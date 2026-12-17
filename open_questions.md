# Open questions

These are questions of law where a careful reader could reasonably decide
the other way. Each question gives the provisions in the words of the official text we used, the question itself,
and what changes if it is answered the other way. The texts come from:
- the US Code at OLRC release point 119-154;
- the eCFR as of 11 December 2026.

The full check in `full/` has since answered each of these. Where the answer turned on one of the questions below, we took
the side that counts the citation as broken:

| Question | Items | Full check |
|---|---:|---|
| A1. 14 U.S.C. 503, moved with no references clause | 32 citations | broken: moved |
| A2. 26 U.S.C. 1221(1)–(4), moved under a new subsection letter | 40 citations | broken: moved |
| A3. 16 U.S.C. 470f and 470j, cited in documents accurate when published | 6 citations | still good, under Pub. L. 113-287 § 6(e) |
| B1. Whether "a Federal law" in 29 U.S.C. 3361(a) covers regulations | regulations citing the 1998 Act | not covered, so broken |
| B2. 8 CFR 245a.1(b) | 1 logic fault | a real mistake, cosmetic, to both readers |
| C1. 41 U.S.C. 1904(a)(2) | 1 citation | broken: repealed |

The "First-pass verdict" under each question is the one in `out/`, kept as a record. Every affected row is listed by its
Lexifina fault id:
- Part A: the rows of `out/part1_merged.csv` where `open_question` is True (78 rows);
- Part B: the rows named under each question.

Part 1 is the citations and Part 2 is the logic faults.

## Part A. Does a citation to the old address still work?

### A1. A section moved by Congress, with no references clause (32 citations, 27 CFR parts)

**Citing text.** 46 CFR part 10, Authority note:

> Authority: 14 U.S.C. 503; 31 U.S.C. 9701; 46 U.S.C. 2101, 2103, 2104, 2110; …

The same citation appears in the Authority notes of 26 other parts of titles 33 and 46, for example 33 CFR parts
5, 114, 115 and 118.

**What happened to 14 U.S.C. 503.** The OLRC Codification note under 14 U.S.C. 502 says:

> The text of section 503 of this title, which was transferred to this section, redesignated as subsec. (b), and
> amended by Pub. L. 119–60, div. G, title LXXII, § 7201(d), was based act Aug. 4, 1949, ch. 393, 63 Stat. 545, § 633

**The provision now at 14 U.S.C. 502(b):**

> (b) Delegation.—The Secretary may promulgate such regulations and orders as he deems appropriate to carry out the
> provisions of this title or any other law applicable to the Coast Guard.

No clause in Pub. L. 119-60, as shown in the Code's notes, deems references to the old section to refer to the new
one.

**Question.** When Congress itself moves a provision to a new address and says nothing about references, does a
regulation that still cites the old address cite valid authority?

**First-pass verdict.** RESOLVED_BY_RULE R10. Both audits decided this. The rule relied on is that the same
grant of power, moved by Congress, remains the cited authority.

**If answered the other way.** Each of the 32 citations becomes GENUINE_DEFECT D1, cosmetic. The rulemaking authority
itself plainly continues, so no obligation changes.

### A2. A paragraph redesignated in 1999, with no references clause (40 citations)

**Citing text, for example.** 26 CFR 1.1502-13(c)(7)(ii)(B)(2) and 26 CFR 1.263A-1(a)(3)(i)(B) cite "section
1221(1)". Others cite 1221(2), (3) and (4).

**What happened.** The OLRC Amendments note under 26 U.S.C. 1221 says:

> 1999—Pub. L. 106–170 designated existing provisions as subsec. (a), inserted heading, and added pars. (6) to (8)
> and subsec. (b).

**The current text.**

> (a) In general For purposes of this subtitle, the term "capital asset" means property held by the taxpayer
> (whether or not connected with his trade or business), but does not include—(1) stock in trade of the taxpayer …

**Question.** After a paragraph list is placed under a new subsection letter, with the paragraph numbers unchanged
and no references clause, does "section 1221(1)" still identify 1221(a)(1)?

**First-pass verdict.** The first-pass verdicts are not uniform:
- 1 citation: RESOLVED_BY_RULE R10. Both audits decided this.
- 18 citations: GENUINE_DEFECT D1, cosmetic. Only one audit had decided these, and we read them.
- 21 citations: RESOLVED_BY_RULE R10. One audit decided these and they were not re-read, so the first pass
  did not count them.

**If answered the other way.**
- If the old number still works, the 18 become RESOLVED_BY_RULE.
- If it does not, the other 22 become GENUINE_DEFECT D1, cosmetic, because the intended paragraph is unambiguous.

Either way, no obligation changes.

### A3. A Federal Register document that was accurate when published (6 items)

**Citing texts.** Three Federal Register documents cite 16 U.S.C. 470f or 470j:
- FR Doc. 07-703, published 15 February 2007;
- FR Doc. 05-17437, published in 2005;
- FR Doc. E7-1977, published in 2007.

**What happened.** Those sections were in force when the documents were published. Pub. L. 113-287 (19 December
2014) later replaced them with provisions of title 54. Its transitional provisions, set out as a note under title 54,
say:

> (e) References to Source Provisions.—A reference to a source provision, including a reference in a regulation,
> order, or other law, is deemed to refer to the corresponding title 54 provision.

**Question.** Is a Federal Register document judged against the law on the day it was published? If so, the fault
report misreads it: the citation was correct then. Or is it judged against today's Code? If so, the references clause
saves it.

**First-pass verdict.** RESOLVED_BY_RULE R5.

**If answered the other way.** The items become MISREAD. Either way the reported fault does not stand.

## Part B. How far does a deeming clause reach?

These change *which rule* saves the citation, and so how sure
the saving is.

### B1. "A reference in a Federal law" (29 U.S.C. 3361(a))

> (a) Workforce Investment Act of 1998 references Except as otherwise specified, a reference in a Federal law to a
> provision of the Workforce Investment Act of 1998 (29 U.S.C. 2801 et seq.) shall be deemed to refer to the
> corresponding provision of this Act.

**Question.** Is a regulation a "Federal law" for this clause? Regulations in titles 20 and 29 of the CFR still
cite provisions of the Workforce Investment Act of 1998. Examples:
- 20 CFR 411.310(d) and 411.315(e), citing 29 U.S.C. 2811;
- 29 CFR 15.1, citing 29 U.S.C. 2897;
- 29 CFR 11.2, citing 29 U.S.C. 2801.

**First-pass verdict.** RESOLVED_BY_RULE R5, on the reading that the clause reaches regulations. These rows are in
`out/part1_merged.csv` with `cl_mech` = deeming_clause_statute and a target in 29 U.S.C. 2801–2945.

The clause plainly covers the statutes that cite the old Act, such as 42 U.S.C. 1437u(b)(3)(A). Only the regulations
are in question.

**If answered the other way.** These citations are stale but harmless, GENUINE_DEFECT D1 cosmetic, because the
successor provisions are identified by the Act.

### B2. "Reference in any other Federal law" (6 U.S.C. 557)

> With respect to any function transferred by or under this chapter … and exercised on or after the effective date
> of this chapter, reference in any other Federal law to any department, commission, or agency or any officer or
> office the functions of which are so transferred shall be deemed to refer to the Secretary, other official, or
> component of the Department to which such function is so transferred.

**Question.** This is the same question as B1, for regulations that still name an agency whose functions moved to
the Department of Homeland Security. The affected item is 8 CFR 245a.1(b). It defines "Service" as the Immigration
and Naturalization Service for the legalization part. Lexifina reports it as a conflicting definition
(`out/part2_merged.csv`, fault `81b1964fcae9`).

The two definitions, verbatim:

> 8 CFR 245a.1(b): Service means the Immigration and Naturalization Service (INS).

> 8 CFR 1.2: Service means U.S. Citizenship and Immigration Services, U.S. Customs and Border Protection, and/or
> U.S. Immigration and Customs Enforcement, as appropriate in the context in which the term appears.

**First-pass verdict.** RESOLVED_BY_RULE R5.

**If answered the other way.** The part's own definition is the more specific one, so it governs in part 245a. The
item becomes GENUINE_DEFECT D1, cosmetic: the definition names an agency that no longer exists, and its successors
are identifiable.

**If answered the other way.** GENUINE_DEFECT D1, cosmetic.

## Part C. A defect that one doctrine might cure

### C1. A statute that adopts the rules of a repealed section (41 U.S.C. 1904(a)(2))

> (2) Prototype projects.—The head of an executive agency, under the authority of paragraph (1), may carry out
> prototype projects that meet the requirements of paragraph (1) in accordance with the requirements and conditions
> provided for carrying out prototype projects under section 845 of the National Defense Authorization Act for
> Fiscal Year 1994 (Public Law 103–160, 10 U.S.C. 2371 note), …

The OLRC References in Text note says:

> Section 845 of the National Defense Authorization Act for Fiscal Year 1994 … referred to in subsec. (a)(2), was
> repealed by Pub. L. 114–92, div. A, title VIII, § 815(c), Nov. 25, 2015, 129 Stat. 896.

**Question.** A statute that adopts another by specific reference is often read to take the adopted provision as it
stood when adopted, so that a later repeal leaves the adopting statute intact. Does that reading apply here? If it
does, paragraph (2) still works, by the terms of section 845 as they stood before 2015. If it does not, the
conditions paragraph (2) imposes no longer exist.

**First-pass verdict.** GENUINE_DEFECT D1, material: what an agency must do to use the authority depends on the
answer.

**If answered the other way.** RESOLVED_BY_RULE R7.
