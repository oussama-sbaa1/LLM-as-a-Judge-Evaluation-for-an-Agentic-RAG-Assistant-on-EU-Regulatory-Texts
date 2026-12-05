# Oussama_RAG: RAG assistant, small judges (O3) and cheap jury (O4)

Three notebooks, run in this order. Each one reads the output of the previous one. All three run on Kaggle (recommended) or Colab, and download the data from this repo by themselves.

| Step | Notebook | What it does | Kaggle settings |
|---|---|---|---|
| 1 | `RAG_v2_hybrid_lookup_crossref.ipynb` | The RAG assistant (O1): BM25 + bge-m3 embeddings merged by rank fusion, bge-reranker-v2-m3, article lookup, cross-reference follow-up and abstention. Answers are written by Gemma 4 31B (`gemma-4-31b-it`) through the Gemini API. Three variants are compared: V0, V1 and V2. Section 12 answers the 150 questions of our question files with each variant and saves `answers_V0/V1/V2.jsonl` with the passages of each answer. Section 13 builds the blind labelling page for our human labels. | GPU T4 x2, internet on, secret `GEMINI_API_KEY` |
| 2 | `judges/Judges_O3_small_models.ipynb` | O3: three small open judges (Qwen2.5-7B-Instruct, Llama-3.1-8B-Instruct, Mistral-7B-Instruct-v0.3), each on its own, grade every answer with our review guide (faithfulness, relevance, completeness, 0 to 2) and the reference answer. The big API judge (gpt-oss-120b, OpenAI's open-weight model with 120 billion parameters, free through NVIDIA's API) grades the core answers, and so does Gemma 4 31B, the model that wrote the answers, for the family test. Section 7 compares each judge with our human labels. Section 8 runs the bias tests on copies of the core answers: planted errors, padding, the order of two answers, language and model family. Saves `judgments_<judge>.jsonl`, `pairwise_<judge>.jsonl`, `judgments_current.csv` and the `bias_*.csv` tables. | GPU T4 x2, internet on, secrets `HF_TOKEN`, `NVIDIA_API_KEY` and `GEMINI_API_KEY`, Add Input: the RAG notebook |
| 3 | `jury/Jury_O4_cheap_judge.ipynb` | O4: the cheap judge, a jury of the three small judges (median of their scores, plus three other rules). Runs no model. Splits the questions into dev and test by rule group, compares every judge and jury with our human labels, measures the kappa gap to the big API judge and the cost per 1,000 evaluations. | Accelerator None, internet on, Add Input: the judge notebook |

## The question set

- `Oussama_questions/`: 50 questions (OS-001 to OS-050) written by Oussama, with `Review_notes_OS-001_to_OS-050.md`, a pre-check of their reference answers.
- `Extra_questions/`: 100 questions (EX-001 to EX-100), drafted with an AI assistant from the official English and French texts. Each passage in the workbook was copied from the project corpus by a script. There are 50 per law, half in English and half in French, with 10 "not in the text" items and 10 pairs that ask the same thing in both languages (for the language test). Their reference answers are marked "Pending": check them like the first batch.
- `rule_groups.csv`: the 150 questions in 83 rule groups. Questions that rely on the same article share a group, so that they always fall on the same side of the dev/test split, as the review guide asks.
- `core_questions.csv`: the 34 questions whose answers (about 100) all three of us label. They were drawn once, at random with a fixed seed (`labelling/choose_core.py`), before any answer was seen: 17 per law, 17 in English and 17 in French.

## Before the first run

- **Gemini key** (RAG notebook): create a free API key in Google AI Studio and add it in Kaggle under Add-ons > Secrets, named `GEMINI_API_KEY`. Never paste a key into a notebook cell or a screenshot.
- **Hugging Face token** (judge notebook): accept the Llama 3.1 licence on huggingface.co (Qwen and Mistral need none), create a token with "Read" access and add it as the Kaggle secret `HF_TOKEN`.
- **NVIDIA key** (judge notebook, big API judge, free): create an account on build.nvidia.com, open the gpt-oss-120b model page, click "Get API Key" and add the key as the Kaggle secret `NVIDIA_API_KEY`. No payment and no card are needed. Without it, the notebook skips the API judge and runs the rest.
- The judge notebook also needs `GEMINI_API_KEY` for its Gemma judge: attach the same secret as in the RAG notebook.

## How to run on Kaggle

1. **RAG:** File > Import Notebook (from this repo), then Save Version > Save & Run All. Section 12 is on (`RUN_QUESTION_SETS = True`); `TEST_QUESTIONS = 5` gives a quick try. The 450 answers take about 30 to 40 minutes, plus Google's waits. If Gemini refuses some answers (error 503, "high demand"), add that saved version to the same notebook with Add Input and run again: saved answers are reused and only the missing ones are asked. Repeat until section 12 prints "150 of 150 answered" for each variant.
2. **Labelling page:** in the Output tab of that saved version, folder `outputs/labelling`, download `Blind_labelling_core.html` (see "Human labels" below).
3. **Judges:** import the judge notebook, attach the three secrets (Add-ons > Secrets), Add Input > Your Work > the RAG notebook version from step 1, then Save Version > Save & Run All. The full run takes about 2 to 3 hours on two T4s: each small judge grades the 450 answers, the core answers again without the guide and without the reference, and the bias copies, while the API judges work at the same time. `TEST_ANSWERS = 15` in section 5 is a quick try on the first 15 answers. If a run stops early, add its saved version as an input and run again: saved judgments are reused.
4. **Jury:** import the jury notebook, Add Input > Your Work > the judge notebook version from step 3, then Run All (a few seconds).

When you switch to a newer version of an input, remove the old one first: each notebook reads the first matching folder it finds.

## Adding your own questions

Use the same format as `Oussama_questions/`, with your own ID prefix:

- a `.jsonl` file with one question per line: `id`, `language` (EN or FR), `law` (GDPR or EU AI Act), `question`;
- a workbook with an "Answer key" sheet (header on row 3): `ID`, `Expected action` (Answer or Abstain), `Draft reference answer`, `Evidence target`, `Review status`.

Then add the `.jsonl` path to `QUESTION_FILES` in section 12 of the RAG notebook, and both paths to `QUESTION_FILES` and `WORKBOOKS` in section 2 of the judge notebook. Answers already saved and judgments already made are reused; only the new questions are processed. When a reference answer is edited, only the answers of that question are graded again.

## Human labels

1. Oussama sends the same `Blind_labelling_core.html` to all three of us. Open it in a recent browser, type your first name, and label every answer with the review guide shown at the top. Your labels stay in that browser as you go.
2. Click **Download my labels** at the end of each session. It gives `human_labels_<name>.csv`, which is also your backup: **Load labels from a file** restores it, on another computer too.
3. When you have finished, put your file in `Oussama_RAG/human_labels/` in the repo, or send it to Oussama. The judge notebook (section 7) and the jury notebook (sections 5 to 8) find it by themselves.

The page never shows which variant wrote an answer, nor any judge score. Label alone, and do not compare labels before all three of us have finished: the agreement between us is one of our results. If time runs short, label in the order shown and stop at the end of a question, all three at the same question.

The file has one row per answer, with the columns `question_id, variant, annotator, faithfulness, relevance, completeness` (scores 0 to 2), followed by `comment`, `card` and `labelled_at`. Labels made another way must use the same first six columns.

## Status (5 December 2026)

- Question set: 150 questions. The reference answers of the extra batch still need the team check.
- RAG: ready for the full run on the 150 questions. Section 13 builds the labelling page from the same run.
- Judges: ready for the full run, with the big API judge, the Gemma judge and the bias tests. Every model and API used is free. The earlier version ran on Kaggle on the first 5 questions, and every reply was readable.
- Jury: ready. It takes `gpt` as the big API judge and reads its price from the judge notebook. The dev/test split follows the rule groups. The comparisons with humans and with the API judge wait for the human labels.
