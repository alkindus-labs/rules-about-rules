"""Retain a true range only with positive evidence of another live member."""

import re
from functools import lru_cache

import pandas as pd
from contexts import W, norm


def catalogue():
    usc = pd.read_parquet(W / "usc_sections.parquet", columns=["identifier", "heading", "status"])
    cfr = pd.read_parquet(W / "ecfr_sections.parquet", columns=["identifier", "heading", "reserved"])
    return {
        norm(k): v
        for table in (usc[usc.status.eq("")], cfr[~cfr.reserved])
        for k, v in zip(table.identifier, table.heading)
        if k
    }


@lru_cache
def reviewed():
    return (
        pd.read_csv("full/series_review.csv", keep_default_na=False).set_index("target_id").to_dict("index")
    )


def witness(r, live):
    if r.report_issue == "series":
        row = reviewed().get(r.target_id)
        return row["checked_member"] if row and row["same_law"] else ""
    k = r.dead_section
    if not k.startswith(("/us/usc/", "/us/cfr/")):
        return ""
    number = k.split("/")[4][1:]
    prefix = k.rsplit("/", 1)[0] + "/s"
    usc = k.startswith("/us/usc/")
    label = r"\d+[a-zA-Z]*(?:-\w+)*" if usc else r"\d+\.\d+[a-zA-Z]*(?:-\w+)*"
    w = norm(r.lex_words)
    # Match adjacent endpoints, not every number in a string containing "through".
    pattern = rf"(?<![\w.(\-])({label})\s*(?:\bthrough\b|\bto\b|-)\s*(?:§\s*)?({label})(?![\w.(\-])"
    for m in re.finditer(pattern, w, re.IGNORECASE):
        lo, hi = m.groups()
        if number not in (lo, hi, lo + "-" + hi):
            continue
        if (
            "-" in m[0]
            and not re.search(r"\b(?:through|to)\b", m[0], re.IGNORECASE)
            and usc
            and not (lo.isdigit() and hi.isdigit() and int(lo) < int(hi) and len(hi) >= len(lo))
        ):
            continue
        options = [hi, lo]
        a, b = [re.fullmatch(r"(.*?)(\d+)", v) for v in (lo, hi)]
        if a and b and a[1] == b[1] and 0 < int(b[2]) - int(a[2]) < 500:
            options.extend(a[1] + str(i) for i in range(int(a[2]) + 1, int(b[2])))
        for n in options:
            path = prefix + n
            if path != k and path in live:
                return path + " " + live[path][:146]
    return ""


def qualify(d, source):
    live = catalogue()
    d = d.join(source.set_index("source_id").lex_words, on="source_id")
    d["live_member"] = ""
    for r in d.itertuples():
        if r.report_issue not in ("", "series", "range with live members"):
            continue
        hit = witness(r, live)
        if hit:
            d.at[r.Index, "live_member"] = hit
            d.at[r.Index, "report_issue"] = (
                "series" if r.report_issue == "series" else "range with live members"
            )
            d.at[r.Index, "needs_read"] = False
        elif r.report_issue:
            d.at[r.Index, "report_issue"] = ""
    return d.drop(columns="lex_words")
