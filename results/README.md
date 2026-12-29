# Recorded outputs and completion status

- `retrieval/bm25_*`: earlier actually computed BM25 retrieval for the revised test set and 390 restored chunks. Primary-page hit@3 excludes uncovered questions. The original source-code fingerprint is retained in provenance; the curation preserves the lexical formula while making imports portable.
- `generation/scoring_UNSCORED.csv`: exactly the user-supplied float32 output CSV, 90 rows. It is not a new generation run performed while preparing this repository. All manual fields are blank.
- `scoring/scoring_PREFILLED.csv`: exact refusals mechanically labelled using explicit researcher rules. It is not a fully scored file.
- `scoring/remaining_for_human_review.csv`: all 27 non-refusal outputs, unedited and unscored, with question IDs and source-page locators.
- `scoring/mechanically_filled_counts.csv`: row counts, not answer-quality metrics.

Model answer accuracy, citation accuracy, unsafe-answer rates and significance tests are not available. No standalone embedding hit@3 artifact was supplied. Keep these recorded files unchanged; write new experimental runs to ignored `runs/` directories. A manually completed scored CSV should be versioned only deliberately, with scoring definitions and reviewer provenance.
