"""Extract citation and applicability windows from pinned official indexes."""

import re
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from lxml import etree as ET

W = Path("data/work")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("–", "-").replace("—", "-")).strip()


def root(pid):
    return "/".join(pid.split("/")[: 6 if "/app-" in pid else 5])


def load():
    d = pd.read_parquet("out/part1_merged.parquet").query("basis=='proved'").fillna("")
    a = pd.read_parquet(W / "a.parquet").query("basis=='proved'").fillna("")
    return d.merge(
        a[
            [
                "source_id",
                "where",
                "citing_text",
                "target_text",
                "successor",
                "target_url",
                "rule_citation",
                "rule_text",
                "words_in_official_text",
            ]
        ],
        validate="1:1",
        on="source_id",
    )


def index(table, ids, cols, key="identifier"):
    result = {}
    for b in pq.ParquetFile(W / (table + ".parquet")).iter_batches(4000, columns=[key] + cols):
        for r in b.to_pandas().itertuples(index=False):
            k = norm(r[0])
            if k in ids:
                result[k] = r
    return result


def sources(d):
    ids = {norm(root(pid)) for pid in [*d.provision_id, *d.target_id]}
    sec = index("ecfr_sections", ids, ["heading", "text", "auth", "source", "part", "reserved"])
    sec.update(index("usc_sections", ids, ["heading", "text", "status", "source_credit"]))
    for t in {pid.split("/")[3][1:] for pid in ids if "/app-" in pid}:
        for _, el in ET.iterparse(str(W.parent / f"raw/ecfr/title-{t}.xml"), tag="DIV9", huge_tree=True):
            part = next((x.get("N") for x in el.iterancestors() if x.get("TYPE") == "PART"), "")
            name = re.sub(r"[^a-zA-Z0-9]+", "-", el.get("N", "")).strip("-")
            pid = f"/us/cfr/t{t}/p{part}/app-{name}"
            if pid in ids:
                sec[pid] = " ".join("".join(el.itertext()).split())
            el.clear()
    return sec


def window(text, words, side=480):
    if len(text) <= 2 * side:
        return text
    pos = norm(text).lower().find(norm(words).lower())
    if pos < 0:
        toks = re.findall(r"\d[\w.-]*(?:\(\w+\))*", words)
        pos = max((norm(text).find(norm(x)) for x in toks), default=0)
    return text[max(0, pos - side) : max(0, pos) + side + len(words)]


def build(d):
    sec = sources(d)
    rows = []
    for r in d.itertuples():
        if r.corpus not in ("cfr", "usc"):
            continue
        sid = norm(root(r.provision_id))
        obj = sec.get(sid, "")
        main = obj if isinstance(obj, str) else obj.text
        heading = main[:130] if isinstance(obj, str) else obj.heading
        cite = r.citing_text
        if not cite or (norm(r.lex_words) not in norm(cite) and norm(r.lex_words) in norm(main)):
            cite = main
        excerpt = window(cite, r.lex_words, 610)
        other = []
        for m in re.finditer(
            r"(?i)applicability date|effective date|as in effect (?:on|before)|applies (?:only )?to (?:taxable|years|transactions|periods)|shall apply (?:only )?to",
            main,
        ):
            other.append(main[max(0, m.start() - 40) : m.end() + 300])
        context = " … ".join(dict.fromkeys(x for x in [heading, main[:320], excerpt, *other[-3:]] if x))
        rows.append({"source_id": r.source_id, "section": sid, "quote": excerpt, "context": context})
    pd.DataFrame(rows).to_parquet(W / "contexts.parquet")


if __name__ == "__main__":
    build(load())
