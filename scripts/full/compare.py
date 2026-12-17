"""All proved rechecks and all rows settled by a reading or re-check."""

import sys

import pandas as pd
from rebuild import F

from review import findings


def compare(d):
    prev = (
        pd.read_parquet("out/part1_merged.parquet").query("basis=='proved'").fillna("").set_index("source_id")
    )
    p = pd.read_csv("review/merged/readings/p1_recheck_all.csv", dtype=str).fillna("").set_index("source_id")
    old = prev.loc[
        prev.index.isin(p.index) | prev.settled_by.str.contains("reading|re-check"),
        ["verdict", "rule_code", "reason", "settled_by"],
    ].copy()
    old.update(p[["verdict", "rule_code", "reason"]])
    old = old.rename(columns={"reason": "prior_reason", "settled_by": "prior_settled_by"})
    j = d.set_index("source_id").join(old, how="inner", validate="1:1")
    assert len(j) == 984

    def match(r):
        if r.verdict == "UNKNOWN":
            return "unrated"
        if r.verdict == "GENUINE_DEFECT":
            ok = r.answer.startswith("broken:")
        elif r.rule_code == "R6":
            ok = r.answer == "right when written"
        elif r.rule_code == "R8":
            ok = r.answer in ("misreported", "still good")
        elif r.rule_code in ("R5", "R9", "R10"):
            ok = r.answer == "still good"
        elif r.verdict == "MISREAD" and r.corpus == "fr":
            ok = r.answer in ("right when written", "misreported")
        else:
            ok = r.answer == "misreported"
        return "agree" if ok else "different"

    j["comparison"] = [match(r) for r in j.itertuples()]
    return j


if __name__ == "__main__":
    preview = "--preview" in sys.argv
    j = compare(pd.read_parquet("data/work/preview.parquet" if preview else F / "citations.parquet"))
    j = findings(j, preview)
    print(j.comparison.value_counts())
    print(j.assessment.value_counts())
    print("Pending", list(j[j.assessment == "review pending"].index))
    if preview:
        j.to_parquet("data/work/check.parquet")
    if not preview:
        j.reset_index()[
            [
                "source_id",
                "citation",
                "target_citation",
                "verdict",
                "rule_code",
                "prior_reason",
                "answer",
                "split",
                "reason",
                "comparison",
                "assessment",
                "explanation",
                "live_member",
                "quote",
                "citing_source",
                "address_evidence",
                "address_url",
                "clause",
                "clause_url",
                "hy4_quote",
                "neon_quote",
                "opus_quote",
                "settled_by",
                "reading_reason",
            ]
        ].to_csv(F / "comparison.csv", index=False)
