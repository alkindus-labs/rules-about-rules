"""Join each pair's two independently checked responses to the reported occurrences."""

import sys

import pandas as pd
from contexts import W, load
from paired import models
from rebuild import assemble


def inputs():
    facts = pd.read_parquet(W / "filtered.parquet")
    d = load()[["source_id", "corpus", "citation", "provision_id", "lex_words"]]
    return d.merge(facts, on="source_id", validate="1:1")


def join(answers, preview=False):
    d = inputs()
    for model, label in zip(models, ["hy4", "neon"]):
        a = answers.loc[answers.model.eq(model), ["pair", "choice", "quote", "valid", "response"]].set_index(
            "pair"
        )
        d = d.join(a.add_prefix(label + "_"), on="pair", validate="m:1")
        if not preview and d.loc[d.needs_read, label + "_response"].isna().any():
            raise ValueError(f"{model} has incomplete batches")
        d[label + "_valid"] = d.needs_read & d[label + "_valid"].eq(True)
        for c in ("choice", "quote", "response"):
            d[label + "_" + c] = d[label + "_" + c].fillna("").where(d.needs_read, "")
    return d


if __name__ == "__main__":
    preview = "--preview" in sys.argv
    a = pd.read_parquet(W / "answers.parquet")
    d = join(a, preview)
    if preview:
        assemble(d).to_parquet(W / "preview.parquet")
    else:
        d.to_parquet("full/right_for_its_time.parquet", index=False)
        pair_data = d[d.needs_read].drop_duplicates("pair").set_index("pair")
        cols = ["section", "dead_section", "tax"] + [
            s + "_" + v for s in ("hy4", "neon") for v in ("choice", "quote", "valid", "response")
        ]
        pair_data[cols].join(
            pd.read_parquet(W / "excerpts.parquet"), validate="1:1"
        ).reset_index().to_parquet("full/reader_pairs.parquet", index=False)
