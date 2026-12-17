"""Part 2 merge: one verdict per Lexifina logic fault, with its status kept apart.

Status (never mixed in counts):
  confirmed: both branches   both decided the same verdict class
  confirmed: merge reading   read in this merge (disagreements, B-only, blind re-check sample)
  single branch, unread      Audit A decided, Audit B UNKNOWN, not in the re-check sample (not counted)
  unknown                    neither branch decided, or the merge reading found no local text

The blind re-check of a stratified sample (stratum = Audit A's verdict class) measures how often Audit A's verdicts
hold on reading. Readings marked 'No local text' are excluded from its denominators.

Writes out/part2_merged.{parquet,csv}, out/part2_counts.csv, out/part2_recheck_agreement.csv,
out/part2_agreement_before.csv and out/part2_disagreements_settled.csv.
"""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from stats import wilson  # noqa: E402
from p2_lists import load  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out'
RAW = ROOT / 'review/merged/readings/p2_raw'
CLASSES = ['TEXT_MISMATCH', 'MISREAD', 'NO_OVERLAP', 'SATISFIABLE', 'RESOLVED_BY_RULE', 'OPEN_TERM',
           'GENUINE_DEFECT', 'UNKNOWN']
DISSOLVED = ['MISREAD', 'NO_OVERLAP', 'SATISFIABLE', 'RESOLVED_BY_RULE', 'OPEN_TERM']


def dec(v):
    return isinstance(v, str) and v not in ('UNKNOWN', '')


def readings(final=True):
    r = pd.concat([pd.read_csv(p, dtype=str) for p in sorted(RAW.glob('p2_*.csv'))], ignore_index=True)
    r = r.fillna('')
    assert r.source_id.is_unique, 'duplicate readings'
    r['na'] = (r.verdict == 'UNKNOWN') & r.reason.str.contains('No local text|needs the', regex=True)
    lst = pd.read_csv(ROOT / 'review/merged/samples/p2_read_list.csv')
    r = r.merge(lst, on='source_id', how='left')
    assert r.list.notna().all(), 'reading not on the read list'
    r['blind_verdict'] = r.verdict
    if final:
        sl = pd.read_csv(ROOT / 'review/merged/readings/p2_second_look.csv', dtype=str).fillna('')
        assert sl.source_id.isin(r.source_id).all(), 'second look on an unread item'
        r = r.set_index('source_id')
        for q in sl.itertuples():
            r.loc[q.source_id, ['verdict', 'rule_code', 'subtype', 'materiality', 'reason']] = \
                [q.verdict, q.rule_code, q.subtype, q.materiality, q.reason]
            r.loc[q.source_id, 'na'] = False
        r['second_look'] = r.index.isin(sl.source_id)
        r = r.reset_index()
    return r


def main():
    m = load()
    m['cx_verdict'] = m.cx_verdict.where(m.cx_verdict.notna(), 'UNKNOWN')
    m['verdict'] = m.verdict.where(m.verdict.notna(), 'UNKNOWN')
    r = readings().set_index('source_id')
    rows = []
    for q in m.itertuples():
        cl, cx = q.verdict, q.cx_verdict
        rd = r.loc[q.source_id] if q.source_id in r.index else None
        row = dict(source_id=q.source_id, kind=q.kind, citation=q.citation, target_citation=q.target_citation,
                   official_url=q.official_url, a_verdict=cl, a_rule=q.rule_code,
                   a_source=q.verdict_source, b_verdict=cx, b_rule=q.cx_rule_code,
                   lexifina_explanation=q.lexifina_explanation)
        if rd is not None:
            v = rd.verdict
            row.update(verdict=v, rule_code=rd.rule_code, subtype=rd.subtype, materiality=rd.materiality,
                       reason=rd.reason, read_list=rd.list, blind_verdict=rd.blind_verdict,
                       second_look=bool(rd.second_look),
                       status='unknown' if rd.na else 'confirmed: merge reading')
        elif dec(cl) and dec(cx) and cl == cx:
            row.update(verdict=cl, rule_code=q.rule_code, subtype=q.defect_subtype, materiality=q.materiality,
                       reason=q.reason, read_list='', status='confirmed: both branches')
        elif dec(cl) and not dec(cx):
            row.update(verdict=cl, rule_code=q.rule_code, subtype=q.defect_subtype, materiality=q.materiality,
                       reason=q.reason, read_list='', status='single branch, unread')
        elif not dec(cl) and not dec(cx):
            row.update(verdict='UNKNOWN', rule_code='', subtype='', materiality='', reason='', read_list='',
                       status='unknown')
        else:
            raise SystemExit(f'unread disagreement or B-only item {q.source_id}')
        rows.append(row)
    f = pd.DataFrame(rows)
    f['dissolved'] = f.verdict.isin(DISSOLVED)
    f.to_parquet(OUT / 'part2_merged.parquet', index=False)
    f.drop(columns=['lexifina_explanation']).to_csv(OUT / 'part2_merged.csv', index=False)

    # Agreement before settlement (both branches decided).
    both = m[m.verdict.map(dec) & m.cx_verdict.map(dec)]
    k, n = int((both.verdict == both.cx_verdict).sum()), len(both)
    a, b = wilson(k, n)
    ct = pd.crosstab(both.verdict, both.cx_verdict)
    ct.to_csv(OUT / 'part2_agreement_before.csv')
    print(f'before settlement: both decided {n}, agree {k} ({100*k/n:.1f}%, 95% CI {100*a:.1f}-{100*b:.1f}%)')

    # Disagreements and B-only: who the reading matched.
    rr = readings()
    rb = readings(final=False).set_index('source_id')
    dis = rr[rr.list.isin(['disagreement', 'B only'])].merge(
        m[['source_id', 'verdict', 'cx_verdict']].rename(columns={'verdict': 'a_verdict', 'cx_verdict': 'b_verdict'}),
        on='source_id')
    dis['matched'] = dis.apply(lambda z: 'no local text' if z.na else
                               ('both' if z.verdict == z.a_verdict == z.b_verdict else
                                'A' if z.verdict == z.a_verdict else
                                'B' if z.verdict == z.b_verdict else 'neither'), axis=1)
    dis[['source_id', 'list', 'a_verdict', 'b_verdict', 'verdict', 'rule_code', 'subtype', 'materiality',
         'matched', 'reason']].to_csv(OUT / 'part2_disagreements_settled.csv', index=False)
    print(dis.groupby('list').matched.value_counts().to_string())

    # Blind re-check of A-only conclusions, by Audit A's verdict class.
    rc = rr[rr.list.str.startswith('A only')].merge(
        m[['source_id', 'verdict', 'rule_code', 'verdict_source']].rename(
            columns={'verdict': 'a_verdict', 'rule_code': 'a_rule'}), on='source_id')
    rc['cls'] = rc.list.str.replace('A only: ', '', regex=False)
    agr = []
    for cls, g in rc.groupby('cls'):
        g2 = g[~g.na]
        gb = rb.loc[g.source_id]
        gb = gb[~gb.na].merge(g[['source_id', 'a_verdict']].set_index('source_id'), left_index=True, right_index=True)
        kk, nn = int((gb.verdict == gb.a_verdict).sum()), len(gb)
        lo, hi = wilson(kk, nn)
        fk = int((g2.verdict == g2.a_verdict).sum())
        N = int(g.stratum_size.iloc[0])
        flo, fhi = wilson(fk, len(g2))
        row = dict(a_class=cls, stratum_size=N, read=len(g), no_local_text=int(len(g) - nn), agree=kk,
                   readable=nn, rate=round(kk / nn, 3) if nn else None, ci95_low=round(lo, 3), ci95_high=round(hi, 3),
                   final_agree=f'{fk}/{len(g2)}', final_rate=round(fk / len(g2), 3), final_ci95_low=round(flo, 3),
                   final_ci95_high=round(fhi, 3))
        if cls == 'RESOLVED_BY_RULE':
            same = g2[g2.verdict == 'RESOLVED_BY_RULE']
            row['same_rule_code'] = f'{int((same.rule_code == same.a_rule).sum())}/{len(same)}'
        for src, gg in gb.merge(g[['source_id', 'verdict_source']].set_index('source_id'), left_index=True,
                                right_index=True).groupby('verdict_source'):
            row[f'blind_agree_{src}'] = f'{int((gg.verdict == gg.a_verdict).sum())}/{len(gg)}'
        row.update({f'blind_to_{v}': int((gb.verdict == v).sum()) for v in CLASSES})
        agr.append(row)
    agr = pd.DataFrame(agr)
    tot_k, tot_n = int(agr.agree.sum()), int(agr.readable.sum())
    lo, hi = wilson(tot_k, tot_n)
    agr.loc[len(agr)] = dict(a_class='ALL (unweighted)', stratum_size=int(agr.stratum_size.sum()),
                             read=int(agr.read.sum()), no_local_text=int(agr.no_local_text.sum()), agree=tot_k,
                             readable=tot_n, rate=round(tot_k / tot_n, 3), ci95_low=round(lo, 3), ci95_high=round(hi, 3))
    agr.to_csv(OUT / 'part2_recheck_agreement.csv', index=False)
    print(agr[['a_class', 'stratum_size', 'readable', 'agree', 'rate', 'ci95_low', 'ci95_high']].to_string(index=False))

    # Read-confirmed counts. Items one audit decided and nobody re-read are counted in no verdict.
    unread = f[f.status == 'single branch, unread']
    count_rows = []
    targets = [(v, None) for v in CLASSES] + [('DISSOLVED', None), ('GENUINE_DEFECT', 'material'), ('GENUINE_DEFECT', 'cosmetic')]
    for v, mat in targets:
        def hit(frame):
            if v == 'DISSOLVED':
                return frame.verdict.isin(DISSOLVED)
            h = frame.verdict == v
            if mat:
                h &= frame.materiality.fillna('') == mat
            return h
        label = v + (f' ({mat})' if mat else '')
        conf_both = int((hit(f) & (f.status == 'confirmed: both branches')).sum())
        conf_read = int((hit(f) & (f.status == 'confirmed: merge reading')).sum())
        count_rows.append(dict(verdict=label, read_confirmed=conf_both + conf_read, confirmed_both_branches=conf_both,
                               confirmed_merge_reading=conf_read, unread_single_branch_items=len(unread)))
    e = pd.DataFrame(count_rows)
    e.to_csv(OUT / 'part2_counts.csv', index=False)
    print(e.to_string(index=False))
    print(f.status.value_counts().to_string())


if __name__ == '__main__':
    main()
