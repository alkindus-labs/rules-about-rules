# How far the two first-pass audits agreed

This file records the first pass, in which two audits each read part of the material. The full check in `full/` has since
answered every citation and every logic fault, and it replaces the first pass where they differ (`METHOD.md`).

"Decided" means a verdict other than UNKNOWN. A verdict of
UNKNOWN from audit B is not a disagreement; only a decided verdict that differs is.

## 1. Item-level agreement before any settlement

| Part | Items both audits decided | Same verdict class | Rate | Table |
|---|---:|---:|---|---|
| 1. Reference faults | 4,292 | 3,612 | 84.2% | `out/part1_merged.csv` (`cl_verdict`, `cx_verdict`) |
| 2. Logic faults | 133 | 76 | 57.1% | `out/part2_agreement_before.csv` |
| 3. Priority cycles | 1 | 1 | — | `out/p345_recheck.csv` (22 U.S.C. 8532(i)) |
| 4. Authority notes (parts flagged by both) | 8 | 2 | — | `out/p345_recheck.csv` |
| 4. Number drift | 0 | — | — | The audits confirmed different drifts |
| 5. Material defects (read by both) | 1 | 1 | — | 31 CFR 205.2: both material. A coded D4, B coded D2; we use D4, a definition that fails its purpose |

**Part 1: where the audits differed.** Of the 680 disagreements, the settled verdict matched audit B in 602 and
audit A in 78, and neither in none. Each was settled by reading, either item by item or once per clause, or by a
dated rule applied by code. The patterns:

| Audit A / Audit B | Items | Settled as A | Settled as B | What decided it |
|---|---:|---:|---:|---|
| GENUINE_DEFECT / RESOLVED_BY_RULE | 540 | 61 | 479 | Mostly codification references clauses and temporal applicability, read once per clause and then checked item by item |
| GENUINE_DEFECT / MISREAD | 105 | 0 | 105 | A Federal Register document speaks as of its date; these were accurate when published |
| GENUINE_DEFECT / TEXT_MISMATCH | 15 | 0 | 15 | The quoted words are not in the current text |
| RESOLVED_BY_RULE / MISREAD | 17 | 17 | 0 | |
| RESOLVED_BY_RULE / NO_OVERLAP | 3 | 0 | 3 | |

In 78 items both audits agreed on RESOLVED_BY_RULE, but our reading finds a redesignation with no references clause.
We kept their verdict and put the question in `open_questions.md` (`out/part1_merged.csv`, `open_question` = True).

**Part 2.** Reading settled the 57 disagreements as follows:

| Reading matched | Items |
|---|---:|
| Audit A | 31 |
| Audit B | 21 |
| Neither | 5 |

Audit B also decided 14 items that audit A left UNKNOWN. Reading matched audit B in 8 and neither in 6. The table is
`out/part2_disagreements_settled.csv`.

**Part 4, the parts both audits flagged.** On the 8 parts both decided, the audits agree that every part still has a
statutory basis or governs only a spent program. They differ on the verdict class:
- Audit A called a stale citation with a live successor a cosmetic defect.
- Audit B called it RESOLVED_BY_RULE R10.

We use D1 cosmetic where no references clause applies, the same rule as in Part 1. Where a codification Act deems the
old reference to refer to the new section, we use R5.

## 2. Re-checking conclusions only one audit reached

### Part 1: blind sample, at least 20 per mechanism

We read 435 items; 20 had no usable local text, which leaves 415 scored. Of these, 305 agreed (73.5%, 69.0–77.5%).

| Whose conclusion | Agree / scored | Rate |
|---|---:|---|
| Audit A only | 229 / 303 | 75.6% |
| Audit B only | 44 / 72 | 61.1% |
| Merge bug fixes (rows changed by this merge's fixes, below) | 32 / 40 | 80.0% |

Every stratum is in `out/p1_recheck_agreement.csv`. The weakest strata:

| Stratum | Agree / scored | Rate | What our reading found instead |
|---|---:|---|---|
| A: stale Presidential or public-law reference | 4 / 26 | 15% | Most are Federal Register documents accurate when published (MISREAD) |
| B: capital asset renumbering | 2 / 20 | 10% | Genuine defects |
| B: amendment cited as parent | 1 / 11 | 9% | |
| A: no such section (slip) | 9 / 16 | 56% | 7 of the others were saved by a rule (R5/R6) |

The strongest strata were each 20 / 20:
- A's "So in original" compiler notes;
- A's "omitted but the law stands";
- A's redesignation deeming clauses;
- B's historical tax versions.

**The timing gap (brief item 2).** Audit A assigned 2,410 reference faults to temporal applicability (R6), plus 340
at low confidence; audit B assigned 145. The cause is in code:
- Audit B assigned R6 only from hand-made lists.
- Audit A's gate in `part1_classify.py` assigns R6 when the cited section was repealed after the citing rule was
  issued. It does not check that the citing rule operates only in the period when the section was in force.

We read 45 of audit A's R6 items:
- 38 are R6 under the criterion in `METHOD.md`: 84%.
- 7 are live rules borrowing from a repealed section, so they are D1.

So audit A assigned it too often and audit B far too rarely. The full check then answered the timing question row by row
for every citation. The 45 readings are in `review/merged/readings/timing_gap_readings.csv`.

### Part 2: blind sample, at least 20 per verdict class (or every item)

| Audit A's class | Items in class | Scored | Agree | Rate |
|---|---:|---:|---:|---|
| GENUINE_DEFECT | 700 | 19 | 15 | 78.9% |
| MISREAD | 52 | 19 | 9 | 47.4% |
| NO_OVERLAP | 3 | 3 | 0 | 0% |
| OPEN_TERM | 12 | 12 | 2 | 16.7% |
| RESOLVED_BY_RULE | 306 | 20 | 10 | 50.0% |
| SATISFIABLE | 226 | 20 | 5 | 25.0% |
| All (unweighted) | 1,299 | 93 | 41 | 44.1% |

**Where the blind reading disagreed:**
- Audit A's dissolved verdicts were usually still dissolved, but by a different route.
- Its SATISFIABLE items were often RESOLVED_BY_RULE, or the reverse.
- Its OPEN_TERM items were mostly SATISFIABLE or resolved.

Agreement by how audit A reached its verdict:

| Audit A's route | Agree / scored |
|---|---:|
| First pass, GENUINE_DEFECT | 11 / 14 |
| First pass, RESOLVED_BY_RULE | 7 / 14 |
| First pass, SATISFIABLE | 5 / 16 |
| Reviewer, every class | 17 / 42 |

These come from `out/part2_recheck_agreement.csv`.

### Parts 3–5: every item

| What | Whose | Items | Same verdict class | Rate | Still material |
|---|---|---:|---:|---|---|
| Priority cycles | A | 20 | 15 | 75.0% | |
| Priority cycles | B | 9 | 9 | 100% | |
| Authority-note parts | A | 23 | 18 | 78.3% | |
| Authority-note parts | B | 12 | 8 | 66.7% | |
| Number drifts | A | 2 | 0 | 0% | |
| Number drifts | B | 6 | 6 | 100% | |
| Material defects | A | 17 | 10 | 58.8% | 6 of 17 (35%; 17–59%) |
| Material defects | B | 7 | 7 | 100% | 5 of 7 (71%; 36–92%) |

`out/p345_recheck_agreement.csv` has these figures; the item-level verdicts are in `out/p345_recheck.csv`.

**Audit A's cycles.**
- 4 that A called SATISFIABLE or MISREAD read as RESOLVED_BY_RULE (R1 or R2).
- The D5 for 28 U.S.C. 524(c)(11) and 31 U.S.C. 9705(l) is an open term: the Attorney General and the Secretary of the
  Treasury decide by agreement which fund takes joint-case proceeds (`review/forfeiture_funds_reading.md`).

**Audit A's 17 material defects.**
- 7 were not genuine defects:
  - the two drifts (R4);
  - the forfeiture funds (an open term);
  - two whose limits can both be met (SATISFIABLE): 14 CFR 61.161(b)(3) and 40 CFR 180.356;
  - 34 CFR 682.407(e)(1)(ii) (SATISFIABLE);
  - 46 CFR 111.30-25(g), a compilation error (R10).
- 3 are defects a court would read as intended (cosmetic):
  - 12 CFR 217.202 and 12 CFR 3.202: the canon against surplusage gives both carve-outs effect;
  - 50 CFR 17.108: the shoreline call and the bearing fix the line.
- 1 is undetermined: 16 CFR 1500.49 depends on incorporated ASTM standards that are not in local text.

**Audit B's 7 material defects.**
- 15 U.S.C. 6309(b)(1) is cosmetic: § 6307a only directs the Association of Boxing Commissions to issue guidelines, so
  the missing "(b)" changes no one's liability.
- 10 U.S.C. 12733(3) is cosmetic: a later amendment added paragraph (5) without striking the same points from (3), and reading the two so that points count once follows the amendment's evident purpose.

## 3. Why we checked everything

The blind re-check above upheld too few of the verdicts that only one audit had reached: 305 of 415 citations and 41 of 93
logic faults. Leaving those verdicts out would have left most items unanswered, and counting them would have published
guesses. So every item was checked again from the start. `full/comparison.csv` sets the new citation answers beside the 984
first-pass readings.

## 4. Pipeline bugs and their effect

Each of these was a data-derived number that differed between the audits, or between two places in one audit. The
cause is in code. We recomputed each number from the pinned source; none was averaged.

| # | Number | Audit A | Audit B | Cause | Correct | Effect |
|---|---|---|---|---|---|---|
| 1 | Theorem statements in the three repositories | 185,735 | 185,733 | A's census regex (`part1b_census.py`, `DECL`) matched two lines of prose inside a Lean block comment as declarations: "lemma kit does not carry…" and "theorem here. -/" in `CaLaw/Rules/SredCreditsProperties.lean` | 185,733 (Canada 53,384) | None on any rate shown to one decimal |
| 2 | Live US Code sections | 50,994 (Part 3); 51,010 (Part 5 rates) | 51,003 | A's Part 3 drops live sections whose heading begins with a word its "dead" pattern lists (9 sections, e.g. 5 U.S.C. 3348 "Vacant office") and keeps one section per number. A's Part 5 counts a model agreement printed inside 25 U.S.C. 5329 as a section. B keeps one section per number, but Congress has enacted 6 numbers twice (e.g. 10 U.S.C. 130g, 28 U.S.C. 1932) | 51,009 sections, 51,003 distinct numbers (`out/live_sections.csv`, counted from the USLM XML) | Shares change by less than 0.1 point |
| 3 | "Notwithstanding any other provision of law" in the Code | 2,777 | 2,432 and 2,430 | A's 2,777 counts every law-wide override (including "notwithstanding any other law", "supersedes" and "shall not apply") under the exact phrase's name. B's 2,432 is every "notwithstanding … law" clause; its 2,430 drops two flagged as inflation adjustments | Exact phrase: 2,143. Law-wide "notwithstanding … law" clauses: 2,432 (`out/live_sections.csv`) | A's label is wrong; the merged text uses 2,143 and 2,432 with their own names |
| 4 | Most-overridden sections | 5 U.S.C. 1013: 57; 31 U.S.C. 3302: 56; 31 U.S.C. 1342: 53 | 31 U.S.C. 1342: 54 addresses (in 52 sections) | A links a statement to its target through the Code's own cross-reference links, so it misses targets cited in the form "31 U.S.C. 1342" without a link. B reads "shall not be subject to" as the yielding "subject to", and does not resolve "subsection (a) of section 1013 of title 5" | Union, in sections: 5 U.S.C. 1013 and 31 U.S.C. 3302, 57 each; 31 U.S.C. 1342, 54 (`out/most_overridden.csv`; lower bounds) | Ranking changes: a tie at the top |
| 5 | The phrase per 100,000 words of new public law, 104th and 118th Congress | 21.4 → 11.6 | 21.5 → 12.1 | A's count misses phrases split by a page marker ("[[Page 138 STAT. …]]") or an "<<NOTE: …>>" marker: 584 instead of 590 in the 104th, 206 instead of 213 in the 118th | 21.5 → 12.1 (B's counts; we recounted both Congresses from the enrolled laws) | The direction holds; the 118th rate is 4% higher |
| 6 | Contradictions "within one section" | 965 of 967 (in A's working notes) | 953 have no target | 953 of the 967 contradictions name no second provision, so they cannot be placed. Of the 14 that do, 12 are within one section and 2 cross sections | Not publishable as stated | Not used |
| 7 | Temporal applicability (R6) in Part 1 | 2,410 + 340 | 145 | See section 2 | Answered row by row in the full check | None on the published numbers; `full/citations.csv` replaces both |
| 8 | Part 1 references saved by codification Acts | | | A's pipeline did not use the Revision Notes tables of positive-law titles. It missed 50 old addresses that those tables list as sources, so the codification Act's references clause applies | 50 rows to R5 (`settled_by` = bugfix: revision-notes map) | Re-check of the fix: 15 / 20 |
| 9 | Title 10 renumberings | | | A's renumbering index keyed the Pub. L. 116-283 title XVIII renumberings to the later amending law, Pub. L. 117-81, so § 1883(b)(1)'s references clause was not applied | 31 rows to R5 | Re-check of the fix: 17 / 20 |

## 5. Sentences in the two audits that we corrected

These sentences say or imply that Lexifina did not encode rules about rules. Lexifina's `Logic/` library does encode
them: specificity, rank, later-over-earlier, defaults, and a drafting-fault classification (see `FINDINGS.md`,
section 3). What the library does not do is apply them to the citation records.
Its logic-fault proofs use one of them, specific over general.

| Audit, file | Sentence | Correction |
|---|---|---|
| A, `FINDINGS.md` (Part 1b headline) | "None of Lexifina's 53,844 rule theorems … reads what a rule requires" | "None of the 53,844 rule theorems in Lexifina's `UsLaw` rules layer reads what a rule requires. The separate `Logic/` library does reason about content: it proves 1,143 per-fault theorems, including 208 that a rule about rules cures." |
| A, `FINDINGS.md` (Part 1, "What the proof could not see") | "The model had the information; it did not have the rule that gives the information legal effect. That rule lives in the second layer, which the encoding left out." | "The reference-fault records carry the information but do not apply the rule that gives it legal effect. Lexifina's `Logic/` kernel does state rules about rules, but no reference fault is checked against them." |
| A, `SURPRISES.md` (Part 1, item 1) | "The data was in the model; the rule that gives it legal effect was not." | As above |
| A, `SURPRISES.md` (Part 1b) | "Lexifina's rules layer is checked for places, never for meaning." | "Lexifina's `UsLaw` rules layer is checked for places, never for meaning; its `Logic/` library is checked for meaning, fault by fault." |
| A, `METHOD.md` (Part 1b mutation) | "checked that no other theorem statement mentions a rule's content fields" | Limited to the `UsLaw` rules layer |
| A, `DECISIONS.md` (Part 1b mutation) | "its rule theorems were judged by reading the two functions they evaluate" | Limited to the `UsLaw` rules layer |
| A, `FINDINGS.md` (Part 3 headline) | "the layer's economy comes from 2,777 'notwithstanding any other provision of law' clauses" | 2,432 law-wide override clauses, 2,143 of them in the exact words (bug 3) |
| A, `FINDINGS.md` (Part 3) | "Of 8 places where two provisions each claim to beat the other, 7 dissolve. One pair is genuinely broken" | None is a deadlock; the eighth is an open term decided jointly by the Attorney General and the Secretary of the Treasury |
| A, `FINDINGS.md` (Part 1b, Lexifina) | "It means the rules layer is unchecked as to meaning." | "It means the `UsLaw` rules layer is unchecked as to meaning; the `Logic/` library is where Lexifina checks meaning." |
| A, `FINDINGS.md` (Part 4) | "300 confirmed 2 real drifts" (counted as material genuine defects) | The statute governs (R4). Both regulations print stale text: real errors in the published rule, not defects in the law |

Audit B's `FINDINGS.md` already says that "the claim that these ideas were absent needs revision". It is kept in
substance.

## 6. Numbers that differ by definition, and are not published

These numbers differ between the audits because the audits counted different things, not because of a bug. We
publish none of them. Reconciling them would mean choosing one definition and recounting, which the merge did not do.

| Number | Audit A | Audit B | Why they differ |
|---|---|---|---|
| Sections with at least one priority statement | 12,532 of 50,994 (24.6%), 29,586 statements | 18,408 of 51,003 (36.1%) contain a candidate phrase | A counts statements its extractor ranks as priority; B counts any of 50,965 candidate phrases before filtering |
| Distinct defined terms / definitions in the Code | 20,661 / 40,291 | 21,227 / 41,129 | Different rules for what counts as a definition and as the same term |
| "State" defined | 944 times | 952 occurrences, 766 wordings | As above |
| "Subject to" phrases that rank one rule over another | 38% of 24,720 | not measured | Only one audit classified them |
| Priority cycles | 8 override cycles + 12 deference cycles | 9 | Different graphs: A links statements by citation; B by operator pairs |

All 28 distinct cycles from both audits were read (section 2), so the cycle finding does not depend on either count.
