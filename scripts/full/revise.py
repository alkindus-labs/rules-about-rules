"""Update the original PR facts from the pinned first pass, official caches and review ledgers."""

import io
import re
import subprocess
import sys

import pandas as pd
from contexts import W, norm, root
from prepare import timing
from rebuild import F
from series import catalogue, reviewed, witness

BASE = "11115a80d7aba9a5c9ff2f5be2a8cf6f1d978c71"


def original(name):
    data = io.BytesIO(subprocess.check_output(["git", "show", BASE + ":full/" + name]))
    return pd.read_csv(data, keep_default_na=False) if name.endswith(".csv") else pd.read_parquet(data)


def scrub(d):
    for col in d.select_dtypes(include=["str", "object"]):
        d[col] = d[col].str.replace(chr(0), "", regex=False)
    return d


def addresses():
    a = original("addresses.parquet")
    rem = pd.read_parquet(W / "removal.parquet").fillna("")
    notes = {norm(k): r for r in rem.itertuples() for k in r.identifier.split()}
    a["successor_note"] = ""
    for r in a.itertuples():
        k = r.address_key.partition("#")[0]
        if not k.startswith("/us/usc/"):
            continue
        dest = ""
        if (
            (n := notes.get(root(k)))
            and r.index_status
            not in (
                "live_section_missing_subdiv",
                "subdiv_repealed",
            )
            and n.see_text
            and n.see_text in n.statement
        ):
            dest = n.see_text
            a.at[r.Index, "successor_note"] = n.statement
        text = r.address_evidence
        if k != root(k) and r.index_status in ("subdiv_repealed", "live_section_missing_subdiv"):
            label = "".join("(" + z + ")" for z in k.split("/")[5:])
            m = re.search(
                r"redesignated (?:former )?(?:(?:subsec|par|subpar|cl)\. )?"
                + re.escape(label)
                + r" as (?:new )?(?:(?:subsec|par|subpar|cl)\. )?((?:\(\w+\))+)",
                text[:280],
                re.IGNORECASE,
            )
            if m and m[1] != label:
                dest = root(k) + "/" + "/".join(re.findall(r"\w+", m[1]))
                if (
                    not r.new_address
                    and "added subsec" not in text[: m.start()]
                    and "added par." not in text[: m.start()]
                ):
                    a.at[r.Index, "address_state"] = "moved"
                a.at[r.Index, "successor_note"] = text
        if not dest:
            m = re.search(
                r"(?i)\b(?:see (?:also )?(?:former )?sections?|(?<=\. )renumbered §|transferred to sections?|reclassified as section) [\w–-]+(?: (?:and|to) [\w–-]+)?(?: of (?:this title|[Tt]itle \d+))?",
                text,
            )
            if (
                m
                and (k == root(k) or r.index_status == "repealed")
                and ("renumbered" not in m[0].lower() or m.start() < 35)
            ):
                suffix = text[m.end() :]
                if suffix.startswith(" of Pub. L."):
                    continue
                extra = re.match(r" et seq\. of (?:this title|Title \d+)", suffix)
                dest = m[0] + (extra[0] if extra else "")
                a.at[r.Index, "successor_note"] = text
        if dest and not r.new_address:
            a.at[r.Index, "new_address"] = dest
        if not r.new_address and r.address_state == "gone":
            # Trace references in codification notes without treating a referral as a redirect.
            where = re.search(
                r"(?i)see (?:also )?sections? [\w–-]+(?: et seq\.)? of (?:this titl[e]?|title \d+)", text
            )
            if where and not dest:
                a.at[r.Index, "new_address"] = where[0]
                a.at[r.Index, "successor_note"] = text
    return scrub(a)


def readings(d):
    # Do not extend a paragraph-specific finding to other subdivisions.
    prior = original("comparison.csv").set_index("source_id")
    benchmark = pd.read_csv(F / "benchmark.csv", keep_default_na=False).set_index("source_id")
    review = pd.read_csv(F / "benchmark_review.csv", keep_default_na=False).set_index("source_id")
    gap = pd.read_csv("review/merged/readings/timing_gap_readings.csv", keep_default_na=False).set_index(
        "source_id"
    )
    ledger = {}
    for r in d.itertuples():
        k = r.source_id
        if k in benchmark.index:
            b = benchmark.loc[k]
            note = (
                review.at[k, "reason"]
                if k in review.index
                else gap.at[k, "reason"]
                if k in gap.index
                else prior.at[k, "prior_reason"]
                if k in prior.index
                else ""
            )
            if note:
                ledger[k] = ("yes" if b.corrected else "no", k, note)
        if k in prior.index:
            old = prior.loc[k]
            if old.assessment == "program miss" or k == "e42a54dd5b06":
                ledger[k] = (
                    "yes",
                    k,
                    old.explanation.split(" The split rule")[0].split(" The readers did")[0],
                )
            elif old.rule_code == "R6" and old.comparison == "agree":
                ledger[k] = ("yes", k, old.prior_reason)
        if r.date_basis.startswith("election dates do not establish"):
            ledger[k] = ("no", "b2836ec941da", review.at["b2836ec941da", "reason"])
        if k == "4b3a646b7823":
            ledger[k] = (
                "no",
                "7 CFR 2.21",
                "The delegation to authorize use of the 4-H Club name and emblem is a standing power under repealed 18 USC 707.",
            )
    d[["reading", "reading_source", "reading_reason"]] = [ledger.get(k, ("", "", "")) for k in d.source_id]
    return d


def revise(preview):
    old = original("citations.parquet")
    d = original("right_for_its_time.parquet").set_index("source_id").loc[old.source_id].reset_index()
    d["baseline_answer"] = old.answer
    d["baseline_issue"] = old.report_issue
    d["baseline_split"] = old.split
    d["first_read"] = old.needs_read
    d["baseline_state"] = old.address_state
    d["no_carry"] = d.open_question & ~d.target_id.isin(["/us/usc/t16/s470f", "/us/usc/t16/s470j"])
    d.loc[d.open_question & ~d.no_carry, "clause_applies"] = True
    live = catalogue()
    d["series_finding"] = ""
    for r in old.itertuples():
        if r.report_issue == "series":
            d.at[r.Index, "series_finding"] = reviewed()[r.target_id]["finding"]
        elif (
            r.report_issue
            and "live members" not in r.report_issue
            or not r.report_issue
            and not re.search(r"\b(?:through|to)\b|\d[-–]\d", r.lex_words)
        ):
            continue
        hit = witness(r, live)
        d.at[r.Index, "live_member"] = hit
        d.at[r.Index, "report_issue"] = (
            ("series" if r.report_issue == "series" else "range with live members") if hit else ""
        )
    law = pd.read_csv(F / "session_law_review.csv", keep_default_na=False).set_index("source_id")
    assert set(law.index) == set(old[old.report_issue == "words absent from session law"].source_id)
    d = d.join(
        law[["provenance", "code_location", "official_note", "amendment", "amending_words", "amendment_url"]],
        on="source_id",
    ).fillna("")
    d.loc[d.provenance.eq("later amendment"), "report_issue"] = ""
    d.loc[d.provenance.str.startswith("editorial"), "report_issue"] = "editorial addition to statutory note"
    d.loc[d.provenance.eq("inherited statutory text"), "report_issue"] = (
        "earlier text attributed to amendment"
    )
    dt = pd.read_parquet(W / "dated.parquet").set_index("source_id")
    fr = d.corpus.eq("fr")
    for c in ["edition", "edition_url", "edition_evidence", "document_date"]:
        d.loc[fr, c] = d.loc[fr, "source_id"].map(dt[c]).fillna("")
    for r in d[fr].join(old.action_date).itertuples():
        d.at[r.Index, "dated_result"], d.at[r.Index, "date_basis"] = timing(r)
    p = scrub(original("reader_pairs.parquet")).set_index("pair")
    d.needs_read = (
        ~fr
        & ~d.no_carry
        & d.report_issue.eq("")
        & d.compiler_note.eq("")
        & ~d.clause_applies
        & d.successor_words.eq("")
        & ~old.address_state.isin(["live", "editorial"])
        & d.pair.isin(p.index)
        & (d.tax | d.signal.ne(""))
    )
    exposed = (
        ~d.needs_read
        & ~fr
        & ~d.no_carry
        & d.report_issue.eq("")
        & ~d.clause_applies
        & ~old.address_state.isin(["live", "editorial"])
        & d.baseline_issue.ne("")
    )
    d.loc[exposed & d.signal.eq("") & ~d.tax, "date_basis"] = "no time limit in text"
    d.loc[exposed & (d.signal.ne("") | d.tax), "date_basis"] = "outside original reader set"
    for name in p.columns:
        if name.startswith(("hy4_", "neon_")):
            values = d.pair.map(p[name])
            d[name] = (
                (values.eq(True) & d.needs_read)
                if name.endswith("_valid")
                else values.where(d.needs_read, "")
            )
    if preview:
        d["opus_choice"] = ""
        d["opus_quote"] = ""
        d["opus_valid"] = False
    else:
        op = pd.read_parquet(F / "opus_pairs.parquet").set_index("pair")
        for col in ["opus_choice", "opus_quote", "opus_valid"]:
            values = d.pair.map(op[col])
            d[col] = values.eq(True) if col.endswith("_valid") else values.fillna("")
    d["signal"] = d.signal.str.replace(r"[ \t]+\r?\n", "\n", regex=True)
    d = readings(d)
    a = addresses()
    if preview:
        d.to_parquet(W / "revise/facts.parquet", index=False)
        a.to_parquet(W / "revise/updated.parquet", index=False)
    else:
        a.to_parquet(F / "addresses.parquet", index=False)
        d = scrub(d)
        p.reset_index().to_parquet(F / "reader_pairs.parquet", index=False)
        d.to_parquet(F / "right_for_its_time.parquet", index=False)


if __name__ == "__main__":
    revise("--preview" in sys.argv)
