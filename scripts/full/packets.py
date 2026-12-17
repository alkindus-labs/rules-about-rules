"""Extract full paragraphs for blind review of the frozen first-pass pairs."""

import html
import re
from functools import lru_cache

import pandas as pd
from contexts import W, index, norm
from dates import D, fr, pres

B = W / "revise"
APPLY = re.compile(
    r"(?i)\b(?:applicability|appl(?:ies|y|icable)\b.{0,165}\b(?:19|20)\d\d|effective dates?|applicable dates?|dates?:|shall (?:become|take) effect|appl(?:ies|y|icable) (?:only )?(?:to|for|on|after|before|beginning|with respect to) (?:taxable|periods|years?|transactions|amounts|payments|expenses|dates?|\w+ \d)|is effective (?:on|for|as of))\b"
)


def clean(v):
    return " ".join(v.replace(chr(0), "").split())


@lru_cache(64)
def raw(path):
    s = html.unescape(re.sub("<[^>]+>", "", path.read_text(errors="replace")))
    s = re.sub(r"<<NOTE:.*?>>|\[\[Page [^]]+\]\]", " ", s, flags=re.DOTALL)
    s = s.replace(chr(0), "")
    sep = r"\n(?:[ \t]*\n+|(?= *(?:\([a-zA-Z0-9]+\) |SEC\. |Sec\. )))"
    if "Presidential Documents" not in s and "Federal Register Volume" in s:
        sep = r"\n(?:[ \t]*\n+|(?= {4}\S|[A-Z]{3,}:))"
    return [clean(q) for q in re.split(sep, s) if clean(q)]


def doc(r):
    k = "/".join(r.provision_id.split("/")[3:5])
    if r.corpus == "pl":
        c, p = k.split("/")
        path = W.parent / f"raw/plaw/PLAW-{c}publ{p}.htm" if int(c) >= 104 else D / f"{c}-{p}.txt"
        lines = raw(path)
        m = re.search(r"/s([^/]+)", r.provision_id)
        if m:
            idx = [
                i
                for i, s in enumerate(lines)
                if re.match(r"(?i)SEC(?:TION|\.)\s*" + re.escape(m[1]) + r"\.", s)
            ]
            if idx:
                i = idx[-1]
                lines = lines[
                    i : next(
                        (j for j in range(i + 1, len(lines)) if re.match(r"(?i)SEC\. \d+\w*\.", lines[j])),
                        len(lines),
                    )
                ]
        heading = lines[0].split("(")[0][:230]
    else:
        n = fr[r.source_id]["document_number"] if r.corpus == "fr" else pres[k]["doc"]
        path = D / (n + ".htm" if n else "eo" + k.split("/")[-1] + ".txt")
        lines = raw(path)
        i = next((i for i, l in enumerate(lines) if l.startswith("AGENCY:")), 0)
        heading = (
            lines[i - 1][:260]
            if i
            else next((l[:220] for l in lines if "Executive Order" in l), lines[0][:200])
        )
        if r.corpus == "pres":
            idx = next(
                (
                    j
                    for j, l in enumerate(lines)
                    if re.match("Executive Order|Memorandum of|Presidential Determination|Proclamation ", l)
                ),
                0,
            )
            heading = " ".join(lines[idx : idx + 2])[:300]
    return heading, lines


def unique(items):
    return list(dict.fromkeys(x for x in items if x))


def extract(d):
    ids = set(d.section)
    sec = index("ecfr_sections", ids, ["heading", "text", "auth", "source"])
    sec.update(index("usc_sections", ids, ["heading", "text"]))
    sub = {}
    import pyarrow.parquet as pq

    for b in pq.ParquetFile(W / "usc_subdivs.parquet").iter_batches(
        20000, columns=["section", "identifier", "text"]
    ):
        for s, i, t in zip(*[c.to_pylist() for c in b.columns]):
            if s in ids or (s and "–" in s and norm(s) in ids):
                sub.setdefault(norm(s), {})[norm(i)] = clean(t)
    rows = []
    for sid, g in d.groupby("section"):
        r = next(g.itertuples())
        obj = sec.get(sid)
        if r.corpus == "usc":
            heading = obj.heading if obj else sid
            parts = sub.get(sid, {})
            lines = sorted(unique(parts.values()), key=len)
            if obj:
                lines.append(clean(obj.text))
        elif r.corpus == "cfr":
            heading = obj.heading if obj else r.citation
            lines = [clean(s) for s in obj.text.splitlines() if clean(s)] if obj else []
        else:
            heading, lines = doc(r)
        extra = []
        for l in lines:
            if r.corpus == "usc" and len(lines) > 1 and l is lines[-1]:
                continue
            if APPLY.search(l) and not (r.corpus == "usc" and any(q in l for q in extra)):
                extra.append(l)
        for pair, gg in g.groupby("pair"):
            paras = []
            targets = []
            for t in gg.itertuples():
                w = norm(t.lex_words).lower()
                a = clean(t.citing_text or t.quote)
                found = [l for l in lines if w in norm(l).lower()]
                if t.corpus == "usc" and (v := parts.get(norm(t.provision_id))) and w in norm(v).lower():
                    found = [v]
                if not found and t.corpus in ("pres", "pl", "fr"):
                    label = t.target_id.split("/")[4].removeprefix("s")
                    found = [
                        l
                        for l in lines
                        if label in l and any(l[j : j + 30] in a for j in range(0, len(l) - 29, 20))
                    ]
                    if not found and t.corpus == "pl" and sum(map(len, lines)) < 12000:
                        found = [" ".join(lines)]
                if not found:
                    found = [l for l in lines if len(l) > 28 and (l in a or a[:100] in l or a[-100:] in l)]
                if found:
                    best = max(
                        found,
                        key=lambda l: (
                            l in a,
                            a[:90] in l or a[-90:] in l,
                            sum(l[i : i + 50] in a for i in range(0, min(len(l), 800), 50)),
                        ),
                    )
                    paras.append(best)
                else:
                    paras.append(a or t.lex_words)
                targets.append(
                    " ".join(
                        unique(
                            [
                                t.target_citation,
                                t.address_state,
                                t.action,
                                t.action_date or "date unknown",
                                t.new_address,
                            ]
                        )
                    )
                )
            paras = unique(paras)
            rows.append(
                {
                    "pair": pair,
                    "section": sid,
                    "heading": clean(heading),
                    "paragraph": "\n".join(paras),
                    "applicability": "\n".join(l for l in extra if l not in paras),
                    "target": " | ".join(unique(targets)),
                }
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = pd.read_parquet(B / "citations.parquet")
    x = d[d.split | (d.hy4_choice.eq("Y") & d.neon_choice.eq("Y") & d.neon_valid & d.hy4_valid)].merge(
        pd.read_parquet(W / "a.parquet", columns=["source_id", "citing_text"]).fillna(""), on="source_id"
    )
    out = extract(x)
    assert len(out) == out.pair.nunique() == 2766
    out.to_parquet(B / "packets.parquet", index=False)
    print(out.map(len).describe())
