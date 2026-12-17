"""Score the Parts 3-5 re-check: every cycle, every regulation part citing only repealed authority, every number
drift and every material defect either branch read, against this merge's reading of the local texts.

Agreement is on the verdict class; for material defects also on materiality (a branch's 'material' agrees only if
the merge reading is a genuine defect that is material). Writes out/p345_recheck.csv (one row per item) and
out/p345_recheck_agreement.csv (by kind and branch, with Wilson 95% intervals).
"""
import re
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from stats import wilson  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'review/merged/readings/p345_raw'


def part_key(item_id):
    m = re.match(r'A-(\d+)CFR(\w+)$', item_id)
    if m:
        return f'{m.group(1)} CFR {m.group(2)}'
    m = re.match(r'B-/us/cfr/t(\d+)/p(\w+)$', item_id)
    return f'{m.group(1)} CFR {m.group(2)}'


def main():
    t = pd.read_csv(ROOT / 'review/merged/samples/p345_items.csv', dtype=str).fillna('')
    rows = []
    for kind in ['cycle', 'drift', 'material']:
        r = pd.read_csv(RAW / f'{kind}.csv', dtype=str).fillna('')
        g = t[t.kind == kind].merge(r, on='item_id', how='left', validate='one_to_one')
        assert g.verdict.ne('').all(), f'unread {kind} items'
        rows.append(g)
    a = pd.read_csv(RAW / 'authority.csv', dtype=str).fillna('')
    g = t[t.kind == 'authority'].copy()
    g['part_key'] = g.item_id.map(part_key)
    g = g.merge(a, on='part_key', how='left')
    assert g.verdict.ne('').all(), 'unread authority items'
    rows.append(g)
    f = pd.concat(rows, ignore_index=True)
    f['agree_class'] = f.branch_verdict == f.verdict
    # For material defects the branch claim is 'genuine defect, material'.
    mat = f.kind == 'material'
    f.loc[mat, 'agree_material'] = (f.verdict == 'GENUINE_DEFECT') & (f.materiality == 'material')
    f.to_csv(ROOT / 'out/p345_recheck.csv', index=False)
    out = []
    for (kind, branch), g in f.groupby(['kind', 'branch']):
        k, n = int(g.agree_class.sum()), len(g)
        lo, hi = wilson(k, n)
        row = dict(kind=kind, branch=branch, items=n, agree_class=k, rate=round(k / n, 3), ci95_low=round(lo, 3),
                   ci95_high=round(hi, 3), merge_verdicts='; '.join(f'{v} {c}' for v, c in g.verdict.value_counts().items()))
        if kind == 'material':
            km = int(g.agree_material.sum())
            ml, mh = wilson(km, n)
            row.update(still_material=km, material_rate=round(km / n, 3), material_ci95_low=round(ml, 3),
                       material_ci95_high=round(mh, 3))
        out.append(row)
    o = pd.DataFrame(out)
    o.to_csv(ROOT / 'out/p345_recheck_agreement.csv', index=False)
    print(o.to_string(index=False))


if __name__ == '__main__':
    main()
