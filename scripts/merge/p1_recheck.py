"""Part 1 single-branch re-check: draw a stratified random sample of conclusions only one branch reached, and write
blind compact packets (no branch verdict, mechanism, rule or reason; strata mixed in hash order).

    python scripts/merge/p1_recheck.py sample   -> review/merged/samples/p1_recheck_sample.csv
    python scripts/merge/p1_recheck.py packets  -> review/merged/packets/p1_recheck_<k>.md (batches of 30)
    python scripts/merge/p1_recheck.py score    -> precision per stratum from review/merged/readings/p1_recheck_*.csv

Strata: the deciding branch's mechanism (Audit A's or Audit B's) among items the other branch left UNKNOWN, plus the two
merge bug fixes. 20 per stratum (all when fewer). The temporal strata reuse the 45 timing-gap readings."""
import hashlib
import re
import sys
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/merge'))
from sample import hsample
from stats import wilson
W = ROOT / 'data/work'
KEY = 'merge-p1-recheck-2026'
N = 20


def strata(m):
    s = m.copy()
    s['stratum'] = ''
    cl = s.settled_by == 'A only'
    s.loc[cl, 'stratum'] = 'A:' + s.loc[cl, 'cl_mech']
    cx = s.settled_by == 'B only'
    s.loc[cx, 'stratum'] = 'B:' + s.loc[cx, 'cx_mech']
    bf = s.settled_by.str.startswith('bugfix')
    s.loc[bf, 'stratum'] = 'merge:' + s.loc[bf, 'settled_by']
    return s[s.stratum != '']


def draw():
    m = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    s = strata(m)
    prior = pd.read_csv(ROOT / 'review/merged/samples/timing_gap_sample.csv', dtype=str)
    rows = []
    for st, g in s.groupby('stratum'):
        ids = list(g.source_id)
        if st == 'A:temporal_applicability':
            continue  # 30 already read (timing_gap_sample.csv)
        if st == 'A:temporal_applicability_reg_dated':
            ids = [i for i in ids if i not in set(prior.source_id)]
            take = hsample(ids, 5, KEY)
        else:
            take = hsample(ids, N, KEY)
        rows += [(i, st, len(g)) for i in take]
    d = pd.DataFrame(rows, columns=['source_id', 'stratum', 'stratum_size'])
    d['order'] = d.source_id.map(lambda i: hashlib.sha256(('order' + i).encode()).hexdigest())
    d = d.sort_values('order').drop(columns='order').reset_index(drop=True)
    d.to_csv(ROOT / 'review/merged/samples/p1_recheck_sample.csv', index=False)
    print(d.stratum.value_counts().to_string(), len(d))


def ws(x):
    return re.sub(r'\s+', ' ', str(x or '')).strip()


def around(text, words, b=220, a=260):
    text = ws(text)
    w = ws(words)
    i = text.find(w) if w else -1
    if i < 0 and w:
        mm = re.search(re.escape(w[:20]).replace(r'\ ', r'\s*'), text)
        i = mm.start() if mm else -1
    if i < 0:
        return text[:b + a]
    return ('…' if i > b else '') + text[max(0, i - b): i + len(w) + a] + '…'


def tbl(name, col, val, cols):
    t = pq.read_table(W / f'{name}.parquet', columns=cols, filters=[(col, '=', val)]).to_pandas()
    if t.empty and name.startswith('usc') and '-' in val:
        t = pq.read_table(W / f'{name}.parquet', columns=cols, filters=[(col, '=', val.replace('-', '–'))]).to_pandas()
    return t


from functools import lru_cache


@lru_cache(None)
def _subdiv_ids():
    return pq.read_table(W / 'usc_subdivs.parquet', columns=['identifier']).to_pandas().identifier


@lru_cache(None)
def _ecfr_index():
    return pq.read_table(W / 'ecfr_sections.parquet', columns=['title', 'section', 'part']).to_pandas().astype(str)


def target(tid, tcit):
    out = []
    if tid.startswith('/us/usc/'):
        sec = re.match(r'(/us/usc/t[^/]+/s[^/]+)', tid).group(1)
        t = tbl('usc_sections', 'identifier', sec, ['heading', 'status'])
        st = 'NOT IN release point 119-154' if t.empty else (t.status.iloc[0] or 'live')
        out.append(f'T: {tcit} [{sec.split("/")[-1]}] status={st}; {ws(t.heading.iloc[0])[:90] if not t.empty else ""}')
        if st == 'live' and tid != sec:
            p = tbl('usc_subdivs', 'identifier', tid, ['identifier'])
            if p.empty:
                kids = pd.DataFrame({'identifier': _subdiv_ids()})
                depth = tid[len(sec):].count('/')
                pre = sec + '/'
                labs = sorted({k[len(sec):] for k in kids.identifier if k.startswith(pre) and k[len(sec):].count('/') == depth})
                out.append(f'   subdivision {tid[len(sec):]} NOT FOUND; present at that level: {", ".join(labs[:25])}')
        n = tbl('usc_notes', 'section', sec, ['topic', 'heading', 'text'])
        pri = ['removalDescription', 'codification', 'dispositionOfSections', 'transferOfFunctions', 'effectiveDate', 'savings']
        n = n[n.topic.isin(pri)]
        n['o'] = n.topic.map(pri.index)
        for r in n.sort_values('o').head(3).itertuples():
            out.append(f'   [{r.topic}] {ws(r.text)[:300]}')
    elif tid.startswith('/us/cfr/'):
        mm = re.match(r'/us/cfr/t(\d+)/s([^/]+)', tid)
        if mm:
            sec = f'/us/cfr/t{mm.group(1)}/s{mm.group(2)}'
            t = tbl('ecfr_sections', 'identifier', sec, ['heading', 'text', 'reserved'])
            if t.empty:
                out.append(f'T: {tcit}: section NOT in eCFR 2026-12-11')
                part = mm.group(2).split('.')[0]
                sib = _ecfr_index()
                sib = sib[(sib.title.astype(str) == mm.group(1)) & sib.section.astype(str).str.startswith(part + '.')]
                out.append(f'   part {part} sections now: ' + ', '.join(sib.section.astype(str).head(30)) + (' …' if len(sib) > 30 else '') if len(sib) else f'   part {part}: no sections in eCFR')
            else:
                out.append(f'T: {tcit}: section present ({ws(t.heading.iloc[0])[:90]}); reserved={t.reserved.iloc[0]}')
                if tid != sec:
                    p = tbl('ecfr_paras', 'identifier', tid, ['identifier'])
                    if p.empty:
                        allp = tbl('ecfr_paras', 'section', sec, ['identifier'])
                        depth = tid[len(sec):].count('/')
                        labs = [k[len(sec):] for k in allp.identifier if k[len(sec):].count('/') == depth]
                        out.append(f'   paragraph {tid[len(sec):]} NOT FOUND; present at that level: {", ".join(labs[:25])}')
                    else:
                        out.append(f'   paragraph {tid[len(sec):]} present')
        else:
            mm = re.match(r'/us/cfr/t(\d+)/p([^/]+)', tid)
            if mm:
                sib = _ecfr_index()
                k = ((sib.title.astype(str) == mm.group(1)) & (sib.part.astype(str) == mm.group(2))).sum()
                out.append(f'T: {tcit}: part {mm.group(2)} has {k} sections in eCFR 2026-12-11')
            else:
                out.append(f'T: {tcit} ({tid})')
    else:
        out.append(f'T: {tcit} ({tid or "no id"})')
    return '\n'.join(out)


def citing(r):
    pid = str(r.provision_id)
    if pid.startswith('/us/cfr/'):
        mm = re.match(r'/us/cfr/t(\d+)/s([^/]+)', pid)
        if mm:
            t = tbl('ecfr_sections', 'identifier', f'/us/cfr/t{mm.group(1)}/s{mm.group(2)}', ['heading', 'text'])
            if not t.empty:
                return ws(t.heading.iloc[0])[:80], ws(t.text.iloc[0])
    if pid.startswith('/us/usc/'):
        mm = re.match(r'(/us/usc/t[^/]+/s[^/]+)', pid)
        t = tbl('usc_sections', 'identifier', mm.group(1), ['heading', 'text', 'status'])
        if not t.empty:
            return ws(t.heading.iloc[0])[:80], ws(t.text.iloc[0])
    return '', ''


def packets():
    s = pd.read_csv(ROOT / 'review/merged/samples/p1_recheck_sample.csv', dtype=str)
    m = pd.read_parquet(ROOT / 'out/part1_merged.parquet').set_index('source_id')
    lex = pd.read_csv(ROOT / 'data/raw/repos/lean-us-law/results/faults.csv', dtype=str,
                      usecols=['id', 'explanation', 'words']).fillna('').set_index('id')
    out_dir = ROOT / 'review/merged/packets'
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    for b in range(start, len(s), 30):
        lines = []
        for n, sid in enumerate(s.source_id[b:b + 30], b + 1):
            r = m.loc[sid]
            words = lex.loc[sid, 'words'] if sid in lex.index else r.lex_words
            head, text = citing(r)
            lines.append(f'### {n}. [{sid}] {r.citation} → {r.target_citation} ({r.kind}, {r.basis}, {r.corpus})')
            lines.append(f'W: "{ws(words)[:140]}"  | claim: {ws(lex.loc[sid, "explanation"])[:150] if sid in lex.index else ""}')
            if text:
                lines.append(f'C: {head} :: {around(text, words)}')
            else:
                lines.append('C: (no official citing text in the local corpus)')
            lines.append(target(str(r.target_id), r.target_citation))
            lines.append('')
        (out_dir / f'p1_recheck_{b // 30 + 1:02d}.md').write_text('\n'.join(lines))
    print('batches', (len(s) + 29) // 30)


def score():
    s = pd.read_csv(ROOT / 'review/merged/samples/p1_recheck_sample.csv', dtype=str)
    r = pd.concat([pd.read_csv(f, dtype=str) for f in sorted((ROOT / 'review/merged/readings').glob('p1_recheck_*.csv'))])
    d = s.merge(r, on='source_id', how='left')
    g = d.groupby('stratum').agg(n=('agrees', lambda x: x.notna().sum()), ok=('agrees', lambda x: (x == 'yes').sum()),
                                 size=('stratum_size', 'first'))
    g['lo'], g['hi'] = zip(*[wilson(int(o), int(n)) if int(n) else (0, 1) for o, n in zip(g.ok, g.n)])
    print(g.to_string())
    return g


if __name__ == '__main__':
    {'sample': draw, 'packets': packets, 'score': score}[sys.argv[1]]()
