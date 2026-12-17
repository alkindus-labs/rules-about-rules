"""Join the two blind readings of Lexifina's 1,516 logic faults into full/contradictions.csv.

A fault is "no problem" only when both readers say it falls, and "real" only when both say it stands. Anything else is
"readers disagree". It counts as material only when both readers say material, and as live only when neither reader says
the rule is spent. The script stops if either reader is missing an item, repeats one, or left one blank."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FULL, OUT = ROOT / 'full', ROOT / 'out'


def reader(n, ids):
    d = pd.DataFrame([json.loads(x) for x in (FULL / f'reader{n}.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()])
    assert len(d) == len(ids) == d.id.nunique() and set(d.id) == ids, f'reader {n}: ids do not match'
    assert d.answer.isin(['falls', 'stands']).all(), f'reader {n}: blank answer'
    assert d[d.answer == 'stands'].materiality.isin(['material', 'cosmetic']).all(), f'reader {n}: blank materiality'
    return d.set_index('id')


def build():
    p2 = pd.read_parquet(OUT / 'part2_merged.parquet').set_index('source_id')
    r1, r2 = reader(1, set(p2.index)), reader(2, set(p2.index))
    cured = pd.read_csv(OUT / 'lexifina_logic_index.csv').set_index('source_id').has_drafting
    d = pd.DataFrame({'citation': p2.citation, 'kind': p2.kind})
    d['lexifina_status'] = pd.Series(d.index, index=d.index).map(cured).map({True: 'cured', False: 'stands behind'}).fillna('withdrew or set aside')
    for name, r in (('gemini', r1), ('claude', r2)):
        for c in ('answer', 'reason_code', 'materiality', 'spent'):
            d[f'{name}_{c}'] = r[c]
    a, b = d.gemini_answer, d.claude_answer
    d['result'] = 'readers disagree'
    d.loc[(a == 'stands') & (b == 'stands'), 'result'] = 'real'
    d.loc[(a == 'falls') & (b == 'falls'), 'result'] = 'no problem'
    both = (d.gemini_materiality == 'material') & (d.claude_materiality == 'material')
    d['material'] = (d.result == 'real') & both
    d['live'] = ~(d.gemini_spent.astype(bool) | d.claude_spent.astype(bool))
    return d.rename_axis('source_id').sort_index()


if __name__ == '__main__':
    d = build()
    d.to_csv(FULL / 'contradictions.csv')
    print(pd.crosstab(d.lexifina_status, d.result, margins=True).to_string())
