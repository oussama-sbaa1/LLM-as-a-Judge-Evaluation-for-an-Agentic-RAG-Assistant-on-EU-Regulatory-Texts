# Oussama_RAG: RAG assistant, small judges (O3) and cheap jury (O4)

Three notebooks, run in this order. Each one reads the output of the previous one. All three run on Kaggle (recommended) or Colab, and download the data from this repo by themselves.

| Step | Notebook | What it does | Kaggle settings |
|---|---|---|---|
| 1 | `RAG_v2_hybrid_lookup_crossref.ipynb` | The RAG assistant (O1): BM25 + bge-m3 embeddings merged by rank fusion, bge-reranker-v2-m3, article lookup, cross-reference follow-up and abstention. Answers are written by Gemma 4 31B (`gemma-4-31b-it`) through the Gemini API. Three variants are compared: V0, V1 and V2. Section 12 answers our question files and saves `answers_V0/V1/V2.jsonl` with the passages of each answer. | GPU T4 x2, internet on, secret `GEMINI_API_KEY` |
| 2 | `judges/Judges_O3_small_models.ipynb` | O3: three small open judges (Qwen2.5-7B-Instruct, Llama-3.1-8B-Instruct, Mistral-7B-Instruct-v0.3), each on its own, grade every answer with our review guide (faithfulness, relevance, completeness, 0 to 2) and the reference answer. Saves `judgments_<judge>.jsonl` and `judgments_current.csv`. Section 7 compares each judge with our human labels. | GPU T4 x2, internet on, secret `HF_TOKEN`, Add Input: the RAG notebook |
| 3 | `jury/Jury_O4_cheap_judge.ipynb` | O4: the cheap judge, a jury of the three small judges (median of their scores, plus three other rules). Runs no model. Splits the questions into dev and test, compares every judge and jury with our human labels, measures the kappa gap to the big API judge and the cost per 1,000 evaluations. | Accelerator None, internet on, Add Input: the judge notebook |

## Before the first run

- **Gemini key** (RAG notebook): create a free API key in Google AI Studio and add it in Kaggle under Add-ons > Secrets, named `GEMINI_API_KEY`. Never paste a key into a notebook cell or a screenshot.
- **Hugging Face token** (judge notebook): accept the Llama 3.1 licence on huggingface.co (Qwen and Mistral need none), create a token with "Read" access and add it as the Kaggle secret `HF_TOKEN`.

## How to run on Kaggle

1. **RAG:** File > Import Notebook (from this repo). In section 12 set `RUN_QUESTION_SETS = True` (`TEST_QUESTIONS = 5` for a quick try), then Save Version > Save & Run All. If Gemini refuses some answers (error 503, "high demand"), add that saved version to the same notebook with Add Input and run again: saved answers are reused and only the missing ones are asked.
2. **Judges:** import the judge notebook, Add Input > Your Work > the RAG notebook version from step 1, then Save & Run All. `TEST_ANSWERS = 15` in section 5 grades only the first 15 answers. On two T4s, 14 answers took 11 minutes for the three judges, downloads included.
3. **Jury:** import the jury notebook, Add Input > Your Work > the judge notebook version from step 2, then Run All (a few seconds).

When you switch to a newer version of an input, remove the old one first: each notebook reads the first matching folder it finds.

## Adding your own questions

Use the same format as `Oussama_questions/`, with your own ID prefix:

- a `.jsonl` file with one question per line: `id`, `language` (EN or FR), `law` (GDPR or EU AI Act), `question`;
- a workbook with an "Answer key" sheet (header on row 3): `ID`, `Expected action` (Answer or Abstain), `Draft reference answer`, `Evidence target`, `Review status`.

Then add the `.jsonl` path to `QUESTION_FILES` in section 12 of the RAG notebook, and both paths to `QUESTION_FILES` and `WORKBOOKS` in section 2 of the judge notebook. Answers already saved and judgments already made are reused; only the new questions are processed. When a reference answer is edited, only the answers of that question are graded again.

## Human labels

Save our blind labels as CSV files with `human_labels` in the name (for example `human_labels_nada.csv`), with these columns:

`question_id, variant, annotator, faithfulness, relevance, completeness`

One row per annotator and answer, scores 0 to 2. Label without seeing the variant or the judges' scores, as the review guide in the workbook asks. Put the files in the repo or add them with Add Input > Upload: the judge notebook (section 7) and the jury notebook (sections 5 to 8) find them by themselves.

## Status (5 December 2026)

- RAG: run on Kaggle with section 12 on the first 5 questions.
- Judges: run on Kaggle with all three judges on those answers; every reply was readable.
- Jury: run on Kaggle on those judgments. The comparisons with humans and with the API judge wait for the human labels and for the choice of the API judge.
- `Oussama_questions/Review_notes_OS-001_to_OS-050.md`: pre-check of the 50 reference answers against the official text, for the reviewer of that batch.
