"""Resolve targets once per address using OLRC derivation, status, amendment and eCFR indexes."""

import pickle
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd
from contexts import W, load, norm, root
from dates import csv, eo, law, paragraph, pl, rem, rev, usc_end

S, N, L, F = pickle.loads((W / "extract.bin").read_bytes())
clauses = csv(Path("full/redirect_clauses.csv"), "clause_id")
revision = defaultdict(dict)
for r in pd.read_parquet("data/merge/revision_map.parquet").itertuples():
    revision[r.old_title, r.old_section][r.new_section_id] = r.old_cell
deriv = defaultdict(dict)
for r in pd.read_parquet(W / "derivation.parquet").itertuples():
    deriv[r.old_title, r.old_section][r.new_section] = r.enacting_pl
renum = {
    (r.old_title, r.old_section): (r.new_section, r.pl)
    for r in pd.read_parquet(W / "renumber.parquet").itertuples()
}
new_title = {
    "5": "89-554",
    "31": "97-258",
    "40": "107-217",
    "41": "111-350",
    "46": "109-304",
    "49": "103-272",
    "51": "111-314",
    "54": "113-287",
    "36": "105-225",
    "37": "87-649",
}


def event(quote):
    m = re.search(r"Pub\. L\. (\d+-\d+)", norm(quote))
    return m[1] if m else ""


def calendar(act):
    return clauses.get(act, {}).get("enacted", "") or pl.get(act.replace("-", "/"), {}).get("date", "")


def paragraph_note(k, path):
    marker = "".join("(" + x + ")" for x in path)
    pat = re.compile(r"(?:Subsec|Par|Subpar|Cl)\w*\. " + re.escape(marker) + r"(?!\()")
    for topic, txt in N.get(k, []):
        if topic != "amendments":
            continue
        for m in pat.finditer(txt):
            chunk = txt[m.start() : m.start() + 550]
            change = re.search("struck out|repealed|redesignated|transferred", chunk[:145])
            if not change:
                continue
            where = re.search(
                r"redesignated (?:former )?(?:subsec|par|subpar)\. "
                + re.escape(marker)
                + r" as (?:subsec|par|subpar)\. ((?:\(\w+\))+)",
                chunk,
            )
            dest = k + "/" + ("/".join(re.findall(r"\w+", where[1]))) if where else ""
            return chunk, dest
    return "", ""


def resolve(r):
    tid = norm(r.target_id)
    k = root(tid)
    path = tid.split("/")[5:]
    kind = r.target_status
    quote = r.target_text
    act = dt = cid = dest = ""
    state = "no record"
    source = r.target_url
    if tid.startswith("/us/pres/eo/"):
        num = tid.split("/")[4]
        dt, act = rev.get(num, ("", ""))
        quote = eo.get(num, {}).get("disposition_notes", "") or act
        if dt:
            state = "gone"
        source = "https://www.federalregister.gov/presidential-documents/executive-orders"
    elif tid.startswith("/us/pl/"):
        num = "/".join(tid.split("/")[3:5])
        source = pl[num]["url"]
        quote = law(num)[:300]
    else:
        t, s = [x[1:] for x in tid.split("/")[3:5]]
        obj = S.get(k, {})
        if tid.startswith("/us/cfr/"):
            dt = rem.get((t, s), "")
            if kind == "missing_para":
                hit = paragraph(L.get(k, []), path)
                state = "live" if hit else "paragraph absent"
                quote = hit or obj.get("heading", "") + " " + obj.get("text", "")[:260]
            elif dt or kind.startswith("reserved") or "reserved" in r.cl_mech:
                state = "gone"
            if (
                t == "8"
                and s.startswith("3.")
                and (n := k.replace("/s3.", "/s1003.")) in S
                and not S[n]["reserved"]
            ):
                state, cid, dest = "moved", "EOIR", n
                quote = S[n]["heading"]
            if t == "29" and s.startswith("1613."):
                state, act, dt, dest = "moved", "60 FR 43371", "1995-08-21", "29 CFR part 1614"
                quote = "Part 1614 replaced the complaint process located at 29 CFR part 1613"
            if not quote and dt:
                quote = "eCFR version history, removal or reservation on " + dt
        elif kind == "live_section_missing_subdiv":
            body = obj.get("text", "")
            # USLM retains its own run-in labels. Exclude references introduced by “section”, etc.
            marker = "".join("(" + x + ")" for x in path)
            hit = re.search(r"(?:^|[.:;—]\s*)" + re.escape(marker) + r"(?=[A-Z\s(])", body)
            old, dest = paragraph_note(k, path)
            if hit:
                state, quote = "live", body[hit.start() : hit.end() + 225]
            elif old:
                state, quote, act = "moved" if dest else "gone", old, event(old)
            else:
                state = "paragraph absent"
            if k == "/us/usc/t26/s1221" and len(path) == 1 and path[0] in ("1", "2", "3", "4"):
                state, dest, act, dt = "moved", k + "/a/" + path[0], "106-170", "1999-12-17"
                quote = N[k][0][1].split("1999—")[1].split("1981—")[0].strip()
        elif kind == "transferred" or k == "/us/usc/t25/s450B":
            state = "editorial"
            dest = r.successor or r.destination
            if not dest and "note under section " in quote:
                dest = "note under section " + quote.split("note under section ")[1].split(",")[0]
            if k.endswith("/s450B"):
                dest = "/us/usc/t25/s5304"
                quote = "Section was formerly classified to section 450b of this title prior to editorial reclassification and renumbering as this section."
            if k == "/us/usc/t14/s503":
                act, state, dest = "119-60", "moved", "/us/usc/t14/s502/b"
                dt = "2025-12-18"
            elif re.search(r"transferred to section [^.;]{1,85} by Pub\. L\.", quote):
                state = "moved"
                act = event(quote.split("transferred to section")[-1])
        else:
            if kind != "no_such_section":
                state = "gone"
                if kind in ("repealed", "subdiv_repealed"):
                    act = event(quote[:240])
                    dt = usc_end(quote[:240])
            if kind == "omitted" and r.cl_mech == "omitted_but_law_stands":
                state = "live"
            if r.successor:
                dest = r.successor
                state = "moved"
            if kind in ("renumbered", "no_such_section") and (t, s) in renum:
                dest, act = renum[t, s]
                state = "moved"
                if t == "10" and act == "117-81" and r.target_id in title10:
                    act = "116-283"
                if act in ("115-232", "116-283", "115-282"):
                    cid = act
            if kind == "renumbered":
                state = "moved"
                if not dest:
                    m = re.search(r"Renumbered § ([-\w]+)", quote)
                    if m:
                        dest = f"/us/usc/t{t}/s{m[1]}"
            if r.rule_citation.startswith("Pub. L.") and r.successor:
                lawid = event(r.rule_citation)
                if lawid in clauses:
                    cid = act = lawid
                    if cid == "115-282" and "403(e)" in r.rule_citation:
                        cid += ":46"
            if (
                kind == "repealed"
                and act
                in ("103-429", "113-287", "103-272", "111-350", "107-217", "111-314", "97-258", "109-304")
                and dest
            ):
                cid = act
            if kind == "no_such_section" and not cid:
                maps = revision[t.rstrip("a"), s]
                news = [n for n in maps if n.split("/")[3][1:] in new_title]
                if news:
                    dest = " | ".join(sorted(news))
                    nt = news[0].split("/")[3][1:]
                    act = cid = deriv[t, s].get(news[0]) or new_title[nt]
                    if cid not in clauses:
                        cid = ""
                    state = "moved"
                elif r.destination and r.cx_mech in (
                    "other recodification",
                    "Title 54",
                    "aviation restatement",
                    "consolidated restatement",
                    "split restatement",
                    "partial or divided mapping",
                    "title 10 redesignation",
                ):
                    dest = r.destination
                    nt = dest.split("/")[3][1:]
                    cid = act = "116-283" if nt == "10" else new_title.get(nt, "")
                    state = "moved"
            if t == "18" and s in ("281", "282", "283", "284", "434", "1914") and act == "87-849":
                cid = act
                state = "moved"
                dest = (
                    "/us/usc/t18/s"
                    + dict(
                        zip(
                            ["281", "282", "283", "284", "434", "1914"],
                            ["203", "204", "205", "207", "208", "209"],
                        )
                    )[s]
                )
            if k in ("/us/usc/t41/s701-707", "/us/usc/t41/s46-48c", "/us/usc/t6/s6-13"):
                dest, act = {
                    "/us/usc/t41/s701-707": ("41 USC chapter 81", "111-350"),
                    "/us/usc/t41/s46-48c": ("41 USC chapter 85", "111-350"),
                    "/us/usc/t6/s6-13": ("31 USC 9304–9308", "97-258"),
                }[k]
                state, cid = "moved", act
            if "of Title 54" in dest and "restated" in dest:
                act = cid = "113-287"
                dt = ""
            if kind == "repealed" and act == "113-128" and t == "29" and "§ 511(a)" in quote:
                state, cid = "moved", act
            if kind == "repealed" and act == "115-282" and "title IV, § 402" in quote:
                state, cid = "moved", "115-282:46"
            if not quote and dest:
                quote = " | ".join(dict.fromkeys(revision[t, s].values()))[:480]
            if not quote:
                quote = obj.get("heading", "")
    if not dt and act:
        dt = calendar(act)
    return {
        "target_id": r.target_id,
        "target_citation": r.target_citation,
        "index_status": kind,
        "address_state": state,
        "action": act,
        "action_date": dt,
        "new_address": dest,
        "clause_id": cid,
        "address_evidence": quote[:1200],
        "address_url": source,
    }


title10 = set(pd.read_csv("review/merged/samples/p1_title10_redesig_hits.csv").source_id)
if __name__ == "__main__":
    d = load()
    title10 = set(d.loc[d.source_id.isin(title10) | (d.cx_mech == "title 10 redesignation"), "target_id"])
    d = (
        d.assign(
            rank=d.rule_citation.str.startswith("Pub. L.").astype(int) * 2 + d.destination.ne("").astype(int)
        )
        .sort_values("rank", ascending=False, kind="stable")
        .drop_duplicates("target_id")
    )
    a = pd.DataFrame([resolve(r) for r in d.itertuples()]).sort_values("target_id")
    print(a.address_state.value_counts(), a.clause_id.value_counts())
    a.to_parquet("full/addresses.parquet", index=False)
