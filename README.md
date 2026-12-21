# The Rules About Rules: dataset

This is the open dataset behind Alkindus Labs' report [The Rules About Rules](https://alkindus.co/research/the-rules-about-rules/). It audits three projects that encode law
in the Lean proof language:
- Lexifina's `lean-us-law` (United States federal law);
- `lean-canadian-law` (Canada);
- `dvns-law` (Italy).

The audit asks one question: when a project reports that the law is broken, is it still broken once the provisions
are read the way the law itself says to read them? The law's rules about rules include deeming clauses, effective
dates, "notwithstanding", and specific-over-general.

**Where to start:**
- `FINDINGS.md`: the results;
- `HEADLINES.md`: 15 claims, each with its number, how it was reached, and the file and rows that hold it.

**How it was done.** All 24,471 citations that Lexifina's kernel "proved" broken were checked one by one. All 1,516 of its
logic faults were read twice, by two readers from two labs who did not see each other's answers. Both live in `full/`, and
they are the published answers. An earlier pass, in which two independent audits read part of the same material, is kept
in `out/` and `review/` as the record of how the work began. Each audit's full output is published with the dataset on
Hugging Face (huggingface.co/datasets/HacCH/rules-about-rules) as `audits/a/` and `audits/b/`.

## Contents

| Path | What it is |
|---|---|
| `FINDINGS.md` | The results, the worked examples, the real mistakes found, and the limits |
| `HEADLINES.md` | 15 claims, each a count, with file and rows |
| `METHOD.md` | How the full check and the first pass were done |
| `full/` | The full check: every citation and every logic fault (see below) |
| `SURPRISES.md` | 35 things a careful reader may not expect |
| `AGREEMENT.md` | How far the two first-pass audits agreed, and the pipeline bugs found |
| `open_questions.md` | Questions of law a careful reader could decide the other way |
| `out/` | Tables from the first pass, and the counts for Parts 3 and 4 |
| `figures/` | Three figures, made by `scripts/merge/figures.py` |
| `review/` | Every reading made in the first pass |
| `spotcheck/`, `readers/` | Two kits for checking first-pass verdicts, not run |
| `scripts/` | Every script that produced the tables |

### Main tables

| File | One row per | Key columns |
|---|---|---|
| `full/citations.csv` / `.parquet` | Citation Lexifina "proved" broken (24,471) | `answer`, `reason`, `authority`, `address_state`, `new_address` |
| `full/redirect_clauses.csv` | Provision that redirects old citations | `clause`, `authority`, `enacted`, `clause_url` |
| `full/contradictions.csv` | Logic fault (1,516) | `result`, `material`, `live`, `lexifina_status`, and each reader's answer |
| `full/reader1.jsonl`, `full/reader2.jsonl` | Logic fault, as each reader answered it | `answer`, `quote`, `why` |
| `full/lean_proofs.csv` | Lexifina logic-fault proof (1,143) | `no_compliance`, `figures`, `uses_limit`, `uses_time`, `uses_rank` |
| `full/wrong_proofs.csv` | Proof that no value complies where one does (40) | both rules in the law's words, `meets_both` |
| `full/named_bugs.csv` | Provision named in `FINDINGS.md` | `the_text`, `checked_against`, `check` |
| `out/headline_numbers.csv` | Headline claim | `number`, `file`, `rows` |
| `out/p345_recheck.csv` | Standoff, Authority note, number drift | `verdict`, `reason` |
| `out/live_sections.csv`, `out/most_overridden.csv` | US Code title; overridden section | counts from the USLM XML |
| `out/part1_merged.csv`, `out/part2_merged.csv` | First-pass verdicts | replaced by `full/` where they differ |

## Sources and versions

| Source | Version |
|---|---|
| Lexifina `lean-us-law` | commit `07d1dc154aefdea4e156a0fdb794ed8ac71d43cc` |
| `lean-canadian-law` | commit `c5fbc45536dd6ff91ff6332c8894c80ae091e69f` |
| `dvns-law` | commit `61c05cabc662f83399c70e161a9e30b88492ffcf` |
| US Code | OLRC release point 119-154 (USLM XML) |
| eCFR | point in time 2026-12-11 |
| Public laws | enrolled text from govinfo |
| Federal Register | federalregister.gov, fetched per item |

Raw downloads are not committed. The fetch scripts and checksums are in audit A's output (`audits/a/scripts/fetch_sources.sh`,
`audits/a/data/CHECKSUMS.sha256`). The merge scripts expect the raw files under `data/raw` and `data/work`, and the two
audits' outputs under `data/inputs/a` and `data/inputs/b`.

## Licences

**This dataset.** The tables, readings and text are Alkindus Labs' work, licensed under Creative Commons Attribution 4.0
International (`LICENSE-DATA`). The scripts are under the MIT licence (`LICENSE`). Each source keeps its own licence,
as below.

**Material from the audited projects.** These tables quote and derive from the three projects' published results:
fault ids, quoted words, explanations, and Lean excerpts.

| Project | Licence | What that means here |
|---|---|---|
| Lexifina `lean-us-law` | CC0 1.0 Universal (`LICENSE`) | Public-domain dedication. No conditions; we credit the project anyway. |
| `lean-canadian-law`, by Richardson Dackam | MIT (`LICENSE`) | Excerpts carry the MIT notice: "Copyright (c) 2026 Richardson Dackam". |
| `dvns-law` (Italy), by Dove Vanno I Nostri Soldi | Code: MIT (`LICENSE`). Data: Creative Commons Attribution 4.0 International (`LICENSE-DATI`). | We reuse the project's data (worklist rows, verdict fields) under CC BY 4.0. Attribution: DVNS Law by Dove Vanno I Nostri Soldi, github.com/dg996/dvns-law, commit `61c05ca`, licensed CC BY 4.0 (creativecommons.org/licenses/by/4.0). Changes: rows were selected and re-checked against official texts. Code excerpts carry the MIT notice: "Copyright (c) 2026 Dove Vanno I Nostri Soldi". |

**Official texts.** Texts of the US Code, the CFR, public laws and the Federal Register are works of the United States
government and are not subject to copyright in the United States. Canadian and Italian official texts are quoted for
the purpose of review.

## Reproducing

The scripts run with Python 3.12, pandas and pyarrow. The figures also need matplotlib.

```bash
python scripts/full/rebuild.py
```

```bash
python scripts/full/contradictions.py
```

```bash
python scripts/merge/headlines.py && python scripts/merge/figures.py
```

`headlines.py` checks every headline number against its table and rewrites `HEADLINES.md`. To rebuild the index of Lexifina's
proofs, run `python scripts/full/proofs.py path/to/lean-us-law` on a clone at commit `07d1dc1`. `full/README.md` covers the
citation check in detail. The first-pass scripts are in `scripts/merge/`.

## Contact and corrections

If you find an error, open an issue with the row id. We will correct it and credit you.
