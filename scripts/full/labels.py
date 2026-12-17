"""Second pass over paragraph markup, including run-ins not assigned identifiers."""

import pickle
import re
from collections import defaultdict

import pandas as pd
from contexts import W, norm, root
from lxml import etree as ET


def scan():
    a = pd.read_parquet("full/addresses.parquet")
    targets = defaultdict(set)
    for row in a[a.index_status.isin(["live_section_missing_subdiv", "missing_para"])].itertuples():
        targets[row.target_id.split("/")[2:4][0], row.target_id.split("/")[3][1:]].add(
            norm(root(row.target_id))
        )
    hits = {}
    for (corpus, title), keys in sorted(targets.items()):
        usc = corpus == "usc"
        file = W.parent / "raw" / (f"usc/xml/usc{title.zfill(2)}.xml" if usc else f"ecfr/title-{title}.xml")
        if not file.exists():
            continue
        for _, node in ET.iterparse(str(file), tag="{*}section" if usc else "DIV8", huge_tree=True):
            k = norm(node.get("identifier", "")) if usc else f"/us/cfr/t{title}/s{node.get('N')}"
            if k in keys:
                if usc:
                    labels = {}
                    for num in node.iter("{*}num"):
                        parent = num.getparent()
                        if parent is node or any(
                            ET.QName(el).localname
                            in ("note", "notes", "sourceCredit", "quotedContent", "quotedStructure")
                            or el.get("status") in ("repealed", "omitted", "transferred")
                            for el in num.iterancestors()
                        ):
                            continue
                        path = []
                        for el in [parent, *parent.iterancestors()]:
                            if el is node:
                                break
                            x = el.find("{*}num")
                            if x is not None:
                                path[:0] = re.findall(r"\((\w+)\)", x.text or "")
                        if path:
                            labels[k + "/" + "/".join(path)] = " ".join("".join(parent.itertext()).split())[
                                :320
                            ]
                    hits[k] = labels
                else:
                    hits[k] = [
                        " ".join("".join(p.itertext()).split())
                        for p in node.iter()
                        if p.tag in ("P", "FP", "PSPACE", "HD", "CHED", "FP-1", "P-1", "LDRWK", "GPOTABLE")
                    ]
            node.clear()
    (W / "labels.bin").write_bytes(pickle.dumps(hits))


if __name__ == "__main__":
    scan()
