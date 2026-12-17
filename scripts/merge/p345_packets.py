"""Blind packets for the Parts 3-5 re-check: every cycle either branch read, every regulation part either branch
flagged as citing only repealed authority, every number drift either branch confirmed, and every material defect
either branch read. Packets show places and quoted words only: no branch, verdict or reason.

Writes review/merged/samples/p345_items.csv (with the branch verdicts, for scoring later) and
review/merged/packets/p345_{cycles,authority,drift,material}.md.
"""
import re
import hashlib
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
I = ROOT / 'data/inputs'
PK = ROOT / 'review/merged/packets'
CX = {'A1': 'TEXT_MISMATCH', 'A2': 'MISREAD', 'A3': 'NO_OVERLAP', 'A4': 'SATISFIABLE', 'A8': 'UNKNOWN'}


def short(s, n=320):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s[:n] + ('…' if len(s) > n else '')


def order(df, key):
    return df.assign(_o=df[key].map(lambda z: hashlib.sha256(('p345' + str(z)).encode()).hexdigest())).sort_values('_o')


def main():
    rows = []
    # Cycles.
    c = pd.read_csv(I / 'a/out/part3_cycle_verdicts.csv')
    for r in c.itertuples():
        rows.append(dict(kind='cycle', item_id=f'A-{r.cycle_type}-{r.cycle}', branch='A',
                         places=f'{r.place_a} | {r.place_b}', words=f'A: {short(r.words_a)}\nB: {short(r.words_b)}',
                         branch_verdict=r.verdict, branch_rule=r.rule, branch_reason=r.reason))
    x = pd.read_csv(I / 'b/out/priority_review.csv')
    for r in x[x.pattern == 'cycle'].itertuples():
        rows.append(dict(kind='cycle', item_id=f'B-{r.id.replace(" ", "-")}', branch='B', places=r.provisions,
                         words=f'A: {short(r.source_words)}\nB: {short(r.other_words)}' +
                               (f'\nC: {short(r.third_words)}' if isinstance(r.third_words, str) else ''),
                         branch_verdict=CX.get(r.rule_code, r.verdict), branch_rule=r.rule_code, branch_reason=r.reason))
    # Parts citing only repealed authority.
    a = pd.read_csv(I / 'a/out/part4_candidates.csv')
    for r in a.itertuples():
        rows.append(dict(kind='authority', item_id=f'A-{r.title}CFR{r.part}', branch='A',
                         places=f'{r.title} CFR part {r.part}', words=f'cited: {short(r.cited, 400)}',
                         branch_verdict=r.verdict, branch_rule=r.rule_code, branch_reason=r.reason))
    b = pd.read_csv(I / 'b/out/authority_review.csv')
    for r in b.itertuples():
        rows.append(dict(kind='authority', item_id=f'B-{r.id}', branch='B', places=str(r.id),
                         words=f'authority: {short(r.source_words, 400)}\ncited: {short(r.target_ids, 300)}',
                         branch_verdict=r.verdict, branch_rule=r.rule_code, branch_reason=r.reason))
    # Number drifts each branch confirmed.
    d = pd.read_csv(I / 'a/out/part4_drift_read.csv')
    for r in d[d.our_verdict == 'GENUINE_DEFECT'].itertuples():
        rows.append(dict(kind='drift', item_id=f'A-{r.candidate_id}', branch='A',
                         places=f'{r.cfr_section} | {r.statute}', words=f'R: {short(r.reg_words)}\nS: {short(r.statute_words)}',
                         branch_verdict=r.our_verdict, branch_rule=r.rule_code, branch_reason=r.reason))
    e = pd.read_csv(I / 'b/out/drift_review.csv')
    drift = e[e.result == 'confirmed textual drift']
    for r in drift.itertuples():
        rows.append(dict(kind='drift', item_id=f'B-{r.id}', branch='B', places=f'{r.section} | {r.statute}',
                         words=f'R: {short(r.reg_words)}\nS: {short(r.statute_words)}',
                         branch_verdict=r.verdict, branch_rule=r.rule_code, branch_reason=r.reason))
    # Material defects each branch read.
    p2 = pd.read_parquet(I / 'a/out/part2_logic_faults.parquet')
    p5 = pd.read_parquet(I / 'a/out/part5_defects.parquet')
    read2 = set(p2[p2.reviewed & (p2.verdict == 'GENUINE_DEFECT') & (p2.materiality == 'material')].source_id)
    # Audit A's Table 5c lists 17 read material defects in law plus one compilation defect; three of them carry
    # method 'data' in part5_defects, so they are added by id.
    extra = {'P1-f77c35193540', 'P2-24eb773a1c08', 'P2-d3319ef7683a'}
    m = p5[(p5.materiality == 'material') & ((((p5.part != '2') | p5.source_id.isin(read2)) & p5.method.str.startswith('reading'))
                                             | p5.defect_id.isin(extra))]
    for r in m.itertuples():
        rows.append(dict(kind='material', item_id=f'A-{r.defect_id}', branch='A', places=str(r.citation),
                         words=f'W: {short(r.words, 400)}', branch_verdict='GENUINE_DEFECT', branch_rule=r.subtype,
                         branch_reason=r.reason, source_id=r.source_id))
    xd = pd.read_csv(I / 'b/out/defects.csv')
    for r in xd[xd.materiality == 'material'].itertuples():
        rows.append(dict(kind='material', item_id=f'B-{r.id}', branch='B', places=str(r.citation),
                         words=f'W: {short(r.source_words, 400)}\nO: {short(r.other_words, 300)}',
                         branch_verdict=r.verdict, branch_rule=r.subtype, branch_reason=r.reason, source_id=r.id))
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / 'review/merged/samples/p345_items.csv', index=False)
    print(t.groupby(['kind', 'branch']).size().to_string())
    for k, g in t.groupby('kind'):
        g = order(g, 'item_id')
        txt = [f'### {i}. [{r.item_id[3:]}] {r.places}\n{r.words}\n' for i, r in enumerate(g.itertuples(), 1)]
        (PK / f'p345_{k}.md').write_text('\n'.join(txt))


if __name__ == '__main__':
    main()
