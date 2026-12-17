"""Combine the blind Part 1 re-check readings with the branch verdicts they test.

Reads review/merged/readings/p1_recheck_raw/*.csv (my blind verdicts),
review/merged/samples/p1_recheck_sample.csv (stratum of each item) and the
branch verdicts in out/part1_merged.parquet, and writes
review/merged/readings/p1_recheck_all.csv plus a per-stratum agreement table
out/p1_recheck_agreement.csv.

Agreement is at verdict level. Items I could not decide for lack of local text
(UNKNOWN with a reason naming missing text or a needed older edition) are
'n/a' and leave the branch verdict in place.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from stats import wilson  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RD = ROOT / 'review/merged/readings'


def main():
    s = pd.read_csv(ROOT / 'review/merged/samples/p1_recheck_sample.csv', dtype=str)
    raw = pd.concat([pd.read_csv(f, dtype=str) for f in sorted((RD / 'p1_recheck_raw').glob('*.csv'))]).fillna('')
    p = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    p = p.set_index('source_id')
    d = s.merge(raw, on='source_id', how='left')
    assert d.verdict.notna().all(), 'unread items'

    def branch(r):
        q = p.loc[r.source_id]
        if r.stratum.startswith('A:'):
            return q.cl_verdict, q.cl_code
        if r.stratum.startswith('B:'):
            return q.cx_verdict, q.cx_code
        # merge strata: every pipeline-bug fix sets RESOLVED_BY_RULE R5 (see part1_merge.fixes)
        return 'RESOLVED_BY_RULE', 'R5'

    bv = d.apply(branch, axis=1, result_type='expand')
    d['branch_verdict'] = bv[0].fillna('')
    d['branch_code'] = bv[1].fillna('')
    unver = (d.verdict == 'UNKNOWN') & d.reason.str.contains('No local text|needs the', regex=True)
    d['agrees'] = (d.verdict == d.branch_verdict).map({True: 'yes', False: 'no'})
    d.loc[unver, 'agrees'] = 'n/a'
    rbr = (d.verdict == 'RESOLVED_BY_RULE') & (d.branch_verdict == 'RESOLVED_BY_RULE')
    d['code_agrees'] = ''
    d.loc[rbr, 'code_agrees'] = (d.loc[rbr, 'rule_code'] == d.loc[rbr, 'branch_code']).map({True: 'yes', False: 'no'})
    d['open_question'] = d.reason.str.contains('see open question')
    cols = ['source_id', 'stratum', 'stratum_size', 'branch_verdict', 'branch_code', 'verdict', 'rule_code', 'subtype',
            'materiality', 'reason', 'agrees', 'code_agrees', 'open_question']
    d[cols].to_csv(RD / 'p1_recheck_all.csv', index=False)

    rows = []
    for st, g in d.groupby('stratum'):
        v = g[g.agrees != 'n/a']
        k, n = int((v.agrees == 'yes').sum()), len(v)
        lo, hi = wilson(k, n) if n else (float('nan'), float('nan'))
        mine = v[v.agrees == 'no'].verdict.value_counts().to_dict()
        rows.append(dict(stratum=st, N=int(g.stratum_size.iloc[0]), read=len(g), unverifiable=int((g.agrees == 'n/a').sum()),
                         n=n, agree=k, rate=k / n if n else float('nan'), lo=lo, hi=hi,
                         code_agree=f"{(g.code_agrees == 'yes').sum()}/{(g.code_agrees != '').sum()}",
                         my_verdicts_when_disagreeing='; '.join(f'{a} {b}' for a, b in mine.items())))
    t = pd.DataFrame(rows)
    t.to_csv(ROOT / 'out/p1_recheck_agreement.csv', index=False)
    pd.set_option('display.width', 250)
    print(t.to_string(index=False, float_format=lambda x: f'{x:.2f}'))
    tot = d[d.agrees != 'n/a']
    print('overall', (tot.agrees == 'yes').sum(), len(tot), 'unverifiable', (d.agrees == 'n/a').sum())


if __name__ == '__main__':
    main()
