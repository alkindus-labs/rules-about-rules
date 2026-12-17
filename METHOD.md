# Method

## The full check

These are the published answers. The tables are in `full/`.

**Citations.** For each of the 24,471 we established three facts: what happened to the cited address, whether any law
redirects old citations to it, and whether the citation was right when it was written. A program then gave the answer. The
facts come from the official Code, its notes, the Federal Register and the enacted laws. Models were used for one question,
whether a citing rule covers only the time when the cited law was in force. A citation was rescued on that ground only when
Claude Opus and at least one of two other models said so with an exact quote, or when a dated document settled it.
206 rows were settled by a documented reading. `full/README.md` has the details and `scripts/full/verify.py` runs the checks.

**Logic faults.** For each of the 1,516 we built a packet with Lexifina's claim and the official text: the section, the
sections it refers to, and its effective-date, scope and priority provisions. Packets show no earlier verdict and do not say
what Lexifina later withdrew or cured.
- **Reader 1** was Gemini 4 Neon (Google), at extra-high effort for the first 5 of 76 packet files and high for the rest.
- **Reader 2** was Claude Opus 5.5 (Anthropic), at medium effort. Each file went to a fresh call with no tools. 94 items with
  formatting problems were read again blind, one at a time.
- Both used `full/READING_RULES.md`. Every answer carries an exact quote from its packet, and scripts check each quote.

A fault counts as a real mistake, or as no problem, only when both readers say so. It counts as material only when both say
material. Disagreements are reported and never counted either way. There was no third reader.

**Proofs.** `scripts/full/proofs.py` indexes all 1,143 of Lexifina's logic-fault proofs: whether each says no one can comply,
how it reads figures, and which of the library's tools it uses. For the 167 that read figures as exact numbers, we compared
the words of both rules with the law. We kept the 40 where both rules point the same way, so that meeting the stricter one
meets both. A second pass dropped doubtful cases, such as deadlines that had passed before the rule existed.

**Named provisions.** Every provision `FINDINGS.md` names as a mistake was checked against its complete current section.
Where the Code is not itself the enacted law and the wording mattered, we checked the enacted law too
(`full/named_bugs.csv`).

# The first pass

The rest of this file describes the earlier pass, which merged two audits that each read part of the material. Its
tables are in `out/`. The full check replaces its answers on citations and logic faults. Its counts for the priority layer,
Authority notes and number drift still stand.

The first pass merged two independent audits that ran the same brief on the same pinned sources:

| Input | Commit | Parts finished |
|---|---|---|
| Audit A | `f130300` | 1, 1b, 2, 3, 3b, 4, 5, 6, 7 |
| Audit B | `86e211e` | 1, 1b, 2, 3, 3b, 4 (partly), 5 (partly), 6 (partly), 7 |

Each audit's full output and its own method are published with the dataset as `audits/a/` and `audits/b/`. This file
covers what the merge did. Every script named below is in `scripts/merge/`, and every reading is in
`review/merged/readings/`.

**Who read.** Both audits and the merge were carried out by AI models reading the official texts: audit A and the
merge by Claude (Anthropic), audit B by Codex (OpenAI). Every verdict here is a model's reading of the law. The
`spotcheck/` kit is the human check.

## Sources

The merge uses the same pinned sources as both audits:
- the three project repositories at the pinned commits:
  - Lexifina `lean-us-law` at `07d1dc154aefdea4e156a0fdb794ed8ac71d43cc`;
  - `lean-canadian-law` at `c5fbc45`;
  - dvns-law (Italy) at `61c05ca`;
- the US Code at OLRC release point 119-154 (USLM XML);
- the eCFR as of 2026-12-11;
- enrolled public laws from govinfo;
- Federal Register documents.

The raw files are not committed. `audits/a/data/CHECKSUMS.sha256` records their hashes.

We verified the official-text checks the brief named against current text on 15 December 2026. We used
federalregister.gov and ecfr.gov for this.

One limitation of the local indexes matters. The section table used by both audits (`usc_sections.parquet`) stops
each section's text at 60,000 characters, which affects 105 sections. Wherever a reading needed a long section, we read
the USLM XML instead. One example is 12 U.S.C. 5390(h)(13)(D).

## Decision procedure

Every verdict follows Appendix A of the brief. The steps are applied in order, and the first that fits is the
verdict:

1. TEXT_MISMATCH
2. MISREAD
3. NO_OVERLAP
4. SATISFIABLE
5. RESOLVED_BY_RULE, with these codes:
   - R1 express priority
   - R2 specific over general
   - R3 later over earlier
   - R4 higher over lower
   - R5 deeming or redirect clause
   - R6 temporal applicability
   - R7 interpretation statute
   - R8 positive law
   - R9 editorial
   - R10 other
6. OPEN_TERM, naming the term and who decides it
7. GENUINE_DEFECT, with these subtypes:
   - D1 slip
   - D2 conflict
   - D3 dead rule
   - D4 failing definition
   - D5 second-layer
8. UNKNOWN

The two audits coded the same steps differently: audit B used A1–A8 where audit A used names. We translated
A1 = TEXT_MISMATCH, A2 = MISREAD, A3 = NO_OVERLAP, A4 = SATISFIABLE, A6 = OPEN_TERM and A8 = UNKNOWN.

**Materiality.** A genuine defect is *material* if it changes anyone's obligation, amount, deadline or eligibility.
It is *cosmetic* if a court would read the text as intended:
- a scrivener's error;
- absurdity;
- punctuation yielding to structure;
- the canon against surplusage;
- natural monuments controlling bearings in a boundary call.

Where the text in hand cannot decide materiality, it is *undetermined*.

### Rules the merge applied the same way everywhere

Where the two audits treated the same pattern differently, we settled the pattern once by reading. We then applied
it to every item with that pattern:

- **R6, temporal applicability.** A reference is R6 when the citing provision can operate only in periods when the
  cited section was in force. That can be:
  - by its own dates;
  - by words such as "as in effect on";
  - because it implements the repealed regime itself;
  - because it describes past acts.

  A live rule that borrows from a repealed section is a genuine defect (D1).
- **Federal Register documents speak as of their date.** A Federal Register document that was accurate when published
  is MISREAD. One that was wrong when published is D1. When the date cannot be fixed, the branch verdict is kept.
- **Codification and redesignation.** A references clause (R5) saves an old reference only if the law has one. We
  checked each clause used against its text:
  - Pub. L. 97-258 § 4(b), 97-449 § 6(b), 103-272 § 6(b), 103-429 § 10(b), 98-89, 109-304, 107-217 § 5(c), 111-350,
    111-314, 113-287, 89-554, 116-283 § 1883(b)(1), 115-232 § 809(t), 115-282 § 123(b)(1);
  - 29 U.S.C. 3361(a), Pub. L. 87-849 § 2, 8 CFR 3.0 and 6 U.S.C. 557.

  A redesignation with no references clause is D1, cosmetic. Where both audits had called such an item resolved, we
  kept their verdict and put the question in `open_questions.md`.
- **Other recurring patterns:**
  - An executed revocation is MISREAD.
  - A range or "et seq." whose first section is gone is MISREAD.
  - An OLRC "So in original" footnote marks D1, cosmetic.
  - A rule's own "or successor regulation" is R5.
  - 1 U.S.C. 109 (the general savings statute) is R10.
- **A regulation that prints an out-of-date statutory number.** These are the "number drift" items, such as a 6-year
  lien refiling period where the statute says 10, or the ESTA fee. The statute governs (R4, step 5), so the verdict is
  RESOLVED_BY_RULE R4. The item is also flagged as *stale text*: a real error in the published regulation that a
  reader who relies on the CFR would act on. Audit A had called two of these material genuine defects. Audit B called
  six of them R4. We use R4 for all eight. This follows the brief's own instruction for 28 U.S.C. 524(c)(11) and
  31 U.S.C. 9705(l): if an authority settles the order, the verdict is RESOLVED_BY_RULE or OPEN_TERM.
- **eCFR compilation errors.** Two items:
  - 42 CFR 410.79(b): we checked the Federal Register instruction, FR 2025-19787.
  - 46 CFR 111.30-25(g): we accepted audit A's account of the two eCFR changes and did not retrieve the Federal
    Register text again. So the item rests on that account.

  In both, the Federal Register amendment as adopted governs over the compilation, so the verdict is R10 and the item
  is flagged as a compilation error.
- **Two limits where obeying the stricter one satisfies both.** These are SATISFIABLE. The brief's own example is
  21 CFR 520.441, where the 5-day withdrawal period binds. We applied it the same way to two other kinds of item:
  - two different tolerances printed for one commodity;
  - two different withdrawal periods for one drug.

### Status labels, never added together

Every merged verdict carries one status:

| Status | Meaning |
|---|---|
| confirmed: both branches | Both audits decided the same verdict class. In Part 2 both audits read every item, so this is read-confirmed. In Part 1 most such items were decided by each audit's data pipeline, so we call them *agreed by both audits*, not read-confirmed. |
| confirmed: merge reading | Read in this merge. This covers settled disagreements, audit-B-only items, the blind re-check sample, and the targeted re-checks of every material defect. |
| rule by code | Part 1 only. A rule settled by reading was applied by code from fetched dates, for example Federal Register publication dates. |
| single branch, unread | One audit decided the item and nobody in the merge read it. It was never counted, and the full check has since answered it. |
| unknown | Neither audit decided the item, or there is no local text. |

The first pass counted only read-confirmed and agreed items.

## Settling disagreements

**Item-level disagreements.** Where both audits decided an item differently, we read the local excerpts: the citing
words, the cited provision, and the deciding rule where one was needed. Each item got one verdict and a one-line
reason. The readings are in:
- `review/merged/readings/timing_disagreements_settled.csv`;
- `review/merged/readings/p2_raw/`;
- `review/merged/readings/p1_recheck_all.csv`.

**Pattern-level disagreements.** Where a disagreement was a pattern (a group of items turning on one clause), we read
the deciding clause once. We then checked every item in the group against it. The groups are listed in
`scripts/merge/part1_merge.py` (`GROUPS`).

**When both audits agree and we disagree.** We did not override them. The item keeps their verdict and goes to
`open_questions.md`.

## Re-checking conclusions only one audit reached

**Blind sample.** For each stratum we drew a random sample by hashing (`sha256(stratum key + item id)`, lowest
first). We sampled at least 20 items per stratum, or every item when the stratum had fewer:
- Part 1: the stratum is the mechanism the deciding audit used;
- Part 2: the stratum is the verdict class.

**Blind packets.** The reading packets (`review/merged/packets/`) show only:
- the citations;
- the verbatim words;
- links.

They hold no audit's verdict, reason or name. The blind verdicts are scored as recorded.

**Second look.** After scoring, we unblinded and looked again at items where the reading and the audit differed, to
catch our own errors. Each change made on the second look is in `review/merged/readings/p2_second_look.csv` (43
rows). The changes move the final verdicts only. Agreement statistics always use the blind verdicts.

**Parts 3–5: every item, not a sample.** For these parts we re-read every item either audit had concluded:
- all 29 cycles (20 + 9);
- all 35 Authority-note parts (23 + 12, covering 26 distinct parts);
- all 8 number drifts (2 + 6);
- every material defect either audit read (17 + 7), plus every item either audit had called material in Part 1.

The scripts are `scripts/merge/p345_packets.py` and `scripts/merge/p345_score.py`.

These packets show no verdicts or reasons, but a reader still knows that every item in the material-defect packet was
claimed as a material defect. We read both audits' reasons before deciding three kinds of item:
- the 6 Part 2 items where the audits agreed on a defect but differed on materiality or subtype;
- the Part 1 items either audit called material;
- two cycles, which are marked in `review/merged/readings/p345_raw/cycle.csv`.

So these readings are a re-check, not a blind one.

## Why single-audit verdicts are not counted

The blind re-check measures how often a verdict that only one audit reached holds on careful reading: 305 of 415 in
Part 1 and 41 of 93 in Part 2. That is too low to count such verdicts as findings, which is why the full check read
everything again. Nothing is extrapolated from the sample.

The code is `scripts/merge/p2_merge.py`.

## Numbers that differed between the audits

A data-derived number that differs between the two audits is a bug in at least one of them. We found the cause in
code and recomputed the number from the pinned source, usually the USLM XML directly. We never averaged. Each case
is in `AGREEMENT.md` with its cause and its effect. The new counting scripts are:
- `scripts/merge/live_sections.py`;
- `scripts/merge/most_overridden.py`.

## Lexifina's `Logic/` library

`scripts/merge/lexifina_logic_index.py` indexes every per-fault Lean file under `Logic/Faults/`. It records:
- the fault's source id;
- which kernel definitions the file uses: `specialis_pair`, `prevailing_by_rank_consistent`, `withDefault`, `Time.`;
- which theorems it proves: `drafting`, `noCompliance`, `found`.

`scripts/merge/lean_block.py` prints one fault's encoding for reading.

## Tools and people

**Who decided.** Every verdict in this merge was decided by reading, by the merging session itself, in batches.

**Model help.** A smaller model was used for one bulk task: gathering local evidence for the 105 surprise items, which
we then judged ourselves. Audit A also used a smaller model for first-pass triage in its own run, marked
"first pass (small model)" in the tables. Audit A records this in its own method.
