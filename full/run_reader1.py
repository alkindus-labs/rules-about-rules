#!/usr/bin/env python3
"""Blind Reader 1 runner: calls a fresh `agy -p` (Gemini 4 Neon xhigh) from an isolated
sandboxed temp folder for each packet file (up to 4 at once), saving after every file.

Each call's temp workspace contains ONLY the individual item markdown files split from that
packet (so `read_file` reads every item cleanly under the 46 KB per-read limit with zero
`-p` prompt truncation and zero access to the repo).

Supports:
  --packets 1-5         run packet_01.md through packet_05.md
  --packets 6-76        run packet_06.md through packet_76.md
  --workers 4           concurrency (max 4)
  --reread-ids ID1,ID2  blind single-item re-read for any item whose quote/JSON failed check
"""
import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKETS_DIR = ROOT / "full" / "packets"
RULES_PATH = ROOT / "full" / "READING_RULES.md"
RAW_DIR = Path(os.environ.get("READER1_RAW_DIR", "/tmp/reader1_raw"))
OUT_JSONL = ROOT / "full" / "reader1.jsonl"
AGY_BIN = os.path.expanduser("~/.local/bin/agy")
MODEL = "gemini-4-neon-high"
EFFORT = "high"

QUOTA_PATTERNS = re.compile(
    r"quota|rate limit|usage limit|limit reached|limit exceeded|too many requests|429|capacity|exhausted",
    re.I,
)


def split_packet_items(packet_text):
    """Return list of (item_id, item_markdown) in order."""
    parts = re.split(r"(?m)(?=^## Item \d+ — `[^`]+`\s*$)", packet_text)
    out = []
    for part in parts:
        first = part.splitlines()[0] if part.strip() else ""
        m = re.match(r"^## Item \d+ — `([^`]+)`\s*$", first)
        if m:
            out.append((m.group(1), part.strip() + "\n"))
    return out


def build_prompt(rules_text, filenames, is_reread=False):
    file_list = ", ".join(filenames)
    extra = (
        "\n\nTask and output format:\n"
        f"- In the current working directory there are {len(filenames)} item file(s): {file_list}.\n"
        "- Read EVERY one of those files in full using `read_file` (you may read several in parallel; "
        "if any read is truncated at the byte limit, read the rest with `ByteOffset` so you see every word of the law text).\n"
        f"- After reading all {len(filenames)} item(s), output ONLY valid JSONL: exactly {len(filenames)} line(s), "
        "one compact JSON object per line, in file order. Do not wrap in markdown code fences and do not add commentary.\n"
        '- Use exact keys: "id", "answer" ("falls" or "stands"), '
        '"reason_code" (one of TEXT_MISMATCH, MISREAD, NO_OVERLAP, SATISFIABLE, RESOLVED_BY_RULE, OPEN_TERM if falls; null if stands), '
        '"rule_code" (one of R1..R10 if reason_code is RESOLVED_BY_RULE; null otherwise), '
        '"materiality" ("material" or "cosmetic" if stands; null if falls), '
        '"spent" (boolean true or false), '
        '"quote" (an EXACT verbatim substring copied character-for-character from one of the ````law blocks in that item — '
        "do not paraphrase, add ellipses, or alter punctuation, quotation marks, or spacing), "
        '"why" (one plain sentence), '
        '"who_it_hurts" (one plain sentence if stands and material; null otherwise).\n'
    )
    if is_reread:
        extra += (
            '- Double-check that "quote" is copied verbatim, character-for-character, from inside a ````law block in the item.\n'
        )
    return rules_text.strip() + extra


def parse_jsonl_output(raw_text, expected_ids):
    """Extract JSON objects from model output; tolerate accidental fences or blank lines."""
    text = raw_text.strip()
    text = re.sub(r"^```(?:json|jsonl)?\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("```"):
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict) and "id" in obj:
                rows.append(obj)
                continue
        except json.JSONDecodeError:
            pass
        m = re.search(r"\{.*\}", s)
        if m:
            try:
                obj = json.loads(m.group(0))
                if isinstance(obj, dict) and "id" in obj:
                    rows.append(obj)
            except json.JSONDecodeError:
                pass
    by_id = {}
    for obj in rows:
        iid = str(obj.get("id", "")).strip()
        if iid in expected_ids:
            by_id[iid] = obj
    missing = [iid for iid in expected_ids if iid not in by_id]
    ordered = [by_id[iid] for iid in expected_ids if iid in by_id]
    return ordered, missing


def run_agy_blind(rules_text, items, tag, is_reread=False, timeout_sec=3000):
    """Create a fresh isolated sandboxed folder with ONLY the packet's item files and run `agy -p`."""
    work_dir = Path(tempfile.mkdtemp(prefix=f"agy_blind_{tag}_"))
    t0 = time.time()
    try:
        filenames = []
        for idx, (iid, md) in enumerate(items, 1):
            fname = f"item_{idx:02d}_{iid}.md"
            (work_dir / fname).write_text(md, encoding="utf-8")
            filenames.append(fname)
        prompt = build_prompt(rules_text, filenames, is_reread=is_reread)
        cmd = [
            AGY_BIN,
            "--model", MODEL,
            "--effort", EFFORT,
            "--sandbox",
            "--disable-slash-commands",
            "--output-format", "text",
            "-p", prompt,
        ]
        res = subprocess.run(
            cmd,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        elapsed = time.time() - t0
        return res.returncode, res.stdout, res.stderr, elapsed
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def rebuild_combined_jsonl():
    """Combine all per-packet JSONL files (plus any blind single-item re-read overrides) into full/reader1.jsonl."""
    overrides = {}
    rr_dir = RAW_DIR / "rereads"
    if rr_dir.exists():
        for p in sorted(rr_dir.glob("*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    obj = json.loads(line)
                    overrides[obj["id"]] = obj

    merged = []
    seen = set()
    for p in sorted(RAW_DIR.glob("packet_*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            iid = obj["id"]
            if iid in overrides:
                obj = overrides[iid]
            if iid not in seen:
                seen.add(iid)
                merged.append(obj)

    tmp = OUT_JSONL.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for obj in merged:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
    tmp.replace(OUT_JSONL)
    return len(merged)


def process_packet(packet_num, rules_text, force=False):
    pf = PACKETS_DIR / f"packet_{packet_num:02d}.md"
    out_jsonl = RAW_DIR / f"packet_{packet_num:02d}.jsonl"
    out_raw = RAW_DIR / f"packet_{packet_num:02d}.raw.txt"
    out_err = RAW_DIR / f"packet_{packet_num:02d}.err.txt"

    packet_text = pf.read_text(encoding="utf-8")
    items = split_packet_items(packet_text)
    expected_ids = [iid for iid, _ in items]

    if out_jsonl.exists() and not force:
        existing = [json.loads(ln) for ln in out_jsonl.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if [x["id"] for x in existing] == expected_ids:
            return {
                "packet": packet_num,
                "status": "skipped_already_done",
                "count": len(existing),
                "expected": len(expected_ids),
                "elapsed": 0.0,
            }

    try:
        rc, stdout, stderr, elapsed = run_agy_blind(rules_text, items, f"p{packet_num:02d}")
    except subprocess.TimeoutExpired:
        return {
            "packet": packet_num,
            "status": "error",
            "rc": -1,
            "elapsed": 3000.0,
            "error": "TimeoutExpired after 3000s",
        }
    out_raw.write_text(stdout, encoding="utf-8")
    if stderr:
        out_err.write_text(stderr, encoding="utf-8")

    combined_err = (stderr or "") + "\n" + (stdout[:600] if rc != 0 else "")
    if rc != 0:
        is_quota = bool(QUOTA_PATTERNS.search(combined_err))
        return {
            "packet": packet_num,
            "status": "quota_limit" if is_quota else "error",
            "rc": rc,
            "elapsed": elapsed,
            "error": combined_err.strip()[:400],
        }

    ordered, missing = parse_jsonl_output(stdout, expected_ids)
    if missing:
        (RAW_DIR / f"packet_{packet_num:02d}.partial.jsonl").write_text(
            "\n".join(json.dumps(o, ensure_ascii=False) for o in ordered) + ("\n" if ordered else ""),
            encoding="utf-8",
        )
        return {
            "packet": packet_num,
            "status": "incomplete",
            "count": len(ordered),
            "expected": len(expected_ids),
            "missing": missing,
            "elapsed": elapsed,
        }

    tmp = out_jsonl.with_suffix(".jsonl.tmp")
    tmp.write_text(
        "\n".join(json.dumps(o, ensure_ascii=False) for o in ordered) + "\n",
        encoding="utf-8",
    )
    tmp.replace(out_jsonl)
    return {
        "packet": packet_num,
        "status": "ok",
        "count": len(ordered),
        "expected": len(expected_ids),
        "elapsed": elapsed,
    }


def process_reread_item(target_id, rules_text):
    manifest = json.loads((PACKETS_DIR / "manifest.json").read_text(encoding="utf-8"))
    rec = next((x for x in manifest["items"] if x["id"] == target_id), None)
    if rec is None:
        return {"id": target_id, "status": "error", "error": "id not in manifest"}
    packet_text = (PACKETS_DIR / rec["packet_file"]).read_text(encoding="utf-8")
    items = split_packet_items(packet_text)
    match = [pair for pair in items if pair[0] == target_id]
    if not match:
        return {"id": target_id, "status": "error", "error": "item not found in packet file"}

    rc, stdout, stderr, elapsed = run_agy_blind(rules_text, match, f"rr_{target_id}", is_reread=True)
    rr_dir = RAW_DIR / "rereads"
    rr_dir.mkdir(parents=True, exist_ok=True)
    (rr_dir / f"{target_id}.raw.txt").write_text(stdout, encoding="utf-8")
    if rc != 0:
        combined_err = (stderr or "") + "\n" + stdout[:400]
        return {
            "id": target_id,
            "status": "quota_limit" if QUOTA_PATTERNS.search(combined_err) else "error",
            "rc": rc,
            "elapsed": elapsed,
            "error": combined_err.strip()[:400],
        }
    ordered, missing = parse_jsonl_output(stdout, [target_id])
    if missing:
        return {"id": target_id, "status": "incomplete", "elapsed": elapsed}
    (rr_dir / f"{target_id}.jsonl").write_text(json.dumps(ordered[0], ensure_ascii=False) + "\n", encoding="utf-8")
    return {"id": target_id, "status": "ok", "elapsed": elapsed}


def parse_range(spec):
    nums = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            nums.extend(range(int(a), int(b) + 1))
        else:
            nums.append(int(part))
    return nums


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packets", help="Packet numbers/ranges, e.g. 1-5 or 6-76")
    ap.add_argument("--reread-ids", help="Comma-separated item IDs to re-read blind")
    ap.add_argument("--workers", type=int, default=4, help="Max concurrent agy calls (1..8)")
    ap.add_argument("--force", action="store_true", help="Re-run even if already saved")
    args = ap.parse_args()

    if args.workers < 1 or args.workers > 8:
        sys.exit("workers must be between 1 and 8")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rules_text = RULES_PATH.read_text(encoding="utf-8")
    t_start = time.time()

    if args.reread_ids:
        ids = [x.strip() for x in args.reread_ids.split(",") if x.strip()]
        print(f"Blind re-reading {len(ids)} item(s) with {args.workers} worker(s)...", flush=True)
        quota_hit = False
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(process_reread_item, iid, rules_text): iid for iid in ids}
            for fut in concurrent.futures.as_completed(futs):
                res = fut.result()
                n_total = rebuild_combined_jsonl()
                print(f"  [reread {res['id']}] {res['status']} ({res.get('elapsed', 0):.1f}s) | combined={n_total}", flush=True)
                if res["status"] == "quota_limit":
                    quota_hit = True
        print(f"Re-read batch done in {time.time() - t_start:.1f}s.", flush=True)
        sys.exit(2 if quota_hit else 0)

    if not args.packets:
        sys.exit("Specify --packets or --reread-ids")

    pnums = parse_range(args.packets)
    print(f"Running packets {pnums[0]}..{pnums[-1]} ({len(pnums)} files) with {args.workers} worker(s) on {MODEL}...", flush=True)

    results = []
    quota_hit = False
    idx = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        in_flight = {}
        while idx < len(pnums) or in_flight:
            while idx < len(pnums) and len(in_flight) < args.workers and not quota_hit:
                pn = pnums[idx]
                idx += 1
                fut = ex.submit(process_packet, pn, rules_text, args.force)
                in_flight[fut] = pn
            if not in_flight:
                break
            done, _ = concurrent.futures.wait(in_flight.keys(), return_when=concurrent.futures.FIRST_COMPLETED)
            for fut in done:
                pn = in_flight.pop(fut)
                res = fut.result()
                results.append(res)
                n_total = rebuild_combined_jsonl()
                extra = f" missing={len(res.get('missing', []))}" if res["status"] == "incomplete" else ""
                err = f" err={res.get('error', '')[:120]}" if res["status"] in ("error", "quota_limit") else ""
                print(
                    f"  [packet_{pn:02d}] {res['status']} ({res.get('elapsed', 0):.1f}s) | saved_total={n_total}{extra}{err}",
                    flush=True,
                )
                if res["status"] == "quota_limit":
                    quota_hit = True

    wall = time.time() - t_start
    ok_n = sum(1 for r in results if r["status"] in ("ok", "skipped_already_done"))
    print(f"\nBatch finished in {wall:.1f}s ({wall / 60:.2f} min): ok={ok_n}/{len(results)}, quota_hit={quota_hit}", flush=True)
    if quota_hit:
        sys.exit(2)
    bad = [r for r in results if r["status"] not in ("ok", "skipped_already_done")]
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
