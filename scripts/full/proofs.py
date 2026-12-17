"""Index what each of Lexifina's 1,143 logic-fault proofs assumes, from a clone of lean-us-law at 07d1dc1.

    python scripts/full/proofs.py path/to/lean-us-law

Writes full/lean_proofs.csv, one row per proof:
  no_compliance  the proof says no one, or no value, can comply with everything the law says
  figures        how its figures are read: 'exact number', 'exact text', 'yes or no', 'duty', or blank
  uses_limit     it uses the library's type for minimums and maximums (Limit, Kernel/Comply.lean)
  uses_time      it uses the library's law-at-a-date tools (Versioned, VLaw, Kernel/Time.lean)
  uses_rank      it uses precedence by rank or date (prevailing_by_rank, posterior_consistent)
  uses_specific  it uses specific over general (MoreSpecific, specialis_pair)"""
import re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
KIND = {'(exact Nat)': 'exact number', '(exact String)': 'exact text', '(exact Bool)': 'yes or no', 'Norm.semantics': 'duty'}


def build(repo):
    rows = []
    for f in sorted((repo / 'Logic/Faults').rglob('*.lean')):
        t = f.read_text(encoding='utf-8')
        for m in re.finditer(r'(?ms)^namespace Logic\.Faults\.F([0-9a-f]{12})(.*?)^end Logic\.Faults\.F\1', t):
            b = m.group(2)
            s = re.search(r'Compliable (\(exact \w+\)|[\w.]+)', b)
            use = lambda p: bool(re.search(p, b))
            rows.append(dict(source_id=m.group(1), lean_file=str(f.relative_to(repo)), no_compliance='theorem noCompliance' in b,
                             figures=KIND.get(s.group(1), s.group(1)) if s else '', uses_limit=use(r'\bLimit\b'),
                             uses_time=use(r'\b(Versioned|VLaw|onDay)\b'), uses_rank=use(r'prevailing_by_rank|posterior_consistent'),
                             uses_specific=use(r'MoreSpecific|specialis_pair')))
    return pd.DataFrame(rows).sort_values('source_id')


if __name__ == '__main__':
    d = build(Path(sys.argv[1]))
    assert len(d) == d.source_id.nunique() == 1143
    d.to_csv(ROOT / 'full/lean_proofs.csv', index=False)
    print(d[['no_compliance', 'uses_limit', 'uses_time', 'uses_rank', 'uses_specific']].sum().to_string())
    print(d[d.no_compliance].figures.value_counts().to_string())
