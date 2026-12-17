"""Print Lexifina's Lean encoding of one fault (namespace Logic.Faults.F<id>) from the pinned repo, read-only.
Usage: python lean_block.py <source_id> [max_chars]"""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
L = ROOT / "data/raw/repos/lean-us-law/Logic/Faults"


def block(fid):
    for f in sorted(L.glob("*/*.lean")):
        src = f.read_text(encoding="utf-8")
        m = re.search(rf"^namespace Logic\.Faults\.F{fid}\s*$", src, re.M)
        if m:
            e = re.search(rf"^end Logic\.Faults\.F{fid}\s*$", src[m.start():], re.M)
            return str(f.relative_to(ROOT / "data/raw/repos/lean-us-law")), src[m.start(): m.start() + (e.end() if e else 6000)]
    return None, None


if __name__ == "__main__":
    f, b = block(sys.argv[1])
    print(f)
    print((b or "")[: int(sys.argv[2]) if len(sys.argv) > 2 else 4000])
