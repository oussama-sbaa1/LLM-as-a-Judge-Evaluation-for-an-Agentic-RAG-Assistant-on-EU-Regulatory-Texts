"""Choose the shared core of questions that all three annotators label (their 3 variants each, about 100 answers).

python -I choose_core.py <folder Oussama_RAG (or its working copy)>
Reads the question files, the two workbooks and rule_groups.csv; writes core_questions.csv into that folder.
The choice is random with a fixed seed, made before any answer is seen, and stratified:
per law 17 questions = 2 EN/FR pairs of the extra batch (same rule in both languages, for the language test),
1 abstain item of each batch, 5 answerable items of Oussama's batch and 6 of the extra batch, with 17 EN and 17 FR overall.
The labelling order interleaves law and language, so that any first part of the list stays balanced.
"""
import json, random, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, r'D:\Temp\pylibs_mlta')
sys.stdout.reconfigure(encoding='utf-8')
import openpyxl

root = Path(sys.argv[1])
FILES = [('OS', root / 'Oussama_questions' / 'Oussama_50_Questions.jsonl', root / 'Oussama_questions' / 'Oussama_50_Ground_Truth_Drafts.xlsx'),
         ('EX', root / 'Extra_questions' / 'Extra_100_Questions.jsonl', root / 'Extra_questions' / 'Extra_100_Ground_Truth.xlsx')]
Q = {}
for batch, jsonl, xlsx in FILES:
    action = {str(r[0]): str(r[1]).strip() for r in openpyxl.load_workbook(xlsx, read_only=True)['Answer key'].iter_rows(min_row=4, values_only=True) if r[0]}
    for line in jsonl.read_text(encoding='utf-8').splitlines():
        if line.strip():
            q = json.loads(line)
            Q[q['id']] = dict(q, batch=batch, action=action[q['id']])
GROUP = {}
for line in (root / 'rule_groups.csv').read_text(encoding='utf-8').splitlines()[1:]:
    qid, group = line.split(',')[:2]
    GROUP[qid] = group
assert len(Q) == 150 and set(Q) == set(GROUP)

PAIRS = [(f'EX-{a:03d}', f'EX-{a + 1:03d}') for a in (1, 3, 5, 7, 9, 51, 53, 55, 57, 59)]
in_pair = {x for p in PAIRS for x in p}
for a, b in PAIRS:
    assert Q[a]['law'] == Q[b]['law'] and {Q[a]['language'], Q[b]['language']} == {'EN', 'FR'}, (a, b)
TARGET_EN = {'GDPR': 9, 'EU AI Act': 8}            # 17 EN and 17 FR in all

rng = random.Random(20261205)
core = []
for law in ('GDPR', 'EU AI Act'):
    pool = lambda batch, action: sorted(i for i, q in Q.items() if q['law'] == law and q['batch'] == batch
                                        and q['action'] == action and i not in in_pair)
    law_pairs = [p for p in PAIRS if Q[p[0]]['law'] == law]
    for attempt in range(10000):
        pick = [x for p in rng.sample(law_pairs, 2) for x in p]
        pick += rng.sample(pool('OS', 'Abstain'), 1) + rng.sample(pool('EX', 'Abstain'), 1)
        pick += rng.sample(pool('OS', 'Answer'), 5) + rng.sample(pool('EX', 'Answer'), 6)
        if sum(Q[i]['language'] == 'EN' for i in pick) == TARGET_EN[law]:
            break
    core += pick

# labelling order: round robin over (law, language), each stratum in a random order
strata = {}
for i in core:
    strata.setdefault((Q[i]['law'], Q[i]['language']), []).append(i)
for key in strata:
    rng.shuffle(strata[key])
order, keys = [], sorted(strata)
while any(strata.values()):
    for key in keys:
        if strata[key]:
            order.append(strata[key].pop())
pair_of = {a: f'{a}/{b}' for a, b in PAIRS} | {b: f'{a}/{b}' for a, b in PAIRS}
with open(root / 'core_questions.csv', 'w', encoding='utf-8', newline='\n') as f:
    f.write('order,question_id,law,language,expected_action,batch,rule_group,en_fr_pair\n')
    for n, i in enumerate(order, 1):
        q = Q[i]
        f.write(f"{n},{i},{q['law']},{q['language']},{q['action']},{q['batch']},{GROUP[i]},{pair_of.get(i, '')}\n")
print(len(order), 'core questions:', Counter((Q[i]['law'], Q[i]['language']) for i in order))
print('actions:', Counter((Q[i]['law'], Q[i]['action']) for i in order), '| batches:', Counter(Q[i]['batch'] for i in order))
print('rule groups in the core:', len({GROUP[i] for i in order}))
print('order:', ' '.join(order))
