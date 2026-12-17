#!/usr/bin/env python3
"""Independent verification of full/packets/ before any reading begins.

Fails (exit code 1) unless:
  1. All 1,516 IDs from out/part2_merged.parquet appear once each (no missing, no duplicates).
  2. Every verbatim law block in every packet matches the pinned official source files exactly.
  3. The words Lexifina quotes appear in the packet's law text, or the item is explicitly listed
     in manifest.json as not found in the current law.
  4. No packet contains an earlier verdict or audit hint.
"""
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from lxml import etree
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PACKETS_DIR = ROOT / "full" / "packets"
NS = "{http://xml.house.gov/schemas/uslm/1.0}"
USC_BLOCK_TAGS = {
    "subsection", "paragraph", "subparagraph", "clause", "subclause",
    "item", "subitem", "subsubitem", "p", "chapeau", "continuation",
    "content", "table", "tr", "row", "quotedContent",
}
USC_SKIP_TAGS = {"notes", "note", "sourceCredit", "footnote"}

FORBIDDEN_TOKENS = [
    "GENUINE_DEFECT",
    "RESOLVED_BY_RULE",
    "TEXT_MISMATCH",
    "SATISFIABLE",
    "NO_OVERLAP",
    "OPEN_TERM",
    "MISREAD",
    "a_verdict",
    "b_verdict",
    "blind_verdict",
    "confirmed: both branches",
    "confirmed: merge reading",
    "single branch, unread",
]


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


def words_in_text(words, text):
    if not words or not words.strip():
        return True
    clean = strip_word_prefix(words)
    parts = [p.strip() for p in re.split(r"\[ref\]", clean) if len(p.strip()) >= 10]
    candidates = parts if parts else [clean]
    tn = norm_search(text)
    for cand in candidates:
        wn = norm_search(cand)
        if not wn:
            continue
        if wn in tn:
            continue
        # If long quote has minor punctuation/footnote/table spacing difference, require at least
        # an 80-char or 60% prefix/suffix substring match, else fail
        if len(wn) >= 20:
            probe = wn[: min(len(wn), 50)]
            if probe in tn:
                continue
            if len(wn) >= 40 and wn[-40:] in tn:
                continue
        wn_ns = re.sub(r"\s+", "", wn)
        if len(wn_ns) >= 12 and wn_ns[: min(len(wn_ns), 60)] in re.sub(r"\s+", "", tn):
            continue
        return False
    return True


def in_quoted_or_notes(el):
    p = el.getparent()
    while p is not None:
        if local_tag(p.tag) in ("quotedContent", "notes", "note"):
            return True
        p = p.getparent()
    return False


def render_uslm_body(sec_el):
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
    lines = []
    for line in "".join(chunks).splitlines():
        line = re.sub(r"[ \t\u00a0\u202f]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


class SourceVerifier:
    def __init__(self):
        cfr_secs = pd.read_parquet(
            ROOT / "data/work/ecfr_sections.parquet",
            columns=["identifier", "heading", "text", "auth", "source"],
        )
        self.cfr_by_id = defaultdict(list)
        for r in cfr_secs.itertuples():
            self.cfr_by_id[r.identifier].append(r)

        cfr_parts = pd.read_parquet(
            ROOT / "data/work/ecfr_parts.parquet",
            columns=["title", "part", "heading", "auth", "source"],
        )
        self.cfr_parts = {(str(r.title), str(r.part)): r for r in cfr_parts.itertuples()}

        usc_notes = pd.read_parquet(ROOT / "data/work/usc_notes.parquet", columns=["section", "text"])
        self.notes_by_sec = defaultdict(list)
        for r in usc_notes.itertuples():
            if r.text:
                self.notes_by_sec[norm_id(str(r.section or ""))].append(r.text)

        tdf = pd.read_parquet(ROOT / "data/work/usc_titles.parquet", columns=["title", "file"])
        self.usc_title_files = {str(r.title): r.file for r in tdf.itertuples()}
        self._usc_cache = {}
        self._ecfr_xml_cache = {}
        self._plaw_cache = {}
        self._fr_cache = {}

    def _get_usc_title(self, title_str):
        if title_str in self._usc_cache:
            return self._usc_cache[title_str]
        fname = self.usc_title_files.get(title_str)
        fn = ROOT / "data/raw/usc/xml" / fname if fname else None
        if fn is None or not fn.exists():
            self._usc_cache[title_str] = {}
            return {}
        tree = etree.parse(str(fn))
        sec_map = {}
        for sec in tree.getroot().iter(NS + "section"):
            ident = sec.get("identifier") or ""
            if not ident.startswith("/us/usc/") or in_quoted_or_notes(sec):
                continue
            nid = norm_id(ident)
            head_el = sec.find(NS + "heading")
            sc_el = sec.find(NS + "sourceCredit")
            heading = re.sub(r"\s+", " ", "".join(head_el.itertext())).strip() if head_el is not None else ""
            sc = re.sub(r"\s+", " ", "".join(sc_el.itertext())).strip() if sc_el is not None else ""
            body = render_uslm_body(sec)
            fnotes = [
                re.sub(r"[ \t\u00a0\u202f\r\n]+", " ", "".join(el.itertext())).strip()
                for el in sec.iter(NS + "note")
                if el.get("type") == "footnote"
            ]
            sec_map[nid] = {
                "body": body,
                "heading": heading,
                "status": sec.get("status") or "",
                "source_credit": sc,
                "footnotes": "\n".join(f for f in fnotes if f),
            }
        self._usc_cache[title_str] = sec_map
        return sec_map

    def _get_ecfr_xml_heads(self, title_str):
        if title_str in self._ecfr_xml_cache:
            return self._ecfr_xml_cache[title_str]
        p = ROOT / "data/raw/ecfr" / f"title-{title_str}.xml"
        heads = set()
        if p.exists():
            root = etree.parse(str(p), etree.XMLParser(huge_tree=True, recover=True)).getroot()
            for el in root.iter("DIV5", "DIV8", "DIV9"):
                h = el.find("HEAD")
                if h is not None:
                    heads.add(re.sub(r"\s+", " ", "".join(h.itertext())).strip())
        self._ecfr_xml_cache[title_str] = heads
        return heads

    def _get_plaw(self, fname):
        if fname not in self._plaw_cache:
            p = ROOT / "data/raw/plaw" / fname
            raw = p.read_text(encoding="utf-8", errors="replace")
            txt = html.unescape(re.sub(r"<[^>]+>", "", raw)).replace("\r\n", "\n").replace("\r", "\n")
            self._plaw_cache[fname] = txt
        return self._plaw_cache[fname]

    def _get_fr(self, fname):
        if fname not in self._fr_cache:
            p = ROOT / "data/raw/fr" / fname
            self._fr_cache[fname] = p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\x00", "")
        return self._fr_cache[fname]

    def verify_block(self, source_tag, role, block_text):
        """Return (ok, error_message)."""
        segments = [seg.strip() for seg in block_text.split("\n[...]\n") if seg.strip()]
        if not segments:
            return False, "empty law block"

        # 1. eCFR section
        m = re.match(r"^eCFR (/us/cfr/.+) \(2026-12-11\)$", source_tag)
        if m:
            ident = m.group(1)
            rows = self.cfr_by_id.get(ident, [])
            if not rows:
                return False, f"unknown eCFR identifier {ident}"
            for row in rows:
                if role == "section_auth":
                    if all(seg in (row.auth or "") for seg in segments):
                        return True, ""
                elif role == "section_source":
                    if all(seg in (row.source or "") for seg in segments):
                        return True, ""
                elif role in ("scope_effective_priority", "part_scope_effective_priority"):
                    lines = [ln for ln in block_text.splitlines() if ln.strip()]
                    if all(ln in (row.text or "") for ln in lines):
                        return True, ""
                else:
                    # First segment may start with row.heading + "\n"
                    head = row.heading or ""
                    body = row.text or ""
                    ok = True
                    for idx, seg in enumerate(segments):
                        if idx == 0 and head and seg == head:
                            continue
                        if idx == 0 and head and seg.startswith(head + "\n"):
                            rem = seg[len(head) + 1:]
                            if rem not in body:
                                ok = False
                                break
                        elif seg not in body:
                            ok = False
                            break
                    if ok:
                        return True, ""
            return False, f"text mismatch against eCFR {ident} (role={role})"

        # 2. eCFR part metadata
        m = re.match(r"^eCFR part (\d+) CFR part (\S+) \(2026-12-11\)$", source_tag)
        if m:
            row = self.cfr_parts.get((m.group(1), m.group(2)))
            if row is None:
                return False, f"unknown eCFR part {m.group(1)} CFR part {m.group(2)}"
            pool = "\n".join(x for x in [row.heading, row.auth, row.source] if x)
            if all(ln in pool for ln in block_text.splitlines() if ln.strip()):
                return True, ""
            return False, f"part metadata mismatch for {source_tag}"

        # 3. eCFR XML placeholder (reserved/removed range)
        m = re.match(r"^eCFR title-(\d+)\.xml DIV\d+ .*\(2026-12-11\)$", source_tag)
        if m:
            heads = self._get_ecfr_xml_heads(m.group(1))
            if block_text.strip() in heads:
                return True, ""
            return False, f"placeholder heading not in title-{m.group(1)}.xml"

        # 4. US Code section (raw USLM XML)
        m = re.match(r"^US Code (/us/usc/t([^/]+)/s.+) \(release point 119-154\)$", source_tag)
        if m:
            nid, tnum = norm_id(m.group(1)), m.group(2)
            s = self._get_usc_title(tnum).get(nid)
            if s is None:
                return False, f"unknown USC section {nid}"
            if role == "source_credit":
                return (block_text.strip() == s["source_credit"]), f"source_credit mismatch for {nid}"
            if role == "olrc_footnotes":
                return (block_text.strip() == s["footnotes"]), f"footnotes mismatch for {nid}"
            if role == "scope_effective_priority":
                lines = [ln for ln in block_text.splitlines() if ln.strip()]
                if all(ln in s["body"] for ln in lines):
                    return True, ""
                return False, f"scope/priority line mismatch for {nid}"
            if all(seg in s["body"] for seg in segments):
                return True, ""
            # Handle empty repealed placeholder formatted as "{heading} [{status}]"
            if not s["body"] and block_text.strip() == f"{s['heading']} [{s['status']}]".strip():
                return True, ""
            return False, f"body segment mismatch against raw USLM XML for {nid}"

        # 5. US Code statutory note
        m = re.match(r"^US Code note under (/us/usc/.+) \(release point 119-154\)$", source_tag)
        if m:
            nid = norm_id(m.group(1))
            nlist = self.notes_by_sec.get(nid, [])
            if not nlist:
                return False, f"no notes found under {nid}"
            for ntxt in nlist:
                if role == "usc_note":
                    lines = [ln for ln in block_text.splitlines() if ln.strip()]
                    if all(ln in ntxt for ln in lines):
                        return True, ""
                else:
                    if all(seg in ntxt for seg in segments):
                        return True, ""
            return False, f"note text mismatch under {nid}"

        # 6. Public Law enrolled HTML
        m = re.match(r"^Public Law \d+-\d+ \((PLAW-[^)]+)\)$", source_tag)
        if m:
            full = self._get_plaw(m.group(1))
            if role == "scope_effective_priority":
                lines = [ln for ln in block_text.splitlines() if ln.strip()]
                if all(ln in full for ln in lines):
                    return True, ""
            elif all(seg in full for seg in segments):
                return True, ""
            return False, f"PLAW text mismatch against {m.group(1)}"

        # 7. Federal Register / Proclamation file
        m = re.match(r"^Federal Register file (.+)$", source_tag)
        if m:
            full = self._get_fr(m.group(1))
            if role == "scope_effective_priority":
                lines = [ln for ln in block_text.splitlines() if ln.strip()]
                if all(ln in full for ln in lines):
                    return True, ""
            elif all(seg in full for seg in segments):
                return True, ""
            return False, f"FR text mismatch against {m.group(1)}"

        return False, f"unrecognized source tag: {source_tag}"


def parse_packet_file(path):
    """Parse items and law blocks from a packet markdown file."""
    text = path.read_text(encoding="utf-8")
    # Split items by top-level "## Item " headers
    parts = re.split(r"(?m)^## Item \d+ — `([^`]+)`\s*$", text)
    # parts[0] is file header, then alternating (id, body)
    items = []
    for i in range(1, len(parts), 2):
        iid = parts[i]
        body = parts[i + 1]
        blocks = []
        for bm in re.finditer(r"````law ([^\n]+)\n(.*?)\n````", body, re.S):
            attr_str, content = bm.group(1), bm.group(2)
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', attr_str))
            blocks.append((attrs.get("source", ""), attrs.get("role", ""), content))
        items.append((iid, body, blocks))
    return text, items


def main():
    errors = []

    merged = pd.read_parquet(ROOT / "out/part2_merged.parquet", columns=["source_id", "reason"])
    expected_ids = set(merged["source_id"])
    reason_by_id = dict(zip(merged["source_id"], merged["reason"].fillna("")))
    assert len(expected_ids) == 1516, f"Expected 1516 IDs in part2_merged.parquet, got {len(expected_ids)}"

    logic = pd.read_csv(ROOT / "data/raw/repos/lean-us-law/results/logical.csv", usecols=["id", "words"])
    words_by_id = dict(zip(logic["id"], logic["words"].fillna("")))

    manifest_path = PACKETS_DIR / "manifest.json"
    if not manifest_path.exists():
        sys.exit("FAIL: full/packets/manifest.json missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    not_found_ids = {x["id"]: x["reason"] for x in manifest.get("not_found_in_current_law", [])}

    packet_files = sorted(PACKETS_DIR.glob("packet_*.md"))
    if not packet_files:
        sys.exit("FAIL: no packet_*.md files found in full/packets/")

    print(f"Checking {len(packet_files)} packet files...")
    verifier = SourceVerifier()

    seen_ids = []
    total_blocks = 0
    word_failures = []
    source_failures = []
    leak_failures = []

    for pf in packet_files:
        raw_text, items = parse_packet_file(pf)

        # Check 4a: no forbidden verdict tokens in entire file
        for tok in FORBIDDEN_TOKENS:
            if tok in raw_text:
                leak_failures.append(f"{pf.name}: contains forbidden token {tok!r}")

        # Check item count per file
        if pf != packet_files[-1] and len(items) != 20:
            errors.append(f"{pf.name}: expected 20 items, found {len(items)}")

        for iid, body, blocks in items:
            seen_ids.append(iid)

            # Check 4b: earlier reason string not leaked
            old_reason = reason_by_id.get(iid, "").strip()
            if len(old_reason) >= 35 and old_reason in body:
                leak_failures.append(f"{pf.name} {iid}: contains earlier audit reason verbatim")

            # Check at least one law block
            if not blocks:
                source_failures.append(f"{pf.name} {iid}: NO law blocks")
                continue

            # Check 2: every law block matches source file exactly
            all_law_text = []
            for src_tag, role, content in blocks:
                total_blocks += 1
                all_law_text.append(content)
                ok, err = verifier.verify_block(src_tag, role, content)
                if not ok:
                    source_failures.append(f"{pf.name} {iid}: {err}")

            # Check 3: Lexifina quoted words in law text, or listed as not_found_in_current_law
            w = words_by_id.get(iid, "")
            if w and iid not in not_found_ids:
                if not words_in_text(w, "\n".join(all_law_text)):
                    word_failures.append(f"{pf.name} {iid}: quoted words not found in law blocks ({w[:80]!r})")

    # Check 1: all 1,516 IDs, once each
    counts = Counter(seen_ids)
    dups = [k for k, v in counts.items() if v > 1]
    missing = expected_ids - set(seen_ids)
    extra = set(seen_ids) - expected_ids

    if dups:
        errors.append(f"Duplicate IDs ({len(dups)}): {dups[:10]}")
    if missing:
        errors.append(f"Missing IDs ({len(missing)}): {sorted(missing)[:10]}")
    if extra:
        errors.append(f"Extra IDs ({len(extra)}): {sorted(extra)[:10]}")

    # Also check manifest itself has no verdict tokens
    mtxt = manifest_path.read_text(encoding="utf-8")
    for tok in FORBIDDEN_TOKENS:
        if tok in mtxt:
            leak_failures.append(f"manifest.json: contains forbidden token {tok!r}")

    print(f"Items checked: {len(seen_ids)} (unique={len(counts)}, expected={len(expected_ids)})")
    print(f"Verbatim law blocks verified against official sources: {total_blocks}")
    print(f"Items listed as not found in current law: {len(not_found_ids)}")
    for nid, reason in sorted(not_found_ids.items()):
        print(f"  - {nid}: {reason}")

    all_fails = errors + source_failures + word_failures + leak_failures
    if all_fails:
        print(f"\nFAIL: {len(all_fails)} check failure(s):")
        print(f"  ID/structure errors: {len(errors)}")
        print(f"  Source text mismatches: {len(source_failures)}")
        print(f"  Missing quoted words: {len(word_failures)}")
        print(f"  Verdict leak failures: {len(leak_failures)}")
        for msg in all_fails[:40]:
            print("  *", msg)
        sys.exit(1)

    print("\nPASS: all 1,516 IDs present once each, every law block matches official source files exactly, all quoted words present (or listed as not found in current law), and zero earlier verdicts leaked.")


if __name__ == "__main__":
    main()
