"""Blind reading packets for Part 1 reference faults.

A packet shows: the fault's id and citation, the citing paragraph (official eCFR/USC text around the cited words),
the section's own applicability sentences, and the target's official status with its own status/effective-date/
transfer notes. It never shows either branch's verdict, mechanism, rule or reason.

    python scripts/merge/packets_part1.py <sample.csv with source_id column> <out.md>
"""
import re, sys
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import pyarrow.compute as pc

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "data/work"
APPLIC = re.compile(r"[^.]{0,200}\b(?:applicab|appl(?:y|ies) to|effective (?:date|for)|taxable years? (?:beginning|ending)|"
                    r"before (?:January|February|March|April|May|June|July|August|September|October|November|December)|"
                    r"as in effect|prior to (?:the )?(?:amendment|repeal))[^.]{0,250}\.", re.I)


def ws(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def load(ids):
    c = pd.read_parquet(ROOT / "data/inputs/a/out/part1_reference_faults.parquet")
    x = pd.read_parquet(ROOT / "data/inputs/b/out/references.parquet")
    lex = pd.read_csv(ROOT / "data/raw/repos/lean-us-law/results/faults.csv", dtype=str,
                      usecols=["id", "citation", "provision_id", "words", "target_citation", "target_id", "kind", "basis"]).fillna("")
    lex = lex[lex.id.isin(ids)].set_index("id")
    return lex, c.set_index("source_id"), x.set_index("id")


def cfr_text(pid):
    sec = re.match(r"(/us/cfr/t\d+/s[^/]+)", pid)
    if not sec:
        return "", ""
    t = pq.read_table(W / "ecfr_sections.parquet", columns=["identifier", "heading", "text"],
                      filters=[("identifier", "=", sec.group(1))]).to_pandas()
    if t.empty:
        return "", ""
    return ws(t.heading.iloc[0]), ws(t.text.iloc[0])


def usc_text(pid):
    sec = re.match(r"(/us/usc/t[^/]+/s[^/]+)", pid)
    if not sec:
        return "", "", ""
    t = pq.read_table(W / "usc_sections.parquet", columns=["identifier", "heading", "text", "status"],
                      filters=[("identifier", "=", sec.group(1))]).to_pandas()
    if t.empty:
        return "", "", "no such section in release point 119-154"
    return ws(t.heading.iloc[0]), ws(t.text.iloc[0]), (t.status.iloc[0] or "live")


def usc_notes(sec, topics=("removalDescription", "effectiveDate", "effectiveDateOfAmendment", "codification",
                           "transferOfFunctions", "savings", "dispositionOfSections", "referencesInText")):
    t = pq.read_table(W / "usc_notes.parquet", columns=["section", "topic", "heading", "text"],
                      filters=[("section", "=", sec)]).to_pandas()
    return [(r.topic, ws(r.heading), ws(r.text)) for r in t.itertuples() if r.topic in topics]


def around(text, words, before=350, after=450):
    if not text:
        return ""
    w = ws(words)
    i = text.find(w) if w else -1
    if i < 0 and w:
        m = re.search(re.escape(w[:25]).replace(r"\ ", r"\s*"), text)
        i = m.start() if m else -1
    if i < 0:
        return text[:before + after] + (" …" if len(text) > before + after else "")
    return ("… " if i > before else "") + text[max(0, i - before): i + len(w) + after] + " …"


def target_block(tid, tcit):
    out = []
    if tid.startswith("/us/usc/"):
        sec = re.match(r"(/us/usc/t[^/]+/s[^/]+)", tid).group(1)
        head, text, status = usc_text(sec)
        out.append(f"Target {tcit}: Code section {sec.split('/')[-1]} status = {status or 'n/a'}; heading: {head[:120]}")
        if status == "live" and tid != sec:
            sub = tid[len(sec):]
            t = pq.read_table(W / "usc_subdivs.parquet", columns=["identifier", "status", "text"],
                              filters=[("identifier", "=", tid)]).to_pandas()
            out.append(f"  subdivision {sub}: " + ("present: " + ws(t.text.iloc[0])[:300] if not t.empty else "NOT FOUND in the section"))
        for topic, h, tx in usc_notes(sec)[:6]:
            if topic in ("referencesInText",) and len(tx) > 600:
                continue
            out.append(f"  [{topic}{(': ' + h) if h else ''}] {tx[:600]}")
    elif tid.startswith("/us/cfr/"):
        head, text = cfr_text(tid)
        sec = re.match(r"(/us/cfr/t\d+/s[^/]+)", tid)
        if not head and not text:
            out.append(f"Target {tcit}: section not in eCFR of 2026-12-11 (removed or never existed)")
        else:
            out.append(f"Target {tcit}: eCFR section present; heading: {head[:140]}; text: {text[:300]}")
            if sec and tid != sec.group(1):
                p = pq.read_table(W / "ecfr_paras.parquet", columns=["identifier", "text"],
                                  filters=[("identifier", "=", tid)]).to_pandas()
                out.append("  paragraph: " + (ws(p.text.iloc[0])[:300] if not p.empty else "NOT FOUND"))
    else:
        out.append(f"Target {tcit} ({tid or 'no id'})")
    return "\n".join(out)


def packet(i, fid, lex, n):
    r = lex.loc[fid]
    pid = r.provision_id
    if pid.startswith("/us/cfr/"):
        head, text = cfr_text(pid)
        url = f"https://www.ecfr.gov/on/2026-12-11/title-{pid.split('/')[3][1:]}/section-{pid.split('/')[4][1:]}"
    elif pid.startswith("/us/usc/"):
        head, text, _ = usc_text(pid)
        url = ""
    else:
        head, text, url = "", "", ""
    app = [ws(m.group(0)) for m in APPLIC.finditer(text)][:3] if text else []
    lines = [f"### {n}. [{fid}] {r.citation} cites {r.target_citation}  ({r.kind}, {r.basis})",
             f"Cited words: \"{ws(r.words)[:200]}\"",
             f"Citing section: {head[:150]} {url}",
             f"Citing text: {around(text, r.words) if text else '(no official text located)'}"]
    if app:
        lines.append("Applicability sentences in citing section: " + " | ".join(a[:300] for a in app))
    lines.append(target_block(r.target_id, r.target_citation))
    return "\n".join(lines)


if __name__ == "__main__":
    s = pd.read_csv(sys.argv[1], dtype=str)
    ids = list(s.source_id)
    lex, c, x = load(set(ids))
    with open(sys.argv[2], "w") as f:
        for n, fid in enumerate(ids, 1):
            f.write(packet(n, fid, fid, n) if False else packet(n, fid, lex, n))
            f.write("\n\n")
    print("wrote", len(ids))
