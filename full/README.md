# The full check

This folder holds the published answers: all 24,471 citations, then all 1,516 logic faults, then the proofs.

## Logic faults and proofs

| File | What it is |
|---|---|
| [contradictions.csv](contradictions.csv) | One row per logic fault, with both readers' answers joined. Built by `scripts/full/contradictions.py`. |
| [reader1.jsonl](reader1.jsonl), [reader2.jsonl](reader2.jsonl) | Each reader's answers: Gemini 4 Neon and Claude Opus 5.5 |
| [READING_RULES.md](READING_RULES.md), [packets/](packets) | The rules and the law text both readers saw. `check_packets.py` and `check_reader1.py` are the checks. |
| [lean_proofs.csv](lean_proofs.csv) | What each of Lexifina's 1,143 logic-fault proofs says and which library tools it uses. Built by `scripts/full/proofs.py`. |
| [wrong_proofs.csv](wrong_proofs.csv) | The 40 proofs that no value complies where one does |
| [named_bugs.csv](named_bugs.csv) | Each provision named in `FINDINGS.md`, checked against the full current law |

In `contradictions.csv` and `wrong_proofs.csv`, `citation` is where Lexifina filed the fault. The two rules can sit elsewhere
in the section; `first_rule` and `second_rule` give their exact places. In `wrong_proofs.csv`, `meets_both` is a value that
obeys every limit in both rules, and " … " marks words left out of a quote.

| Both readers say | Count |
|---|---:|
| A real mistake | 1,136 |
| … that changes what someone must do, pay or receive, or when | 497 |
| No problem | 133 |
| They disagree | 247 |

## Citations

[Counts and top 20 provisions](COUNT.md) · [Citations](citations.parquet) · [CSV](citations.csv) · [Comparison with prior readings](comparison.csv)

## Rebuild without network access

From the repository root, run `python scripts/full/rebuild.py`. The build uses pandas and PyArrow (tested with Python 3.12, pandas 3.0.5 and 3.1.2 and PyArrow 26.0.1). It writes both exports and the count sheet. It reads the three tables below and checks the population against the proved rows in the original merge. It uses no model, API key or ignored directory.

| Input | Unit and evidence |
|---|---|
| [addresses.parquet](addresses.parquet) | One row per `address_key`. Original index status, disposition, action and date when known, new address, evidence, scope of negative search and source URL. |
| [redirect_clauses.csv](redirect_clauses.csv) | One row per provision. The sentence, authority, source link, enactment date where available, document classes and restrictions. |
| [right_for_its_time.parquet](right_for_its_time.parquet) | One row per `source_id`. Source and target keys, printed words, source window, document type, dates, edition, any reporting error, scope checks, timing signal and reader responses and documented decisions. |

Run `python scripts/full/verify.py` for the full validation, including fresh checks against [the first two readers’ excerpts](reader_pairs.parquet) and [Opus paragraphs](opus_pairs.parquet). Run `python scripts/full/score.py` to reproduce the benchmark, `python scripts/full/compare.py` for the earlier readings, and `python -m unittest discover -s scripts/full` for regression tests.

## How to read a row

The original `target_id` stays intact. Three additional keys distinguish the § 845 note at 10 USC 2371 from the main section, the fee authority cited as 31 USC 483(a) when the same line names § 501 of the Independent Offices Appropriations Act, and references inside Tariff Act chapter 4 from references outside it. Of 11,709 distinct parsed targets, some are separate paragraphs of the same section.

1. The source check separates lists, closed ranges and open series. A comma, “and” or “or” leaves each item independent. A range must contain the reported endpoint and a live member of that range. The [43 open series](series_review.csv) have a separate same-law determination. A section with a similar number can belong to another law. The table keeps the initial candidate, the member actually checked and its source credit.
2. The [104 session-law checks](session_law_review.csv) compare the reported enactment with the Code note and its statutory history. In 41 cases the Code editors supplied the reference or classification. In 60 the report assigned older statutory words to an amendment that did not enact them. These count as misreported. Three have affirmative evidence of a later inserting amendment. They follow the ordinary rules, with the amendment, words and GovInfo link retained. A whole-law text hit alone is only a search lead.
3. A live address or a source error is misreported. An official correction supports a typo. A successor phrase, applicable references clause or editorial transfer takes precedence over timing. A cross-reference in a disposition note can identify a successor without giving the former citation continuing force. Where a note identifies a former subdivision that was redesignated and replaced, the historical destination does not establish where the replacement went.
4. The original 78 flags stay visible. The explicit no-carry instruction applies to 32 references to 14 USC 503 and 40 capital-asset references. The remaining six cite 16 USC 470f or 470j and fall under Pub. L. 113-287 § 6(e).
5. Every Federal Register occurrence has a publication date, including a rule or preamble. Standing CFR provisions, executive orders and public laws do not get that date test. The cached annual CFR parts yielded 204 matches, 49 missing paragraphs, 24 absent sections and 75 cases marked `no edition`. The last group counts as broken with no record. Annual snapshots can miss changes within the year.
6. The paragraph search checks the section text and nesting. A missing subdivision of a live section is distinct from the repeal, revocation, removal or reservation of an entire provision. Where no disposition is known the answer is no record. A negative search records its scope. Action dates may be enactment, effective dates or the first observed removal as indicated by the evidence.

## Timing and review

The original 9,612 questions grouped occurrences by citing section and dead target section. All remaining US Code title 26 targets qualified. Other targets needed a date, a past act or another temporal signal. The [filter test](filter_test.csv) retained 19 of 19 previously positive non-tax controls. The [benchmark](benchmark.csv) preserves 202 first readings and [four documented corrections](benchmark_review.csv). Joint-yes precision with HY4 was 54/60 (90.00%) before correction and 58/60 (96.67%) afterward at both Neon levels. Low won the tie. Both missed 22 corrected positives. This measures precision on the reviewed sample, with no independent holdout.

[Opus 5.5 medium](opus_calls.csv) independently reviewed all 1,628 original splits and 1,138 valid joint yeses. Each of the 111 original calls started in a fresh empty directory with tools disabled and no previous votes. The prompts grouped 25 pairs per call except the final partial group of 16. Two additional blind calls replaced 44 inputs, supplying the full presidential document for repeated references and the Code note for statutory references missing from the session-law window. The [superseded packets](opus_superseded.parquet) remain available for audit and have no vote. The [packet table](opus_pairs.parquet) retains the heading, cited paragraphs, applicability material, disposition, response and validation for each pair. Long quotes, formatting and ambiguous paragraph boundaries can affect retrieval. A quote must occur contiguously in the corresponding reader input after whitespace normalization. `split` reports disagreement or failed evidence from the first two readers where they still apply. `baseline_split` preserves the original flag.

A model-based timing rescue needs verified yeses from Opus and at least one of HY4 and Neon. A dated source or a carry provision never depends on that vote. Newly exposed references outside the requested review population have no automatic timing rescue. `date_basis` identifies these and the cases without a time signal. Documented readings take precedence over votes and carry `settled by reading`, a source and an explanation. The [984-row comparison](comparison.csv) covers every original recheck and reading. A genuine defect matches any broken subtype. R5 and R9 denote current relief, R6 historical scope and R8 either surviving law or a reporting error.

## Source preparation

The optional extraction scripts use the audit A snapshot from the work repository's PR 2, the version and publication files in `review/merged/fr_dates`, and `data/merge/revision_map.parquet`. They expect audit A's `part1_reference_faults.parquet` as `data/work/a.parquet` and the original `usc_*`, `ecfr_*`, `derivation` and `renumber` indexes under `data/work`. The source XML, session laws, cached documents and model responses stay outside Git. Collection also uses lxml, requests, Beautiful Soup, python-dateutil and pdftotext.

The source stages in `scripts/full` are `fetch.py`, `html_parts.py`, `documents.py`, `contexts.py`, `extract.py`, `scope.py`, `dates.py` and `check_laws.py`. The annual search used 146 distinct part-years for 352 initially unresolved Federal Register occurrences. All 352 retain the annual evidence. Address extraction runs `addresses.py`, `labels.py`, `enrich.py`, `history.py`, `resolve_history.py`, `evidence.py`, `additional.py`, `cfr_paths.py` and `dispositions.py` in order. The references table is curated. The first-pass queue came from `filter.py`.

The separate reader utilities are for research runs. They incur plan usage when invoked with a model. The revised run used 401 grouped requests per reader, including batches added as source checks changed eligibility. It evaluated 9,754 fresh questions per reader. The original deterministic checks displaced 235 of them. Earlier, a single-reader run was interrupted after 124 batches when the protocol changed. Its answers are excluded. The paired run starts from the benchmark and its own cache. The normal rebuild never contacts either provider.

The review update is reproducible separately from the offline rebuild. `revise.py` uses the original PR revision `11115a8`, cached dates and indexes, the two review CSVs and the committed Opus results. `packets.py` prepares the blind inputs from the frozen original citations copied to `data/work/revise/`. The optional `opus.py pilot` and `opus.py finish` commands incur plan usage. `opus.py collect` reads completed local receipts. The corresponding correction stages in `repair_packets.py` are `prepare`, `rerun` (paid) and `collect`. The normal rebuild and checks have no provider dependency.
