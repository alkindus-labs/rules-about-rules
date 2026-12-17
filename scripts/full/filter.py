"""Create one question per citing section and target section after deterministic checks."""

import hashlib
import pickle
import re

import pandas as pd
from addresses import clauses
from contexts import W, norm, root, window
from dates import fr
from prepare import combine, flags, timing
from scope import frtype, section_key, sign

from readers import bench

bodies = pickle.loads((W / "bodies.bin").read_bytes())


def packet(r):
    key = section_key(r)
    body = bodies.get(key, "")
    q = r.quote
    if not q and body:
        q = window(body, r.lex_words)
    if r.corpus == "cfr" and r.where == "authority note":
        # A section can incorporate a common part authority.
        body = q + " " + body
    if not body:
        body = q
    body = re.sub(r"(?i)^.{0,70}PUBLIC LAW [0-9-]+.{0,60}Congress", "", body)
    if r.corpus in ("pl", "pres", "fr"):
        body = re.sub(r"(?i)\[.*?\]", " ", body)
    cue = sign(body)
    return key, body, cue, q


def check_filter(d):
    tests = bench()
    positives = set(tests.loc[tests.gold.eq(True), "source_id"])
    positives.update(pd.read_csv("full/benchmark.csv").query("corrected").source_id)
    positives.update(
        pd.read_csv("review/merged/readings/p1_recheck_all.csv").query("rule_code=='R6'").source_id
    )
    positives.update(
        d.loc[(d.rule_code == "R6") & d.settled_by.str.contains("reading|re-check"), "source_id"]
    )
    sample = d[d.source_id.isin(positives) & ~d.target_id.str.startswith("/us/usc/t26/")]
    records = []
    for r in sample.itertuples():
        key, _body, cue, _q = packet(r)
        records.append((r.source_id, key, r.target_id, bool(cue), cue))
    a = pd.DataFrame(records, columns=["source_id", "section", "target_id", "kept", "signal"])
    a.to_csv("full/filter_test.csv", index=False)
    print("non-tax positive control", a.kept.sum(), len(a), a[~a.kept].source_id.tolist())


def main():
    d = combine()
    check_filter(d)
    rows = []
    for r in d.itertuples():
        key, body, cue, q = packet(r)
        issue, own, err = flags(r)
        if r.target_id == "/us/usc/t42/s229b-21" and "[42 U.S.C. 299b–21 et seq.]" in q:
            err = "(42 U.S.C. 229b–21 et seq.) [42 U.S.C. 299b–21 et seq.]"
        typ = frtype(fr[r.source_id]["document_number"]) if r.corpus == "fr" else "standing"
        dated = r.corpus == "fr"
        dt, why = timing(r) if dated else ("", "")
        if issue == "reported revocation" or (
            r.target_id.startswith("/us/pres/eo/")
            and r.corpus == "fr"
            and re.search("revok|revocat|rescind|supersed|originally established to comply", q, re.IGNORECASE)
        ):
            issue = "reported revocation"
        if r.section == "/us/cfr/t1/s21.52":
            issue = "format example"
        if r.target_id.startswith("/us/cfr/"):
            m = re.search(r"§§?\s*(\d+\.\d+)\s*(?:through|to|[-–])\s*(\d+\.\d+)", q)
            if (
                m
                and r.target_id.split("/")[4][1:] in m.groups()
                and any("/us/cfr/" + r.target_id.split("/")[3] + "/s" + z in cfr_live for z in m.groups())
            ):
                issue = "range with live members"
        if r.corpus == "cfr" and r.where == "authority note":
            token = r.target_id.split("/")[4][1:]
            if re.search(r"\b" + re.escape(token) + r" Stat\.", q) and not re.search(
                r"U\.S\.C\.\s*" + re.escape(token) + r"\b", q
            ):
                issue = "Statutes at Large volume"
        if "7(B)" in q and r.target_id == "/us/usc/t5/s552/b/7/b":
            issue = "correct express designation"
        if r.target_id == "/us/usc/t50/s5/b" and "TWEA" in q:
            issue = ""
        tax = r.target_id.startswith("/us/usc/t26/")
        applies = r.corpus in clauses.get(r.clause_id, {}).get("corpora", "").split()
        if r.clause_id == "87-849":
            applies = applies and bool(re.search(r"(?i)exempt|shall not|without regard|not .*subject", q))
        if r.clause_id == "102-83:5" and r.provision_id.startswith("/us/usc/t38/"):
            applies = False
        if r.clause_id == "102-583":
            applies = applies and bool(r.document_date and r.document_date < "1992-11-02")
        if r.clause_id == "103-465":
            applies = (
                applies
                and (r.corpus != "fr" or typ == "rule")
                and (r.corpus != "pres" or r.provision_id.startswith("/us/pres/eo/"))
            )
        if r.open_question and r.clause_id != "113-287":
            applies = False
        if r.target_id == "/us/usc/t7/s1018" and "1018 (repealed)" in q:
            issue = "reported repeal"
        if r.target_id == "/us/usc/t22/s2291/i" and r.provision_id.startswith("/us/pl/100/204/"):
            from dates import law

            q = window(law("100/204"), "are defined in section 481(i) of the Foreign Assistance Act", 280)
        if r.corpus == "pl" and r.source_id in absent_pl:
            issue = "words absent from session law"
        if (
            r.corpus == "pl"
            and "hereby repealed" in q
            and r.target_id in ("/us/pl/102/1", "/us/usc/t10/s2371")
        ):
            issue = "executed repeal"
        if r.source_id in ("f044f05f1ec2", "5723911ec11c", "3fb4a75e8196", "860ca050158d"):
            issue = "words absent from session law"
        if r.source_id in ("01d23ec4ce3a", "3b17e3613efd"):
            issue = "named chapter read as section"
        # Evidence that contradicts a timing inference even when the two answers agree.
        if r.target_id == "/us/usc/t42/s6726" and "July 1, 1977" in body:
            why = "period starts July 1, 1977 after May 23 repeal"
        if r.target_id == "/us/cfr/t26/s1.732-2/d/3/iv" and key == "/us/cfr/t26/s1.752-7":
            why = "election dates do not establish missing paragraph (d)"
        if r.source_id == "a65b54f93d95":
            issue = "correct express designation"
        if r.source_id == "c69c9b7c11a3" and dated:
            dt, why = "yes", "2013 notice predates 2014 title 52 reclassification"
        if not issue and not err and q:
            w = norm(r.lex_words).lower()
            official = norm(q).lower()
            # Reject a match inside a longer number, e.g. section 1130 in section 11305.
            if (
                w
                and w[-1].isdigit()
                and w in official
                and not re.search(re.escape(w) + r"(?![0-9])", official)
                and "," not in w
                and " and " not in w
            ):
                issue = "truncated citation number"
        if not dated:
            dt = ""
        timing_needed = not (
            r.open_question
            or issue
            or own
            or err
            or applies
            or r.address_state in ("editorial", "live")
            or dated
        )
        read = timing_needed and bool(tax or cue)
        if timing_needed and not read:
            why = "no time limit in text"
        target = root(r.target_id)
        pair = hashlib.sha256((key + "|" + target).encode()).hexdigest()[:16]
        rows.append(
            {
                "source_id": r.source_id,
                "address_key": r.address_key,
                "section": key,
                "target_id": r.target_id,
                "quote": q,
                "citing_source": r.url or r.citing_url,
                "document_date": r.document_date,
                "document_type": typ,
                "edition": r.edition if dated else "",
                "edition_url": r.edition_url if dated else "",
                "edition_evidence": r.edition_evidence if dated else "",
                "report_issue": issue,
                "successor_words": own,
                "compiler_note": err,
                "clause_applies": applies,
                "dated_result": dt,
                "date_basis": why,
                "needs_read": read,
                "open_question": r.open_question,
                "pair": pair,
                "signal": cue,
                "tax": tax,
                "dead_section": target,
            }
        )
    from series import qualify

    f = qualify(pd.DataFrame(rows), d)
    f.to_parquet(W / "filtered.parquet", index=False)
    print(
        f[f.needs_read].groupby("tax").pair.nunique(),
        f[f.needs_read].section.nunique(),
        f.date_basis.eq("no time limit in text").sum(),
    )
    print(f.groupby(["document_type", "needs_read"]).size())


if __name__ == "__main__":
    cfr_live = set(
        pd.read_parquet(W / "ecfr_sections.parquet", columns=["identifier", "reserved"])
        .query("not reserved")
        .identifier
    )
    absent_pl = set(
        pd.read_csv(W / "plreview.csv")
        .query("issue=='absent' and law.str.split('/').str[0].astype('int')>=104")
        .source_id
    )
    main()
