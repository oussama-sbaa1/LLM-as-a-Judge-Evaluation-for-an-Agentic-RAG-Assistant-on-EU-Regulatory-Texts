# Can We Trust the Judge?

**Validating LLM-as-a-Judge Evaluation for an Agentic RAG Assistant on EU Regulatory Texts**

A project by Oussama Sbaa, Nada Malki and Manar Benabirez for the MLTA course of the Master Data and Intelligence for Smart Systems at Claude Bernard Lyon 1 University (Fall 2026), supervised by Prof. Chao Zhang.

[Slides (PDF)](docs/Can_We_Trust_the_Judge_slides.pdf) | [Notebooks](notebooks/) | [Results](results/) | [How to run](#how-to-run)

RAG assistants are usually graded by another LLM, and that judge is rarely checked against people. Yet an LLM judge can be swayed by the order and the length of the answers, and it may prefer text written by its own model family. On legal questions, where an unsupported claim or a wrong refusal has real consequences, an unchecked judge is a weak basis for evaluation.

We built a RAG assistant that answers questions on the EU AI Act and the GDPR in English and French, and used its answers to test three kinds of judges: a large model behind an API, small open models scoring alone, and a jury in which the small models discuss each answer before a final verdict. Our research question:

> Can an LLM judge be trusted to score a regulatory RAG assistant, and can a cheap jury of small open models get within 0.05 kappa of a large API judge, at under 10% of its cost?

## Main findings

- The large API judge, GPT OSS 120B on Groq, matched all three of our scores on 44 of the 50 answers. It was the only judge to give all 4 wrong refusals a completeness of 0, as our scoring guide requires.
- Small open models scoring alone matched between 36 answers (Qwen 2.5 7B) and 45 (Mistral 7B). Mistral's lead rests on 3 wrong refusals it scored 2 on every criterion, and only Llama 3.1 8B caught wrong refusals (3 of 4).
- The jury of the three small models matched 40 answers. Its quadratic weighted kappa with the API judge averages 0.23, and its estimated gap on completeness is about 0.5, ten times the 0.05 margin we aimed for.
- The API judge is the cheaper option as well, at $0.33 per 1,000 answers against $1.91 for a single round of the small judges on Kaggle GPUs.

On our 50 questions, the large API judge is both the more reliable and the cheaper choice.

## The RAG assistant

![The five steps of the RAG assistant: question, hybrid search, reranking, refusal gate and answer](docs/img/rag_pipeline.png)

The corpus is the official English and French text of both laws, taken from EUR-Lex with their annexes. Each numbered paragraph becomes one chunk with an ID such as `ai-act/art6/3` (AI Act, Article 6(3)), and the recitals are kept for lookup only.

For each question, our BM25 index and a dense search with BGE M3 (`BAAI/bge-m3`) return 50 chunks each, merged by reciprocal rank fusion (k = 60). The BGE reranker v2 M3 (`BAAI/bge-reranker-v2-m3`) reads the question together with each candidate and gives it a score between 0 and 1. When the best chunk scores under 0.584, the assistant replies "Insufficient evidence" without calling the LLM. Otherwise Gemma 4 31B (`gemma-4-31b-it`, through the Gemini API, temperature 0) writes the answer from the 5 best passages, with citations such as "AI Act, Article 6(3)".

Before generation, the assistant follows the cross references in those passages. They are found in the English text with regular expressions (for example "referred to in Annex III") and fetched with an article lookup that returns the exact provision for a reference such as "GDPR Article 20(1)". The French chunks share the same IDs, so both languages benefit. Section 11 of the notebook wraps these tools in a DSPy ReAct agent that decides on its own when to call them. That agent is still experimental and off by default (`RUN_AGENT = False`), so every result below comes from the fixed pipeline.

We chose Gemma on purpose: a judge may favour answers written by its own model family, and none of our judges comes from Google.

## Data

| Set | Size | Role |
|---|---|---|
| EU AI Act and GDPR, official texts from EUR-Lex | 2 laws in English and French | Corpus for search and lookup |
| AI Act Evaluation Benchmark (2026, CC BY 4.0) | 136 English questions, one correct article each | Retrieval test |
| Our questions | 50 questions, 25 in English and 25 in French, on both laws | Answered by the RAG and scored by every judge |
| Extra questions | 20 taken from our bank of 100 | RAG run only |

The benchmark file holds 137 questions. We corrected 2 labels that are clearly wrong and dropped 1 question whose answer does not match its label (`LABEL_FIXES` and `DROP` in notebook 1). Four of our 50 questions have no answer in the law, so the right reply is a refusal. The 20 extra questions, 5 per language and per law, have no reference answer and were not judged.

## The judges

Every judge receives the question, the retrieved passages, the RAG answer and our reference answer, together with a written rubric but no scored examples. It returns a score from 0 to 2 on each criterion with a short reason.

| Criterion | What the judge checks |
|---|---|
| Faithfulness | Are the claims supported by the passages? |
| Relevance | Does the answer address the question? |
| Completeness | Does it cover our reference answer? |

A wrong refusal, "Insufficient evidence" on a question the law does answer, gets completeness 0.

| Judge | Models | Where it ran |
|---|---|---|
| Large API judge | GPT OSS 120B (`openai/gpt-oss-120b`), temperature 0, low reasoning effort | Groq API |
| Small judges | Qwen 2.5 7B Instruct, Llama 3.1 8B Instruct and Mistral 7B Instruct v0.3, each scoring every answer alone with greedy decoding | Kaggle, 2 T4 GPUs |
| Jury | The same three models. Each one revises its assessment after reading the other two, and a chair writes the final verdict. The chair rotates: Qwen 17 answers, Llama 17, Mistral 16. | Kaggle, 2 T4 GPUs |

**How we compare.** We wrote our own answer to each of the 50 questions and scored it 2 on all three criteria. Every judge sees our answer as the reference, never our scores. Because all 150 of our scores are 2, kappa against them would be 0 for every judge. We therefore count how often a judge gives the same score as us, and use quadratic weighted kappa to compare the jury with the API judge.

## Results

### Retrieval on the 136 benchmark questions

| Method | R@1 | R@3 | R@5 | R@10 | MRR@10 |
|---|---|---|---|---|---|
| BM25 | 0.625 | 0.794 | 0.890 | 0.941 | 0.729 |
| Dense (BGE M3) | 0.706 | 0.853 | **0.934** | **0.971** | 0.797 |
| Hybrid (BM25 and dense, fused) | 0.728 | 0.875 | 0.904 | 0.949 | 0.808 |
| Hybrid with reranker | **0.757** | **0.882** | 0.926 | **0.971** | **0.827** |

With the reranker, the right article comes first for 75.7% of the questions, against 62.5% for BM25 alone, and MRR@10 rises from 0.729 to 0.827. Dense search alone gives the best top 5 (93.4%). With 136 questions, none of the top-5 gains over BM25 is certain, since every 95% paired bootstrap interval includes zero.

### RAG answers

| | All | Our 50 | Extra 20 |
|---|---|---|---|
| Asked | 70 | 50 | 20 |
| Answered | 57 | 42 | 15 |
| Not answered | 13 | 8 | 5 |

Among our 50, the refusals on questions 24, 25, 49 and 50 were right, since the law has no answer to them. The refusals on questions 5, 6, 10 and 47 were wrong. In all 8 cases the best chunk scored under 0.584, so Gemma was never called. Of the 5 extra questions left unanswered, 3 received "Insufficient evidence" and 2 got no reply because the Gemini server was overloaded.

### Judges against our scores

Answers, out of 50, on which each judge gave the same score as us:

| Judge | Faithfulness | Relevance | Completeness | All three | Wrong refusals with completeness 0 |
|---|---|---|---|---|---|
| GPT OSS 120B (API) | 47 | 46 | 44 | 44 | 4 of 4 |
| Qwen 2.5 7B | 50 | 48 | 36 | 36 | 0 of 4 |
| Llama 3.1 8B | 48 | 48 | 43 | 43 | 3 of 4 |
| Mistral 7B | 47 | 47 | 45 | 45 | 0 of 4 |
| Jury of the three small models | 45 | 48 | 40 | 40 | 0 of 4 |

Mistral's 45 includes 3 wrong refusals that it scored 2 on every criterion. Leaving the 4 wrong refusals aside, the API judge comes first with 44 of 46, ahead of Llama and Mistral at 42. By language, out of 25 English and 25 French answers, the API judge matched 23 and 21, Qwen 21 and 15, Llama 21 and 22, and Mistral 24 and 21: only Qwen drops clearly in French. The jury did better than the API judge on relevance (48 against 46) and worse on completeness (40 against 44), and it gave every wrong refusal completeness 1 where our guide asks for 0.

### Jury against the API judge

The quadratic weighted kappa between the jury and the API judge is 0.35 on faithfulness, about 0 on relevance and 0.38 on completeness, or 0.23 on average. Measured against our guide on completeness (our scores, with the 4 wrong refusals set to 0), the API judge reaches 0.94 and the jury 0.43, a gap of about 0.5 where we aimed for 0.05.

### Cost per 1,000 answers

| Judge | Runs on | What we measured | List price | Per 1,000 answers |
|---|---|---|---|---|
| GPT OSS 120B | Groq | About 1,350 input and 210 output tokens per answer | $0.15 in, $0.60 out per million tokens | $0.33 |
| Small judges, first round | Kaggle, 2 T4 GPUs | 9.8 seconds per answer | $0.35 per GPU hour | $1.91 |
| Jury, full discussion | Kaggle, 2 T4 GPUs | Not timed | $0.35 per GPU hour | More than $1.91 |

One round of the small judges already costs 5.8 times as much as the API judge, while our target was under 10% of its cost. Compared with a far more expensive model such as GPT 5.5, it would come to 15%. The project itself cost nothing, as it ran on the Groq free plan, the Gemini free tier and Kaggle's free GPUs.

### Answer to the research question

| Question | What we found | Answer |
|---|---|---|
| Can an LLM judge be trusted? | The API judge gave our three scores on 44 of 50 answers and caught all 4 wrong refusals. | Yes, on our 50 questions |
| Can small judges do it alone? | Mistral 45, Llama 43 and Qwen 36 out of 50. Only Llama caught wrong refusals (3 of 4). | Partly |
| Does the language matter? | Qwen matched 21 English answers but only 15 French ones. The other judges differ by 3 or less. | Only for Qwen |
| Is the jury within 0.05 kappa of the API judge? | On completeness, against our guide: 0.94 for the API judge, 0.43 for the jury. | No, the gap is about 0.5 |
| Does the jury cost under 10% of the API judge? | Its first round alone costs 5.8 times as much. | No |

To replace the API judge, a jury of small models would have to give wrong refusals completeness 0 while costing a fraction of what it costs now.

## Limitations

1. **The kappa gap of about 0.5 is only an estimate.** It compares the judges with our own reference on 50 answers, after setting the 4 wrong refusals to completeness 0. Independent human scores could move it.
2. **The costs are estimates.** They come from measured tokens and GPU time at list prices. In practice everything ran on free plans, and the full jury discussion was not timed.
3. **The retrieval test is narrow.** It relies on only 136 benchmark questions, all in English and on the AI Act alone. With so few questions the top-5 gains remain uncertain: every 95% interval includes zero.

## Repository layout

```
notebooks/
  1_rag_assistant.ipynb           RAG pipeline, retrieval test, answers to the 70 questions
  2_large_api_judge.ipynb         GPT OSS 120B scores the 50 answers through the Groq API
  3_small_judges.ipynb            Qwen, Llama and Mistral score the same answers, each alone
  4_jury_of_small_judges.ipynb    the small models deliberate; agreement and cost
data/
  eur-lex/                        AI Act and GDPR in English and French (official HTML)
  ai-act-benchmark/qa_pairs.json  benchmark questions for the retrieval test
  questions/                      our 50 questions with reference answers, plus the bank of 100 extra questions
labelling/make_labelling_page.py  offline page for scoring the answers blind
results/                          CSV outputs of the final runs
docs/                             presentation slides and the pipeline figure
```

| Result file | Content |
|---|---|
| [`retrieval_eval.csv`](results/retrieval_eval.csv) | Recall at 1, 3, 5 and 10 and MRR@10 per retrieval method, with the R@5 gain over BM25 and its 95% interval |
| [`api_judge_scores_50.csv`](results/api_judge_scores_50.csv) | Scores and reasons of GPT OSS 120B for the 50 answers |
| [`small_judges_scores_50.csv`](results/small_judges_scores_50.csv) | Scores and reasons of each small judge alone, next to the API judge |
| [`jury_scores_50.csv`](results/jury_scores_50.csv) | Final jury verdicts with the chair of each answer, next to the API judge |

Tools: Python, PyTorch, Hugging Face Transformers and sentence-transformers, DSPy, NumPy and pandas, BeautifulSoup, openpyxl, the Gemini and Groq APIs, Kaggle GPUs.

## How to run

The notebooks were written for Kaggle, which offers free T4 GPUs, and they run on Google Colab too. Each notebook installs its own dependencies in its first cell and reads the output of the previous one, so run them in order.

Add the keys below as Kaggle secrets (Add-ons > Secrets) and turn on Internet in the notebook settings.

| Secret | Used by | Where to get it |
|---|---|---|
| `GEMINI_API_KEY` | Notebook 1, and notebook 2 if some answers are missing | Google AI Studio, free tier |
| `GROQ_API_KEY` | Notebook 2 | Groq console, free plan (paid organisations may be billed) |
| `HF_TOKEN` | Notebooks 3 and 4 | Hugging Face read token, after accepting the Llama 3.1 licence |

1. **RAG assistant** (`notebooks/1_rag_assistant.ipynb`, GPU T4 x2). Use Save Version > Save & Run All. The notebook clones this repository, builds the index, runs the retrieval test and writes the 70 answers to `outputs/v2_70/answers_V2.jsonl`. The first run takes about 10 minutes, most of it spent downloading the two search models.
2. **Large API judge** (`notebooks/2_large_api_judge.ipynb`, no GPU). Add the saved output of notebook 1 as an input and run everything once with `LIMIT = 1` as a test. Set `LIMIT = 50` for the full run; the checkpoint skips answers that are already scored. The scores land in `judge_team_v2_50/` and in `judge_50_backup.zip`.
3. **Small judges** (`notebooks/3_small_judges.ipynb`, GPU T4 x2). Add `judge_50_backup.zip` or the output of notebook 2 as an input and run all. Each model writes its scores to `small_judges_v2_50/small_v2_<model>.json`.
4. **Jury** (`notebooks/4_jury_of_small_judges.ipynb`, GPU T4 x2). Add the outputs of notebooks 2 and 3 and run all. The verdicts, the full deliberation log, the agreement tables and the cost comparison are written to `cheap_judge_v2_50/`.

To compare the judges with your own scores, open `v2_70/labelling/Blind_labelling_core.html`, built by section 13 of notebook 1. The page works offline: each reviewer scores the 50 answers without seeing any judge score and downloads `human_labels_<name>.csv`, which notebooks 2 to 4 read when it is attached.

## Sources

- Regulation (EU) 2024/1689 (AI Act) and Regulation (EU) 2016/679 (GDPR), official English and French texts from [EUR-Lex](https://eur-lex.europa.eu).
- AI Act Evaluation Benchmark (2026), released under CC BY 4.0, for the retrieval test.
- Models: Gemma 4 31B (Google), GPT OSS 120B (OpenAI, served by Groq), Qwen 2.5 7B Instruct, Llama 3.1 8B Instruct, Mistral 7B Instruct v0.3, and BGE M3 with the BGE reranker v2 M3 (BAAI).
