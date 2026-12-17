#!/usr/bin/env python3
"""Validate full/reader1.jsonl against out/part2_merged.parquet and official law texts.

Fails (exit code 1) unless:
  1. All 1,516 IDs from out/part2_merged.parquet appear once each (no missing, repeated, or blank).
  2. Every answer has valid schema fields per full/READING_RULES.md.
  3. Every quote in an answer is an exact match to the official law text in its packet
     (which full/check_packets.py verifies matches the official source files exactly).

Pass --partial to validate only the items currently present in full/reader1.jsonl (skipping the
1,516 completeness check) while still checking duplicates, schema, and exact quotes.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PACKETS_DIR = ROOT / "full" / "packets"
READER_JSONL = ROOT / "full" / "reader1.jsonl"

VALID_REASONS = {
    "TEXT_MISMATCH",
    "MISREAD",
    "NO_OVERLAP",
    "SATISFIABLE",
    "RESOLVED_BY_RULE",
    "OPEN_TERM",
}
VALID_RULES = {f"R{i}" for i in range(1, 11)}
VALID_MAT = {"material", "cosmetic"}


def load_packet_law_texts():
    """Map item_id -> list of exact law block strings from full/packets/packet_*.md."""
    law_by_id = {}
    for pf in sorted(PACKETS_DIR.glob("packet_*.md")):
        txt = pf.read_text(encoding="utf-8")
        parts = re.split(r"(?m)^## Item \d+ — `([^`]+)`\s*$", txt)
        for i in range(1, len(parts), 2):
            iid = parts[i]
            body = parts[i + 1]
            blocks = [m.group(1) for m in re.finditer(r"````law [^\n]+\n(.*?)\n````", body, re.S)]
            law_by_id[iid] = blocks
    return law_by_id


def quote_matches_official(quote, law_blocks):
    """Exact substring match against any official law block (exact match, or single-space newline join)."""
    if not isinstance(quote, str) or not quote.strip():
        return False
    q = quote.strip()
    for blk in law_blocks:
        if q in blk:
            return True
        # Also allow exact match when a quote spans a single line break inside a verbatim block
        blk_flat = re.sub(r"\n+", " ", blk)
        q_flat = re.sub(r"\n+", " ", q)
        if q_flat in blk_flat:
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true", help="Allow fewer than 1,516 items (for in-progress checks)")
    ap.add_argument("--print-bad-ids", action="store_true", help="Print comma-separated IDs failing quote/schema checks")
    args = ap.parse_args()

    expected_ids = set(pd.read_parquet(ROOT / "out/part2_merged.parquet", columns=["source_id"])["source_id"])
    assert len(expected_ids) == 1516

    if not READER_JSONL.exists():
        sys.exit(f"FAIL: {READER_JSONL} does not exist")

    law_by_id = load_packet_law_texts()

    rows = []
    parse_errors = []
    for lineno, line in enumerate(READER_JSONL.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            parse_errors.append(f"line {lineno}: blank line")
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            parse_errors.append(f"line {lineno}: invalid JSON ({e})")
            continue
        rows.append((lineno, obj))

    seen_ids = []
    schema_errors = []
    quote_errors = []
    bad_ids = []

    for lineno, obj in rows:
        iid = str(obj.get("id") or "").strip()
        if not iid:
            schema_errors.append(f"line {lineno}: blank id")
            continue
        seen_ids.append(iid)
        if iid not in expected_ids:
            schema_errors.append(f"line {lineno} ({iid}): unknown id not in part2_merged.parquet")
            continue

        ans = obj.get("answer")
        rc = obj.get("reason_code")
        rule = obj.get("rule_code")
        mat = obj.get("materiality")
        spent = obj.get("spent")
        quote = obj.get("quote")
        why = obj.get("why")
        who = obj.get("who_it_hurts")

        item_ok = True
        if ans not in ("falls", "stands"):
            schema_errors.append(f"{iid}: invalid answer {ans!r}")
            item_ok = False
        if ans == "falls":
            if rc not in VALID_REASONS:
                schema_errors.append(f"{iid}: invalid reason_code {rc!r}")
                item_ok = False
            if rc == "RESOLVED_BY_RULE":
                # Accept exact R1..R10 or "R10 (...)"
                r_norm = str(rule or "").strip()
                r_head = r_norm.split()[0].rstrip(":,-") if r_norm else ""
                if r_head not in VALID_RULES:
                    schema_errors.append(f"{iid}: RESOLVED_BY_RULE missing valid rule_code ({rule!r})")
                    item_ok = False
            if mat not in (None, ""):
                schema_errors.append(f"{iid}: falls item should not have materiality ({mat!r})")
                item_ok = False
        elif ans == "stands":
            if mat not in VALID_MAT:
                schema_errors.append(f"{iid}: stands item invalid materiality {mat!r}")
                item_ok = False
            if mat == "material" and (not isinstance(who, str) or not who.strip()):
                schema_errors.append(f"{iid}: stands+material missing who_it_hurts")
                item_ok = False

        if not isinstance(spent, bool):
            schema_errors.append(f"{iid}: spent must be boolean, got {spent!r}")
            item_ok = False
        if not isinstance(why, str) or not why.strip():
            schema_errors.append(f"{iid}: blank why")
            item_ok = False
        if not isinstance(quote, str) or not quote.strip():
            quote_errors.append(f"{iid}: blank quote")
            item_ok = False
        elif not quote_matches_official(quote, law_by_id.get(iid, [])):
            quote_errors.append(f"{iid}: quote not exact match in official text: {quote[:100]!r}")
            item_ok = False

        if not item_ok:
            bad_ids.append(iid)

    counts = Counter(seen_ids)
    dups = [k for k, v in counts.items() if v > 1]
    missing = sorted(expected_ids - set(seen_ids))

    print(f"Reader1 rows: {len(rows)} (unique valid IDs: {len(set(seen_ids) & expected_ids)} / 1516)")
    print(f"  Parse/blank line errors: {len(parse_errors)}")
    print(f"  Duplicate IDs:           {len(dups)}")
    print(f"  Missing IDs:             {len(missing)}" + (" (ignored under --partial)" if args.partial else ""))
    print(f"  Schema errors:           {len(schema_errors)}")
    print(f"  Exact-quote failures:    {len(quote_errors)}")

    if args.print_bad_ids and bad_ids:
        print("BAD_IDS=" + ",".join(sorted(set(bad_ids))))

    for label, errs in [("Parse", parse_errors), ("Dup", dups), ("Schema", schema_errors), ("Quote", quote_errors)]:
        if errs:
            print(f"\nSample {label} errors (up to 25):")
            for e in errs[:25]:
                print("  *", e)

    fail = bool(parse_errors or dups or schema_errors or quote_errors or (not args.partial and missing))
    if fail:
        sys.exit(1)
    print("\nPASS: reader1.jsonl validated cleanly (all IDs present once each, valid schema, every quote exact match to official text)."
          if not args.partial else "\nPASS (partial): all present items have valid schema and exact quotes.")


if __name__ == "__main__":
    main()
