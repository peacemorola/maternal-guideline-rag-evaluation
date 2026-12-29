# Model card: maternal guideline evaluation prototype

**Status:** exploratory research pipeline; incomplete human evaluation; not a medical product. This is a system card for an existing pretrained generator with retrieval, not a newly trained clinical model.

| Item | Description |
|---|---|
| Maintainer | Morola Oyeyemi |
| Intended use | Study retrieval, source grounding and abstention on a small fixed-source question set |
| Generator | Qwen/Qwen2.5-1.5B-Instruct; reported commit `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| Settings | Float32, greedy decoding, one beam, seed 42, 256 maximum new tokens |
| Retrieval | No retrieval, BM25 top-3, or all-MiniLM-L6-v2 top-3 with window aggregation |
| Guideline corpus | One supplied WHO antenatal-care PDF from 2016; 172 pages; 390 page-bounded chunks |
| Evaluation set | 30 AI-assisted draft questions: 18 answerable, 6 uncovered, 6 risky; all need human checking |
| Training/fine-tuning | None performed in this project |
| Data involving people | No patient data; questions are research drafts, not real patient messages |

## What it does

Runs controlled A/B/C pipeline comparisons with a shared generator; preserves source page locators; saves unedited generated answers and a manual scoring sheet. The source-only variants are instructed to cite PDF pages and abstain exactly with `NOT COVERED` when the supplied passages lack support. Prompt instructions are not guarantees.

## What it cannot establish

It cannot diagnose, triage, prescribe personal doses, replace a health worker, identify all dangerous symptoms, provide current medical guidance, or establish that a response is safe because it has a citation. It cannot guarantee faithful answers or appropriate abstention. The corpus is a historical document and not a comprehensive maternal-care knowledge base.

## Who should not rely on it

Pregnant people, families, community health workers, clinicians, emergency services and policy-makers should not use its generated answers to make care decisions. Its intended audience is researchers inspecting experimental behaviour.

## Evidence and limits

Recorded BM25 page-level hit@3 is 20/24 eligible questions; six uncovered questions are N/A. This is not answer accuracy. A 90-row float32 generation CSV was supplied by the user; full original GPU traces were not supplied. Sixty-three exact refusals received only researcher-defined mechanical labels; 27 other outputs remain unscored. No clinical accuracy, citation accuracy or unsafe-answer rate is established.

Limits include a small hand-authored set, one generator, incomplete hand scoring, non-clinician gold review, uncertain rotated-table extraction, fragmented chunks, potentially diluted embedding windows, possible pretraining overlap, and no repeated-generation or significance study. English-only output does not establish suitability across African languages, settings or health systems.

## Safeguards and their limits

The pipeline uses a fixed-source prompt, shared safety instruction, float32 recovery, fresh run folders, sanity checks, raw-output preservation and blank manual fields. It flags repeated-character and very short outputs; these heuristics cannot establish correctness or safety. The full batch requires human review of sanity outputs, and old broken checkpoint import is disabled.
