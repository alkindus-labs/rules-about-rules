"""Part 2: lists for reading. (a) both branches decided and differ; (b) Audit B decided, Audit A UNKNOWN; (c) blind re-check
sample of A-only conclusions: 20 per verdict class by stable hash (census where the class is smaller).
Writes review/merged/samples/p2_read_list.csv and packets review/merged/packets/p2_NN.md (blind: no verdicts or reasons)."""
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from sample import hsample  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CXV = {'A1': 'TEXT_MISMATCH', 'A2': 'MISREAD', 'A3': 'NO_OVERLAP', 'A4': 'SATISFIABLE', 'A8': 'UNKNOWN'}


def load():
    c = pd.read_parquet(ROOT / 'data/inputs/a/out/part2_logic_faults.parquet')
    x = pd.read_parquet(ROOT / 'data/inputs/b/out/logic.parquet').rename(columns={'id': 'source_id'})
    m = c.merge(x[['source_id', 'verdict', 'rule_code', 'subtype', 'materiality', 'reason', 'source_words', 'other_words',
                   'other_url', 'method', 'confidence']].add_prefix('cx_').rename(columns={'cx_source_id': 'source_id'}),
                on='source_id', how='outer')
    return m


def main():
    m = load()
    dec = lambda v: v not in ('UNKNOWN', None) and isinstance(v, str)  # noqa: E731
    both = m[m.verdict.map(dec) & m.cx_verdict.map(dec)]
    print('both decided', len(both), 'agree', (both.verdict == both.cx_verdict).sum())
    rows = []
    for r in both[both.verdict != both.cx_verdict].itertuples():
        rows.append((r.source_id, 'disagreement'))
    for r in m[~m.verdict.map(dec) & m.cx_verdict.map(dec)].itertuples():
        rows.append((r.source_id, 'B only'))
    single = m[m.verdict.map(dec) & ~m.cx_verdict.map(dec)]
    for v, g in single.groupby('verdict'):
        for sid in hsample(list(g.source_id), 20, 'merge-p2-recheck-2026'):
            rows.append((sid, f'A only: {v}'))
    t = pd.DataFrame(rows, columns=['source_id', 'list']).drop_duplicates('source_id')
    sizes = single.verdict.value_counts().to_dict()
    t['stratum_size'] = t.list.map(lambda s: sizes.get(s.split(': ')[1]) if s.startswith('A only') else None)
    t = t.sort_values('source_id', key=lambda s: s.map(lambda z: __import__('hashlib').sha256(('p2order' + z).encode()).hexdigest()))
    t.to_csv(ROOT / 'review/merged/samples/p2_read_list.csv', index=False)
    print(t.list.value_counts().to_string())
    mm = m.set_index('source_id')
    out = []
    for i, r in enumerate(t.itertuples(), 1):
        q = mm.loc[r.source_id]
        pw = str(q.provision_words_official or q.cx_source_words or '')[:700]
        ow = str(q.cx_other_words or '')[:500]
        out.append(f'### {i}. [{r.source_id}] {q.kind} · {q.citation} ↔ {q.target_citation or ""}\n'
                   f'L: {str(q.lexifina_explanation)[:300]}\nP: {pw}\nO: {ow}\nURL: {q.official_url} | {q.cx_other_url}\n')
    for k in range(0, len(out), 30):
        (ROOT / f'review/merged/packets/p2_{k // 30 + 1:02d}.md').write_text('\n'.join(out[k:k + 30]))


if __name__ == '__main__':
    main()
