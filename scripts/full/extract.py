"""Cache official paragraph labels, amendment histories and nearby OLRC footnotes."""

import pickle
from collections import defaultdict

import pyarrow.parquet as pq
from contexts import W, index, load, norm, root
from lxml import etree as ET


def extract():
    d = load()
    ids = set(map(norm, map(root, d.target_id)))
    cited = set(map(norm, map(root, d.provision_id)))
    ids.update(x.replace("/s3.", "/s1003.") for x in list(ids) if "/cfr/t8/s3." in x)
    sec = index("ecfr_sections", ids, ["heading", "text", "auth", "source", "part", "reserved"])
    sec.update(index("usc_sections", ids, ["heading", "text", "status", "source_credit"]))
    notes = defaultdict(list)
    for b in pq.ParquetFile(W / "usc_notes.parquet").iter_batches(
        10000, columns=["section", "topic", "text"]
    ):
        for s, k, v in b.to_pandas().itertuples(index=False):
            if norm(s) in ids and k in (
                "amendments",
                "effectiveDate",
                "codification",
                "referencesInText",
                "priorProvisions",
            ):
                notes[norm(s)].append((k, v))
    labels = defaultdict(list)
    foot = defaultdict(list)
    for title in sorted({x.split("/")[3][1:] for x in ids | cited if x.startswith("/us/usc/")}):
        f = W.parent / f"raw/usc/xml/usc{title.zfill(2)}.xml"
        if not f.exists():
            continue
        for _, el in ET.iterparse(str(f), tag="{*}section", huge_tree=True):
            k = norm(el.get("identifier", ""))
            if k in cited:
                for n in el.findall('.//{*}note[@type="footnote"]'):
                    txt = "".join(n.itertext())
                    if "so in original" in txt.lower():
                        prev = n.getprevious()
                        if prev is None:
                            continue
                        p = prev.getprevious()
                        around = (
                            (p.text or "") + " " + (p.tail or "")
                            if p is not None
                            else prev.getparent().text or ""
                        )
                        foot[k].append((around[-145:], txt))
            el.clear()
    for title in sorted({x.split("/")[3][1:] for x in d.loc[d.target_status == "missing_para", "target_id"]}):
        for _, el in ET.iterparse(str(W.parent / f"raw/ecfr/title-{title}.xml"), tag="DIV8", huge_tree=True):
            k = f"/us/cfr/t{title}/s{el.get('N')}"
            if k in ids:
                labels[k] = ["".join(x.itertext()).strip()[:250] for x in el.iter("P")]
            el.clear()
    with open(W / "extract.bin", "wb") as f:
        pickle.dump(({k: v._asdict() for k, v in sec.items()}, dict(notes), dict(labels), dict(foot)), f)


if __name__ == "__main__":
    extract()
