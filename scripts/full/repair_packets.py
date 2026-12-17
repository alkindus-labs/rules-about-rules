"""Repair ambiguous repeated presidential references and recover statutory note text."""

import re
import sys
from pathlib import Path

import pandas as pd
from dates import D
from lxml import etree as ET
from opus import MODEL, B, parse, read
from packets import clean, raw


def note_paragraphs(x):
    groups = {}
    for r in x.itertuples():
        groups.setdefault("/".join(r.provision_id.split("/")[:5]), []).append(r)
    hits = {}
    for file in sorted(Path("data/raw/usc/xml").glob("usc*.xml")):
        for _, node in ET.iterparse(file, tag="{*}section", huge_tree=True):
            for note in node.iter("{*}quotedContent"):
                origin = note.get("origin", "")
                for r in groups.get("/".join(origin.split("/")[:5]), []):
                    if (
                        not set(re.findall(r"/s\d+\w*", origin)).intersection(
                            re.findall(r"/s\d+\w*", r.provision_id)
                        )
                        and "/s" in r.provision_id
                    ):
                        continue
                    for ref in note.iter("{*}ref"):
                        if (
                            ref.get("href", "").replace("–", "-") != r.target_id
                            and clean("".join(ref.itertext())).lower() != clean(r.lex_words).lower()
                        ):
                            continue
                        parent = ref.getparent()
                        while parent is not note and ET.QName(parent).localname not in (
                            "paragraph",
                            "subsection",
                            "p",
                        ):
                            parent = parent.getparent()
                        body = clean("".join(parent.itertext()))
                        hits.setdefault(r.pair, body)
            node.clear()
    return hits


def corrections():
    pk = pd.read_parquet(B / "packets.parquet")
    x = pk.merge(
        pd.read_parquet(B / "citations.parquet").query("needs_read").drop_duplicates("pair"),
        on=["section", "pair"],
    )
    pres = x[x.corpus.eq("pres")].copy()
    pres["duplicate"] = pres.groupby(["citing_source", "paragraph"]).section.transform("nunique").gt(1)
    changes = {}
    for r in pres[pres.duplicate].itertuples():
        lines = raw(D / r.citing_source.split("/")[-1])
        body = "\n".join(lines)
        # Include the complete source in ambiguous cases so the reader sees all
        # occurrences as well as the heading, dates and controlling definitions.
        changes[r.pair] = body
    pl = x[x.corpus.eq("pl")]
    unmatched = pl[
        [r.target_id.split("/")[4][1:] not in r.paragraph.replace("–", "-") for r in pl.itertuples()]
    ]
    for pair, words in note_paragraphs(unmatched).items():
        changes[pair] = pk.loc[pk.pair.eq(pair), "paragraph"].iloc[0] + "\nUS Code statutory note:\n" + words
    z = pk[pk.pair.isin(changes)].copy()
    z.paragraph = z.pair.map(changes)
    z.to_parquet(B / "corrections.parquet", index=False)
    print(z.section.str.split("/").str[2].value_counts(), z.paragraph.str.len().sum())


def rerun():
    z = pd.read_parquet(B / "corrections.parquet").sort_values("section")
    receipts = []
    rows = []
    for i, start in enumerate(range(0, len(z), 25), 112):
        g = z.iloc[start : start + 25]
        v = read((i, g))
        receipts.append(
            {
                "batch": i,
                "pairs": len(g),
                "model": MODEL,
                "effort": "medium",
                "cost_usd": v["total_cost_usd"],
                "request_hash": v["key"],
            }
        )
        rows.extend(dict(row, batch=i, number=j) for j, row in enumerate(parse(v, g), 1))
    pd.DataFrame(receipts).to_csv(B / "replacement_calls.csv", index=False)
    z.merge(pd.DataFrame(rows), on="pair", validate="1:1").to_parquet(
        B / "replacement_pairs.parquet", index=False
    )


def collect():
    calls = pd.read_csv("full/opus_calls.csv")
    initial = pd.read_parquet("full/opus_pairs.parquet")
    updated = pd.read_parquet(B / "replacement_pairs.parquet")
    superseded = initial[initial.pair.isin(updated.pair)]
    assert len(superseded) == len(updated) == 44 and superseded.batch.max() <= 111
    superseded.to_parquet("full/opus_superseded.parquet", index=False)
    pd.concat([initial[~initial.pair.isin(updated.pair)], updated]).sort_values("pair").to_parquet(
        "full/opus_pairs.parquet", index=False
    )
    calls = pd.concat([calls, pd.read_csv(B / "replacement_calls.csv")])
    calls.to_csv("full/opus_calls.csv", index=False)
    print(len(calls), calls.cost_usd.sum())


if __name__ == "__main__":
    {"prepare": corrections, "rerun": rerun, "collect": collect}[sys.argv[1]]()
