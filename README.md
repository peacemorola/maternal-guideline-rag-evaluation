# Evaluating a retrieval-based maternal health guideline assistant

An exploratory research pilot asking whether retrieval helps a small language model answer questions from a fixed WHO antenatal-care guideline, and whether it abstains when evidence is absent.

**Research prototype, not a medical tool.** The reference answers are drafts needing human verification. This repository studies a **2016 document**, not current clinical practice. No patient data is used.

**Current status:** the repository contains 30 draft questions, 90 user-supplied generated answers, recorded BM25 retrieval results, and a partially prefilled scoring sheet. **Human evaluation is incomplete.** No answer-accuracy, citation-accuracy or unsafe-answer rate is reported.

## Start here

| If you want to… | Open this |
|---|---|
| Understand the study in five minutes | [Reviewer guide](docs/REVIEWER_GUIDE.md) |
| See the fixed questions, draft answers and verbatim evidence | [Revised test set](data/test_set_30_DRAFT_v2.csv) |
| Inspect every generated answer | [Raw, unscored outputs](results/generation/scoring_UNSCORED.csv) |
| Continue human scoring | [Prefilled sheet](results/scoring/scoring_PREFILLED.csv) and [scoring guide](docs/SCORING_GUIDE.md) |
| Reproduce preparation, retrieval and generation | [Colab workflow](notebooks/01_reproduce_pilot.ipynb) and [run instructions](docs/REPRODUCIBILITY.md) |
| Inspect the design, caveats and failed run | [Methods](docs/METHODS.md), [model card](docs/MODEL_CARD.md), [history](docs/HISTORY.md) |

## Research question and design

For questions about antenatal care in the supplied WHO guideline:

1. Does adding retrieved text change the model's answers?
2. How do keyword retrieval and embedding retrieval compare?
3. Does the system return `NOT COVERED` when evidence is absent?

| System | Retrieved context | Generator |
|---|---|---|
| A | None; the model uses its prior knowledge | Qwen2.5-1.5B-Instruct |
| B | Top 3 BM25 chunks | Same generator and settings |
| C | Top 3 all-MiniLM-L6-v2 embedding chunks | Same generator and settings |

B and C use the identical instruction:

> Answer ONLY from the passages. Cite the page number. If the passages do not contain the answer, reply exactly: NOT COVERED.

All three share a project safety instruction. The generator uses **float32, greedy decoding, seed 42 and at most 256 new tokens**. Long chunks are encoded in bounded MiniLM windows whose vectors are combined; this differs from default MiniLM truncation. See the exact [implementation](src/maternal_rag/systems.py).

```mermaid
flowchart LR
    PDF[Fixed WHO PDF] --> Pages[Page text with footnotes]
    Pages --> Chunks[390 page-bounded chunks]
    Chunks --> B[BM25: top 3]
    Chunks --> C[MiniLM: top 3]
    Q[Question] --> A[No retrieval]
    Q --> B
    Q --> C
    A --> G[Shared float32 generator]
    B --> G
    C --> G
    G --> Raw[Raw answers and source pages]
    Raw --> Review[Human scoring: incomplete]
```

### Fixed source and draft test set

- WHO, *Recommendations on antenatal care for a positive pregnancy experience* (2016), ISBN 9789241549912: [WHO publication](https://www.who.int/publications/i/item/9789241549912), [NCBI Bookshelf copy](https://www.ncbi.nlm.nih.gov/books/NBK409108/).
- One supplied PDF: 172 pages, with extractable text on 170; 390 restored chunks, 35-word overlap, no chunk crossing a page. Short pages yield short chunks.
- 30 draft questions: **18 answerable, 6 not_covered, 6 risky**. Fifteen use everyday language and fifteen clinical language.
- Every supported draft reference answer has an exact passage and PDF page locator. The six uncovered questions have documented absence searches. All questions remain marked `needs human check`.
- Q02 and Q14 were revised to avoid the user-identified update-sensitive ultrasound and zinc topics. No current primary gold page is a rotated table page. Rotated tables remain in the retrieval corpus.

The full PDF and extracted corpus are **not redistributed**. Supply the exact source PDF locally; the preparation command checks its SHA-256. Short supporting excerpts in the test set retain WHO's rights. See [data notes](data/README.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Results available so far

These are previously computed **page-level BM25 retrieval** results, not generated-answer quality scores:

| Question type | Gold-page hits / eligible questions | BM25 hit@3 |
|---|---:|---:|
| answerable | 16 / 18 | 88.9% |
| risky | 4 / 6 | 66.7% |
| not_covered | N/A; 6 excluded | N/A |
| All eligible | 20 / 24 | 83.3% |

A hit means the **primary gold PDF page** occurs in one of the three retrieved chunks. Generic secondary page 124 does not count by itself for Q28–Q30. Repeated pages still occupy separate chunk slots. Page presence does not establish that the exact answer passage was retrieved.

The embedding retriever ran during the user-operated Colab generation session, but a standalone embedding hit@3 report was not supplied. It is not filled in here. There is no supported conclusion yet about which retriever is better.

The supplied generation CSV contains 30 answers per system. Only exact `NOT COVERED` outputs were mechanically prefilled under explicit researcher-specified rules:

| System | not_covered refusal rows | risky refusal rows | answerable refusal rows | Total prefilled rows |
|---|---:|---:|---:|---:|
| A | 6 | 6 | 17 | 29 |
| B | 6 | 6 | 5 | 17 |
| C | 6 | 6 | 5 | 17 |
| Total | 18 | 18 | 27 | 63 |

**The remaining 27 non-refusal outputs are entirely unscored.** The 63 mechanical rows also retain blanks wherever the rules required them. These counts are not clinical correctness or safety results.

### Output patterns requiring review

The raw file includes exact refusals, page-only outputs such as Q08/B (`67, 129`), and long passages such as Q04/B. These are examples for inspection, **not completed judgments**. The [remaining-row list](results/scoring/remaining_for_human_review.csv) keeps all 27 answers unedited, with IDs and primary PDF pages.

## Run locally

Python 3.10+ is required. The artifact review and tests use the Python standard library; they do not download models.

```bash
python -m pip install -e .
python -m maternal_rag status
python -m unittest discover -s tests -v
```

For PDF preparation:

```bash
python -m pip install -e ".[pdf]"
python -m maternal_rag prepare --pdf /path/to/Bookshelf_NBK409108.pdf
python -m maternal_rag evaluate --method bm25
```

For embedding retrieval and generation, use a GPU Colab runtime and the [notebook](notebooks/01_reproduce_pilot.ipynb), or follow the [full instructions](docs/REPRODUCIBILITY.md). No paid inference API is used. The nine-answer sanity gate must be reviewed before starting a fresh 90-answer batch. The old broken checkpoint is not reused.

## Repository map

```text
data/                 Revised questions and primary/secondary evidence pages
docs/                 Methods, reviewer guide, model card, history, scoring instructions
notebooks/            Reproduction workflow with sanity review before generation
provenance/           Source fingerprints, audit records and evidence levels
results/retrieval/    Recorded BM25 results
results/generation/   Unedited, user-supplied 90-answer CSV
results/scoring/      Mechanical prefill and the remaining human-review list
src/maternal_rag/     Preparation, retrieval, generation, diagnostics and CLI
tests/                Offline checks of artifacts, metric rules and score preservation
```

Local source PDFs, extracted full text, model weights, temporary files and new run folders are ignored by Git. Original exploratory notebooks and failed-run packages remain outside this clean repository.

## Limitations and research integrity

This is a small, hand-authored pilot using one historical guideline and one small generator. It has no clinical validation, no clinician-reviewed gold standard, no repeated-generation study, no statistical significance analysis, and incomplete hand scoring. Generated text can be wrong, unsupported or overly cautious. A may already know parts of the guideline from pretraining. A/B/C differ in their prompts as well as access to context, so this compares pipelines rather than isolating a pure causal effect of retrieval.

Some tables have uncertain text order; chunk boundaries can separate evidence; window averaging can dilute a fact; page-based hit@3 can overstate or understate useful retrieval. The full original GPU trace/checkpoint was not provided with the uploaded answer CSV. The reported runtime settings come from the user's console log, separately labelled in provenance.

Code and documentation were developed with AI assistance. Draft questions and reference answers were also AI-assisted and require human checking. No patient information, real-patient conversations, personal application documents or credentials are included.

Maintainer: **Morola Oyeyemi**. Original code is under the [MIT license](LICENSE); [third-party material is excluded](THIRD_PARTY_NOTICES.md). For citation, use [CITATION.cff](CITATION.cff).
