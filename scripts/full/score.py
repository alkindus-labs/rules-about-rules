"""Measure precision of joint yeses. Preserve both the original and corrected benchmark."""

from pathlib import Path

import pandas as pd

F = Path("full")


def read(model):
    return pd.read_csv(F / f"test-{model}.csv", keep_default_na=False).set_index("source_id")


def score():
    h = read("hy4-flash")
    changes = pd.read_csv(F / "benchmark_review.csv", keep_default_na=False).set_index("source_id")
    excerpts = pd.read_parquet(F / "benchmark_excerpts.parquet").set_index("source_id").loc[h.index]

    def validate(t):
        expected = [
            choice in ("Y", "N") and bool(q.strip()) and " ".join(q.split()) in " ".join(text.split())
            for choice, q, text in zip(t.choice, t.quote, excerpts.context)
        ]
        if not t.valid.eq(expected).all():
            raise ValueError("Benchmark quote flags changed")

    validate(h)
    result = h[["section", "target_id", "gold"]].copy()
    result["corrected"] = result.gold
    for k, r in changes.iterrows():
        if r.change:
            assert r.evidence and r.reason and result.at[k, "gold"] != r.corrected
            result.at[k, "corrected"] = r.corrected
    result["hy4"] = h.choice
    result["hy4_quote"] = h.quote
    result["hy4_valid"] = h.valid
    scores = []
    for level in ["low", "medium"]:
        n = read("gemini-4-neon-" + level).loc[h.index]
        validate(n)
        assert n.gold.equals(h.gold) and n.section.equals(h.section) and n.target_id.equals(h.target_id)
        result[level] = n.choice
        result[level + "_quote"] = n.quote
        result[level + "_valid"] = n.valid
        agreed = (n.choice == h.choice) & (h.choice.eq("Y") != h.gold)
        assert set(h[agreed].index) <= set(changes.index), h[agreed].index.difference(changes.index)
        yes = n.choice.eq("Y") & h.choice.eq("Y") & n.valid & h.valid
        print(
            level,
            "before corrections",
            f"{(yes & result.gold).sum()}/{yes.sum()}",
            "after corrections",
            f"{(yes & result.corrected).sum()}/{yes.sum()}",
        )
        wrong = yes & ~result.corrected
        missed = ~yes & result.corrected
        result[level + "_wrong_yes"] = wrong
        result[level + "_missed_yes"] = missed
        precision = 1 - wrong.sum() / yes.sum()
        print(
            level,
            "joint yes",
            yes.sum(),
            "wrong yes",
            wrong.sum(),
            "precision",
            precision,
            "missed",
            missed.sum(),
            list(wrong[wrong].index),
        )
        scores.append((int(wrong.sum()), level, float(precision)))
    result.to_csv(F / "benchmark.csv")
    return min(scores)


if __name__ == "__main__":
    print("chosen", score())
