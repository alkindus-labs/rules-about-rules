"""Most-overridden US Code sections: the union of both branches' extracted override statements.

Audit A (out/part3_edges.parquet) links a statement to a target through the Code's own cross-reference links, so it
misses targets cited as "31 U.S.C. 1342" with no link. Audit B (operators_*.parquet) reads "shall not be subject to"
as the yielding "subject to" and does not resolve "subsection (a) of section 1013 of title 5", so it misses those.
A section counts once per target if either branch found a statement in it that overrides any part of the target.
Counts are lower bounds: a statement neither extractor resolved is missed. Writes out/most_overridden.csv.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
I = ROOT / 'data/inputs'


def main():
    e = pd.read_parquet(I / 'a/out/part3_edges.parquet')
    e = e[(e.winner_section != e.loser_section) & ~e.excluded.fillna(False).astype(bool)]
    cl = e[['loser_section', 'winner_section']].rename(columns={'loser_section': 'target', 'winner_section': 'section'})
    o = pd.concat([pd.read_parquet(p) for p in sorted((I / 'b/out').glob('operators_*.parquet'))])
    o = o[o.loser.fillna('') != '']
    o['target'] = o.loser.str.extract(r'^(/us/usc/t[^/]+/s[^/]+)')[0]
    cx = o[o.target != o.section][['target', 'section']].dropna()
    u = pd.concat([cl.assign(branch='A'), cx.assign(branch='B')]).drop_duplicates()
    g = u.groupby(['target', 'section']).branch.agg(lambda s: '+'.join(sorted(set(s)))).reset_index()
    t = g.groupby('target').agg(sections=('section', 'nunique'),
                                A=('branch', lambda s: int(s.str.contains('A').sum())),
                                B=('branch', lambda s: int(s.str.contains('B').sum())),
                                both=('branch', lambda s: int((s == 'A+B').sum())))
    t = t.sort_values('sections', ascending=False).head(15).reset_index()
    t.to_csv(ROOT / 'out/most_overridden.csv', index=False)
    print(t.to_string(index=False))


if __name__ == '__main__':
    main()
