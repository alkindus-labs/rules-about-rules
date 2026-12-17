"""Assemble dated evidence and the de-duplicated undated reading queue."""

import re

import pandas as pd
from addresses import F
from contexts import W, load, norm
from dates import R, csv, eo, fr


def combine():
    d = load()
    cites = pd.read_parquet(W / "contexts.parquet")
    dated = pd.read_parquet(W / "dated.parquet")
    d = d.merge(pd.concat([cites, dated]), on="source_id", validate="1:1").fillna("")
    d["address_key"] = d.target_id
    # The twenty internal citations all fall in chapter 4 of title 19.
    tariff = d.target_id.eq("/us/usc/t19/s1303") & d.provision_id.str.match(
        r"/us/usc/t19/s(?:1315|1514|1516a|1675b?|1677[gij]?)(?:/|$)"
    )
    d.loc[tariff, "address_key"] += "#internal"
    fees = d.target_id.eq("/us/usc/t31/s483") & d.quote.str.contains(
        r"Independent Offices Appropriations Act|501, 65 Stat. 290"
    )
    note = (
        d.target_id.eq("/us/usc/t10/s2371")
        & d.quote.str.contains("2371 note")
        & ~d.quote.str.contains(r"2371 or Section 845")
        & d.lex_words.eq("10 U.S.C. 2371")
    )
    d.loc[fees | note, "address_key"] += "#specific"
    return d.merge(
        pd.read_parquet("full/addresses.parquet").drop(columns="target_citation"),
        on="address_key",
        validate="m:1",
        how="left",
    )


def typo(r):
    if r.corpus != "usc":
        return ""
    token = r.target_id.split("/")[-1]
    for near, note in F.get(r.section, []):
        marker = "(" + token + ")" if len(r.target_id.split("/")) > 5 else token[1:]
        if marker and marker in norm(near)[-42:] and norm(near)[-28:] in norm(r.quote):
            return near + " " + note
    return ""


def flags(r):
    q = norm(r.quote)
    w = norm(r.lex_words)
    i = q.lower().find(w.lower())
    local = q[max(0, i - 65) : i + len(w) + 85] if i >= 0 else ""
    own = ""
    if re.search(r"(?i)or (?:its |any |a )?successor regulations?", local):
        own = local
    if r.source_id == "fb003879cc00":
        own = "7 CFR part 1970 or its successor regulation"
    issue = ""
    if (
        not q and r.corpus == "cfr" and "/pNone/" not in r.section
    ) or r.cx_mech == "amendment cited as parent":
        issue = "citing provision absent or amendment does not contain quoted words"
    if r.section.startswith("/us/cfr/t1/s21.45"):
        issue = "format example"
    if r.corpus == "pres" and pres_rev.get(r.source_id, {}).get("citing_order_revoked_target") == "yes":
        issue = "executed revocation"
    if (
        r.corpus == "fr"
        and r.target_id.startswith("/us/pres/")
        and re.search(r"(?i)revok|revocat|supersed|rescind", local)
    ):
        issue = "reported revocation"
    # An open statutory series survives the loss of its first member.
    if re.search(r"(?i)et seq\b", w) or (i >= 0 and re.match(r"(?i)[, .]*et seq\b", q[i + len(w) :])):
        issue = "series"
    return issue, own, typo(r)


def timing(r):
    if not r.document_date:
        return "", ""
    if r.edition:
        return ("yes" if r.edition == "present" else "no"), r.edition
    if r.corpus == "fr":
        info = fr[r.source_id]
        if info["in_force_at_publication"] in ("yes", "no"):
            return info["in_force_at_publication"], info["end_source"] + " " + info["target_end"]
    if r.action_date and r.document_date < r.action_date:
        if r.target_id.startswith("/us/pres/eo/"):
            start = eo.get(r.target_id.split("/")[-1], {}).get("signing_date", "")
            if start and start > r.document_date:
                return "no", "order not yet signed"
        return "yes", "document predates recorded change"
    return (
        "no",
        "no dated evidence of validity" if not r.action_date else "document on or after recorded change",
    )


pres_rev = csv(R / "pres_items.csv", "source_id")
