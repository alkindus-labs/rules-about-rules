"""Index Lexifina's per-fault Logic/ encodings (pinned 07d1dc1): one row per formalised fault.

For each namespace Logic.Faults.F<id>: the folder (kind), the rules r1, r2, ... with their citation and the words
quoted in their docstring, the fault's summary line, and which theorems the encoding proves (found, foundGrid,
unordered, drafting, noCompliance, againstIntent, ...). Read-only over data/raw/repos/lean-us-law.
"""
import re, sys, json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
L = ROOT / "data/raw/repos/lean-us-law/Logic/Faults"
NS = re.compile(r"^namespace Logic\.Faults\.F([0-9a-f]{12})\s*$", re.M)
RULE = re.compile(r'/--\s*(?P<doc>(?:(?!-/).)*)-/\s*\n\s*(?:abbrev|def) (?P<name>\w+)\s*:[^\n]*?⟨"(?P<cite>[^"]*)"', re.S)
CITE = re.compile(r"\b\d+ (?:CFR|U\.S\.C\.) [0-9A-Za-z.\-–]+(?:\([0-9A-Za-z]+\))*")
THM = re.compile(r"^(?:theorem|def|lemma) (\w+)", re.M)
SUMMARY = re.compile(r"/--\s*\*\*(?P<head>[^*]+)\*\*\s*\((?P<id>[0-9a-f]{12}), (?P<kind>[^)]*)\)\.\s*(?P<text>.*?)-/", re.S)

rows = []
for f in sorted(L.glob("*/*.lean")):
    src = f.read_text(encoding="utf-8")
    starts = [(m.group(1), m.start()) for m in NS.finditer(src)]
    for i, (fid, st) in enumerate(starts):
        en = starts[i + 1][1] if i + 1 < len(starts) else len(src)
        block = src[st:en]
        rules = [{"name": m.group("name"), "cite": m.group("cite"),
                  "doc": re.sub(r"\s+", " ", m.group("doc")).strip()} for m in RULE.finditer(block)]
        thms = sorted(set(THM.findall(block)))
        sm = SUMMARY.search(block)
        words = re.findall(r"Words: “(.*?)”", block, re.S)
        cites = sorted(set(m.group(0).strip() for m in CITE.finditer(block)))
        prefs = re.findall(r"(?:prefer|prevailing|specialis_pair'?|Law\.MoreSpecific)", block)
        rows.append({
            "source_id": fid,
            "lean_file": str(f.relative_to(ROOT / "data/raw/repos/lean-us-law")),
            "folder": f.parent.name,
            "encoded_kind": sm.group("kind").strip() if sm else "",
            "summary": re.sub(r"\s+", " ", sm.group("text")).strip() if sm else "",
            "n_rules": len(rules),
            "rule_cites": " | ".join(r["cite"] for r in rules),
            "rule_docs": " || ".join(f'{r["cite"]}: {r["doc"]}' for r in rules),
            "theorems": " ".join(thms),
            "has_drafting": "drafting" in thms,
            "has_unordered": "unordered" in thms,
            "has_noCompliance": "noCompliance" in thms,
            "has_found": "found" in thms or "foundGrid" in thms or "foundCandidates" in thms,
            "words": " | ".join(re.sub(r"\s+", " ", w) for w in words),
            "cites_mentioned": " | ".join(cites),
            "uses_preference": bool(prefs),
            "block_chars": len(block),
        })
df = pd.DataFrame(rows)
out = ROOT / "out/lexifina_logic_index.csv"
out.parent.mkdir(exist_ok=True)
df.to_csv(out, index=False)
print(len(df), df.source_id.nunique())
print(df.folder.value_counts().to_dict())
print("drafting", df.has_drafting.sum(), "unordered", df.has_unordered.sum(), "noCompliance", df.has_noCompliance.sum())
print(df.n_rules.value_counts().head().to_dict())
