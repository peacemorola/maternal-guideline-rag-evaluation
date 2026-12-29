# Contributing

Keep research claims tied to artifacts. Do not add patient data, credentials, full guideline PDFs or model weights. Preserve the raw output files and draft-review flags. Changes to questions, chunking, retrieval, prompts, precision or model commits should create a new experiment version.

Run `python -m unittest discover -s tests -v` and `python -m maternal_rag status` before proposing a change. Neural runs are not part of lightweight CI. Describe which commands actually ran, the effective configuration, and any failures or limitations; do not invent results for unexecuted stages.

Clinical or guideline-content changes require checking the supplied PDF and appropriate human review. Repository checks validate file consistency, not medical correctness.
