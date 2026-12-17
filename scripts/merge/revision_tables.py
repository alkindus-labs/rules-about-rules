"""Build the complete old-to-new map from the Revision Notes tables of the positive-law titles.

Each section of a title enacted as positive law carries a "Revised Section | Source (U.S. Code) | Source (Statutes
at Large)" table. A source cell such as "41:601." or "42 U.S.C. 2473(a), (b)." or "46 App.:1223(a)." names the old
Code address the revised section restates. audit A built its derivation index from a narrower parse
(5,606 rows) and so missed most of these cells; this rebuild reads every table row.

Output: data/merge/revision_map.parquet  (old_title, old_app, old_section, old_cell, new_section_id)."""
import re, glob
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SEC = re.compile(r'<section\b[^>]*\bidentifier="(/us/usc/t[^"/]+/s[^"/]+)"')
ROW = re.compile(r'<tr\b[^>]*>(.*?)</tr>', re.S)
TD = re.compile(r'<td\b[^>]*>(.*?)</td>', re.S)
TAG = re.compile(r'<[^>]+>')
SRC1 = re.compile(r'(\d+)( App\.)?:\s*([0-9][0-9A-Za-z\-–]*)')               # 41:601.  46 App.:1223(a).
SRC2 = re.compile(r'(\d+)\s+U\.S\.C\.( App\.)?\s+([0-9][0-9A-Za-z\-–]*)')      # 42 U.S.C. 2473(a)


def cells(row):
    return [re.sub(r'\s+', ' ', TAG.sub(' ', c)).strip() for c in TD.findall(row)]


def main():
    out = []
    for f in sorted(glob.glob(str(ROOT / 'data/raw/usc/xml/usc*.xml'))):
        t = open(f, encoding='utf-8').read()
        starts = [(m.start(), m.group(1)) for m in SEC.finditer(t)]
        for i, (pos, sid) in enumerate(starts):
            end = starts[i + 1][0] if i + 1 < len(starts) else len(t)
            body = t[pos:end]
            if ('Revised' not in body and 'Derivation' not in body) or '<table' not in body:
                continue
            for tb in re.findall(r'<table\b.*?</table>', body, re.S):
                head = TAG.sub(' ', tb[:3000])
                if not (('Revised' in head and 'Source' in head) or ('Derivation' in head and 'U.S. Code' in head)):
                    continue
                for row in ROW.findall(tb):
                    cs = cells(row)
                    if len(cs) < 2:
                        continue
                    src = cs[1]
                    for m in list(SRC1.finditer(src)) + list(SRC2.finditer(src)):
                        sec = re.sub(r'\(.*$', '', m.group(3)).rstrip('.–-')
                        out.append((m.group(1), bool(m.group(2)), sec, src[:120], sid))
    d = pd.DataFrame(out, columns=['old_title', 'old_app', 'old_section', 'old_cell', 'new_section_id']).drop_duplicates()
    d.to_parquet(ROOT / 'data/merge/revision_map.parquet', index=False)
    print(len(d), d.new_section_id.str.extract(r'/us/usc/t([^/]+)/')[0].value_counts().head(15).to_dict())


if __name__ == '__main__':
    main()
