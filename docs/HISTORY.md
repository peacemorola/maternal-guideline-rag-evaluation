# Experiment history and version boundaries

1. **Initial preparation:** the supplied PDF was extracted page by page. A bottom-page crop removed some substantive footnotes, including IPV minimum requirements on PDF 63. Early chunk counts are obsolete for current retrieval.
2. **Corpus restoration:** full-height extraction retained the missing footnotes. The active corpus has 390 chunks. All 28 draft supporting passages match corrected text. Some running headers remain; rotated tables still need visual checking.
3. **Question revision:** original Q02 (ultrasound, PDF 76) and Q14 (zinc, PDF 49) were replaced by midwife continuity (PDF 107) and tetanus vaccination (PDF 88). Other questions were unchanged. Use only `test_set_30_DRAFT_v2.csv` with the restored corpus.
4. **Retrieval metric:** BM25 was computed on the revised questions: 20 primary-page hits among 24 eligible items. No standalone embedding hit@3 report was supplied.
5. **Reported float16 failure:** the user reported 90 answers consisting of repeated `!` characters. Numerical overflow/NaNs were suspected, not measured or established. That run is invalid and is not included in this repository's result files.
6. **Float32 recovery:** the generator was changed to float32 while retaining the model, prompts, greedy decoding and 256-token cap. A new folder and a nine-answer sanity review prevented reuse of the failed checkpoint. The user reported successful sanity review and supplied the later 90-row generation CSV.
7. **Mechanical prefill:** under explicit user instructions, only exact `NOT COVERED` outputs received selected fields. Sixty-three rows were prefilled; 27 non-refusal rows remain wholly unscored. Real-answer quality was not judged.
8. **Repository curation:** original exploratory files stay outside this clean repository. Source preparation, retrieval, float32 sanity/batch generation and prefill were organized into a package and a notebook. Recorded data values are preserved; workstation paths are removed from public provenance. Neural inference was not rerun during curation.

The repository is not a snapshot of every failed iteration. It preserves the active workflow, the supplied results and enough history to explain the methodological changes. Future changes to questions, chunking, prompts or models should create a new experiment version rather than overwrite these baseline results.
