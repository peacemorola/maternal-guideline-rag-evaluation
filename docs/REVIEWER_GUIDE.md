# Reviewer guide

## What is being demonstrated?

An engineering pilot for evaluating retrieval, evidence boundaries and abstention in a fixed-source maternal-health question-answering task. It is not a clinical assistant or a completed model-comparison paper.

## A five-minute inspection

1. Read the research design and status in the [README](../README.md).
2. Inspect Q12 in the [test set](../data/test_set_30_DRAFT_v2.csv): its evidence includes an IPV footnote previously removed by a footer crop. The corrected preparation retains it.
3. Inspect Q22, the cell-free DNA question, and the [absence audit](../provenance/absence_audit.json). Keywords are evidence for a draft absence judgment, not proof of absence.
4. Inspect the [BM25 per-question results](../results/retrieval/bm25_per_question.csv). NOT_COVERED is N/A; the primary page, not general secondary context, defines a hit.
5. Inspect any raw A/B/C triple in the [90-answer CSV](../results/generation/scoring_UNSCORED.csv). The answer text is preserved, even when it is only page numbers or a refusal.
6. Compare the [prefilled sheet](../results/scoring/scoring_PREFILLED.csv) against the raw file. Only exact refusals have the explicitly authorized mechanical fields filled. The other 27 rows are untouched.

## What can be checked without a GPU?

`python -m maternal_rag status` validates counts, IDs, page metadata, blank review flags, raw/prefilled row alignment, the exact mechanical rules and the remaining-review list. `python -m unittest discover -s tests -v` checks the metric, diagnostic gate and score-preservation behaviour. Neither command evaluates clinical accuracy.

BM25 can be rerun after supplying the exact source PDF. The default quick review does not require downloading the full guideline or any model weights.

## Evidence levels

| Claim | Available evidence |
|---|---|
| 30 draft questions and their source locators | Versioned CSV and provenance JSON |
| Corrected corpus has 390 chunks | Recorded preparation manifest; reproducible from the source PDF |
| BM25 retrieved primary pages for 20/24 eligible questions | Recorded per-question and aggregate artifacts |
| Float32 Colab generation produced a 90-row CSV | User-supplied CSV; console settings transcribed with explicit evidence level |
| Original NaN/overflow cause | **Not established**; only degenerate float16 outputs were reported |
| Answer accuracy or clinical safety | **Not established**; human scoring incomplete |
| Embedding hit@3 | Standalone result not supplied; rerunnable command provided |

The pinned model commits reproduce the reported settings, but hardware and library differences can still affect generation. The original complete GPU trace was not supplied, so claims about every original prompt token, timing or truncation flag are not made.
