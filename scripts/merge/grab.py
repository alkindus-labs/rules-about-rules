"""Print a slice of a CFR or USC section's local text starting at the n-th occurrence of a marker.
Usage: grab.py CFR 46 111.30-25 "(g) The" [chars] [occurrence]"""
import sys
import re
import pandas as pd
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
kind, title, sec, marker = sys.argv[1:5]
n = int(sys.argv[5]) if len(sys.argv) > 5 else 1200
occ = int(sys.argv[6]) if len(sys.argv) > 6 else 1
if kind == 'CFR':
    t = pd.read_parquet(ROOT / 'data/work/ecfr_sections.parquet', filters=[('title', '==', str(title))])
    t = t[t.section == sec]
else:
    t = pd.read_parquet(ROOT / 'data/work/usc_sections.parquet', columns=['identifier', 'text'])
    t = t[t.identifier == f'/us/usc/t{title}/s{sec}']
text = re.sub(r'\s+', ' ', ' '.join(t.text.astype(str)))
pos = -1
for _ in range(occ):
    pos = text.find(marker, pos + 1)
print(f'[{len(text)} chars, at {pos}]', text[pos:pos + n] if pos >= 0 else 'NOT FOUND')
