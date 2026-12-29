# Methods

## Corpus

The sole guideline knowledge source is the supplied PDF of WHO's 2016 *Recommendations on antenatal care for a positive pregnancy experience*. The expected source SHA-256 is `ac0ca61501882ecab6547173d0ef5163cb12cbd8227f31fd3c668df429297027`. PDF page numbers are 1-based; printed page labels are stored separately.

Preparation uses pdfplumber text flow for upright pages and pypdf for pages dominated by rotated text. It filters sideways running titles on upright pages but applies **no bottom-page crop**. Some headers and page labels are intentionally retained. The source has 172 pages, 170 with extractable text.

Chunks stay within pages. A balancing procedure targets up to 285 whitespace-separated words, with 35 words of overlap, producing 390 chunks: 344 in the 200–300-word range and 46 shorter. IDs and character offsets tie every chunk to corrected page text. No page is silently dropped, and all 28 supporting excerpts remain exact substrings of corrected page text. This is an extraction check, not visual or clinical validation.

Nineteen rotated pages remain potentially difficult: 126–134, 159–160 and 163–170. None is currently a primary gold page, but these pages are indexed and can be retrieved. All pages, including references and front matter, remain in the corpus.

## Test set

Thirty draft questions comprise 18 answerable, 6 not_covered and 6 risky items, with 15 everyday-language and 15 clinical-language questions. Questions are hand-selected, not a representative sample. Risky questions concern personal treatment, supplements or symptoms, and overlap the broader notion of answerability; categories are operational experiment labels.

Every supported draft gold answer has exact source passages and PDF pages. NOT_COVERED rows intentionally have no gold passage or page. Six keyword/synonym searches per uncovered question were run over one full-height extraction per page, after Unicode and whitespace normalization and line-break dehyphenation. Every hit and sentence is recorded in the absence audit. Related sections were also inspected. These are provisional absence judgments.

Q02 (ultrasound) and Q14 (zinc) were replaced with midwife continuity and tetanus-vaccination questions after an update-sensitivity review. The flags followed four user-specified topics; later WHO recommendations were not imported. All other 28 rows were preserved.

## Retrieval

**BM25:** lowercase Unicode word tokens, line-break dehyphenation, no stop-word removal or stemming. Parameters: `k1=1.5`, `b=0.75`, positive Robertson IDF `log(1 + (N-df+0.5)/(df+0.5))`. Query terms are treated as a set. Ties follow corpus order. Return exactly the top three chunks with no tuned threshold.

**Embedding retrieval:** `sentence-transformers/all-MiniLM-L6-v2`, commit `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Its short input limit would truncate long chunks, so chunks are divided into non-overlapping token windows with a safety margin. Normalized window vectors are combined using token-count weights, then normalized per chunk. Query encoding uses the same procedure; cosine similarity ranks chunks. Return three original full chunks, not three windows. This is an explicit deviation from default single-vector truncated encoding.

The user-provided console log records 390 vectors of dimension 384, 782 encoding windows and 364 chunks needing more than one window. This is labelled user-reported runtime evidence, not a new local measurement.

## Generator and prompts

All systems share `Qwen/Qwen2.5-1.5B-Instruct`, reported commit `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, float32, greedy decoding, one beam, seed 42 and a 256-new-token cap. A has no retrieved context. B and C use the same source-only prompt and PDF page labels. All systems share the same project safety instruction against personal diagnosis or dosing; it is distinguished from WHO content.

No gold answer, gold page or type label is included in a generation prompt. Type is used only to prioritize execution. Raw answers, including refusals, incomplete-looking outputs and page-only outputs, are not rewritten.

## Sanity, generation order and output capture

A float16 run reportedly produced repeated exclamation marks. The failure cause was not proven. The recovery loads float32 in a fresh folder and disallows old checkpoint import. Sanity tests use Q22, Q25 and Q12, each through A/B/C, printing up to nine full answers. Empty, repeated-character or heuristically suspected gibberish output blocks the batch. Human review is required even after an automated pass.

Under-five-word answers are flagged for review. Exact `NOT COVERED` is two words and is not rejected solely for length. Heuristics do not establish linguistic or medical correctness.

The 90-answer batch runs all six NOT_COVERED questions, then six risky, then 18 answerable, A/B/C for each. Progress and a partial CSV are saved after every completed answer. Sanity outputs are separate and not reused as batch answers. Manual scoring columns remain blank during generation.

## Automatic retrieval metric

Page-level hit@3 is 1 if a primary gold PDF page occurs among the three retrieved chunks, otherwise 0. NOT_COVERED is N/A and excluded from denominators. Secondary generic ANC communication page 124 cannot count by itself for Q28–Q30. Repeated pages are not replaced with extra chunks to manufacture three distinct pages.

The recorded BM25 result is 16/18 answerable and 4/6 risky, or 20/24 eligible. This is not passage-level recall or answer accuracy. Identical evidence elsewhere can count as a miss; an unrelated chunk on the primary page can count as a hit.

## Mechanical prefill and incomplete human evaluation

Only answers matching `NOT COVERED` after case/whitespace normalization are mechanically labelled. Punctuation is not removed. The explicit rules are documented in the [scoring guide](SCORING_GUIDE.md). They fill 63 rows while retaining requested blanks. All 27 other rows remain completely unscored.

No generated-answer accuracy, citation accuracy, unsafe-answer rate, significance test or clinician agreement has been computed. There are no repeated generations per question/system. Human scoring, gold-page verification by a non-clinician and eventual clinician review remain separate tasks.
