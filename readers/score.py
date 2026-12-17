"""Score a reader's answers against the settled verdicts.

    python readers/score.py <responses.jsonl or .csv> [--answers readers/answers.csv]

Each response needs `id` (R001-R200) and either the four fields `verdict`, `rule_code`, `subtype`, `materiality`, or a
`text` field holding the five-line answer the prompt asks for. Prints, with 95% Wilson intervals:
  - agreement on the verdict (the Appendix A step), overall and by settled verdict;
  - agreement on "does the reported problem stand" (GENUINE_DEFECT or not), with Cohen's kappa;
  - agreement on the rule code where both say RESOLVED_BY_RULE, and on materiality where both say GENUINE_DEFECT;
  - the confusion table.
Missing or unparseable answers count as disagreements and are reported separately."""
import argparse
import json
import math
import re
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
VERDICTS = ['TEXT_MISMATCH', 'MISREAD', 'NO_OVERLAP', 'SATISFIABLE', 'RESOLVED_BY_RULE', 'OPEN_TERM', 'GENUINE_DEFECT',
            'UNKNOWN']


def wilson(k, n, z=1.96):
    if n == 0:
        return float('nan'), float('nan')
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - s) / d, (c + s) / d


def parse_text(t):
    out = {}
    for f in ('verdict', 'rule_code', 'subtype', 'materiality'):
        m = re.search(rf'^\s*{f}\s*:\s*(.*)$', str(t), re.M | re.I)
        out[f] = m.group(1).strip() if m else ''
    return out


def norm(r):
    v = str(r.get('verdict', '') or '').strip().upper().replace(' ', '_')
    v = v if v in VERDICTS else ''
    code = re.search(r'R(10|[1-9])\b', str(r.get('rule_code', '') or '').upper())
    sub = re.search(r'D[1-5]', str(r.get('subtype', '') or '').upper())
    mat = str(r.get('materiality', '') or '').strip().lower()
    return dict(verdict=v, rule_code=code.group(0) if code else '', subtype=sub.group(0) if sub else '',
                materiality=mat if mat in ('material', 'cosmetic', 'undetermined') else '')


def load_responses(path):
    p = Path(path)
    if p.suffix == '.jsonl':
        rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    else:
        rows = pd.read_csv(p, dtype=str).fillna('').to_dict('records')
    out = []
    for r in rows:
        fields = parse_text(r['text']) if 'text' in r and not r.get('verdict') else r
        out.append(dict(id=r['id'], **norm(fields)))
    return pd.DataFrame(out).drop_duplicates('id', keep='last')


def kappa(a, b):
    n = len(a)
    po = (a == b).mean()
    pe = sum((a == x).mean() * (b == x).mean() for x in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else float('nan'), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('responses')
    ap.add_argument('--answers', default=str(HERE / 'answers.csv'))
    a = ap.parse_args()
    key = pd.read_csv(a.answers, dtype=str).fillna('')
    resp = load_responses(a.responses)
    m = key.merge(resp, on='id', how='left', suffixes=('', '_r')).fillna('')
    missing = int((m.verdict_r == '').sum())
    m['agree'] = m.verdict == m.verdict_r
    k, n = int(m.agree.sum()), len(m)
    lo, hi = wilson(k, n)
    print(f'Items: {n}; missing or unparseable answers: {missing}')
    print(f'Verdict agreement: {k}/{n} = {k / n:.1%} (95% CI {lo:.1%}-{hi:.1%})\n')
    print('By settled verdict:')
    for v, g in m.groupby('verdict'):
        kk, nn = int(g.agree.sum()), len(g)
        l, u = wilson(kk, nn)
        print(f'  {v:<17} {kk:>3}/{nn:<3} {kk / nn:6.1%}  ({l:.1%}-{u:.1%})')
    stand = m.verdict == 'GENUINE_DEFECT'
    stand_r = m.verdict_r == 'GENUINE_DEFECT'
    kk = int((stand == stand_r).sum())
    l, u = wilson(kk, n)
    kap, _ = kappa(stand.astype(int), stand_r.astype(int))
    print(f'\nDoes the problem stand (GENUINE_DEFECT vs not): {kk}/{n} = {kk / n:.1%} ({l:.1%}-{u:.1%}); kappa {kap:.2f}')
    rb = m[(m.verdict == 'RESOLVED_BY_RULE') & (m.verdict_r == 'RESOLVED_BY_RULE') & (m.rule_code != '')]
    if len(rb):
        kk = int((rb.rule_code == rb.rule_code_r).sum())
        l, u = wilson(kk, len(rb))
        print(f'Rule code, where both say RESOLVED_BY_RULE: {kk}/{len(rb)} ({l:.1%}-{u:.1%})')
    gd = m[(m.verdict == 'GENUINE_DEFECT') & (m.verdict_r == 'GENUINE_DEFECT') & (m.materiality != '')]
    if len(gd):
        kk = int((gd.materiality == gd.materiality_r).sum())
        l, u = wilson(kk, len(gd))
        print(f'Materiality, where both say GENUINE_DEFECT: {kk}/{len(gd)} ({l:.1%}-{u:.1%})')
    print('\nConfusion (rows: settled verdict; columns: reader):')
    print(pd.crosstab(m.verdict, m.verdict_r.replace('', '(none)')).to_string())


if __name__ == '__main__':
    main()
