# Oussama_RAG: RAG assistant, small judges and a cheap jury

Two notebooks, run in this order. The second one reads the output of the first. Both run on Kaggle (recommended) or Colab, and download the data from this repo by themselves.

| Step | Notebook | What it does | Kaggle settings |
|---|---|---|---|
| 1 | `RAG_v2_hybrid_lookup_crossref.ipynb` | The RAG assistant: BM25 + bge-m3 embeddings merged by rank fusion, bge-reranker-v2-m3, article lookup, cross-reference follow-up and abstention. Answers are written by Gemma 4 31B (`gemma-4-31b-it`) through the Gemini API. Three variants are compared: V0, V1 and V2. Section 12 answers the 150 questions of our question files with each variant and saves `answers_V0/V1/V2.jsonl` with the passages of each answer. Section 13 builds the blind labelling page for our human labels. | GPU T4 x2, internet on, secret `GEMINI_API_KEY` |
| 2 | `judges/Judges_O3_small_models.ipynb` | Three small open judges (Qwen2.5-7B-Instruct, Llama-3.1-8B-Instruct, Mistral-7B-Instruct-v0.3), each on its own, grade every answer with our review guide (faithfulness, relevance, completeness, 0 to 2) and the reference answer. The jury, our cheap judge, takes the median of their three scores. Section 7 compares each judge and the jury with our human labels, and us with each other. Section 8 gives the cost of the jury per 1,000 answers. | GPU T4 x2, internet on, secret `HF_TOKEN`, Add Input: the RAG notebook |

## The question set

- `Oussama_questions/`: 50 questions (OS-001 to OS-050) written by Oussama, with `Review_notes_OS-001_to_OS-050.md`, a pre-check of their reference answers.
- `Extra_questions/`: 100 questions (EX-001 to EX-100), drafted with an AI assistant from the official English and French texts. Each passage in the workbook was copied from the project corpus by a script. There are 50 per law, half in English and half in French, with 10 "not in the text" items and 10 pairs that ask the same thing in both languages. Their reference answers are marked "Pending": check them like the first batch.
- `rule_groups.csv`: the 150 questions in 83 rule groups (questions that rely on the same article share a group).
- `core_questions.csv`: the 34 questions whose answers (about 100) all three of us label. They were drawn once, at random with a fixed seed (`labelling/choose_core.py`), before any answer was seen: 17 per law, 17 in English and 17 in French.

## Before the first run

- **Gemini key** (RAG notebook): create a free API key in Google AI Studio and add it in Kaggle under Add-ons > Secrets, named `GEMINI_API_KEY`. Never paste a key into a notebook cell or a screenshot.
- **Hugging Face token** (judge notebook): accept the Llama 3.1 licence on huggingface.co (Qwen and Mistral need none), create a token with "Read" access and add it as the Kaggle secret `HF_TOKEN`.

## How to run on Kaggle

1. **RAG:** File > Import Notebook (from this repo), then Save Version > Save & Run All. Section 12 is on (`RUN_QUESTION_SETS = True`); `TEST_QUESTIONS = 5` gives a quick try. The 450 answers take about 30 to 40 minutes, plus Google's waits. If Gemini refuses some answers (error 503, "high demand"), add that saved version to the same notebook with Add Input and run again: saved answers are reused and only the missing ones are asked. Repeat until section 12 prints "150 of 150 answered" for each variant.
2. **Labelling page:** in the Output tab of that saved version, folder `outputs/labelling`, download `Blind_labelling_core.html` (see "Human labels" below).
3. **Judges:** import the judge notebook, attach `HF_TOKEN` (Add-ons > Secrets), Add Input > Your Work > the RAG notebook version from step 1, then Save Version > Save & Run All. The full run takes about an hour on two T4s. `TEST_ANSWERS = 15` in section 5 is a quick try on the first 15 answers. If a run stops early, add its saved version as an input and run again: saved judgments are reused.
4. **Results:** when our three label files are in `Oussama_RAG/human_labels/`, add the saved version of step 3 to the judge notebook as an input, set the Accelerator to None, and Save & Run All again (a few minutes, nothing is graded again). Sections 6 to 8 give the results.

When you switch to a newer version of an input, remove the old one first: each notebook reads the first matching folder it finds.

## Adding your own questions

Use the same format as `Oussama_questions/`, with your own ID prefix:

- a `.jsonl` file with one question per line: `id`, `language` (EN or FR), `law` (GDPR or EU AI Act), `question`;
- a workbook with an "Answer key" sheet (header on row 3): `ID`, `Expected action` (Answer or Abstain), `Draft reference answer`, `Evidence target`, `Review status`.

Then add the `.jsonl` path to `QUESTION_FILES` in section 12 of the RAG notebook, and both paths to `QUESTION_FILES` and `WORKBOOKS` in section 2 of the judge notebook. Answers already saved and judgments already made are reused; only the new questions are processed. When a reference answer is edited, only the answers of that question are graded again.

## Human labels

1. Oussama sends the same `Blind_labelling_core.html` to all three of us. Open it in a recent browser, type your first name, and label every answer with the review guide shown at the top. Your labels stay in that browser as you go.
2. Click **Download my labels** at the end of each session. It gives `human_labels_<name>.csv`, which is also your backup: **Load labels from a file** restores it, on another computer too.
3. When you have finished, put your file in `Oussama_RAG/human_labels/` in the repo, or send it to Oussama. The judge notebook (section 7) finds it by itself.

The page never shows which variant wrote an answer, nor any judge score. Label alone, and do not compare labels before all three of us have finished: the agreement between us is one of our results. If time runs short, label in the order shown and stop at the end of a question, all three at the same question.

The file has one row per answer, with the columns `question_id, variant, annotator, faithfulness, relevance, completeness` (scores 0 to 2), followed by `comment`, `card` and `labelled_at`. Labels made another way must use the same first six columns.

## Status (5 December 2026)

- Question set: 150 questions. The reference answers of the extra batch still need the team check.
- RAG: ready for the full run on the 150 questions. Section 13 builds the labelling page from the same run.
- Judges and jury: ready for the full run. Every model used is free. The comparison with us waits for the human labels.
