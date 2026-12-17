"""Rebuild classifications offline using only the three full/ fact tables."""

from pathlib import Path

import pandas as pd

F = Path("full")
ANSWERS = (
    "misreported",
    "still good",
    "right when written",
    "broken: moved",
    "broken: repealed",
    "broken: paragraph missing",
    "broken: typo",
    "broken: no record",
)
STEPS = (
    "Original PR",
    "Separate list items",
    "Date all FR documents",
    "Limit override to 72",
    "Check same law",
    "Trace session laws",
    "Record redesignations",
    "Require Opus and one reader",
    "Use documented readings",
    "Separate missing paragraphs",
)


def vote(r):
    return (
        r.needs_read
        and r.opus_choice == "Y"
        and r.opus_valid
        and ((r.hy4_valid and r.hy4_choice == "Y") or (r.neon_valid and r.neon_choice == "Y"))
    )


def broken(r):
    if r.address_state == "moved":
        return "broken: moved"
    if r.address_state == "paragraph absent" or r.index_status in (
        "live_section_missing_subdiv",
        "subdiv_repealed",
        "missing_para",
    ):
        return "broken: paragraph missing"
    if r.address_state == "gone":
        return "broken: repealed"
    if r.address_state == "no record":
        return "broken: no record"
    raise ValueError(r.address_state)


def decide(r):
    if r.no_carry:
        return "broken: moved", "explicit no-carry instruction"
    if r.report_issue:
        return "misreported", r.report_issue
    if r.compiler_note:
        return "broken: typo", "official correction or footnote"
    if r.address_state == "live":
        return "misreported", "live text"
    if r.successor_words:
        return "still good", "express successor"
    if r.clause_applies and r.corpus in r.corpora.split():
        return "still good", r.authority
    if r.address_state == "editorial":
        return "still good", "editorial transfer"
    if r.corpus == "fr":
        if r.edition == "no edition":
            return "broken: no record", "no edition"
        if r.dated_result == "yes":
            return "right when written", r.date_basis
        return broken(r), r.date_basis
    if r.reading:
        return ("right when written" if r.reading == "yes" else broken(r)), "settled by reading"
    if vote(r):
        return "right when written", "Opus and supporting reader"
    if r.needs_read:
        return broken(r), "insufficient quoted support"
    return broken(r), r.date_basis or r.address_state


def assemble(facts):
    a = pd.read_parquet(F / "addresses.parquet")
    c = pd.read_csv(F / "redirect_clauses.csv", dtype=str, keep_default_na=False)
    d = facts.merge(a, on="address_key", how="left", validate="m:1").merge(
        c, on="clause_id", how="left", validate="m:1"
    )
    if d.address_state.isna().any() or d.loc[d.clause_id.ne(""), "authority"].isna().any():
        raise ValueError("Unresolved address or clause key")
    d = d.fillna("")
    d["split"] = d.needs_read & (~d.hy4_valid | ~d.neon_valid | d.hy4_choice.ne(d.neon_choice))
    d["answer"], d["reason"] = zip(*(decide(r) for r in d.itertuples()))
    d["settled_by"] = d.reason.where(d.reason.eq("settled by reading"), "program")
    first = [
        "source_id",
        "answer",
        "split",
        "reason",
        "settled_by",
        "corpus",
        "citation",
        "lex_words",
        "target_citation",
        "target_id",
    ]
    return d[first + [x for x in d if x not in first]].sort_values("source_id").reset_index(drop=True)


def history(d):
    # Replay the old rule until each change takes effect. Count per-row changes,
    # including swaps that cancel out in the net count.
    z = d.baseline_answer.copy()
    yield z.copy()
    unreviewed = d.assign(reading="")
    provisional = pd.Series([decide(r)[0] for r in unreviewed.itertuples()])
    legacy = {"broken: repealed": "broken: gone", "broken: paragraph missing": "broken: gone"}
    interim = provisional.replace(legacy)
    before_opus = pd.Series([decide(r)[0] for r in unreviewed.assign(opus_valid=False).itertuples()]).replace(
        legacy
    )
    previously_yes = (
        d.needs_read
        & d.hy4_choice.eq("Y")
        & d.neon_choice.eq("Y")
        & d.hy4_valid
        & d.neon_valid
        & d.date_basis.eq("")
    )
    before_opus.loc[previously_yes] = "right when written"
    moved = d.baseline_state.ne(d.address_state)
    before_successors = before_opus.where(~(moved & before_opus.eq("broken: moved")), "broken: gone")
    was_list = d.baseline_issue.str.contains("live members") | d.report_issue.str.contains("live members")
    for mask in [
        was_list & ~d.open_question & ~d.baseline_issue.eq("series"),
        d.corpus.eq("fr") & ~d.open_question & ~d.baseline_issue.eq("series"),
        d.open_question,
        d.baseline_issue.eq("series"),
        d.provenance.ne(""),
    ]:
        z.loc[mask] = before_successors[mask]
        yield z.copy()
    yield before_opus
    yield interim
    yield d.answer.replace(legacy)
    yield d.answer


def counts(d):
    totals = d.answer.value_counts()
    carried = d[(d.answer == "still good") & (d.reason == d.authority)]
    broken_n = d.answer.str.startswith("broken:").sum()
    lines = [
        "# What happened to 24,471 reported citations?",
        "",
        f"**{broken_n:,} count as broken** ({broken_n / len(d):.1%}). Of the {totals['still good']:,} still good today, {len(carried):,} rely on a references provision, {d.reason.eq('editorial transfer').sum():,} on an editorial transfer and {d.reason.eq('express successor').sum()} on express successor language.",
        "",
        "| Answer | Citations | Share |",
        "|---|---:|---:|",
    ]
    for ans in ANSWERS:
        lines.append(f"| {ans} | {totals.get(ans, 0):,} | {totals.get(ans, 0) / len(d):.1%} |")
    lines += [
        "",
        "## Change from the first PR version",
        "",
        "Each line shows totals after that step. Changed counts individual citations. The last line divides the former gone category.",
        "",
        "| Step | Changed | Misreported | Still good | Right then | Moved | Gone | Repealed | Missing paragraph | Typo | No record | Total broken |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    last = d.baseline_answer
    for name, z in zip(STEPS, history(d), strict=True):
        v = z.value_counts()
        nums = [
            z.ne(last).sum(),
            *[v.get(k, 0) for k in (*ANSWERS[:4], "broken: gone", *ANSWERS[4:])],
            z.str.startswith("broken:").sum(),
        ]
        lines.append("| " + name + " | " + " | ".join(f"{x:,}" for x in nums) + " |")
        last = z
    lines += [
        "",
        f"All {d.corpus.eq('fr').sum():,} Federal Register occurrences carry publication dates. {d.edition.eq('no edition').sum()} citations lack an annual edition. The {d.split.sum():,} split flags record the first two readers. Of these, {(d.split & d.answer.eq('right when written')).sum():,} are right when written. {d.reason.eq('settled by reading').sum():,} rows were settled by reading. {d.date_basis.eq('outside original reader set').sum()} newly exposed citations fall outside the original reader set and receive no model-based relief.",
        "",
        "Joint-yes precision was **54/60 (90.00%)** before the four documented benchmark corrections and **58/60 (96.67%)** afterward. The first two readers missed 22 corrected positives.",
        "",
        "## The 20 provisions that carried the most citations",
        "",
        "The [clause table](redirect_clauses.csv) quotes the sentences and identifies their scope. Each citation counts once.",
        "",
        "| Authority | Citations |",
        "|---|---:|",
    ]
    ranked = (
        carried.groupby(["authority", "clause_url"])
        .size()
        .rename("count")
        .reset_index()
        .sort_values(["count", "authority"], ascending=[False, True])
    )
    for r in ranked.head(20).itertuples():
        lines.append(f"| [{r.authority}]({r.clause_url}) | {r.count:,} |")
    (F / "COUNT.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    facts = pd.read_parquet(F / "right_for_its_time.parquet")
    d = assemble(facts)
    d.to_parquet(F / "citations.parquet", index=False)
    d.to_csv(F / "citations.csv", index=False)
    counts(d)
    from verify import verify

    verify(pairs=False)
