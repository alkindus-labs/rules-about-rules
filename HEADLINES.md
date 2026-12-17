# Headlines

Each claim comes with its number, how it was reached, and the file and rows that hold it. `scripts/merge/headlines.py` recomputes the numbers and stops if one no longer matches its table. Every number is a count of items checked; nothing is extrapolated. Where a count is a floor, the claim says "at least".

## 1. At least 9,947 of the 24,471 citations that Lexifina's Lean kernel 'proved' broken are not broken: 4,767 still point at law in force, 4,613 were right when written, and 567 misreport what the text cites. The other 14,524 count as broken.

- **Number:** 9,947 not broken (4,767 + 4,613 + 567); 14,524 broken
- **How:** every citation checked
- **File:** full/citations.csv
- **Rows:** answer in {still good, right when written, misreported}

## 2. Thirty-one provisions of law redirect 2,991 of those citations to the new address, and three sentences carry 1,901 of them. One sentence from 1994, Pub. L. 103-272 § 6(b), carries 870.

- **Number:** 31 provisions; 2,991 citations; 1,901 from three; 870 from one
- **How:** every citation checked
- **File:** full/citations.csv; full/redirect_clauses.csv
- **Rows:** answer == 'still good', clause_id is not empty and reason is not 'editorial transfer'

## 3. For 3,959 of the 4,767 citations that still point at law in force, Lexifina's own explanation already names the new address. The record holds the fact and does not apply the rule that gives it effect.

- **Number:** 3,959 of 4,767
- **How:** counted
- **File:** full/citations.csv; out/part1_merged.csv
- **Rows:** answer == 'still good' and destination is not empty

## 4. Two readers from two labs, each blind to the other, read all 1,516 logic faults. Both call 1,136 a real mistake in the law, both find no problem in 133, and they disagree on 247.

- **Number:** 1,136 real; 133 no problem; 247 disputed
- **How:** every item read twice
- **File:** full/contradictions.csv
- **Rows:** result

## 5. Both readers call real 801 of the 935 faults Lexifina stands behind, 198 of the 373 it withdrew or set aside, and 137 of the 208 it counts as cured.

- **Number:** 801 of 935; 198 of 373; 137 of 208
- **How:** every item read twice
- **File:** full/contradictions.csv
- **Rows:** lexifina_status by result

## 6. Both readers say 497 of the 1,516 change what someone must do, pay or receive, or when. In 434 of those neither reader says the rule's time has passed.

- **Number:** 497; 434 live
- **How:** every item read twice
- **File:** full/contradictions.csv
- **Rows:** material; material and live

## 7. Lexifina's library has a type for minimums and maximums, a model of the law at a date, and rules of precedence by rank and date. None of its 1,143 logic-fault proofs uses any of them.

- **Number:** 0 of 1,143 for each
- **How:** counted (scripts/full/proofs.py)
- **File:** full/lean_proofs.csv
- **Rows:** uses_limit, uses_time, uses_rank

## 8. Of the 167 proofs that read figures as exact numbers and conclude no value complies, at least 40 are wrong about the law: it sets two minimums, two maximums or two deadlines, and the stricter one meets both. In 20 of the 40 both readers still find a real mistake in the text.

- **Number:** at least 40 of 167; 20 with a real mistake
- **How:** each of the 40 read against the text
- **File:** full/wrong_proofs.csv; full/lean_proofs.csv
- **Rows:** no_compliance and figures == 'exact number'

## 9. Both readers find no problem in 41 of the faults Lexifina stands behind. For 34 of those its Lean proves that no one can comply.

- **Number:** 41; 34
- **How:** every item read twice; counted
- **File:** full/contradictions.csv; full/lean_proofs.csv
- **Rows:** result == 'no problem' and lexifina_status == 'stands behind'; no_compliance

## 10. The US Code in force (release point 119-154) has 51,009 sections and uses the exact words 'notwithstanding any other provision of law' 2,143 times; counting every clause that sets aside 'any other law' in other words, 2,432.

- **Number:** 51,009 sections; 2,143 exact phrases; 2,432 law-wide clauses
- **How:** counted
- **File:** out/live_sections.csv (scripts/merge/live_sections.py)
- **Rows:** row TOTAL

## 11. The provisions most often overridden by name are 5 U.S.C. 1013 and 31 U.S.C. 3302, each set aside by at least 57 sections, then 31 U.S.C. 1342 by at least 54.

- **Number:** at least 57; at least 57; at least 54
- **How:** counted
- **File:** out/most_overridden.csv (scripts/merge/most_overridden.py)
- **Rows:** first three rows, column sections

## 12. None of the 28 places where two provisions each appear to claim priority over the other is a deadlock; reading dissolves 27, and the last, the Justice and Treasury forfeiture funds, is left by statute to the Attorney General and the Secretary of the Treasury to settle.

- **Number:** 28 read; 0 deadlocks
- **How:** every item read
- **File:** out/p345_recheck.csv
- **Rows:** kind == 'cycle'

## 13. Per 100,000 words of new public law, 'notwithstanding any other provision of law' appeared 21.5 times in the 104th Congress (1995-96) and 12.1 times in the 118th (2023-24); the rate fluctuates, peaking at 27.4 in the 108th, and shows no rise over the period.

- **Number:** 21.5 -> 12.1
- **How:** counted
- **File:** audits/b/out/flow_laws.parquet (recounted in scripts/merge, AGREEMENT bug 5)
- **Rows:** congress in {104, 118}: sum(literal) / sum(words) * 100000

## 14. Each of the 26 CFR parts flagged as resting on repealed authority still rests on a statute: 12 through a saving or transition rule for the repealed program, 3 through a redirect or the general savings statute, and 11 on a live successor statute that the Authority note fails to name, a citation slip.

- **Number:** 26 parts read; 0 without authority; 11 citation slips
- **How:** every item read
- **File:** out/p345_recheck.csv
- **Rows:** kind == 'authority' (one row per part_key)

## 15. Eight regulations print a number the statute they implement has since changed; the statute governs, but a reader relying on the CFR would act on the wrong figure.

- **Number:** 8 regulations
- **How:** every item read
- **File:** out/p345_recheck.csv
- **Rows:** kind == 'drift'
