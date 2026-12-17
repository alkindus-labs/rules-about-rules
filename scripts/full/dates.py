"""Document dates and version-specific evidence."""

import html
import re
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from contexts import W, load, norm, window
from lxml import etree as ET

sys.path.insert(0, "scripts/merge")
from fr_dates import eo_ends, usc_end

__all__ = ["usc_end"]

D = W / "docs"
R = Path("review/merged/fr_dates")


def csv(path, key):
    return pd.read_csv(path, dtype=str).fillna("").drop_duplicates(key).set_index(key).to_dict("index")


fr = csv(R / "fr_items.csv", "source_id")
pl = csv(D / "pl.csv", "id")
pres = csv(D / "pres.csv", "id")
eo = csv(R / "eo_all.csv", "eo")
rev = eo_ends()
rem = {
    (r.title, r.section): r.removed_on
    for r in pd.read_csv(R / "cfr_removals.csv", dtype=str).fillna("").itertuples()
    if r.removed_on
}
for k, dt in [
    ("11281", "1966-05-13"),
    ("11390", "1968-01-22"),
    ("11919", "1976-06-09"),
    ("12188", "1980-01-02"),
]:
    pres["eo/" + k] = {"date": dt, "doc": "", "publication": ""}
for k, dt in zip(
    [37, 60, 74, 75, 86, 101],
    ["2025-11-12", "2025-12-18", "2026-01-23", "2026-02-03", "2026-04-30", "2026-07-11"],
):
    pl["119/" + str(k)] = {
        "date": dt,
        "url": f"https://www.govinfo.gov/content/pkg/PLAW-119publ{k}/html/PLAW-119publ{k}.htm",
    }


@lru_cache(64)
def text(path):
    if not path.exists():
        return ""
    raw = html.unescape(re.sub("<[^>]+>", "", path.read_text(errors="replace")))
    return " ".join(re.sub(r"<<NOTE:.*?>>|\[\[Page [^]]+\]\]", " ", raw, flags=re.DOTALL).split())


def law(k):
    c, p = k.split("/")
    return text(W.parent / f"raw/plaw/PLAW-{c}publ{p}.htm") if int(c) >= 104 else text(D / f"{c}-{p}.txt")


def document(r):
    k = "/".join(r.provision_id.split("/")[3:5])
    if r.corpus == "pl":
        info = pl[k]
        body = law(k)
        if r.source_id == "5723911ec11c":
            return (
                info["date"],
                window(body, "Section 305 of title 46, United States Code, is amended", 250),
                info["url"],
            )
        if r.source_id == "f044f05f1ec2":
            return (
                info["date"],
                window(body, "plan of a State for child-welfare services developed under part B", 260),
                info["url"],
            )
        m = re.search("/s([^/]+)", r.provision_id)
        if m:
            locs = list(re.finditer(r"\bSEC(?:TION|\.)\s*" + re.escape(m[1]) + r"\s*\.", body, re.IGNORECASE))
            if locs:
                pos = locs[-1].start()
                end = re.search(r"\bSEC\. \d+\w*\.", body[pos + 15 :], re.IGNORECASE)
                part = body[pos : pos + 15 + end.start()] if end else body[pos:]
                if (
                    norm(r.lex_words).lower() in norm(part).lower()
                    or r.cx_mech == "amendment cited as parent"
                    or norm(r.lex_words).lower() not in norm(body).lower()
                ):
                    body = part
                if r.source_id == "3fb4a75e8196":
                    return (
                        info["date"],
                        window(part, "section 421 of the Medicare Catastrophic Coverage Act", 260),
                        info["url"],
                    )
        return info["date"], window(body, r.lex_words, 350), info["url"]
    if r.corpus == "fr":
        info = fr[r.source_id]
        doc, dt, pub = info["document_number"], info["pub_date"], info["pub_date"]
    else:
        info = pres[k]
        doc, dt, pub = info["doc"], info["date"], info["publication"]
    if not doc:
        num = k.split("/")[-1]
        return (
            dt,
            window(text(D / f"eo{num}.txt"), r.lex_words, 420),
            f"https://www.archives.gov/federal-register/codification/executive-order/{num}.html",
        )
    return (
        dt,
        window(text(D / (doc + ".htm")), r.lex_words, 350),
        f"https://www.govinfo.gov/content/pkg/FR-{pub}/html/{doc}.htm",
    )


def paragraph(lines, path):
    # CFR levels are lower-case, digits, Roman, capitals, italic digits, italic Roman.
    # Only paragraph starts and run-in labels count, never inline cross-references.
    stack = []
    for line in lines:
        m = re.match(r"^((?:\([a-zA-Z0-9]+\)\s*)+)", line)
        if not m:
            continue
        seq = re.findall(r"\((\w+)\)", m[1])
        if len(seq) == 1:
            nested = re.match(r"[^()]{1,100}[.—:] +\((1|i|A)\)", line[m.end() :])
            if nested:
                seq.append(nested[1])
        x = seq[0]
        level = (
            1
            if x.isdigit()
            else 3
            if x.isupper()
            else 2
            if re.fullmatch("[ivxlcdm]+", x) and len(stack) >= 2
            else 0
        )
        if (
            level == 2
            and len(path) == 1
            and x == path[0]
            and len(stack) > 0
            and len(stack[0]) == 1
            and ord(stack[0]) + 1 == ord(x)
        ):
            level = 0
        if x.isdigit() and len(stack) >= 4 and len(path) > 4 and stack[:4] == path[:4]:
            level = 4
        stack = stack[:level] + seq
        if stack[: len(path)] == path:
            return line[:290]
    return ""


@lru_cache(150)
def edition(file):
    tree = ET.parse(str(file))
    sections = {}
    for s in tree.iter("SECTION"):
        num = re.sub(r"^[§\s]+", "", s.findtext("SECTNO", "")).strip()
        if num in sections:
            continue
        sections[num] = [
            " ".join("".join(x.itertext()).split()) for x in s.iter() if x.tag in ("SUBJECT", "P", "RESERVED")
        ]
    return tree.findtext(".//FDSYS/DATE", ""), sections


def annual(r, dt):
    title, sec, *path = r.target_id.split("/")[3:]
    t, s = title[1:], sec[1:]
    p = s.split(".")[0]
    file = W / f"annual/{dt[:4]}-{t}-{p}.xml"
    url = f"https://www.govinfo.gov/link/cfr/{t}/{p}?year={dt[:4]}&link-type=xml"
    if file.with_suffix(".html").exists():
        raw = file.with_suffix(".html").read_text(errors="replace")
        url = file.with_suffix(".url").read_text().replace("/pdf/", "/html/").replace(".pdf", ".htm")
        date = re.search(r"edition\) - ([^\]]+?) Edition", raw)[1]
        sections = re.split(r"(?m)^Sec\. +(?=\d+\.[\w-]+  )", raw)[1:]
        lines = next(
            (re.split(r"\n    (?=\()", re.sub("<[^>]*>", "", x)) for x in sections if x.startswith(s + " ")),
            [],
        )
        if not lines:
            return "absent", date + " § " + s + " absent from part " + p, url
        quote = paragraph(lines, path) if path else lines[0][:310]
        return (
            ("present" if quote else "paragraph absent"),
            date + " " + " ".join((quote or lines[0]).split())[:360],
            url,
        )
    if not file.exists():
        return "no edition", "", url
    date, secs = edition(file)
    lines = secs.get(s, [])
    if not lines or "[Reserved]" in lines[0]:
        return "absent", date + " " + (" ".join(lines)[:240] or "§ " + s + " absent from part " + p), url
    quote = paragraph(lines, path) if path else " ".join(lines)[:310]
    return ("present" if quote else "paragraph absent"), date + " " + (quote or lines[0]), url


if __name__ == "__main__":
    rows = []
    for r in load().itertuples():
        if r.corpus in ("usc", "cfr"):
            continue
        dt, quote, url = document(r)
        record = ("", "", "")
        if (
            r.corpus == "fr"
            and r.target_id.startswith("/us/cfr/")
            and fr[r.source_id]["in_force_at_publication"] == "unknown"
        ):
            record = annual(r, dt)
        rows.append((r.source_id, dt, quote, url, *record))
    d = pd.DataFrame(
        rows,
        columns=["source_id", "document_date", "quote", "url", "edition", "edition_evidence", "edition_url"],
    )
    print(d.edition.value_counts(), d[d.quote == ""].source_id.tolist()[:40])
    d.to_parquet(W / "dated.parquet")
