# Data and source access

`test_set_30_DRAFT_v2.csv` contains the 30 revised research questions, operational type, topic, draft gold answer, exact source passage(s), 1-based PDF page(s), and `needs_human_check` flag. A semicolon separates multiple PDF pages. All gold answers remain drafts.

`question_provenance_v2.json` separates the primary evidence page from secondary context. For Q28–Q30, page 124 is general ANC communication context and cannot count by itself as a retrieval hit.

The sole guideline source is WHO's 2016 *Recommendations on antenatal care for a positive pregnancy experience*, ISBN 9789241549912. Links: [WHO](https://www.who.int/publications/i/item/9789241549912), [NCBI Bookshelf](https://www.ncbi.nlm.nih.gov/books/NBK409108/). Source SHA-256: `ac0ca61501882ecab6547173d0ef5163cb12cbd8227f31fd3c668df429297027`.

The full PDF, corrected page text and full chunks are local inputs, not distributed files. Place the PDF through the preparation command; `data/source/` and `data/processed/` are ignored by Git. Do not add patient information. Source passages in the CSV are limited excerpts for verifying research labels and retain WHO's rights; see [third-party notices](../THIRD_PARTY_NOTICES.md).

PDF pages and printed labels differ. Verify the actual PDF page, including remarks and footnotes. Do not reconstruct missing recommendations from other sources. A NOT_COVERED label means no answer was located in this fixed corpus after documented searches; it does not claim that WHO has no guidance elsewhere.
