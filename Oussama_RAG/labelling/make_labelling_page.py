"""Build the blind labelling page of the shared core (about 100 answers) from the RAG notebook's answer files.

Section 13 of the RAG notebook calls build(). It can also be run by hand:
    python make_labelling_page.py <Oussama_RAG folder> <folder with answers_V*.jsonl> <output folder>

It writes Blind_labelling_core.html: a single page that works offline in any browser. Each annotator types their
name, scores every answer with the review guide, and downloads human_labels_<name>.csv, in the format that the judge
(O3) and jury (O4) notebooks read. The page never shows which variant wrote an answer, nor any judge score.
"""
import base64
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

QUESTION_FILES = ['Oussama_questions/Oussama_50_Questions.jsonl', 'Extra_questions/Extra_100_Questions.jsonl']
WORKBOOKS = ['Oussama_questions/Oussama_50_Ground_Truth_Drafts.xlsx', 'Extra_questions/Extra_100_Ground_Truth.xlsx']
VARIANTS = ['V0', 'V1', 'V2']
SEED = 'mlta-core-2026'          # fixes the order of the answers inside a question; it says nothing about the variant
CRITERIA = ['faithfulness', 'relevance', 'completeness']
GUIDE_FALLBACK = {               # the "Review guide" sheet of the workbooks, used if the sheet cannot be read
    'faithfulness': '2 = all material claims supported by the evidence supplied with the answer. 1 = a minor '
                    'unsupported detail. 0 = a central claim is unsupported or contradicted. For an abstention, check '
                    'whether any added factual claim is supported.',
    'relevance': '2 = directly addresses the question. 1 = partly addresses it or adds distracting material. '
                 '0 = addresses another issue. A justified abstention can fully address a question.',
    'completeness': '2 = covers every material point in the approved key. 1 = covers some but misses a condition or '
                    'requested part. 0 = misses the core answer. For an abstention item, full credit requires '
                    'identifying what the texts cannot establish.',
}


def read_workbooks(root):
    """{question id: (expected action, reference answer)} from the "Answer key" sheets, and the review guide."""
    import openpyxl
    keys, guide = {}, dict(GUIDE_FALLBACK)
    for rel in WORKBOOKS:
        book = openpyxl.load_workbook(root / rel, read_only=True, data_only=True)
        rows = list(book['Answer key'].iter_rows(min_row=3, values_only=True))
        header = [str(h).strip() if h is not None else '' for h in rows[0]]
        i_id, i_action, i_ref = (header.index(name) for name in ('ID', 'Expected action', 'Draft reference answer'))
        for row in rows[1:]:
            if row and row[i_id]:
                keys[str(row[i_id]).strip()] = (str(row[i_action]).strip(), str(row[i_ref]).strip())
        if 'Review guide' in book.sheetnames:
            for row in book['Review guide'].iter_rows(values_only=True):
                if row and row[0] and len(row) > 1 and row[1]:
                    for c in CRITERIA:
                        if str(row[0]).strip().lower().startswith(c):
                            guide[c] = str(row[1]).strip()
    return keys, guide


def build(root, answers_dir, out_dir, variants=VARIANTS):
    """Write the page into out_dir and return a short summary (questions, cards, answers, missing answers, path)."""
    root, answers_dir, out_dir = Path(root), Path(answers_dir), Path(out_dir)
    questions = {}
    for rel in QUESTION_FILES:
        for line in (root / rel).read_text(encoding='utf-8').splitlines():
            if line.strip():
                q = json.loads(line)
                questions[q['id']] = q
    with open(root / 'core_questions.csv', encoding='utf-8') as f:
        core = sorted(csv.DictReader(f), key=lambda r: int(r['order']))
    keys, guide = read_workbooks(root)

    by_text = {q['question']: q for q in questions.values()}
    latest = {}                                   # (question id, variant) -> its latest saved answer
    for variant in variants:
        path = answers_dir / f'answers_{variant}.jsonl'
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            q = by_text.get(record['question'])
            if q is not None and not record.get('failed'):
                latest[(q['id'], record.get('variant', variant))] = record

    page, missing, n_answers = [], [], 0
    for row in core:
        qid = row['question_id']
        q = questions[qid]
        action, reference = keys[qid]
        groups = {}                               # identical answer and passages (often V1 and V2): shown once
        for variant in variants:
            record = latest.get((qid, variant))
            if record is None:
                missing.append(f'{qid} {variant}')
                continue
            passages = [[e['label'], e.get('text', '(passage text not saved)')] for e in record['evidence']]
            signature = hashlib.sha1(json.dumps([record['answer'], passages], ensure_ascii=False).encode('utf-8')).hexdigest()
            group = groups.setdefault(signature, dict(text=record['answer'], passages=passages, variants=[]))
            group['variants'].append(variant)
            n_answers += 1
        cards = []
        for signature, group in groups.items():
            card_id = 'R' + hashlib.sha1(f'{SEED}|{qid}|{signature}'.encode('utf-8')).hexdigest()[:10]
            key = base64.b64encode(','.join(f'{qid}|{v}' for v in group['variants']).encode('ascii')).decode('ascii')
            cards.append(dict(row=card_id, k=key, text=group['text'],
                              passages=[dict(label=label, text=text) for label, text in group['passages']]))
        cards.sort(key=lambda c: c['row'])        # a fixed order, unrelated to the variant
        page.append(dict(n=int(row['order']), qid=qid, lang=q['language'], law=q['law'], question=q['question'],
                         action=action, reference=reference, answers=cards))

    data = dict(built=time.strftime('%Y-%m-%d %H:%M'), missing=missing, guide=guide, questions=page)
    blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / 'Blind_labelling_core.html'
    target.write_text(TEMPLATE.replace('__DATA__', blob), encoding='utf-8')
    return dict(questions=len(page), cards=sum(len(p['answers']) for p in page), answers=n_answers,
                missing=missing, path=target)


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blind labelling of the core answers</title>
<style>
  :root { --ink: #1d2433; --soft: #5b6475; --line: #d9dee7; --bg: #f6f7f9; --accent: #1f5fae; --ok: #2e7d4f; --warn: #b3261e; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--ink); background: var(--bg); }
  header { position: sticky; top: 0; z-index: 5; background: #fff; border-bottom: 1px solid var(--line); padding: 10px 16px; }
  .bar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; max-width: 1100px; margin: 0 auto; }
  .bar input[type=text] { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; font: inherit; width: 160px; }
  button { font: inherit; padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; background: #fff; cursor: pointer; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button:disabled { opacity: .45; cursor: default; }
  #progress { color: var(--soft); margin-left: auto; }
  #nav { display: flex; flex-wrap: wrap; gap: 4px; max-width: 1100px; margin: 8px auto 0; }
  #nav button { padding: 2px 0; width: 30px; font-size: 12px; }
  #nav button.part { background: #fff4d6; }
  #nav button.done { background: #dff1e5; border-color: #9fd1b0; }
  #nav button.here { outline: 2px solid var(--accent); }
  main { max-width: 1100px; margin: 0 auto; padding: 16px; }
  .banner { background: #fde7e5; border: 1px solid #f2b8b5; color: var(--warn); padding: 10px 14px; border-radius: 8px; margin-bottom: 14px; }
  details.box { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 8px 14px; margin-bottom: 14px; }
  details.box summary { cursor: pointer; font-weight: 600; }
  .guide dt { font-weight: 600; margin-top: 6px; }
  .guide dd { margin: 0 0 4px 0; }
  section.q { display: none; }
  section.q.shown { display: block; }
  .qhead { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 12px 16px; margin-bottom: 14px; }
  .meta { color: var(--soft); font-size: 13px; }
  .question { font-size: 17px; font-weight: 600; margin: 6px 0 10px; }
  .ref { background: #eef4fb; border-left: 4px solid var(--accent); padding: 8px 12px; border-radius: 4px; white-space: pre-wrap; }
  article { background: #fff; border: 1px solid var(--line); border-radius: 8px; padding: 12px 16px; margin-bottom: 14px; }
  article.complete { border-color: #9fd1b0; }
  article h3 { margin: 0 0 8px; font-size: 16px; }
  .passages { max-height: 20em; overflow: auto; background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 6px 10px; margin: 6px 0 10px; }
  .passage { margin: 6px 0 10px; white-space: pre-wrap; font-size: 14px; }
  .passage b { display: block; color: var(--accent); }
  .answer { white-space: pre-wrap; border: 1px solid var(--line); border-radius: 6px; padding: 8px 12px; margin-bottom: 10px; }
  .crit { display: grid; grid-template-columns: 130px auto 1fr; gap: 8px; align-items: center; padding: 4px 0; border-top: 1px dashed var(--line); }
  .crit .name { font-weight: 600; }
  .crit .hint { color: var(--soft); font-size: 13px; }
  .crit label { margin-right: 10px; white-space: nowrap; cursor: pointer; }
  textarea { width: 100%; min-height: 2.4em; font: inherit; padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; margin-top: 6px; }
  .pager { display: flex; justify-content: space-between; gap: 10px; margin: 8px 0 30px; }
  .needname { color: var(--warn); font-weight: 600; }
</style>
</head>
<body>
<header>
  <div class="bar">
    <strong>Blind labelling</strong>
    <label>Your first name <input type="text" id="who" placeholder="e.g. Nada" autocomplete="off"></label>
    <button class="primary" id="download">Download my labels</button>
    <button id="load">Load labels from a file</button>
    <input type="file" id="file" accept=".csv" hidden>
    <button id="next-open">First unfinished answer</button>
    <span id="progress"></span>
  </div>
  <div id="nav"></div>
</header>
<main>
  <div id="banner"></div>
  <details class="box" id="howto" open>
    <summary>How to label (read once)</summary>
    <ol>
      <li>Type your first name above. Your labels are kept in this browser as you go, under that name.</li>
      <li>For each question, read the question and the reference answer. Then, for each answer, read the passages given with it and the answer itself, and give the three scores with the review guide.</li>
      <li>Judge <b>faithfulness</b> only against the passages shown with that answer, not against what you know of the law. Judge <b>completeness</b> against the reference answer.</li>
      <li>Some questions have fewer than three answers: when two versions of the assistant wrote the same answer from the same passages, it is shown once.</li>
      <li>Work alone, and do not discuss the answers with the others until all three of you have finished.</li>
      <li>At the end of each session, click <b>Download my labels</b> and keep the file: it is also your backup. When you have finished, send <code>human_labels_&lt;name&gt;.csv</code> to Oussama, or put it in the repo folder <code>Oussama_RAG/human_labels/</code>.</li>
      <li>If time runs short, label in the order shown and stop at the end of a question. All three of you should stop at the same question.</li>
    </ol>
  </details>
  <details class="box guide" open>
    <summary>Review guide (scores 0 to 2)</summary>
    <dl id="guide"></dl>
  </details>
  <div id="questions"></div>
</main>
<script>
const DATA = __DATA__;
const CRIT = ['faithfulness', 'relevance', 'completeness'];
const HINT = {
  faithfulness: '2 every material claim supported by the passages | 1 a minor unsupported detail | 0 a central claim unsupported or contradicted',
  relevance: '2 directly addresses the question | 1 partly, or adds distracting material | 0 addresses another issue',
  completeness: '2 every material point of the reference | 1 misses a condition or a requested part | 0 misses the core answer'
};
const STORE = 'mlta-blind-labels|';
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const rich = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>');
const cards = DATA.questions.flatMap(q => q.answers.map(a => ({q, a})));
let who = localStorage.getItem('mlta-blind-annotator') || '';
let labels = {};
let current = Math.min(+(localStorage.getItem('mlta-blind-question') || 0), DATA.questions.length - 1);

function loadLabels() { labels = who ? JSON.parse(localStorage.getItem(STORE + who) || '{}') : {}; }
function saveLabels() { if (who) localStorage.setItem(STORE + who, JSON.stringify(labels)); }
function complete(row) { const l = labels[row]; return !!l && CRIT.every(c => l[c] !== undefined && l[c] !== null); }
function started(row) { const l = labels[row]; return !!l && CRIT.some(c => l[c] !== undefined && l[c] !== null); }

function render() {
  if (DATA.missing.length) {
    document.getElementById('banner').innerHTML = '<div class="banner"><b>This page is incomplete:</b> ' +
      DATA.missing.length + ' answers of the core are missing (' + esc(DATA.missing.slice(0, 8).join(', ')) +
      (DATA.missing.length > 8 ? ', ...' : '') + '). Run section 12 of the RAG notebook again, then use the new page. Do not start labelling with this one.</div>';
  }
  document.getElementById('guide').innerHTML = CRIT.map(c =>
    '<dt>' + c[0].toUpperCase() + c.slice(1) + '</dt><dd>' + esc(DATA.guide[c]) + '</dd>').join('');
  const total = DATA.questions.length;
  document.getElementById('questions').innerHTML = DATA.questions.map((q, i) => {
    const answers = q.answers.map((a, j) => {
      const letter = String.fromCharCode(65 + j);
      const passages = a.passages.length ? a.passages.map(p =>
        '<div class="passage"><b>[' + esc(p.label) + ']</b>' + esc(p.text) + '</div>').join('') : '<div class="passage">(no passages)</div>';
      const crit = CRIT.map(c => '<div class="crit"><span class="name">' + c[0].toUpperCase() + c.slice(1) + '</span><span>' +
        [0, 1, 2].map(v => '<label><input type="radio" name="' + a.row + '|' + c + '" value="' + v + '"> ' + v + '</label>').join('') +
        '</span><span class="hint">' + esc(HINT[c]) + '</span></div>').join('');
      return '<article id="' + a.row + '"><h3>Answer ' + letter + '</h3>' +
        '<details open><summary>Passages given with this answer (' + a.passages.length + ')</summary><div class="passages">' + passages + '</div></details>' +
        '<div class="answer">' + rich(a.text) + '</div>' + crit +
        '<textarea data-row="' + a.row + '" placeholder="Comment (optional): what is wrong or missing"></textarea></article>';
    }).join('');
    return '<section class="q" id="q' + i + '"><div class="qhead"><div class="meta">Question ' + q.n + ' of ' + total + ' | ' +
      (q.lang === 'FR' ? 'French' : 'English') + ' | ' + esc(q.law) + ' | ' + esc(q.qid) + '</div>' +
      '<div class="question">' + esc(q.question) + '</div>' +
      '<div class="ref"><b>Reference answer</b> (expected action: ' + esc(q.action) + ')\n' + esc(q.reference) + '</div></div>' +
      answers + '<div class="pager"><button data-go="' + (i - 1) + '"' + (i === 0 ? ' disabled' : '') + '>Previous question</button>' +
      '<button class="primary" data-go="' + (i + 1) + '"' + (i === total - 1 ? ' disabled' : '') + '>Next question</button></div></section>';
  }).join('');
  document.getElementById('nav').innerHTML = DATA.questions.map((q, i) =>
    '<button data-go="' + i + '" title="Question ' + q.n + '">' + q.n + '</button>').join('');
}

function fill() {
  document.querySelectorAll('input[type=radio]').forEach(r => {
    const [row, c] = r.name.split('|');
    r.checked = !!labels[row] && String(labels[row][c]) === r.value;
    r.disabled = !who;
  });
  document.querySelectorAll('textarea').forEach(t => { t.value = (labels[t.dataset.row] || {}).comment || ''; t.disabled = !who; });
  status();
}

function status() {
  const done = cards.filter(x => complete(x.a.row)).length;
  document.getElementById('progress').innerHTML = who ? done + ' of ' + cards.length + ' answers labelled'
    : '<span class="needname">Type your first name to start</span>';
  document.querySelectorAll('article').forEach(a => a.classList.toggle('complete', complete(a.id)));
  document.querySelectorAll('#nav button').forEach((b, i) => {
    const rows = DATA.questions[i].answers.map(a => a.row);
    b.classList.toggle('done', rows.every(complete));
    b.classList.toggle('part', !rows.every(complete) && rows.some(started));
    b.classList.toggle('here', i === current);
  });
}

function show(i) {
  if (i < 0 || i >= DATA.questions.length) return;
  current = i;
  localStorage.setItem('mlta-blind-question', String(i));
  document.querySelectorAll('section.q').forEach((s, j) => s.classList.toggle('shown', j === i));
  status();
  window.scrollTo(0, 0);
}

function localTime() {
  const d = new Date(), pad = n => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
}

function cell(v) { const s = v === undefined || v === null ? '' : String(v); return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }

function csvText() {
  const lines = ['question_id,variant,annotator,faithfulness,relevance,completeness,comment,card,labelled_at'];
  let n = 0;
  cards.forEach(({a}) => {
    if (!complete(a.row)) return;
    const l = labels[a.row];
    n += 1;
    atob(a.k).split(',').forEach(pair => {
      const [qid, variant] = pair.split('|');
      lines.push([qid, variant, who, l.faithfulness, l.relevance, l.completeness, l.comment || '', a.row, l.time || ''].map(cell).join(','));
    });
  });
  return {text: lines.join('\r\n') + '\r\n', n};
}

function download() {
  if (!who) { alert('Type your first name first.'); return; }
  const {text, n} = csvText();
  const blob = new Blob(['\ufeff' + text], {type: 'text/csv;charset=utf-8'});
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = 'human_labels_' + who.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '_') + '.csv';
  document.body.appendChild(link); link.click(); link.remove();
  if (n < cards.length) alert(n + ' of ' + cards.length + ' answers are fully labelled. The file holds those ' + n + '; keep going and download again later.');
}

function parseCsv(text) {
  const rows = []; let row = [], field = '', quoted = false;
  text = text.replace(/^\ufeff/, '');
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') quoted = false;
      else field += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ',') { row.push(field); field = ''; }
    else if (ch === '\n' || ch === '\r') { if (ch === '\r' && text[i + 1] === '\n') i++; row.push(field); rows.push(row); row = []; field = ''; }
    else field += ch;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  return rows.filter(r => r.some(x => x !== ''));
}

function loadFile(file) {
  file.text().then(text => {
    const rows = parseCsv(text);
    const head = rows.shift() || [];
    const at = name => head.indexOf(name);
    const cardOf = {};
    cards.forEach(({a}) => atob(a.k).split(',').forEach(pair => { cardOf[pair] = a.row; }));
    let name = who, n = 0;
    rows.forEach(r => {
      const row = cardOf[r[at('question_id')] + '|' + r[at('variant')]];
      if (!row) return;
      if (!name && at('annotator') >= 0) name = r[at('annotator')];
      labels[row] = {comment: at('comment') >= 0 ? r[at('comment')] : '', time: at('labelled_at') >= 0 ? r[at('labelled_at')] : ''};
      CRIT.forEach(c => { if (r[at(c)] !== '' && r[at(c)] !== undefined) labels[row][c] = +r[at(c)]; });
      n += 1;
    });
    if (!who && name) { who = name; document.getElementById('who').value = who; localStorage.setItem('mlta-blind-annotator', who); }
    saveLabels(); fill();
    alert(n + ' labels loaded for ' + (who || 'nobody: type your first name and load the file again') + '.');
  });
}

render();
document.getElementById('who').value = who;
loadLabels(); fill(); show(current);
document.getElementById('who').addEventListener('change', e => {
  who = e.target.value.trim();
  localStorage.setItem('mlta-blind-annotator', who);
  loadLabels(); fill();
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.type === 'radio' && who) {
    const [row, c] = t.name.split('|');
    labels[row] = Object.assign(labels[row] || {}, {[c]: +t.value, time: localTime()});
    saveLabels(); status();
  }
});
document.addEventListener('input', e => {
  const t = e.target;
  if (t.tagName === 'TEXTAREA' && who) { labels[t.dataset.row] = Object.assign(labels[t.dataset.row] || {}, {comment: t.value}); saveLabels(); }
});
document.addEventListener('click', e => {
  const go = e.target.dataset && e.target.dataset.go;
  if (go !== undefined) show(+go);
});
document.getElementById('download').addEventListener('click', download);
document.getElementById('load').addEventListener('click', () => document.getElementById('file').click());
document.getElementById('file').addEventListener('change', e => { if (e.target.files[0]) loadFile(e.target.files[0]); e.target.value = ''; });
document.getElementById('next-open').addEventListener('click', () => {
  const i = DATA.questions.findIndex(q => q.answers.some(a => !complete(a.row)));
  if (i >= 0) { show(i); const a = DATA.questions[i].answers.find(a => !complete(a.row)); document.getElementById(a.row).scrollIntoView(); }
  else alert('Every answer is labelled. Download your labels.');
});
</script>
</body>
</html>
'''

if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    summary = build(*sys.argv[1:4])
    print(f"{summary['questions']} questions, {summary['cards']} cards for {summary['answers']} answers -> {summary['path']}")
    if summary['missing']:
        print(f"{len(summary['missing'])} core answers missing: {summary['missing']}")
