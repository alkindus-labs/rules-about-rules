"""Explanations for the reading comparison only. Reviewed findings are also recorded in the timing facts."""

from pathlib import Path

import pandas as pd

NOTES = {
    "e42a54dd5b06": (
        "earlier error",
        "The exemption ends at the implementation dates in § 69.51(e). Paragraph (e)(4) sets December 1, 2010 at all locations. The earlier reader noticed removal of § 80.29 but overlooked this endpoint.",
    ),
    "66e66bec5615": (
        "priority change",
        "The transitional provision cites the displaced Workforce Investment Act. Section 513(a) covers a reference in federal law and takes priority over the earlier timing analysis.",
    ),
    "791058f7021f": (
        "priority change",
        "The changeover is explicit. This statutory reference is within 29 USC 3361(a), which takes priority over timing.",
    ),
    "d2dc3764f922": (
        "priority change",
        "The 2006 document predates the 2011 move. Section 6(c) independently carries references to the replaced Javits-Wagner-O’Day provision and takes priority.",
    ),
    "0703d4bd421f": (
        "earlier error",
        "The disposition index was incomplete. EO 13764 expressly revoked EO 10450. Its preservation of earlier actions does not reinstate the order.",
    ),
    "080cdfd07885": (
        "earlier error",
        "Pub. L. 106-402 § 401 repealed the old Act. Section 142 of the new Act covers the same subject at 42 USC 15042. Reuse of § 142 does not redirect the printed § 6042.",
    ),
    "74b6dd2f1473": (
        "earlier error",
        "The transfer note for R.S. § 1723 and the codification note at 22 USC 4209 both identify § 1189 as the former location of the excessive-fees provision.",
    ),
    "4e0fef41c55c": (
        "earlier error",
        "The authority line ties 46 USC 1114 to § 204, 49 Stat. 1987. Section 805 appears separately with 46 USC 1223. The repeal table for Pub. L. 109-304 includes § 204. No replacement for that entry was established.",
    ),
    "9387182e80ff": (
        "earlier error",
        "The rule prints 470(f). Section 470 contains the short title and findings, while § 470f was the provision restated at 54 USC 306108. Naming the Act does not supply the missing subdivision.",
    ),
    "c69c9b7c11a3": (
        "priority change",
        "The 2013 notice predates the reclassification. The official transfer from 2 USC 437f to 52 USC 30108 independently carries the citation and takes priority.",
    ),
    "8b87249f7a2f": (
        "priority change",
        "The reference is to the range 191 through 195. The live member recorded here makes the single-address report misleading, irrespective of the enactment-date language.",
    ),
    "01d23ec4ce3a": (
        "earlier error",
        "The Executive Schedule and subchapter II identify chapter 53 of title 5. Section 5311 opens that subchapter. Parsing the number as former § 53 leads to an unrelated provision.",
    ),
    "3b17e3613efd": (
        "earlier error",
        "The Single Audit Act identifies chapter 75 of title 31, including § 7502. The former § 75 is unrelated.",
    ),
    "8ca484a8855c": (
        "earlier error",
        "The earlier analysis relied on the signing date. The amendment directs future work to be consistent with EO 12958. The standing text does not freeze the order on that date.",
    ),
    "23bd559a99be": (
        "program miss",
        "The delegation is specifically to make the reports required by § 3 of Pub. L. 102-1. It depends on that reporting obligation.",
    ),
    "2fca25b0a34c": (
        "program miss",
        "The memorandum recounts the completed act of issuing EO 13583. The historical point survives revocation.",
    ),
    "68ce104a1c63": (
        "program miss",
        "The policy recital describes what EO 13514 established, an act already completed.",
    ),
    "ea08c9e7f957": (
        "program miss",
        "EO 14058 recounts a policy previously established by EO 13985. The reference describes a past act.",
    ),
    "435c18a9d9c8": (
        "program miss",
        "The opening of § 1.103-10 applies § 103(b)(6) to exempt small issues. The election to use a $10 million ceiling administers that old exemption.",
    ),
    "a1c3ce815ace": (
        "program miss",
        "This determination records attainment for the Philadelphia-Wilmington area under the 1997 standard. Its continuing effects follow a completed determination.",
    ),
    "af00e8580e7f": (
        "program miss",
        "This determination records attainment under the 1997 standard. Section 51.1004(c) is the authority for that completed act.",
    ),
    "f3a56d30cdba": (
        "program miss",
        "The provision limits its coverage to Biodiesel Fuel Education Program grants awarded under FSRIA § 9004.",
    ),
}
TIMING = {
    "/us/cfr/t26/s1.909-6": "Paragraph (h) and the section heading limit the computation to pre-2011 foreign taxes of section 902 corporations. The earlier historical reading is supported.",
    "/us/cfr/t26/s1.817-2": "Paragraph (a) expressly covers taxable years beginning after December 31, 1958 and before January 1, 1962.",
    "/us/cfr/t26/s9.1": "Section 9.1 addresses old public utility elections, including elections made before March 10, 1972 and their treatment under the 1975 credit.",
    "/us/cfr/t26/s12.3": "Paragraph (a) expressly sets March 9, 1972 as the last day for making the elections.",
}


def findings(frame, preview=False):
    evidence = pd.read_csv(Path("full/benchmark_review.csv"), keep_default_na=False).set_index("source_id")

    def assess(r):
        if r.comparison == "agree":
            return "", ""
        if r.comparison == "unrated":
            return "no earlier decision", "The earlier recheck did not give a determinate verdict."
        if r.reason == "settled by reading":
            return "settled by reading", r.reading_reason
        if r.provenance.startswith("editorial"):
            return (
                "earlier error",
                "The Code note adds the reported reference in editorial text. See "
                + r.code_location
                + " and the quoted note in the session-law review.",
            )
        if r.provenance == "inherited statutory text":
            return (
                "earlier error",
                "The older enactment supplies these words. The reported amendment does not enact them. See the source history at "
                + r.code_location
                + ".",
            )
        if r.no_carry:
            return (
                "priority change",
                "The historical limitation identified by the earlier reader is supported. The express instruction for the 72 no-carry cases controls the published result.",
            )
        if r.reason in ("series", "range with live members"):
            return (
                "earlier error",
                "The reference covers a series. The earlier analysis evaluated the isolated first number. The surviving members control under the range rule.",
            )
        if r.Index in NOTES:
            side, reason = NOTES[r.Index]
        elif r.clause_id == "115-232":
            side, reason = (
                "earlier error",
                "Section 809(t) says “in a provision of law”. The citation to § 5148 occurs in a regulation and the clause does not mention regulations.",
            )
        elif r.target_id.startswith("/us/usc/t29/") and r.rule_code == "R5":
            side, reason = (
                "earlier error",
                "29 USC 3361(a) says “in a Federal law”. This is a regulation. The earlier reader extended the sentence beyond its text.",
            )
            if r.answer == "right when written":
                reason += " The separate historical test succeeds."
        elif r.Index in evidence.index:
            note = evidence.loc[r.Index]
            side = "program miss" if note.corrected and r.answer.startswith("broken:") else "earlier error"
            reason = note.reason
        elif r.section in TIMING:
            side, reason = "program miss", TIMING[r.section]
        elif preview:
            return "review pending", ""
        else:
            raise ValueError("Unreviewed difference " + r.Index)
        return side, reason

    frame["assessment"], frame["explanation"] = zip(*(assess(r) for r in frame.itertuples()))
    return frame
