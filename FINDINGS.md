# The Rules About Rules: findings

**What we audited.** Lexifina's `lean-us-law`, at commit `07d1dc1`, encodes United States federal law in the Lean proof
language and reports where the law is broken. We checked all 24,471 of the citations its kernel "proved" broken and all
1,516 of its logic faults. We also looked at two smaller projects, `lean-canadian-law` (commit `c5fbc45`) and `dvns-law`
(Italy, commit `61c05ca`).

**The question.** A proof checker can confirm that a conclusion follows from what was typed in. Two things can still go
wrong before the conclusion is true of the law:
- **Faithfulness.** What was typed in may not say what the law says.
- **Rules about rules.** The law has rules for reading its own rules: sentences that redirect old citations, effective
  dates, "notwithstanding". If they are left out, the conclusion can be wrong even when everything typed in is right.

**What we found.**
- At least 9,947 of the 24,471 citations are not broken. Rules about rules account for 9,380 of them, and 567 were misread.
- Most of the 1,516 logic faults are real mistakes in the law. Two readers from two labs both say so for 1,136.
- Some proofs about those mistakes are still false. At least 40 prove that no value complies with a rule that can be
  obeyed.

Every number here is a count of items checked. Nothing is extrapolated. `HEADLINES.md` gives each claim with its file and
rows, and `METHOD.md` explains how each was reached.

## 1. Citations

| What happened to the 24,471 citations | Count | Share |
|---|---:|---:|
| Still points at law in force | 4,767 | 19.5% |
| Right when written | 4,613 | 18.9% |
| Misread by Lexifina | 567 | 2.3% |
| **Not broken** | **9,947** | **40.6%** |
| No record of the address | 4,879 | 19.9% |
| Paragraph missing | 4,784 | 19.5% |
| Repealed | 3,784 | 15.5% |
| Moved, and no law redirects the old address | 866 | 3.5% |
| Typo | 211 | 0.9% |
| **Broken** | **14,524** | **59.4%** |

Rows: `full/citations.csv`. Figure: `figures/citations.png`. Close calls count as broken, so 9,947 is a floor.

**What the proof checks.** For a citation, Lexifina's kernel asks whether the address exists and whether it is in force
(`Evidence.check` in `UsLaw/Kernel/Fault.lean`). It does not ask whether another law redirects the address, or when the
citing document was written. The proof that the old address is gone is correct. "So the citation is broken" does not follow.

**One sentence can flip the answer.** In 1994 Congress rewrote the transportation laws as a new title 49 and added this
(Pub. L. 103-272 § 6(b)):

> A reference to a law replaced by sections 1–4 of this Act, including a reference in a regulation, order, or other law,
> is deemed to refer to the corresponding provision enacted by this Act.

That sentence alone rescues 870 citations. Three such sentences rescue 1,901, and 31 provisions rescue 2,991. Another 1,773
point at sections the official editors of the Code moved to a new address, and 3 cite a provision "or successor". The
provisions are quoted in `full/redirect_clauses.csv`.

**The fact was in the data.** For 3,959 of the 4,767 citations that still point at law in force, Lexifina's own
explanation names the new address. The record holds the fact and does not apply the rule that gives it effect.

**Right when written.** A notice published in 2004 speaks as of 2004. A tax rule for years before a repeal still governs
those years. A citation in such a document was right, and it did not break when the law later changed.

## 2. Logic faults

Two readers from two labs, Gemini (Google) and Claude (Anthropic), each read all 1,516 against the official text. Neither
saw the other's answers or any earlier verdict. The reading rules are in `full/READING_RULES.md`. They lean against us: an
unsure reader must say the mistake is real, and a wrong number, date or address is a mistake even if a person could work
around it.

| Lexifina's own position | Both say real | Readers disagree | Both say no problem | All |
|---|---:|---:|---:|---:|
| Stands behind | 801 | 93 | 41 | 935 |
| Counts as cured by a rule about rules | 137 | 53 | 18 | 208 |
| Withdrew or set aside | 198 | 101 | 74 | 373 |
| **All** | **1,136** | **247** | **133** | **1,516** |

Rows: `full/contradictions.csv`. Figure: `figures/contradictions.png`.

- **Lexifina was right about most of them.** It was right about more than it now claims: both readers call real 198 of the
  faults it withdrew or set aside.
- **497 matter.** Both readers say these change what someone must do, pay or receive, or when. In 434 neither reader says
  the rule's time has passed.
- **Reading found them.** Lexifina's data marks 1,514 of the 1,516 as found by reading and 2 as mechanical. Lean came
  afterwards, to encode 1,143 of them.

## 3. What the proofs say about the law

A hamster of exactly 80 grams falls in two rows of the cage table in 9 CFR 3.28(c)(2)(iii). One row sets a minimum of 13
square inches of floor. The other sets 16. Give it 16 and both are obeyed.

Lexifina's encoding (`Logic/Faults/Contradiction/B028.lean`, fault `1d3c1a704929`) describes the figures as the animal's
"minimum floor space". It then types them in as exact numbers:

```lean
abbrev r1 : Rule Case Nat := ⟨"9 CFR 3.28(c)(2)(iii), table", fun c => 60 ≤ c.weight ∧ c.weight ≤ 80, fun c => 13⟩
abbrev r2 : Rule Case Nat := ⟨"9 CFR 3.28(c)(2)(iii), table", fun c => 80 ≤ c.weight ∧ c.weight ≤ 100, fun c => 16⟩
/-- In this case no value complies with everything the law says. -/
theorem noCompliance : ¬ law.Compliable (exact Nat) := …
```

The proof is valid. The statement is false of the law.

**The right tool was on the shelf.** The same library defines a type for minimums and maximums, and proves that two
minimums, or two maximums, never clash (`Limit.clash_iff` in `Logic/Kernel/Comply.lean`). Its guide says to use that type
for a floor or a ceiling. None of the 1,143 proofs does. The library also models the law at a date and precedence by rank
or date. None of the 1,143 proofs uses those either. Of the rules about rules, the proofs use one: the specific beats the
general, which 336 of them test.

| Of Lexifina's 1,143 logic-fault proofs | Count |
|---|---:|
| Prove that no one, or no value, can comply | 637 |
| … and read the figures as exact numbers | 167 |
| … where the law sets two minimums, two maximums or two deadlines, so the stricter one meets both | at least 40 |
| … and both readers still find a real mistake in the text | 20 |

The 40 are listed in `full/wrong_proofs.csv` with the words of both rules and what meets them. Five are pairs of maximum
prison terms. There, Lexifina could answer that the law should have one maximum, and the 20 with a real mistake in the text
make the same point. That answers "is this a mistake?", and the theorem claims something else: that no value complies.

**A real mistake can have a false proof.** Table 3 of 47 CFR 90.619 lists an antenna height of 4,000 feet under 75 watts
and again under 70 watts. That is a real slip. The proof says no value complies (fault `4a36fda73d36`). Both figures are
maximums, so 70 watts complies.

**A rule about rules can move a real mistake.** 31 U.S.C. 5321(a)(7) sets a penalty of at least twice the transaction and
at most $1,000,000. Lexifina proves that no penalty is lawful above $500,000 (fault `f29edf090bea`). But a yearly inflation
rule, 31 CFR 1010.821, has raised the maximum to $1,776,364. The mistake is real, and it starts at $888,182.

**A note can settle the case.** 17 CFR 270.22e-4 sorts investments by how fast they turn into cash, in business days in one
definition and calendar days in another. Lexifina proves that one investment can be both "highly liquid" and "moderately
liquid" (fault `f4430633502e`). The section's own note settles it:

> If an investment could be viewed as either a highly liquid investment or a moderately liquid investment, because the
> period to convert the investment to cash depends on the calendar or business day convention used, a fund should
> classify the investment as a highly liquid investment.

**An official can settle it.** 7 CFR 2.90 names two offices to lead the response to a major spill, and closes both
paragraphs with "as determined by the Assistant Secretary for Administration" (fault `7ddf5625f036`).

**A label can be invented.** 8 U.S.C. 1815 sends half of a fee to one agency in subsection (c) and all of it to the
Treasury in subsection (d). Lexifina's encoding adds a feature, `inShare`, for fees "within the 50 percent" (fault
`90ed2538774a`). With it, subsection (c) looks narrower than (d), so the specific rule wins and the conflict counts as cured.
The statute has no such label. Both readers call the conflict real.

Lexifina's documentation says plainly that Lean does not prove the reading is right. These are cases where that gap changes
the answer.

## 4. Real mistakes, checked against the full law

We checked each one named here against the complete section, current through Public Law 119-154 (2 December 2026) or the
eCFR of 15 December 2026. The record is `full/named_bugs.csv`.

| Provision | What is wrong |
|---|---|
| 31 U.S.C. 5321(a)(7) | The money laundering penalty is at least twice the transaction and at most $1,776,364 after inflation. Above $888,182 no lawful amount exists. |
| 8 U.S.C. 1375b(b)(4)(D) | A pamphlet on the rights of trafficking victims must cover "the right of the nonimmigrant to relinquish possession of his or her passport to his or her employer". The word "not" is missing, in the law as Congress passed it. |
| 7 U.S.C. 5843 | The council may have "not more than 13" appointed members. The same section then requires 6, 3, 4 and 4, which is 17. One 2018 law set both numbers. |
| 8 U.S.C. 1815(c), (d) | Half of the fee goes to Immigration and Customs Enforcement, and "All of the fees" go to the Treasury. Both were enacted together in 2025. |
| 8 U.S.C. 1254a(c)(1)(B) | The same 2025 law sends all of another fee to the Treasury and leaves in the old sentence that sends all of it to the agency. A court could let the later clause win. |
| 49 CFR 561.3(b) | Small makers get an extra year for vehicles "under" 4,536 kilograms and "over" 4,536. A small maker of one rated at exactly 4,536 gets none. The vehicle can still comply; its maker just loses the extra year. |
| 31 CFR 205.2 | A term is defined as a median and then calculated as a mean. It sets interest between the Treasury and the States. |
| 25 CFR 115.605(a)(4) | A notice delivered by hand must say the account will be restricted 5 days after the notice was mailed. It was never mailed, and the restriction starts one day after delivery. |
| 16 CFR 305.20(g)(11), (12) | One air conditioner can need a label saying it may be installed in every state and a label saying it may be installed only in some. |
| 42 CFR 440.70(f) | A home health visit may take place up to 30 days after services start, and must be documented as having taken place before. |
| 15 U.S.C. 650(h)(1) | A court may appoint a receiver in proceedings under two paragraphs that do not exist. The official footnote says so. |

## 5. The priority layer of the US Code (release point 119-154)

| Finding | Number |
|---|---|
| Sections in force | 51,009 (51,003 distinct numbers; Congress has enacted 6 numbers twice) |
| "notwithstanding any other provision of law", exact words | 2,143 |
| Every clause that sets aside "any other law" in some form | 2,432 |
| Places where two provisions each appear to claim priority over the other | 28 read; 0 deadlocks |
| Most overridden | 5 U.S.C. 1013 and 31 U.S.C. 3302, at least 57 sections each; 31 U.S.C. 1342, at least 54 |
| The exact phrase per 100,000 words of new public law | 21.5 in the 104th Congress (1995–96); 12.1 in the 118th (2023–24); peak 27.4 in the 108th; no rise over the period (`figures/notwithstanding_by_congress.png`) |

Of the 28 standoffs, reading dissolves 27. The last is the Justice and Treasury forfeiture funds, 28 U.S.C. 524(c)(11) and
31 U.S.C. 9705(l). Each claims joint-case proceeds notwithstanding the other. The same Act leaves the division to the
Attorney General and the Secretary of the Treasury, and the departments have settled the order in writing
(`review/forfeiture_funds_reading.md`).

## 6. Regulations said to rest on repealed law, and numbers that drift

**Authority notes.** We read all 26 CFR parts flagged as resting on repealed authority. None stands on nothing:
- 12 rest on a saving or transition rule for the repealed program;
- 3 rest on a redirect clause or the general savings statute (1 U.S.C. 109);
- 11 rest on a live successor statute that the Authority note fails to name.

**Number drift.** Eight regulations print a number that their statute has since changed. The statute governs. A reader who
relies on the regulation would act on the wrong figure.

Rows: `out/p345_recheck.csv`.

## 7. Canada and Italy

**Canada.** On 8 December the project withdrew its first headline numbers after a reader reported four modelling errors. It
checked each against the source, fixed the generator, published the old and new numbers side by side, and found more errors
of the same kind itself. All four were text read without the rule that says what kind of text it is. References inside
reprinted blocks of other Acts are one example: 15,256 moved out.

**Italy.** The project's worklist marks its own uncertain items for verification ("da_verificare").

We checked three Canadian findings and one Italian one (`SURPRISES.md`, items 32–35) and did not repeat the rest.

## 8. Limits

- **Models did the reading.** No lawyer has reviewed the readings. Citations were settled mostly by a program applying
  dated facts, with models judging timing (`full/README.md`). `spotcheck/` is a kit for a human check, and it has not been run.
- **The readers saw the claim.** Each logic fault was shown with Lexifina's claim, which can nudge a reader to agree. Gemini
  called 1,359 real and Claude 1,160. We count only what both say.
- **The readers saw the published text.** They did not see Federal Register history. We know of two faults that both call
  real and that history explains:
  - 42 CFR 410.79: the final rule (FR 2025-19787) replaced a definition, and the eCFR prints the old one beside the new.
  - 33 CFR 117.1089: the rule that added paragraph (b) (FR 2025-09136) suspended paragraph (a) for the same months.

  There may be others, so 1,136 is a count of readings and not a ruling on each.
- **Our test for a cure was strict.** We let the specific beat the general only when the narrower rule's own words carve its
  cases out. A court can apply that canon more freely, so some of the 137 that Lexifina counts as cured may be curable.
- **Some sections were long.** 233 main sections were cut to fit, with a mark where text was removed. Claude flagged 19 items
  where the cut could matter. Every provision named in section 4 was checked in full.
- **The 40 are a floor.** One reader compared the 167 proofs with the words of the law in two passes. Doubtful cases were
  left out.
- **Broken does not mean harmful.** A citation counts as broken if no rule we found rescues it. Often a reader can still see
  what was meant.
- **We did not rebuild Lexifina's Lean.** We read its source and took its proofs as valid.

## 9. What changed from the first pass

An earlier pass, kept in `out/part1_merged.csv` and `out/part2_merged.csv`, read part of the material. The full check
replaces it, and where the two differ the full check is the answer. On citations the two point the same way. On logic faults
they do not. The first pass often treated a fault as no problem when a person could obey both rules. Whether the law has a
mistake and whether it can be obeyed are separate questions, and sections 2 and 3 now answer them separately.
