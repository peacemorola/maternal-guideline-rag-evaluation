# Reproduce the pilot

## 1. Review recorded artifacts without models

From the repository root, with Python 3.10 or newer:

```bash
python -m pip install -e .
python -m maternal_rag status
python -m unittest discover -s tests -v
```

The base package has no third-party runtime dependencies. `status` checks the recorded CSVs and provenance. It does not download a model, inspect clinical accuracy, or fill new manual scores.

## 2. Obtain the fixed PDF

The full guideline and extracted text are not in Git. Obtain the 2016 English PDF from the [WHO publication page](https://www.who.int/publications/i/item/9789241549912) or the [NCBI Bookshelf record](https://www.ncbi.nlm.nih.gov/books/NBK409108/). The study used the file named `Bookshelf_NBK409108.pdf`.

Expected SHA-256:

```text
ac0ca61501882ecab6547173d0ef5163cb12cbd8227f31fd3c668df429297027
```

A PDF with the same title can have different bytes or pagination. The code rejects a different source; it does not silently mix editions. Ask the maintainer for the exact authorized source if the available download differs.

```bash
python -m pip install -e ".[pdf]"
python -m maternal_rag prepare --pdf /path/to/Bookshelf_NBK409108.pdf
```

The canonical local copy goes to ignored `data/source/`; corrected pages and chunks go to ignored `data/processed/`. The rebuilt pages/chunks must match the recorded fingerprints. Package/font differences can affect extraction; if checks fail, inspect them before comparing retrieval runs. Nineteen rotated pages still need visual layout review.

## 3. Recompute retrieval hit@3

BM25 needs no GPU or model download:

```bash
python -m maternal_rag evaluate --method bm25
```

Embedding retrieval needs the inference libraries and a public Hugging Face model download; it can run on CPU:

```bash
python -m pip install -e ".[inference]"
python -m maternal_rag evaluate --method embedding
```

Each command creates a new ignored folder under `runs/` and prints the actual per-question retrieval, by-type counts and N/A handling. Recorded result files are never overwritten. The archived BM25 table is 16/18 answerable, 4/6 risky, 20/24 eligible; the six uncovered questions are excluded.

## 4. Generate new answers in Colab

Open [the notebook](../notebooks/01_reproduce_pilot.ipynb) in Google Colab through **File → Upload notebook**. Download the repository ZIP from GitHub first and upload it when the notebook asks. The notebook uses this repository's package, not an older Step 5 ZIP.

Choose a T4 GPU before generation. Float32 uses more GPU memory than float16. Use the same dependency pins in `requirements.txt`; Colab's CUDA-enabled PyTorch build is retained if it satisfies the minimum. Exact installed versions and GPU details are saved.

The model commits are fixed in `src/maternal_rag/cli.py`:

| Component | Commit |
|---|---|
| Qwen2.5-1.5B-Instruct | `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| all-MiniLM-L6-v2 | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |

These are transcribed from the user's reported float32 run. Public downloads do not require a paid inference API key; access or rate limits may still affect downloads.

The sanity command creates a fresh run and prints Q22/Q25/Q12 across A/B/C:

```bash
python -m maternal_rag sanity
```

Read all nine answers. A heuristic pass does not establish clinical correctness. Empty, repeated-character and suspected-gibberish outputs block the batch. Exact `NOT COVERED` is short and flagged, but shortness alone does not fail sanity.

Only after reviewing the output, use the **actual run path printed by the command**:

```bash
python -m maternal_rag run --run-dir runs/<the-fresh-run-folder> --approve-sanity
```

The placeholders above are explanatory; replace the folder with the printed value. The notebook instead saves the actual path for you, and leaves its batch-approval switch `False` by default.

The batch order is six NOT_COVERED, six risky, then 18 answerable questions, each through A/B/C. It saves each completed answer and a partial unscored CSV. Final `scoring_UNSCORED.csv` is created only once all 90 records exist. Sanity outputs are separate. If a batch is interrupted, rerun the same command with its same fresh run directory; configuration checks must pass. Old float16 checkpoint import is disabled.

## 5. Apply only the existing mechanical prefill rules

```bash
python -m maternal_rag prefill --input runs/<run>/scoring_UNSCORED.csv --output runs/<run>/scoring_PREFILLED.csv
```

The command refuses to overwrite an existing destination or an input containing scores. It changes only score fields for exact refusals. The recorded prefill can also be reproduced from `results/generation/scoring_UNSCORED.csv` into a new ignored run path.

## What is not fully reproducible from the supplied artifacts?

The full original GPU checkpoint, exact per-answer prompt trace, token counts and timing logs were not supplied with the CSV. The repository preserves that CSV exactly and labels runtime settings as user-reported. Re-execution can test reproducibility; it does not prove bit-for-bit identity with the prior run. Hardware/library changes can affect output even under greedy decoding.

No full human scoring or clinical validation is available to reproduce yet. Do not interpret blank scoring cells as zero, or mechanically prefilled fields as independent clinical judgments.
