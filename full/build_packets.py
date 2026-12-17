#!/usr/bin/env python3
"""Build verbatim law packets for all 1,516 Part 2 items in full/packets/.

Every law text block is copied verbatim from the pinned official source files:
  - US Code: OLRC USLM XML (release point 119-154) in data/raw/usc/xml/
  - eCFR: pinned 2026-12-11 XML/index in data/raw/ecfr/ and data/work/ecfr_*.parquet
  - Public Laws: enrolled HTML in data/raw/plaw/ or OLRC statutory notes in data/work/usc_notes.parquet
  - Federal Register & Proclamations: federalregister.gov full text in data/raw/fr/

No earlier verdicts, audit outputs, or withdrawn/cured status are ever read or included.
Output: full/packets/packet_01.md .. packet_76.md (20 items per file, shuffled fixed order)
        full/packets/manifest.json (deterministic index + not-found-in-current-law list)
"""
import hashlib
import html
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from lxml import etree
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "full" / "packets"
SEED = "full-packets-2026-12-16"
MAX_WHOLE = 20000
ITEMS_PER_FILE = 20

NS = "{http://xml.house.gov/schemas/uslm/1.0}"
USC_BLOCK_TAGS = {
    "subsection", "paragraph", "subparagraph", "clause", "subclause",
    "item", "subitem", "subsubitem", "p", "chapeau", "continuation",
    "content", "table", "tr", "row", "quotedContent",
}
USC_SKIP_TAGS = {"notes", "note", "sourceCredit", "footnote"}

RULE_SENTENCE_RE = re.compile(
    r"\b("
    r"effective date|takes? effect|becomes? effective|shall take effect|"
    r"applicab(?:le|ility)|applies? (?:only |to )|does not apply|shall (?:not )?apply|"
    r"no longer applies?|ceases? to (?:apply|be effective)|expires? on|terminates? on|sunset|"
    r"scope of this (?:part|subpart|section|chapter|subchapter|title)|"
    r"purpose of this (?:part|subpart|section)|"
    r"this (?:part|subpart|section|chapter|subchapter) (?:applies|governs|does not apply|establishes|prescribes)|"
    r"notwithstanding|in the event of (?:a |any )?conflict|prevails? over|"
    r"takes? precedence|controls? over|supersedes?|governs? over|"
    r"to the extent of any (?:conflict|inconsistency)|"
    r"shall (?:control|govern|prevail)|more stringent|stricter|"
    r"except as otherwise provided|subject to the provisions of|"
    r"deemed to refer|reference to|shall be considered a reference|"
    r"transition(?:al)? (?:rule|period|provision)"
    r")\b",
    re.I,
)

SCOPE_HEADING_RE = re.compile(
    r"\b(scope|applicab|purpose|effective|compliance|general|conflict|precedence|"
    r"priority|authority|preempt|supersede|transition|sunset|savings|construction|"
    r"relation to other|relationship to other)\b",
    re.I,
)


def local_tag(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def norm_id(s):
    return s.replace("–", "-").replace("—", "-")


def norm_search(s):
    if not isinstance(s, str):
        return ""
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("``", '"').replace("''", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-").replace("--", "-")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def strip_word_prefix(words):
    if not isinstance(words, str):
        return ""
    return re.sub(r"^[a-zA-Z0-9]+(?:/[a-zA-Z0-9]+)*:\s*", "", words).strip()


# ---------------------------------------------------------------------------
# USLM XML full-section extractor (untruncated, clean block newlines, no inline footnoteRef digits)
# ---------------------------------------------------------------------------

def in_quoted_or_notes(el):
    p = el.getparent()
    while p is not None:
        if local_tag(p.tag) in ("quotedContent", "notes", "note"):
            return True
        p = p.getparent()
    return False


def render_uslm_body(sec_el):
    """Render official USLM section text verbatim with block newlines, omitting inline footnoteRef numbers and notes."""
    chunks = []

    def walk(el):
        t = local_tag(el.tag)
        if t in USC_SKIP_TAGS:
            if el.tail:
                chunks.append(el.tail)
            return
        if t == "ref" and el.get("class") == "footnoteRef":
            if el.tail:
                chunks.append(el.tail)
            return
        is_block = t in USC_BLOCK_TAGS
        if is_block:
            chunks.append("\n")
        if el.text:
            chunks.append(el.text)
        for ch in el:
            walk(ch)
        if t in ("num", "heading"):
            chunks.append(" ")
        elif is_block:
            chunks.append("\n")
        if el.tail:
            chunks.append(el.tail)

    if sec_el.text:
        chunks.append(sec_el.text)
    for ch in sec_el:
        walk(ch)

    raw = "".join(chunks)
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"[ \t\u00a0\u202f]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def extract_uslm_footnotes(sec_el):
    out = []
    for el in sec_el.iter(NS + "note"):
        if el.get("type") == "footnote":
            txt = re.sub(r"[ \t\u00a0\u202f\r\n]+", " ", "".join(el.itertext())).strip()
            if txt:
                out.append(txt)
    return out


class USCLoader:
    """Lazy-loads raw USLM XML titles on demand for exact untruncated section text."""

    def __init__(self):
        self._titles = {}
        self._meta = {}
        tdf = pd.read_parquet(ROOT / "data/work/usc_titles.parquet")
        for r in tdf.itertuples():
            self._meta[str(r.title)] = {
                "file": r.file,
                "positive_law": str(r.positive_law),
                "publication": str(r.publication),
            }

    def _load_title(self, title_str):
        if title_str in self._titles:
            return self._titles[title_str]
        info = self._meta.get(title_str)
        if not info:
            # try finding matching file
            cand = list((ROOT / "data/raw/usc/xml").glob(f"usc{title_str.zfill(2)}*.xml"))
            if not cand:
                self._titles[title_str] = {}
                return {}
            fn = cand[0]
        else:
            fn = ROOT / "data/raw/usc/xml" / info["file"]
        if not fn.exists():
            self._titles[title_str] = {}
            return {}
        tree = etree.parse(str(fn))
        root = tree.getroot()
        sec_map = {}
        for sec in root.iter(NS + "section"):
            ident = sec.get("identifier") or ""
            if not ident.startswith("/us/usc/") or in_quoted_or_notes(sec):
                continue
            nid = norm_id(ident)
            head_el = sec.find(NS + "heading")
            sc_el = sec.find(NS + "sourceCredit")
            heading = re.sub(r"\s+", " ", "".join(head_el.itertext())).strip() if head_el is not None else ""
            sc = re.sub(r"\s+", " ", "".join(sc_el.itertext())).strip() if sc_el is not None else ""
            body = render_uslm_body(sec)
            fnotes = extract_uslm_footnotes(sec)
            # find parent chapter/subchapter identifier
            anc_ids = []
            p = sec.getparent()
            while p is not None:
                aid = p.get("identifier") or ""
                if aid.startswith("/us/usc/"):
                    anc_ids.append(norm_id(aid))
                p = p.getparent()
            sec_map[nid] = {
                "identifier": ident,
                "nid": nid,
                "title": title_str,
                "file": fn.name,
                "status": sec.get("status") or "",
                "heading": heading,
                "source_credit": sc,
                "text": body,
                "footnotes": fnotes,
                "ancestors": anc_ids,
            }
        self._titles[title_str] = sec_map
        return sec_map

    def get_section(self, title_str, sec_num):
        tmap = self._load_title(str(title_str))
        nid = norm_id(f"/us/usc/t{title_str}/s{sec_num}")
        return tmap.get(nid)

    def positive_law_info(self, title_str):
        return self._meta.get(str(title_str), {})

    def chapter_sections(self, title_str, parent_id):
        tmap = self._load_title(str(title_str))
        return [v for v in tmap.values() if parent_id in v["ancestors"]]


# ---------------------------------------------------------------------------
# Public Law HTML loader
# ---------------------------------------------------------------------------

_PLAW_CACHE = {}


def load_plaw_text(cong, num):
    key = (str(cong), str(num))
    if key in _PLAW_CACHE:
        return _PLAW_CACHE[key]
    p = ROOT / "data/raw/plaw" / f"PLAW-{cong}publ{num}.htm"
    if not p.exists():
        _PLAW_CACHE[key] = None
        return None
    raw = p.read_text(encoding="utf-8", errors="replace")
    txt = html.unescape(re.sub(r"<[^>]+>", "", raw))
    # Normalize only CRLF to LF so every line is verbatim from the HTML text
    txt = txt.replace("\r\n", "\n").replace("\r", "\n")
    _PLAW_CACHE[key] = (txt, p.name)
    return _PLAW_CACHE[key]


def extract_plaw_section(full_text, citation, words, pid):
    """Isolate the specific section of an enrolled Public Law containing the faulted words.
    Requires a strong match of `words` (never a short 12-char generic prefix)."""
    pos = find_offset_fuzzy(full_text, words, require_strong=True)
    if pos < 0 and words and "[" in words:
        # Try stripping OLRC bracketed editorial insertions like "[of State]" or "[June 15, 2000]"
        no_br = re.sub(r"\[[^\]]+\]", "", words)
        pos = find_offset_fuzzy(full_text, no_br, require_strong=True)
    if pos < 0:
        return "", -1

    # Walk backwards from pos to the enclosing SEC. header
    sec_headers = list(re.finditer(r"(?m)^\s*(?:SEC\.|Section)\s+\d+[A-Za-z0-9\-]*\.", full_text))
    start = 0
    end = len(full_text)
    for idx, hm in enumerate(sec_headers):
        if hm.start() <= pos:
            start = hm.start()
            if idx + 1 < len(sec_headers):
                end = sec_headers[idx + 1].start()
            else:
                end = len(full_text)
        else:
            break
    sec_txt = full_text[start:end].strip("\n")
    if len(sec_txt) < 100:
        a = max(0, pos - 4000)
        b = min(len(full_text), pos + 8000)
        sec_txt = full_text[a:b].strip("\n")
        return sec_txt, pos - a
    return sec_txt, pos - start


# ---------------------------------------------------------------------------
# Fuzzy offset locator (maps normalized match back to exact original text offset)
# ---------------------------------------------------------------------------

def build_norm_with_map(text):
    """Normalize text for search while keeping an index map back to original char offsets."""
    norm_chars = []
    orig_map = []
    i = 0
    n = len(text)
    prev_space = True
    while i < n:
        ch = text[i]
        # handle two-char ASCII quotes/dashes
        two = text[i:i + 2]
        if two in ("``", "''"):
            norm_chars.append('"')
            orig_map.append(i)
            prev_space = False
            i += 2
            continue
        if two == "--":
            norm_chars.append("-")
            orig_map.append(i)
            prev_space = False
            i += 2
            continue
        if ch.isspace():
            if not prev_space:
                norm_chars.append(" ")
                orig_map.append(i)
                prev_space = True
            i += 1
            continue
        if ch in ("\u201c", "\u201d"):
            ch = '"'
        elif ch in ("\u2018", "\u2019"):
            ch = "'"
        elif ch in ("\u2013", "\u2014"):
            ch = "-"
        norm_chars.append(ch.lower())
        orig_map.append(i)
        prev_space = False
        i += 1
    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        orig_map.pop()
    return "".join(norm_chars), orig_map


def find_offset_fuzzy(text, needle, require_strong=False):
    """Return exact original start offset in `text` matching `needle`, or -1."""
    if not text or not isinstance(needle, str) or not needle.strip():
        return -1
    clean_needle = strip_word_prefix(needle)
    # Remove [ref] placeholders if Lexifina put them in words
    parts = [p.strip() for p in re.split(r"\[ref\]", clean_needle) if len(p.strip()) >= 12]
    candidates = [clean_needle] + parts if parts else [clean_needle]
    tn, omap = build_norm_with_map(text)
    if not tn:
        return -1
    for cand in candidates:
        wn = norm_search(cand)
        if not wn:
            continue
        if len(wn) < 12:
            m = re.search(r"(?<![a-z0-9])" + re.escape(wn) + r"(?![a-z0-9])", tn)
            if m:
                return omap[m.start()]
            idx = tn.find(wn)
            if idx >= 0:
                return omap[idx]
            continue
        if require_strong:
            min_cut = min(len(wn), 45)
            cuts = [c for c in (len(wn), 160, 100, 60, min_cut) if c >= min_cut]
        else:
            min_cut = min(len(wn), 32)
            cuts = [c for c in (len(wn), 160, 100, 60, 35, min_cut) if c >= min_cut]
        for cut in cuts:
            if cut > len(wn):
                continue
            k = wn[:cut]
            idx = tn.find(k)
            if idx >= 0:
                return omap[idx]
        # also try suffix if prefix had a heading/numbering difference
        if len(wn) >= 40:
            k = wn[-40:]
            idx = tn.find(k)
            if idx >= 0:
                return omap[idx]
        # fallback for table cells concatenated without spaces (e.g. "2000 and after100,000")
        wn_ns = re.sub(r"\s+", "", wn)
        if len(wn_ns) >= 12:
            tn_ns_chars = []
            tn_ns_map = []
            for ti, ch in enumerate(tn):
                if not ch.isspace():
                    tn_ns_chars.append(ch)
                    tn_ns_map.append(omap[ti])
            tn_ns = "".join(tn_ns_chars)
            idx = tn_ns.find(wn_ns[: min(len(wn_ns), 60)])
            if idx >= 0:
                return tn_ns_map[idx]
    return -1


# ---------------------------------------------------------------------------
# Smart >20,000 char excerpter (opening + definitions + faulted passage + claim refs)
# ---------------------------------------------------------------------------

def snap_interval(text, a, b):
    """Snap [a, b] outward to line boundaries."""
    a = max(0, a)
    b = min(len(text), b)
    if a > 0:
        nl = text.rfind("\n", 0, a)
        a = nl + 1 if nl >= 0 and (a - nl) < 600 else a
    if b < len(text):
        nl = text.find("\n", b)
        b = nl if nl >= 0 and (nl - b) < 600 else b
    return (a, b)


def merge_intervals(intervals, gap=400):
    if not intervals:
        return []
    ivs = sorted(intervals)
    merged = [ivs[0]]
    for a, b in ivs[1:]:
        pa, pb = merged[-1]
        if a <= pb + gap:
            merged[-1] = (pa, max(pb, b))
        else:
            merged.append((a, b))
    return merged


def find_claim_locations(text, explanation, citation):
    """Find offsets in `text` for subdivisions, tables, or quoted phrases named in `explanation`."""
    hits = []
    if not explanation or not text:
        return hits

    # 1. Quoted phrases inside single or double quotes in explanation (>= 5 chars)
    for q in re.findall(r"['\"]([^'\"]{5,90})['\"]", explanation):
        pos = find_offset_fuzzy(text, q)
        if pos >= 0:
            hits.append(pos)

    # 2. Table references like "Table 517.1.1" or "Table D-1"
    for tm in re.finditer(r"\bTable\s+[A-Za-z0-9.\-]+", explanation, re.I):
        idx = text.lower().find(tm.group(0).lower())
        if idx >= 0:
            hits.append(idx)

    # 3. Subdivision markers like "(c)(3)", "(q)", "paragraph (4)", "subsection (d)"
    sub_tokens = set()
    for m in re.finditer(r"\(([a-zA-Z0-9]{1,4})\)(?:\(([a-zA-Z0-9]{1,4})\))?", explanation):
        tok = m.group(0)
        sub_tokens.add(tok)
    for tok in sorted(sub_tokens)[:12]:
        # Prefer line-start occurrence of the subdivision marker
        m1 = re.search(r"(?m)^\s*" + re.escape(tok) + r"(?:\s|$|[.—\-])", text)
        if m1:
            hits.append(m1.start())
        else:
            # Try first parenthetical level if compound like (b)(3)
            first = re.match(r"\([^)]+\)", tok).group(0)
            m2 = re.search(r"(?m)^\s*" + re.escape(first) + r"(?:\s|$|[.—\-])", text)
            if m2:
                hits.append(m2.start())
    return hits


def find_definition_intervals(text, explanation):
    """Locate definitions subsections/paragraphs inside a long section."""
    ivs = []
    # Look for a Definitions heading near start of a line
    for m in re.finditer(
        r"(?im)^(?:\([a-z0-9]+\)\s*)?(?:definitions?\.?(?:\s|$|—|-)|for purposes of this (?:section|subsection|paragraph)|as used in this (?:section|subsection))",
        text,
    ):
        start = m.start()
        # Take up to 5000 chars of the definitions block
        end = min(len(text), start + 5000)
        # Stop at next top-level subsection if shorter
        cur_sub = re.match(r"\(([a-z])\)", text[start:start + 6])
        if cur_sub:
            nxt_letter = chr(ord(cur_sub.group(1)) + 1)
            nxt = re.search(rf"(?m)^\({nxt_letter}\)\s", text[start + 20:end])
            if nxt:
                end = start + 20 + nxt.start()
        ivs.append(snap_interval(text, start, end))
        if len(ivs) >= 2:
            break
    return ivs


def excerpt_long_text(text, words, explanation, citation, max_whole=MAX_WHOLE, target_budget=28000):
    """Return full text if <= max_whole; otherwise verbatim merged windows covering opening,
    definitions, faulted passage (+ generous context), and all claim-named subdivisions."""
    if len(text) <= max_whole:
        return text, False

    intervals = []
    # 1. Section opening (first 3,200 chars)
    intervals.append(snap_interval(text, 0, min(len(text), 3200)))

    # 2. Definitions block(s)
    intervals.extend(find_definition_intervals(text, explanation))

    # 3. Primary faulted passage (+ generous surrounding context: -4500 / +6500)
    wpos = find_offset_fuzzy(text, words)
    if wpos >= 0:
        intervals.append(snap_interval(text, wpos - 4500, wpos + 6500))

    # 4. Every subdivision / table / phrase named in Lexifina's claim
    claim_hits = find_claim_locations(text, explanation, citation)
    for hpos in claim_hits:
        intervals.append(snap_interval(text, hpos - 1800, hpos + 3200))

    merged = merge_intervals(intervals, gap=300)
    total_len = sum(b - a for a, b in merged)

    # If still over target_budget, trim non-primary windows gently while preserving
    # opening, definitions start, and primary faulted passage intact
    if total_len > target_budget and wpos >= 0:
        tight = [snap_interval(text, 0, min(len(text), 2500))]
        for a, b in find_definition_intervals(text, explanation)[:1]:
            tight.append(snap_interval(text, a, min(b, a + 3500)))
        tight.append(snap_interval(text, wpos - 3500, wpos + 5500))
        for hpos in claim_hits[:6]:
            tight.append(snap_interval(text, hpos - 1200, hpos + 2200))
        merged = merge_intervals(tight, gap=250)

    parts = [text[a:b].strip("\n") for a, b in merged if text[a:b].strip()]
    return "\n[...]\n".join(parts), True


# ---------------------------------------------------------------------------
# Cross-reference extraction ("any other section the claim or the passage names")
# ---------------------------------------------------------------------------

CFR_FULL_RE = re.compile(r"\b(\d{1,2})\s+C\.?F\.?R\.?\s+(?:§+\s*)?(\d+\.\d+[A-Za-z0-9.\-]*)", re.I)
USC_FULL_RE = re.compile(r"\b(\d{1,2})\s+U\.?S\.?C\.?\s+(?:§+\s*)?(\d+[A-Za-z0-9\-]*)", re.I)
CFR_LOCAL_RE = re.compile(r"(?:§§?|section)\s+(\d+\.\d+[A-Za-z0-9.\-]*)", re.I)
USC_LOCAL_RE = re.compile(r"\bsection\s+(\d+[A-Za-z0-9\-]*)\s+of\s+this\s+title\b", re.I)
USC_SEC_RE = re.compile(r"(?:§§?|section)\s+(\d+[A-Za-z0-9\-]*)(?:\([a-zA-Z0-9]+\))?", re.I)


def extract_other_section_refs(pid, target_id, target_citation, explanation, passage_text):
    """Return (claim_refs, passage_refs), each an ordered deduplicated list of ('cfr'|'usc', title, section)."""
    claim_refs, passage_refs = [], []
    seen = set()

    # Determine self key
    self_key = None
    cur_kind, cur_title = None, None
    mc = re.match(r"/us/cfr/t([^/]+)/s([^/]+)", pid or "")
    mu = re.match(r"/us/usc/t([^/]+)/s([^/]+)", pid or "")
    mcp = re.match(r"/us/cfr/t([^/]+)/p([^/]+)", pid or "")
    if mc:
        cur_kind, cur_title = "cfr", mc.group(1)
        self_key = ("cfr", mc.group(1), mc.group(2))
    elif mcp:
        cur_kind, cur_title = "cfr", mcp.group(1)
    elif mu:
        cur_kind, cur_title = "usc", mu.group(1)
        self_key = ("usc", mu.group(1), norm_id(mu.group(2)))

    def add(dest, kind, title, sec):
        sec = norm_id(sec.rstrip(".,;:"))
        sec = re.sub(r"\(.*$", "", sec)
        if not sec or not title:
            return
        k = (kind, str(title), sec)
        if k == self_key or k in seen:
            return
        seen.add(k)
        dest.append(k)

    # 1. Explicit target_id
    if isinstance(target_id, str) and target_id:
        m = re.match(r"/us/(cfr|usc)/t([^/]+)/s([^/]+)", target_id)
        if m:
            add(claim_refs, m.group(1), m.group(2), m.group(3))

    # 2. Target citation + Lexifina explanation (high priority)
    claim_blob = f"{target_citation or ''} {explanation or ''}"
    for m in CFR_FULL_RE.finditer(claim_blob):
        add(claim_refs, "cfr", m.group(1), m.group(2))
    for m in USC_FULL_RE.finditer(claim_blob):
        add(claim_refs, "usc", m.group(1), m.group(2))
    if cur_kind == "cfr" and cur_title:
        for m in CFR_LOCAL_RE.finditer(claim_blob):
            add(claim_refs, "cfr", cur_title, m.group(1))
    elif cur_kind == "usc" and cur_title:
        for m in USC_LOCAL_RE.finditer(claim_blob):
            add(claim_refs, "usc", cur_title, m.group(1))
        for m in USC_SEC_RE.finditer(claim_blob):
            add(claim_refs, "usc", cur_title, m.group(1))

    # 3. Faulted passage itself (secondary priority)
    if passage_text:
        for m in CFR_FULL_RE.finditer(passage_text):
            add(passage_refs, "cfr", m.group(1), m.group(2))
        for m in USC_FULL_RE.finditer(passage_text):
            add(passage_refs, "usc", m.group(1), m.group(2))
        if cur_kind == "cfr" and cur_title:
            for m in CFR_LOCAL_RE.finditer(passage_text):
                add(passage_refs, "cfr", cur_title, m.group(1))
        elif cur_kind == "usc" and cur_title:
            for m in USC_LOCAL_RE.finditer(passage_text):
                add(passage_refs, "usc", cur_title, m.group(1))

    return claim_refs, passage_refs


# ---------------------------------------------------------------------------
# Effective date / scope / controlling-rule sentence extractor
# ---------------------------------------------------------------------------

def extract_matching_sentences(text, must_mention=None, max_chars=2500):
    """Extract verbatim lines/sentences matching RULE_SENTENCE_RE (exact substrings of `text`)."""
    if not text:
        return []
    hits = []
    used = 0
    for line in text.splitlines():
        ls = line.strip()
        if not ls or len(ls) < 20:
            continue
        if must_mention and must_mention not in ls:
            continue
        if RULE_SENTENCE_RE.search(ls):
            # If the line is very long (>800 chars), split into exact sentence substrings
            if len(ls) > 800:
                # Split on sentence boundaries while keeping exact substrings of ls
                for sm in re.finditer(r"[^.?!\n]+[.?!](?=\s|$)|[^.?!\n]+$", ls):
                    sent = sm.group(0).strip()
                    if len(sent) >= 20 and RULE_SENTENCE_RE.search(sent):
                        if must_mention and must_mention not in sent:
                            continue
                        if sent in text and used + len(sent) <= max_chars:
                            hits.append(sent)
                            used += len(sent)
            else:
                if ls in text and used + len(ls) <= max_chars:
                    hits.append(ls)
                    used += len(ls)
        if used >= max_chars:
            break
    return hits


def format_law_block(source_tag, citation_label, text, role=None):
    """Wrap exact verbatim source text in a machine-checkable law fence."""
    attrs = f'source="{source_tag}" citation="{citation_label}"'
    if role:
        attrs += f' role="{role}"'
    # Guard against any quadruple backticks in text (none expected, check anyway)
    fence = "````"
    return f"{fence}law {attrs}\n{text.strip()}\n{fence}"


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Load authoritative IDs from out/part2_merged.parquet (ONLY source_id, zero verdicts!)
    merged_ids = pd.read_parquet(ROOT / "out/part2_merged.parquet", columns=["source_id"])["source_id"].tolist()
    assert len(merged_ids) == 1516 and len(set(merged_ids)) == 1516, "Expected 1516 unique IDs"

    # Load Lexifina claims & citations from logical.csv (ONLY non-verdict claim columns)
    logic = pd.read_csv(
        ROOT / "data/raw/repos/lean-us-law/results/logical.csv",
        usecols=["id", "citation", "provision_id", "words", "target_citation", "target_id", "explanation"],
    )
    assert set(logic["id"]) == set(merged_ids), "ID mismatch between logical.csv and part2_merged.parquet"
    logic = logic.set_index("id")

    # Deterministic shuffled order
    ordered_ids = sorted(
        merged_ids,
        key=lambda x: hashlib.sha256((SEED + ":" + x).encode()).hexdigest(),
    )

    print("Loading eCFR and USC indexes...")
    cfr_secs = pd.read_parquet(
        ROOT / "data/work/ecfr_sections.parquet",
        columns=["identifier", "title", "part", "section", "type", "heading", "reserved", "text", "auth", "source"],
    )
    cfr_parts = pd.read_parquet(
        ROOT / "data/work/ecfr_parts.parquet",
        columns=["title", "part", "heading", "auth", "source", "reserved"],
    )
    usc_notes = pd.read_parquet(
        ROOT / "data/work/usc_notes.parquet",
        columns=["section", "topic", "role", "heading", "text"],
    )

    # Index CFR by (title, section), by identifier, and by (title, part)
    cfr_by_ts = {}
    cfr_by_part = defaultdict(list)
    for r in cfr_secs.itertuples():
        key = (str(r.title), str(r.section))
        # prefer non-reserved / longer text if duplicate key exists
        if key not in cfr_by_ts or (len(r.text or "") > len(cfr_by_ts[key].text or "")):
            cfr_by_ts[key] = r
        cfr_by_part[(str(r.title), str(r.part))].append(r)

    cfr_part_meta = {}
    for r in cfr_parts.itertuples():
        cfr_part_meta[(str(r.title), str(r.part))] = r

    # Index USC notes by normalized section identifier
    notes_by_sec = defaultdict(list)
    for r in usc_notes.itertuples():
        nid = norm_id(str(r.section or ""))
        notes_by_sec[nid].append(r)

    # Pre-normalize USC notes text ONLY for searching /us/pl/ and /us/pres/ notes
    # Build a small lookup helper on demand
    notes_norm_cache = None

    def search_usc_note_by_words(words_str):
        nonlocal notes_norm_cache
        if notes_norm_cache is None:
            notes_norm_cache = [
                (norm_search(r.text or ""), r) for r in usc_notes.itertuples() if r.text
            ]
        w = norm_search(strip_word_prefix(words_str))
        if len(w) < 12:
            return None
        for cut in (len(w), 90, 60, 45):
            if cut > len(w):
                continue
            k = w[:cut]
            if len(k) < min(len(w), 35):
                break
            for nt, r in notes_norm_cache:
                if k in nt:
                    return r
        return None

    usc_loader = USCLoader()

    # Load reserved/removed eCFR XML headings directly for the 2 known missing CFR parts/sections
    def lookup_ecfr_xml_placeholder(title_str, sec_str, part_str=None):
        xml_path = ROOT / "data/raw/ecfr" / f"title-{title_str}.xml"
        if not xml_path.exists():
            return None, None
        tree = etree.parse(str(xml_path), etree.XMLParser(huge_tree=True, recover=True))
        root = tree.getroot()
        # Check DIV8 ranges like "742.9-742.10"
        for el in root.iter("DIV8"):
            n = (el.get("N") or "").replace("§", "").strip()
            head_el = el.find("HEAD")
            head = re.sub(r"\s+", " ", "".join(head_el.itertext())).strip() if head_el is not None else ""
            if n == sec_str or (sec_str and sec_str in n) or (sec_str and sec_str in head):
                return head, f"eCFR title-{title_str}.xml DIV8 N={n} (2026-12-11)"
        # Check DIV5 part ranges like "1302-1306"
        pnum = part_str or (sec_str.split(".")[0] if sec_str and "." in sec_str else None)
        if pnum and pnum.isdigit():
            pi = int(pnum)
            for el in root.iter("DIV5"):
                n = (el.get("N") or "").strip()
                m = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", n)
                if m and int(m.group(1)) <= pi <= int(m.group(2)):
                    head_el = el.find("HEAD")
                    head = re.sub(r"\s+", " ", "".join(head_el.itertext())).strip() if head_el is not None else ""
                    return head, f"eCFR title-{title_str}.xml DIV5 N={n} (2026-12-11)"
        return None, None

    # Helper to render an "other section" block
    def fetch_other_section(kind, title, sec, claim_blob, max_len=6000):
        if kind == "cfr":
            row = cfr_by_ts.get((title, sec))
            if row is None:
                ph, psrc = lookup_ecfr_xml_placeholder(title, sec)
                if ph:
                    return format_law_block(psrc, f"{title} CFR {sec}", ph, role="referenced_section")
                return None
            full = (row.heading + "\n" + (row.text or "")).strip() if row.heading else (row.text or "")
            if not full:
                return None
            if len(full) > max_len:
                excerpt, _ = excerpt_long_text(full, "", claim_blob, f"{title} CFR {sec}", max_whole=max_len, target_budget=max_len)
            else:
                excerpt = full
            return format_law_block(
                f"eCFR {row.identifier} (2026-12-11)",
                f"{title} CFR {sec}",
                excerpt,
                role="referenced_section",
            )
        elif kind == "usc":
            s = usc_loader.get_section(title, sec)
            if s is None:
                return None
            full = s["text"]
            if not full:
                full = f"{s['heading']} [{s['status']}]".strip()
            if len(full) > max_len:
                excerpt, _ = excerpt_long_text(full, "", claim_blob, f"{title} U.S.C. {sec}", max_whole=max_len, target_budget=max_len)
            else:
                excerpt = full
            return format_law_block(
                f"US Code {s['nid']} (release point 119-154)",
                f"{title} U.S.C. {sec}",
                excerpt,
                role="referenced_section",
            )
        return None

    # Build all 1,516 items
    rendered_items = []
    manifest_items = []
    not_found_in_current_law = []
    stats = defaultdict(int)

    for idx, iid in enumerate(ordered_ids, 1):
        r = logic.loc[iid]
        citation = str(r["citation"])
        pid = str(r["provision_id"] or "")
        explanation = str(r["explanation"] or "").strip()
        words = str(r["words"]) if pd.notna(r["words"]) else ""
        target_cit = str(r["target_citation"]) if pd.notna(r["target_citation"]) else ""
        target_id = str(r["target_id"]) if pd.notna(r["target_id"]) else ""

        primary_blocks = []
        other_blocks = []
        rule_blocks = []
        primary_full_text = ""
        primary_source = ""
        is_not_found_current = False
        not_found_reason = ""
        excerpted = False
        cur_cfr_tp = None  # (title, part)
        cur_cfr_sec = None
        cur_usc_sec = None

        # ---------------- 1. PRIMARY LAW TEXT ----------------
        mc = re.match(r"/us/cfr/t([^/]+)/s([^/]+)", pid)
        mu = re.match(r"/us/usc/t([^/]+)/s([^/]+)", pid)

        if mc:
            t, s = mc.group(1), mc.group(2)
            cur_cfr_sec = s
            row = cfr_by_ts.get((t, s))
            if row is not None:
                cur_cfr_tp = (str(row.title), str(row.part))
                primary_full_text = row.text or ""
                primary_source = f"eCFR {row.identifier} (2026-12-11)"
                if row.reserved or not primary_full_text.strip():
                    is_not_found_current = True
                    not_found_reason = f"Reserved/empty in pinned eCFR (2026-12-11): {row.heading}"
                    primary_blocks.append(format_law_block(primary_source, f"{t} CFR {s}", row.heading))
                else:
                    body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
                    # Include heading verbatim above body (or inside heading block)
                    full_with_head = (row.heading + "\n" + body_out) if row.heading else body_out
                    primary_blocks.append(format_law_block(primary_source, f"{t} CFR {s}", full_with_head))
                if row.auth:
                    rule_blocks.append(format_law_block(primary_source, f"{t} CFR {s} (Authority)", row.auth, role="section_auth"))
                if row.source:
                    rule_blocks.append(format_law_block(primary_source, f"{t} CFR {s} (Source/Citation)", row.source, role="section_source"))
            else:
                ph, psrc = lookup_ecfr_xml_placeholder(t, s)
                is_not_found_current = True
                not_found_reason = f"Section not present in pinned eCFR (2026-12-11): {ph or 'removed/reserved'}"
                if ph:
                    primary_source = psrc
                    primary_full_text = ph
                    primary_blocks.append(format_law_block(psrc, f"{t} CFR {s}", ph))
                else:
                    raise RuntimeError(f"Unresolved CFR section with no XML placeholder: {iid} {citation} {pid}")
                # Still capture part metadata if part exists
                pguess = s.split(".")[0] if "." in s else ""
                if (t, pguess) in cfr_part_meta:
                    cur_cfr_tp = (t, pguess)

        elif pid.startswith("/us/cfr/"):
            # Appendix / Supplement / Table in a CFR part
            mm = re.match(r"(\d+)\s+CFR\s+part\s+([^,\s]+),?\s*(.*)", citation, re.I)
            if not mm:
                raise RuntimeError(f"Cannot parse CFR appendix citation: {iid} {citation}")
            t, part_no, rest = mm.group(1), mm.group(2).rstrip(","), mm.group(3)
            cur_cfr_tp = (t, part_no)
            cand = [x for x in cfr_by_part.get((t, part_no), []) if x.type == "DIV9"]
            chosen = None
            rest_clean = re.sub(r",\s*(paragraph|table|section|part)\b.*$", "", rest, flags=re.I).strip()
            def app_norm(s):
                s = norm_search(s)
                s = re.sub(r"[^a-z0-9]+", " ", s).strip()
                return s
            rn = app_norm(rest_clean)
            # 1. Match heading/section prefix cleanly (e.g. "appendix a 8 to part 60", "appendix b to subpart y of part 431")
            head_matches = []
            for c in cand:
                hn = app_norm(c.heading or "")
                sn = app_norm(c.section or "")
                if rn and (sn == rn or hn.startswith(rn + " ") or hn == rn or sn.startswith(rn + " ")):
                    head_matches.append(c)
            if len(head_matches) == 1:
                chosen = head_matches[0]
            elif len(head_matches) > 1:
                # disambiguate multiple heading matches by strong words match
                for c in head_matches:
                    if words and find_offset_fuzzy(c.text or "", words, require_strong=True) >= 0:
                        chosen = c
                        break
                if chosen is None:
                    chosen = head_matches[0]
            # 2. Fallback: strong words match across DIV9 candidates in the part
            if chosen is None:
                for c in cand:
                    if words and find_offset_fuzzy(c.text or "", words, require_strong=True) >= 0:
                        chosen = c
                        break
            # 3. Fallback: substring heading match
            if chosen is None:
                for c in cand:
                    if rn and rn in app_norm(c.heading or ""):
                        chosen = c
                        break
            if chosen is None and len(cand) == 1:
                chosen = cand[0]
            if chosen is None:
                raise RuntimeError(f"Cannot locate CFR DIV9 appendix: {iid} {citation} (candidates={len(cand)})")
            primary_source = f"eCFR {chosen.identifier} (2026-12-11)"
            primary_full_text = chosen.text or ""
            if chosen.reserved or not primary_full_text.strip():
                is_not_found_current = True
                not_found_reason = f"Reserved/empty in pinned eCFR (2026-12-11): {chosen.heading}"
                primary_blocks.append(format_law_block(primary_source, chosen.heading, chosen.heading))
            else:
                body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
                full_with_head = (chosen.heading + "\n" + body_out) if chosen.heading else body_out
                primary_blocks.append(format_law_block(primary_source, f"{t} CFR part {part_no} ({chosen.section})", full_with_head))
            if chosen.source:
                rule_blocks.append(format_law_block(primary_source, f"{t} CFR part {part_no} ({chosen.section} Source)", chosen.source, role="section_source"))

        elif mu:
            t, s = mu.group(1), norm_id(mu.group(2))
            sec_obj = usc_loader.get_section(t, s)
            if sec_obj is None:
                raise RuntimeError(f"Missing USC section in XML: {iid} {citation} {pid}")
            cur_usc_sec = sec_obj
            primary_source = f"US Code {sec_obj['nid']} (release point 119-154)"
            primary_full_text = sec_obj["text"]
            body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
            primary_blocks.append(format_law_block(primary_source, f"{t} U.S.C. {s}", body_out))
            # Footnotes (OLRC)
            if sec_obj["footnotes"]:
                fn_text = "\n".join(sec_obj["footnotes"])
                primary_blocks.append(format_law_block(primary_source, f"{t} U.S.C. {s} (OLRC Footnotes)", fn_text, role="olrc_footnotes"))
            # Source credit + positive law metadata
            pl_info = usc_loader.positive_law_info(t)
            if sec_obj["source_credit"]:
                rule_blocks.append(format_law_block(primary_source, f"{t} U.S.C. {s} (Source Credit)", sec_obj["source_credit"], role="source_credit"))
            if pl_info.get("positive_law"):
                rule_blocks.append(
                    f"- **Title positive-law status (OLRC XML metadata):** Title {t} `is-positive-law={pl_info['positive_law']}`"
                )

        elif pid.startswith("/us/pl/"):
            mm = re.match(r"/us/pl/(\d+)/(\d+)", pid)
            cong, pnum = mm.group(1), mm.group(2)
            # First check if this is an OLRC-codified statutory note containing the exact quoted words
            # (especially when words contain OLRC editorial brackets or reflect later amendments)
            plaw_loaded = load_plaw_text(cong, pnum)
            used_plaw = False
            if plaw_loaded is not None and not (words and "[" in words):
                full_plaw, fname = plaw_loaded
                sec_txt, woff = extract_plaw_section(full_plaw, citation, words, pid)
                if woff >= 0:
                    primary_source = f"Public Law {cong}-{pnum} ({fname})"
                    primary_full_text = sec_txt
                    body_out, excerpted = excerpt_long_text(sec_txt, words, explanation, citation)
                    primary_blocks.append(format_law_block(primary_source, f"Pub. L. {cong}-{pnum}", body_out))
                    used_plaw = True
            if not used_plaw:
                note_row = search_usc_note_by_words(words)
                if note_row is not None:
                    primary_source = f"US Code note under {norm_id(note_row.section)} (release point 119-154)"
                    primary_full_text = note_row.text
                    body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
                    primary_blocks.append(format_law_block(primary_source, f"{citation} (codified note under {norm_id(note_row.section)})", body_out))
                elif plaw_loaded is not None:
                    full_plaw, fname = plaw_loaded
                    sec_txt, woff = extract_plaw_section(full_plaw, citation, words, pid)
                    if woff >= 0:
                        primary_source = f"Public Law {cong}-{pnum} ({fname})"
                        primary_full_text = sec_txt
                        body_out, excerpted = excerpt_long_text(sec_txt, words, explanation, citation)
                        primary_blocks.append(format_law_block(primary_source, f"Pub. L. {cong}-{pnum}", body_out))
                    else:
                        raise RuntimeError(f"Cannot locate Public Law text in PLAW HTML or USC notes: {iid} {citation} {pid}")
                else:
                    raise RuntimeError(f"Cannot locate Public Law text in PLAW HTML or USC notes: {iid} {citation} {pid}")

        elif pid.startswith("/us/pres/"):
            mm = re.search(r"Proclamation\s+(\d+)", citation)
            if mm:
                fp = ROOT / "data/raw/fr" / f"proclamation-{mm.group(1)}.txt"
                if not fp.exists():
                    raise RuntimeError(f"Missing Proclamation text: {fp}")
                primary_full_text = fp.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\x00", "")
                primary_source = f"Federal Register file {fp.name}"
                body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
                primary_blocks.append(format_law_block(primary_source, f"Proclamation {mm.group(1)}", body_out))
            else:
                note_row = search_usc_note_by_words(words)
                if note_row is None:
                    raise RuntimeError(f"Cannot locate Presidential doc in USC notes: {iid} {citation} {pid}")
                primary_source = f"US Code note under {norm_id(note_row.section)} (release point 119-154)"
                primary_full_text = note_row.text
                body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
                primary_blocks.append(format_law_block(primary_source, citation, body_out))

        elif pid.startswith("/us/fr/"):
            mm = re.match(r"/us/fr/\d+/([^/]+)", pid)
            fp = ROOT / "data/raw/fr" / f"{mm.group(1)}.txt"
            if not fp.exists():
                raise RuntimeError(f"Missing FR text: {fp}")
            primary_full_text = fp.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\x00", "")
            primary_source = f"Federal Register file {fp.name}"
            body_out, excerpted = excerpt_long_text(primary_full_text, words, explanation, citation)
            primary_blocks.append(format_law_block(primary_source, f"FR Doc. {mm.group(1)}", body_out))

        else:
            raise RuntimeError(f"Unknown provision_id scheme: {iid} {pid}")

        # Verify quoted words are in primary_blocks unless marked not_found_in_current_law
        if not is_not_found_current and words:
            joined_primary = "\n".join(primary_blocks)
            if find_offset_fuzzy(joined_primary, words) < 0:
                # Could the words be in the full text outside our excerpt? Force-include a window!
                pos_full = find_offset_fuzzy(primary_full_text, words)
                if pos_full >= 0:
                    a, b = snap_interval(primary_full_text, pos_full - 2500, pos_full + 4000)
                    extra = primary_full_text[a:b].strip("\n")
                    primary_blocks.append(format_law_block(primary_source, f"{citation} (faulted passage window)", extra, role="faulted_passage"))
                else:
                    # Words truly not in the current official text! Record it explicitly for check_packets.py
                    is_not_found_current = True
                    not_found_reason = f"Quoted words not found in current pinned source ({primary_source})"

        # ---------------- 2. OTHER REFERENCED SECTIONS ----------------
        # Extract passage around faulted words (for scanning passage-level section refs)
        wpos = find_offset_fuzzy(primary_full_text, words) if primary_full_text else -1
        if primary_full_text:
            if len(primary_full_text) <= 4000:
                passage_for_refs = primary_full_text
            elif wpos >= 0:
                passage_for_refs = primary_full_text[max(0, wpos - 1200): min(len(primary_full_text), wpos + 1800)]
            else:
                passage_for_refs = primary_full_text[:3000]
        else:
            passage_for_refs = ""

        claim_refs, passage_refs = extract_other_section_refs(pid, target_id, target_cit, explanation, passage_for_refs)
        claim_blob = f"{target_cit} {explanation}"
        for kind, rt, rs in claim_refs[:5]:
            blk = fetch_other_section(kind, rt, rs, claim_blob, max_len=6000)
            if blk:
                other_blocks.append(blk)
        for kind, rt, rs in passage_refs[:3]:
            blk = fetch_other_section(kind, rt, rs, claim_blob, max_len=3500)
            if blk:
                other_blocks.append(blk)

        # ---------------- 3. EFFECTIVE DATES, SCOPE, CONTROLLING-RULE SENTENCES ----------------
        # (a) If primary section was excerpted (>20k), add any matching sentences from the primary section not already shown
        if excerpted and primary_full_text:
            shown_so_far = "\n".join(primary_blocks)
            sec_sents = [s for s in extract_matching_sentences(primary_full_text, max_chars=2500) if s not in shown_so_far]
            if sec_sents:
                rule_blocks.append(
                    format_law_block(primary_source, f"{citation} (additional effective-date/scope/priority sentences)", "\n".join(sec_sents), role="scope_effective_priority")
                )

        # (b) CFR part-level metadata + scope / effective-date / controlling-rule sentences across the part
        if cur_cfr_tp is not None:
            pt, pp = cur_cfr_tp
            pmeta = cfr_part_meta.get((pt, pp))
            if pmeta is not None:
                part_src = f"eCFR part {pt} CFR part {pp} (2026-12-11)"
                meta_lines = []
                if pmeta.heading:
                    meta_lines.append(pmeta.heading)
                if pmeta.auth:
                    meta_lines.append(pmeta.auth)
                if pmeta.source:
                    meta_lines.append(pmeta.source)
                if meta_lines:
                    rule_blocks.append(format_law_block(part_src, f"{pt} CFR part {pp} (Part Metadata)", "\n".join(meta_lines), role="part_metadata"))

            # Scan other sections in the same CFR part
            part_secs = cfr_by_part.get((pt, pp), [])
            # Priority 1: sections in the part that mention this section number
            # Priority 2: sections in the part whose heading matches SCOPE_HEADING_RE (scope, applicability, effective date, general, conflicts, definitions)
            part_budget = 1600
            used_part = 0
            seen_part_secs = set()
            if cur_cfr_sec:
                seen_part_secs.add(cur_cfr_sec)

            # Priority 1: explicit mentions of current section number in sibling sections
            if cur_cfr_sec:
                for psec in part_secs:
                    if psec.section in seen_part_secs or not psec.text:
                        continue
                    if cur_cfr_sec in psec.text:
                        sents = extract_matching_sentences(psec.text, must_mention=cur_cfr_sec, max_chars=1000)
                        if sents and used_part + sum(len(x) for x in sents) <= part_budget:
                            rule_blocks.append(
                                format_law_block(
                                    f"eCFR {psec.identifier} (2026-12-11)",
                                    f"{pt} CFR {psec.section} ({psec.heading[:80]})",
                                    "\n".join(sents),
                                    role="part_scope_effective_priority",
                                )
                            )
                            used_part += sum(len(x) for x in sents)
                            seen_part_secs.add(psec.section)

            # Priority 2: scope / applicability / effective date / conflict / general sections in the same part
            for psec in part_secs:
                if used_part >= part_budget:
                    break
                if psec.section in seen_part_secs or not psec.text:
                    continue
                if SCOPE_HEADING_RE.search(psec.heading or ""):
                    sents = extract_matching_sentences(psec.text, max_chars=min(1200, part_budget - used_part))
                    if sents:
                        rule_blocks.append(
                            format_law_block(
                                f"eCFR {psec.identifier} (2026-12-11)",
                                f"{pt} CFR {psec.section} ({psec.heading[:80]})",
                                "\n".join(sents),
                                role="part_scope_effective_priority",
                            )
                        )
                        used_part += sum(len(x) for x in sents)
                        seen_part_secs.add(psec.section)

        # (c) USC section notes & parent chapter/subchapter notes (effective dates, applicability, codification, transfer of functions, etc.)
        if cur_usc_sec is not None:
            sec_nid = cur_usc_sec["nid"]
            important_topics = {
                "effectiveDate", "codification", "transferOfFunctions",
                "referencesInText", "construction", "savings", "repeals",
                "terminationDate", "miscellaneous",
            }
            important_head_re = re.compile(
                r"effective|applicab|terminat|sunset|codification|transfer of functions|"
                r"references in text|savings|construction|prior provisions|repeal|amendment",
                re.I,
            )
            note_budget = 2500
            used_notes = 0
            # Check section notes first, then ancestor notes (subchapter/chapter)
            note_sources = [(sec_nid, notes_by_sec.get(sec_nid, []))]
            for aid in cur_usc_sec["ancestors"][:2]:
                note_sources.append((aid, notes_by_sec.get(aid, [])))

            for n_owner, nlist in note_sources:
                for nr in nlist:
                    if used_notes >= note_budget:
                        break
                    if not nr.text:
                        continue
                    is_key = (nr.topic in important_topics) or bool(important_head_re.search(nr.heading or ""))
                    if not is_key:
                        continue
                    # For giant "Amendments" notes, keep only matching sentences (effective date/priority/redesignation)
                    if (nr.heading or "").lower().startswith("amendment") and len(nr.text) > 1200:
                        sents = extract_matching_sentences(nr.text, max_chars=min(1200, note_budget - used_notes))
                        if not sents:
                            continue
                        ntxt = "\n".join(sents)
                    else:
                        if len(nr.text) <= min(1600, note_budget - used_notes):
                            ntxt = nr.text
                        else:
                            sents = extract_matching_sentences(nr.text, max_chars=min(1400, note_budget - used_notes))
                            ntxt = "\n".join(sents) if sents else nr.text[: min(1200, note_budget - used_notes)]
                    if ntxt.strip():
                        rule_blocks.append(
                            format_law_block(
                                f"US Code note under {n_owner} (release point 119-154)",
                                f"Note under {n_owner}: {nr.heading or nr.topic or 'Statutory Note'}",
                                ntxt,
                                role="usc_note",
                            )
                        )
                        used_notes += len(ntxt)

        # Track stats
        stats["total"] += 1
        if excerpted:
            stats["excerpted_over_20k"] += 1
        if other_blocks:
            stats["has_other_sections"] += 1
        if rule_blocks:
            stats["has_rule_sentences"] += 1
        if is_not_found_current:
            stats["not_found_in_current_law"] += 1
            not_found_in_current_law.append({
                "id": iid,
                "citation": citation,
                "provision_id": pid,
                "reason": not_found_reason,
            })

        # Format the item markdown
        lines = [
            f"## Item {idx} — `{iid}`",
            "",
            f"- **ID:** `{iid}`",
            f"- **Citation:** {citation}",
            f"- **Claim:** {explanation}",
        ]
        if words:
            lines.append(f"- **Quoted words in claim:** {words}")
        if target_cit:
            lines.append(f"- **Other cited provision in claim:** {target_cit}")
        lines += ["", "### Primary law text", ""] + primary_blocks

        if other_blocks:
            lines += ["", "### Other referenced sections", ""]
            for ob in other_blocks:
                lines += [ob, ""]

        if rule_blocks:
            lines += ["", "### Effective dates, scope, and controlling-rule provisions (section and part)", ""]
            for rb in rule_blocks:
                lines += [rb, ""]

        lines.append("---")
        rendered_items.append((iid, "\n".join(lines).strip() + "\n"))
        manifest_items.append({
            "index": idx,
            "id": iid,
            "packet_file": f"packet_{(idx - 1) // ITEMS_PER_FILE + 1:02d}.md",
            "citation": citation,
            "provision_id": pid,
            "primary_source": primary_source,
            "excerpted": excerpted,
            "not_found_in_current_law": is_not_found_current,
            "not_found_reason": not_found_reason,
        })

    # Write packet files (20 items per file -> 76 files)
    for old in OUT_DIR.glob("packet_*.md"):
        old.unlink()

    num_files = (len(rendered_items) + ITEMS_PER_FILE - 1) // ITEMS_PER_FILE
    file_sizes = []
    for fidx in range(num_files):
        chunk = rendered_items[fidx * ITEMS_PER_FILE: (fidx + 1) * ITEMS_PER_FILE]
        fname = f"packet_{fidx + 1:02d}.md"
        header = (
            f"# Contradiction Review Packet {fidx + 1:02d} of {num_files:02d}\n\n"
            f"Contains {len(chunk)} items (items {fidx * ITEMS_PER_FILE + 1}–{fidx * ITEMS_PER_FILE + len(chunk)} of {len(rendered_items)}).\n\n"
            "---\n\n"
        )
        content = header + "\n\n".join(text for _, text in chunk)
        (OUT_DIR / fname).write_text(content, encoding="utf-8")
        file_sizes.append(len(content))

    manifest = {
        "seed": SEED,
        "total_items": len(rendered_items),
        "items_per_file": ITEMS_PER_FILE,
        "num_files": num_files,
        "not_found_in_current_law": not_found_in_current_law,
        "items": manifest_items,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("Build complete!")
    print("Stats:", dict(stats))
    print(f"Packet files: {num_files}, size min={min(file_sizes):,}, median={sorted(file_sizes)[len(file_sizes)//2]:,}, max={max(file_sizes):,} chars")
    print(f"Not found in current law ({len(not_found_in_current_law)}):")
    for nf in not_found_in_current_law:
        print(" ", nf)


if __name__ == "__main__":
    main()
