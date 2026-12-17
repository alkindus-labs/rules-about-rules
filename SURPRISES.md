# Surprises

These are things a careful reader may not expect, drawn from both audits and checked again in the merge. Every item
was verified against the local official text or the tables. Each item ends with how it was checked.

The full list of 105 candidate items is in `review/merged/surprises/verification.csv`, with the status of each. These
were left out:
- items we could not verify locally;
- items the verdicts no longer support;
- notes about the audits' own pipelines.

## The law's rules about references

1. **Lexifina's own explanation often names the answer.** For 4,224 of the citations its kernel "proved" broken, Lexifina's
   explanation names the new address ("was recodified as…", "was transferred to…"). 3,959 of them still point at law in
   force. The fact the explanation records is the fact that saves the citation. The record does not apply the rule that
   gives it effect.
   *Checked:* `full/citations.csv`, joined to the `destination` column of `out/part1_merged.csv`.
2. **One 1994 sentence rescues 870 citations.** Pub. L. 103-272, § 6(b), rewrote transportation law as title 49. It deems a
   reference to a replaced law, "including a reference in a regulation", to refer to the new provision.
   *Checked:* `full/citations.csv`, where `authority` is Pub. L. 103-272 § 6(b) and the answer is "still good"; the sentence is
   in `full/redirect_clauses.csv`.
3. **Congress's recodification Acts redirect both ways.** Pub. L. 113-287 moved the National Park Service laws into
   title 54. It deems a reference to an old provision to refer to the new one, and a reference to the new one to refer
   to the old. It also keeps each moved provision's original enactment date for deciding which law is later.
   *Checked:* Pub. L. 113-287 § 6(c)–(e), enrolled text.
4. **Agencies write their own rules about rules.** The FDA's 21 CFR 1.4(c) says: "References to an act or a section
   thereof include references to amendments to that act or section."
   *Checked:* eCFR text of 21 CFR 1.4(c).
5. **Repeal is often not repeal.** 26 U.S.C. 902 was repealed in 2017 only for "taxable years of foreign corporations
   beginning after Dec. 31, 2017". Lexifina reports 289 citations of it as broken. 173 were right when written, because the
   rules citing it still govern earlier years. We count the other 116 as broken.
   *Checked:* the OLRC Effective Date of Repeal note under 26 U.S.C. 902, and `full/citations.csv`.
6. **The Revision Counsel flags 1,170 slips itself.** When the enacted text cites the wrong place, the official
   compiler prints "So in original". Lexifina reports 1,170 such places. A blind re-reading of 20, drawn at random,
   found all 20 real and cosmetic: a court reads the intended reference.
   *Checked:* `out/p1_recheck_agreement.csv`, stratum `official_compiler_so_in_original`.
7. **A section number can be reused for something else.** 10 U.S.C. 133, as cited by the Authority note of 32 CFR
   part 142, was renumbered 113. The current § 133 is a different office, and it has itself been repealed.
   *Checked:* the notes under 10 U.S.C. 133 and the Authority note of 32 CFR part 142.
8. **A statute's own citation can name the wrong Act.** 16 U.S.C. 396d(c) cites "the Acts approved August 25, 1916
   (39 Stat. 535; 16 U.S.C. 461–467)". The OLRC's References in Text note says the 1916 Act "enacted sections 1, 2,
   3, and 4 of this title". Sections 461–467 belong to the 1935 Act cited next in the same sentence.
   *Checked:* text and notes of 16 U.S.C. 396d.
9. **A definition of one Act's term can live in another title's notes.** The definition of "Secretary" for 43 U.S.C.
   31k is in section 2 of Pub. L. 116-9, set out as a note under 16 U.S.C. 1.
   *Checked:* the notes under 43 U.S.C. 31k and 16 U.S.C. 1.
10. **Within one title, an agency is a "person" in one place and not in another.** 5 U.S.C. 551(2) defines "person" to
    exclude "an agency". 5 U.S.C. 7103(a)(1) defines "person" as "an individual, labor organization, or agency".
    *Checked:* text of both sections.
11. **The old parole law lives by annual extension.** 28 CFR part 2 cites sections that the Sentencing Reform Act of
    1984 repealed. Congress keeps them alive for people sentenced under the old law: Pub. L. 119-75, § 5011 (3
    February 2026) suspends the expiration date "during the period beginning on October 1, 2025, and ending on
    January 30, 2031."
    *Checked:* the Effective Date; Savings Provision note under 18 U.S.C. 3551.
12. **The Federal Register's format guide looks like broken law.** The first rows of Lexifina's fault list are in 1 CFR
    part 21, the drafting handbook for regulations. The "authorities" there are examples of how to write a citation,
    introduced by "For example".
    *Checked:* eCFR 1 CFR 21.52; the merged verdict is MISREAD (`out/part1_merged.csv`, the group "format example in 1
    CFR part 21").

## Provisions that are broken as written

13. **Congress enacted a direct contradiction in July 2025.** Pub. L. 119-21, § 100017, is codified at 8 U.S.C. 1815.
    It has two subsections, both headed "Disposition of inadmissible alien apprehension fees":
    - Subsection (c) credits 50 percent of the fees to U.S. Immigration and Customs Enforcement, to spend "without
      further appropriation".
    - Subsection (d) says "All of the fees collected pursuant to this section shall be deposited into the general fund
      of the Treasury."

    No rule orders them.
    *Checked:* text of 8 U.S.C. 1815(c)–(d).
14. **A vehicle rated exactly 4,536 kilograms gets no extra year.** 49 CFR 561.3(b)(1) covers vehicles rated 4,536
    kg or less. The deferral in (b)(3) covers only those "under 4,536 kilograms", and (b)(4) covers those over. A
    maker of a vehicle rated exactly 4,536 kg gets no deferral. It is a gap, not a conflict: the vehicle can still comply.
    *Checked:* text of 49 CFR 561.3(b).
15. **One child in each large county is not weighted.** The Title I weighting tables in 20 U.S.C. 6335 and 6337 end
    one band at 93,810 children and start the next "above 93,811". The 93,811th child falls in neither band.
    *Checked:* text of 20 U.S.C. 6335(c)(1)(C) and 6337(d)(1)(A)(iii).
16. **A definition that contradicts its own formula.** 31 CFR 205.2 defines the dollar-weighted average day of clearance
    as "the day when, on a cumulative basis, 50 percent of funds have been paid out": a median. It then tells the
    reader to calculate it as a weighted average: a mean. The two differ when payments are uneven. The figure sets
    interest between the Treasury and the States.
    *Checked:* text of 31 CFR 205.2.
17. **A notice must describe a clock that may never start.** Under 25 CFR 115.605(a)(4), a notice delivered by hand
    must state that the account will be restricted "5 days after the date the notice was sent United States certified
    mail". Under 115.604(b), a notice delivered by hand restricts the account one day after delivery.
    *Checked:* text of 25 CFR 115.604–115.605.
18. **A receivership power with no valid trigger.** 15 U.S.C. 650(h)(1) applies in proceedings under "(f)(4)" or
    "(g)(6)(C)". Subsection (f) ends at paragraph (3), and (g)(6) ends at (B).
    *Checked:* text of 15 U.S.C. 650.
19. **A missing "no".** 40 CFR 421.44, a standard of performance for new sources in the nonferrous metals rules, reads: "There shall be discharge of
    process wastewater pollutants into navigable waters." Read literally, it requires discharge.
    *Checked:* eCFR text of 40 CFR 421.44. We read this one item in the merge; it was not part of the blind sample.
20. **A contingency that failed the day it was enacted.** 2 U.S.C. 1979(e) takes effect "on December 8, 2004", and its
    paragraph (1) applies to the rest of fiscal year 2004 "if this Act is enacted before October 1, 2004". Fiscal year
    2004 had ended before the section took effect.
    *Checked:* text of 2 U.S.C. 1979(e).
21. **A typo in an Authority note points at a title that has no such sections.** The Authority note of 46 CFR part
    188 cites "6 U.S.C. 2103, 2113, 3306". Title 6 has no such sections. The shipping statutes are 46 U.S.C. 2103, 2113
    and 3306.
    *Checked:* eCFR part Authority note; US Code section index.

## What the published regulation says, and what governs

22. **The regulation everyone reads is not always the regulation.** Since 1 January 2026, the eCFR text of 42 CFR
    410.79(b) shows two definitions of "Extended flexibilities period", one of 4 years and one of 6. The final rule,
    FR 2025-19787, *revised* the definition. The compilation added the new one without removing the old.
    *Checked:* eCFR text, and the amendatory instruction in FR 2025-19787.
23. **Two agencies, one statute, two numbers.** The IRS lien-refiling rule follows the statute's 10 years. The
    Alcohol and Tobacco Tax and Trade Bureau's twin rule, 27 CFR 70.149, still says 6. The statute governs.
    *Checked:* text of 27 CFR 70.149 and of the statute.
24. **A fee below the statutory floor.** 8 CFR 217.5(h)(1) still sets the ESTA fee at $21 "Through September 30,
    2027". The statute now requires a fee of at least $40. The statute governs.
    *Checked:* text of 8 CFR 217.5 and the statute; CBP notice FR 2025-16453.
25. **Eight regulations print a number the statute has since changed.** Examples:
    - the tax rules on service for plan participation (3 years where the statute says 2);
    - the tax rules on foreign-source income (50 percent where the statute says 25);
    - the top-paid-group test for fringe benefits, which still prints the pre-1996 test;
    - the TIFIA project-size threshold.

    In every case the statute governs, but a reader relying on the CFR would act on the wrong figure.
    *Checked:* all eight read (`out/p345_recheck.csv`, kind drift).
26. **"Currently set at $100,000."** 29 CFR 1470.36(d)(1) describes the simplified acquisition threshold as "currently
    set at $100,000". 41 U.S.C. 134 has said $250,000 since 2017.
    *Checked:* text of both, and the amendment note under 41 U.S.C. 134.
27. **A suspended program, printed in full.** The wheat end-use certificate program in 7 CFR part 782 was suspended
    in 2012 (77 FR 51459). Its rules are still printed.
    *Checked:* the part and its suspension note.

## The priority layer of the Code

28. **No two provisions are in a priority deadlock.** We read all 28 places where two provisions each appear to claim
    priority over the other. 27 dissolve, in one of these ways:
    - an express priority word decides;
    - the specific provision governs;
    - the two never apply to the same case;
    - both can be obeyed;
    - the claim misreads the text.

    The last is the Justice and Treasury forfeiture funds, 28 U.S.C. 524(c)(11) and 31 U.S.C. 9705(l). Each claims
    joint-case proceeds "notwithstanding" the other. The same Act commits the division of jointly produced proceeds
    to the Attorney General and the Secretary of the Treasury, and the departments have settled the order in writing.
    It is an open term, not a broken rule.
    *Checked:* `out/p345_recheck.csv`, kind cycle; `review/forfeiture_funds_reading.md`.
29. **The most-overridden rules are housekeeping.** At least 57 sections each override advisory-committee termination
    (5 U.S.C. 1013) and the miscellaneous-receipts rule (31 U.S.C. 3302). At least 54 override the ban on voluntary
    services (31 U.S.C. 1342).
    *Checked:* `out/most_overridden.csv`, the union of two independent extractions.
30. **No priority inflation.** Per 100,000 words of new public law, "notwithstanding any other provision of law"
    appeared 21.5 times in the 104th Congress (1995–96) and 12.1 times in the 118th (2023–24). The rate fluctuates,
    peaking at 27.4 in the 108th, but it does not rise.
    *Checked:* recount of the enrolled laws of both Congresses (`AGREEMENT.md`, bug 5).

## CFR parts said to stand on nothing

31. **None does.** Each of the 26 CFR parts flagged as resting on repealed authority still rests on a statute:
    - 12 through a saving or transition rule for the repealed program;
    - 3 through a redirect or the general savings statute;
    - 11 on a live successor that the Authority note fails to name.

    Several govern programs that have closed, such as the Great Plains Conservation Program (7 CFR part 631).
    *Checked:* all read (`out/p345_recheck.csv`, kind authority).

## Italy and Canada

32. **Some "historical" Italian references died with their own article.** In two cases the citing article was repealed
    in 1924 or 1925. Its target was repealed only in 2010.
    *Checked:* rows S00048 and S00348 of the Italian worklist, with their repeal notes.
33. **Canada's definition check reaches further than its Interpretation Act.** The project clears 1,316 definition
    faults. 640 of them are cleared through a sibling regulation, or a regulation defining a term for its own Act.
    Section 16 of the Interpretation Act covers neither route.
    *Checked:* the Canadian definition summary table, and the text of I-21 s. 16.
34. **Canada's "read as" sections were made by ministerial order.** The Employment Insurance Act sections from
    s. 153.1301 onward were added by Interim Order SOR/2020-169.
    *Checked:* E-5.6 text and its amendment citations.
35. **Canada checks numbers well and duties hardly at all.** Ten mutations of each kind were rebuilt and tested. The
    project's own checks caught:
    - every amount multiplied by 1,000;
    - 9 of 10 reversed comparisons;
    - 6 of 10 deleted exceptions;
    - 1 of 10 duties turned into permissions.

    *Checked:* `audits/a/out/part1b_mutation_summary.csv`. That audit rebuilt the modules; the merge did not rerun
    the builds.
