"""Build readers/: 200 settled items, balanced by verdict class, for testing other readers (people or models).

Items are drawn by stable hash from verdicts settled by reading in this merge (never from unread single-branch
verdicts), excluding the 60 spot-check items. The item file carries no verdict, rule, reason or source of the
verdict; the answers are in a separate file.
Writes readers/items.jsonl, readers/answers.csv."""
import json
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/merge'))
import spotcheck as sc  # noqa: E402

OUT = ROOT / 'readers'
TARGET = {'TEXT_MISMATCH': 17, 'MISREAD': 30, 'NO_OVERLAP': 10, 'SATISFIABLE': 35, 'RESOLVED_BY_RULE': 40,
          'OPEN_TERM': 11, 'GENUINE_DEFECT material': 12, 'GENUINE_DEFECT cosmetic': 45}


def h(x):
    return sc.h('readers' + str(x))


def pools(exclude):
    rows = []
    p1 = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    read = set(pd.read_csv(ROOT / 'review/merged/readings/p1_recheck_all.csv', dtype=str).source_id)
    read |= set(pd.read_csv(ROOT / 'review/merged/readings/timing_gap_readings.csv', dtype=str).source_id)
    ok = (p1.source_id.isin(read) | p1.settled_by.str.contains('reading|re-check', na=False)) & \
        ~p1.open_question.fillna(False).astype(bool) & (p1.verdict != 'UNKNOWN')
    for r in p1[ok].drop_duplicates('citation').itertuples():
        rows.append(('Part 1', r.source_id, r.verdict, r.rule_code, r.defect_subtype, r.materiality))
    p2 = pd.read_parquet(ROOT / 'out/part2_merged.parquet')
    for r in p2[(p2.status != 'single branch, unread') & (p2.verdict != 'UNKNOWN')].itertuples():
        rows.append(('Part 2', r.source_id, r.verdict, r.rule_code, r.subtype, r.materiality))
    f = pd.read_csv(ROOT / 'out/p345_recheck.csv', dtype=str).fillna('')
    f = f[f.kind.isin(['cycle', 'drift'])].drop_duplicates('places')
    for r in f.itertuples():
        rows.append(('Part 3' if r.kind == 'cycle' else 'Part 4', r.item_id, r.verdict, r.rule_code, r.subtype, r.materiality))
    t = pd.DataFrame(rows, columns=['part', 'item_id', 'verdict', 'rule_code', 'subtype', 'materiality'])
    t = t[~t.item_id.isin(exclude)].drop_duplicates('item_id')
    t['cls'] = t.apply(lambda r: f'{r.verdict} {r.materiality}' if r.verdict == 'GENUINE_DEFECT' else r.verdict, axis=1)
    return t


def main():
    OUT.mkdir(exist_ok=True)
    spot = set(pd.read_csv(ROOT / 'spotcheck/items.csv', dtype=str).item_id)
    t = pools(spot)
    chosen = []
    short = 0
    for cls, n in TARGET.items():
        g = t[t.cls == cls].assign(_h=lambda d: d.item_id.map(h)).sort_values('_h')
        chosen.append(g.head(n))
        short += max(0, n - len(g))
    if short:  # fill any shortfall from the largest classes, by hash
        rest = t[~t.item_id.isin(pd.concat(chosen).item_id) & t.cls.isin(['RESOLVED_BY_RULE', 'SATISFIABLE', 'GENUINE_DEFECT cosmetic'])]
        chosen.append(rest.assign(_h=lambda d: d.item_id.map(h)).sort_values('_h').head(short))
    c = pd.concat(chosen).drop(columns='_h').reset_index(drop=True)
    assert len(c) == 200, len(c)
    c = c.assign(_o=c.item_id.map(lambda x: h('order' + x))).sort_values('_o').drop(columns='_o').reset_index(drop=True)
    c['n'] = [f'R{i:03d}' for i in range(1, 201)]
    with open(OUT / 'items.jsonl', 'w') as fh:
        for r in c.itertuples():
            if r.part == 'Part 1':
                claim, texts, links, _, _ = sc.part1_page(r.item_id)
            elif r.part == 'Part 2':
                claim, texts, links, _, _ = sc.part2_page(r.item_id)
            else:
                claim, texts, links, _, _ = sc.p345_page(r.item_id)
            fh.write(json.dumps(dict(id=r.n, reported_problem=claim, texts='\n'.join(texts), links=links)) + '\n')
    c[['n', 'part', 'item_id', 'verdict', 'rule_code', 'subtype', 'materiality']].rename(columns={'n': 'id'}).to_csv(
        OUT / 'answers.csv', index=False)
    print(c.cls.value_counts().to_string(), '\n', c.part.value_counts().to_string())


if __name__ == '__main__':
    main()
