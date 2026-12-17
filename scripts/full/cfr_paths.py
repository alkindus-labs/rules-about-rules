"""Recover a label embedded in a reported CFR section number if the parent exists.

Keep true parenthesized numbers (such as Treasury regulations ending in -1)
intact. Check full paths in XML. No model or historical CFR download is needed.
"""

import re
from collections import defaultdict
from pathlib import Path

import pandas as pd
from contexts import W, root
from dates import paragraph, rem
from lxml import etree as ET


def correct():
    file = Path("full/addresses.parquet")
    a = pd.read_parquet(file).set_index("address_key")
    sec = pd.read_parquet(W / "ecfr_sections.parquet", columns=["identifier", "heading", "reserved"])
    sec = sec.drop_duplicates("identifier").set_index("identifier")
    by_title = defaultdict(lambda: defaultdict(list))
    for k, r in a[a.index_status.eq("no_section")].iterrows():
        sid = root(k)
        parent = re.sub(r"(?:\(\w+\))+$", "", sid)
        if not parent.startswith("/us/cfr/") or parent == sid:
            continue
        title, number = [x[1:] for x in parent.split("/")[3:5]]
        path = re.findall(r"\((\w+)\)", sid) + k.split("/")[5:]
        if parent not in sec.index:
            if rem.get((title, number)):
                date = rem[title, number]
                a.loc[k, ["address_state", "action_date", "address_evidence", "search_record"]] = [
                    "gone",
                    date,
                    "eCFR version history, removal or reservation on " + date,
                    "",
                ]
            continue
        if sec.at[parent, "reserved"]:
            a.loc[k, ["address_state", "address_evidence", "search_record"]] = [
                "gone",
                sec.at[parent, "heading"],
                "",
            ]
            continue
        by_title[title][number].append((k, parent, path))
    for title, targets in by_title.items():
        for _, node in ET.iterparse(
            str(W.parent / f"raw/ecfr/title-{title}.xml"), tag="DIV8", huge_tree=True
        ):
            number = node.get("N")
            if number in targets:
                lines = [
                    " ".join("".join(p.itertext()).split())
                    for p in node.iter()
                    if p.tag in ("P", "FP", "HD", "PSPACE")
                ]
                for k, parent, path in targets[number]:
                    hit = paragraph(lines, path)
                    a.loc[k, ["address_state", "address_evidence", "search_record"]] = [
                        "live" if hit else "paragraph absent",
                        hit or sec.at[parent, "heading"] + " " + " ".join(lines)[:260],
                        "Checked " + parent + "/" + ("/".join(path)) + " in section XML",
                    ]
            node.clear()
    a.reset_index().to_parquet(file, index=False)


if __name__ == "__main__":
    correct()
