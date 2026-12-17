"""Fail closed on either export. Run from the root of the repository."""

import pandas as pd
from rebuild import ANSWERS, F, assemble, vote


def check(value, message):
    if not value:
        raise ValueError(message)


def population(t, ref):
    ids = t.source_id
    check(ids.notna().all() and ids.str.strip().ne("").all(), "blank id")
    check(not ids.duplicated().any(), "repeated id")
    check(set(ids) == set(ref), "missing or extra ids")
    check(t.answer.isin(ANSWERS).all(), "invalid or blank answer")
    check(t.split.dtype == bool, "split must be boolean")


def verify(pairs=True):
    ref = (
        pd.read_parquet(
            "out/part1_merged.parquet", columns=["source_id", "basis", "target_id", "open_question"]
        )
        .query("basis=='proved'")
        .set_index("source_id")
    )
    check(len(ref) == ref.index.nunique() == 24471, "unexpected reference population")
    par = pd.read_parquet(F / "citations.parquet")
    for name, t in [
        ("parquet", par),
        ("csv", pd.read_csv(F / "citations.csv", keep_default_na=False, dtype=str, low_memory=False)),
    ]:
        if name == "csv":
            for col in par.select_dtypes("bool").columns:
                check(t[col].isin(["True", "False"]).all(), f"invalid boolean in {col}")
                t[col] = t[col].eq("True")
        population(t, ref.index)
        x = t.set_index("source_id").reindex(ref.index)
        check((ref.target_id == x.target_id).all(), "target changed")
        check(
            ref.open_question.sum() == 78 and x.open_question.equals(ref.open_question),
            "open question id mismatch",
        )
        exception = ref.open_question & ref.target_id.isin(["/us/usc/t16/s470f", "/us/usc/t16/s470j"])
        check(
            exception.sum() == 6 and x.no_carry.equals(ref.open_question & ~exception), "wrong override set"
        )
        check(x.loc[x.no_carry, "answer"].eq("broken: moved").all(), "no-carry mismatch")
        check(
            x.loc[exception, "answer"].eq("still good").all()
            and x.loc[exception, "clause_id"].eq("113-287").all(),
            "historic preservation clause missed",
        )
        check(
            not any(
                t[col].str.contains(chr(0), regex=False).any()
                for col in t.select_dtypes(include=["str", "object"])
            ),
            "NUL byte",
        )
        check(not x.report_issue.str.contains("list").any(), "list rescue")
        check(x.loc[x.corpus.eq("fr"), "document_date"].ne("").all(), "missing publication date")
        print(
            f"{name}: {len(t):,} proved IDs, 0 missing, 0 extra, 0 repeated, 0 blank, 0 invalid answers, {t.split.sum():,} split"
        )
    pd.testing.assert_frame_equal(par, t, check_dtype=False)
    print(
        "CSV and Parquet agree on every field. 72 overrides are broken: moved. Six are still good under Pub. L. 113-287."
    )
    x = par[par.needs_read]
    check(x.neon_response.ne("").all() and x.hy4_response.ne("").all(), "incomplete responses")
    check((x.tax | x.signal.ne("")).all(), "timing question without a signal")
    check(not x.corpus.eq("fr").any(), "sent a dated document")
    check(
        not (x.clause_applies | x.successor_words.ne("") | x.address_state.eq("editorial")).any(),
        "redirect sent for timing",
    )
    check((x.split == (~x.hy4_valid | ~x.neon_valid | x.hy4_choice.ne(x.neon_choice))).all(), "bad split")
    check(not par[~par.needs_read].split.any(), "unexpected split")
    check(
        par.loc[par.edition.eq("no edition"), "answer"].str.startswith("broken:").all(), "no edition rescued"
    )
    check((par.address_evidence.ne("") | par.search_record.ne("")).all(), "missing address evidence")
    check(par.citing_source.ne("").all() and par.address_url.ne("").all(), "missing source locator")
    check(par.loc[par.quote.eq(""), "report_issue"].ne("").all(), "missing citing words")
    check(
        par[par.answer.eq("right when written") & ~par.needs_read & par.reason.ne("settled by reading")]
        .corpus.eq("fr")
        .all(),
        "standing document rescued by date",
    )
    check(
        par[par.answer.eq("still good") & par.reason.eq(par.authority)]
        .apply(lambda r: r.corpus in r.corpora.split(), axis=1)
        .all(),
        "unsupported scope",
    )
    print(
        f"{x.pair.nunique():,} timing pairs across {len(x):,} citations. No redirect or dated document relied on a reader."
    )
    if pairs:
        p = pd.read_parquet(F / "reader_pairs.parquet").set_index("pair")
        check(
            p.index.is_unique
            and set(p.index) == set(par.loc[par.first_read, "pair"])
            and set(x.pair) <= set(p.index),
            "reader pair keys differ",
        )
        for reader in ("hy4", "neon"):
            for col in ("choice", "quote", "valid", "response"):
                name = reader + "_" + col
                check((x.pair.map(p[name]) == x[name]).all(), f"{name} varies within pair")
            valid = [
                choice in ("Y", "N") and bool(q.strip()) and " ".join(q.split()) in " ".join(text.split())
                for choice, q, text in zip(p[reader + "_choice"], p[reader + "_quote"], p.excerpt)
            ]
            check((p[reader + "_valid"] == valid).all(), f"{reader} quote check changed")
            print(f"{reader}: {sum(valid):,}/{len(p):,} valid quoted answers, {len(p) - sum(valid):,} failed")
        initial = ~p.hy4_valid | ~p.neon_valid | p.hy4_choice.ne(p.neon_choice)
        double = ~initial & p.hy4_choice.eq("Y")
        op = pd.read_parquet(F / "opus_pairs.parquet").set_index("pair")
        check(
            initial.sum() == 1628
            and double.sum() == 1138
            and op.index.is_unique
            and set(op.index) == set(p[initial | double].index),
            "wrong Opus cohort",
        )
        calls = pd.read_csv(F / "opus_calls.csv")
        check(
            len(calls) == 113
            and calls.pairs.sum() == 2810
            and calls.pairs.value_counts().to_dict() == {25: 111, 16: 1, 19: 1},
            "incomplete batch manifest",
        )
        check(calls.model.eq("claude-opus-5-5").all() and calls.effort.eq("medium").all(), "unexpected model")
        prior = pd.read_parquet(F / "opus_superseded.parquet").set_index("pair")
        check(
            len(prior) == 44 and set(prior.index) == set(op[op.batch.gt(111)].index),
            "unexpected packet corrections",
        )
        all_calls = pd.concat([op, prior])
        check(calls.set_index("batch").pairs.equals(all_calls.groupby("batch").size()), "batch sizes changed")
        check(
            not all_calls.reset_index().duplicated(["batch", "number"]).any(), "duplicate response position"
        )
        for r in op.itertuples():
            quote = " ".join(r.opus_quote.split())
            exact = (
                bool(quote)
                and r.opus_choice in ("Y", "N")
                and quote in " ".join((r.heading + " " + r.applicability + " " + r.paragraph).split())
            )
            check(exact == r.opus_valid, "Opus quote flag changed")
        for col in ["opus_choice", "opus_quote", "opus_valid"]:
            check(
                par.pair.map(op[col]).fillna(False if col == "opus_valid" else "").eq(par[col]).all(),
                "Opus pair mismatch",
            )
        rescued = par[
            par.answer.eq("right when written") & par.corpus.ne("fr") & par.reason.ne("settled by reading")
        ]
        check(all(vote(r) for r in rescued.itertuples()), "unsupported timing vote")
        reviewed = par[par.reason.eq("settled by reading")]
        check(
            reviewed.reading_reason.ne("").all() and reviewed.reading_source.ne("").all(),
            "missing reading evidence",
        )
        check(
            reviewed.answer.eq("right when written").equals(reviewed.reading.eq("yes")),
            "documented reading contradicted",
        )
        check(par.loc[par.edition.eq("no edition")].shape[0] == 75, "missing annual evidence")
        check(
            len(pd.read_csv(F / "session_law_review.csv")) == 104
            and len(pd.read_csv(F / "series_review.csv")) == 43,
            "incomplete manual review",
        )
        pd.testing.assert_frame_equal(assemble(pd.read_parquet(F / "right_for_its_time.parquet")), par)
        print(
            f"Opus 5.5 medium: {len(op):,} pairs (1,628 split and 1,138 joint yes), {op.opus_valid.sum():,} valid quotes. {len(rescued):,} timing rescues with two verified yeses."
        )
        print(f"{len(reviewed):,} settled by reading. 75 no edition. No NULs. Offline rebuild agrees.")


if __name__ == "__main__":
    verify()
