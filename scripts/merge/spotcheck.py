"""Build spotcheck/: 60 items for a two-hour human check of the merged verdicts.

Strata (all items drawn from verdicts settled by reading, by stable hash, never by hand):
  Part 1 reference faults 20, Part 2 logic faults 20, Parts 3-5 (cycles, Authority notes, number drift, material
  defects) 14, and 6 calibration items whose answer is fixed by the brief or by unambiguous text. Calibration pages
  show no verdict: the checker decides them first, and spotcheck/calibration_key.csv gives the answer.
Writes spotcheck/pages/NN.md, spotcheck/items.csv, spotcheck/calibration_key.csv, spotcheck/CHECKLIST.md."""
import hashlib
import re
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/merge'))
import packets_part1 as pk  # noqa: E402
from p2_lists import load as p2load  # noqa: E402

OUT = ROOT / 'spotcheck'
SEED = 'spotcheck-2026-12-15'
RULES = {'R1': 'express priority words', 'R2': 'specific over general', 'R3': 'later over earlier',
         'R4': 'higher over lower', 'R5': 'a deeming or redirect clause', 'R6': 'temporal applicability',
         'R7': 'an interpretation statute', 'R8': 'positive-law status', 'R9': 'editorial move or Act-relative reference',
         'R10': 'another rule, named in the reason'}


def h(x):
    return hashlib.sha256((SEED + str(x)).encode()).hexdigest()


def pick(df, n, key='source_id', exclude=()):
    df = df[~df[key].isin(exclude)]
    return df.assign(_h=df[key].map(h)).sort_values('_h').head(n).drop(columns='_h')


def usc_link(cit):
    m = re.match(r'(\d+)\s+U\.S\.C\.\s+([0-9A-Za-z\-]+)', str(cit))
    return (f'https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title{m.group(1)}-section{m.group(2)}'
            f'&num=0&edition=prelim') if m else ''


def cfr_link(cit):
    m = re.match(r'(\d+)\s+CFR\s+(?:part\s+)?([0-9A-Za-z.\-]+)', str(cit))
    if not m:
        return ''
    t, s = m.group(1), m.group(2).rstrip('.')
    return f'https://www.ecfr.gov/on/2026-12-11/title-{t}/' + (f'section-{s}' if '.' in s else f'part-{s}')


def link(cit):
    return usc_link(cit) or cfr_link(cit)


def verdict_line(v, code, sub, mat):
    s = v
    if code:
        s += f' {code} ({RULES.get(code, code)})'
    if sub:
        s += f' {sub}'
    if mat:
        s += f', {mat}'
    return s


def clip(s, n=900):
    s = pk.ws(s)
    return s if len(s) <= n else s[:n] + ' …'


# ---------------- Part 1
def part1_items(exclude):
    m = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    read = set(pd.read_csv(ROOT / 'review/merged/readings/p1_recheck_all.csv', dtype=str).source_id)
    tg = pd.read_csv(ROOT / 'review/merged/readings/timing_gap_readings.csv', dtype=str)
    read |= set(tg.source_id)
    readby = m.settled_by.str.contains('reading|re-check', na=False)
    pool = m[(m.source_id.isin(read) | readby) & (m.verdict != 'UNKNOWN') & ~m.open_question.fillna(False).astype(bool)]
    pool = pool[pool.citing_url.fillna('').ne('') | pool.provision_id.fillna('').str.startswith('/us/')]
    strata = [
        ('RBR R5', (pool.verdict == 'RESOLVED_BY_RULE') & (pool.rule_code == 'R5'), 3),
        ('RBR R6', (pool.verdict == 'RESOLVED_BY_RULE') & (pool.rule_code == 'R6'), 3),
        ('RBR other', (pool.verdict == 'RESOLVED_BY_RULE') & ~pool.rule_code.isin(['R5', 'R6']), 2),
        ('MISREAD', pool.verdict == 'MISREAD', 4),
        ('TEXT_MISMATCH', pool.verdict == 'TEXT_MISMATCH', 1),
        ('NO_OVERLAP', pool.verdict == 'NO_OVERLAP', 1),
        ('GD cosmetic', (pool.verdict == 'GENUINE_DEFECT') & (pool.materiality == 'cosmetic'), 4),
        ('GD material', (pool.verdict == 'GENUINE_DEFECT') & (pool.materiality == 'material'), 2),
    ]
    rows = []
    for name, mask, n in strata:
        s = pick(pool[mask].drop_duplicates('citation'), n, exclude=exclude)
        for r in s.itertuples():
            rows.append(('Part 1', name, r.source_id))
    return rows


def part1_page(fid):
    m = pd.read_parquet(ROOT / 'out/part1_merged.parquet').set_index('source_id').loc[fid]
    lex, _, _ = pk.load({fid})
    r = lex.loc[fid]
    pid = r.provision_id
    if pid.startswith('/us/cfr/'):
        head, text = pk.cfr_text(pid)
    elif pid.startswith('/us/usc/'):
        head, text, _ = pk.usc_text(pid)
    else:
        head, text = '', ''
    claim = (f"Lexifina reports that {r.citation} cites {r.target_citation or '(no target given)'} and that the cited "
             f"place does not exist or does not say what is cited ({r.kind}, basis: {r.basis}).")
    texts = [f'**Citing text** ({r.citation}; the words Lexifina flags: "{clip(r.words, 200)}"):',
             '', '> ' + clip(pk.around(text, r.words), 1100) if text else '> (no official text located)', '',
             '**Cited place, official status and notes:**', '', '```', clip(pk.target_block(r.target_id, r.target_citation), 1300), '```']
    links = [x for x in [m.citing_url or link(r.citation), link(r.target_citation)] if x]
    return claim, texts, links, verdict_line(m.verdict, m.rule_code, m.defect_subtype, m.materiality), m.reason


# ---------------- Part 2
def part2_items(exclude):
    p = pd.read_parquet(ROOT / 'out/part2_merged.parquet')
    pool = p[(p.status != 'single branch, unread') & (p.verdict != 'UNKNOWN')]
    strata = [('SATISFIABLE', pool.verdict == 'SATISFIABLE', 4), ('RESOLVED_BY_RULE', pool.verdict == 'RESOLVED_BY_RULE', 4),
              ('MISREAD', pool.verdict == 'MISREAD', 3), ('NO_OVERLAP', pool.verdict == 'NO_OVERLAP', 2),
              ('OPEN_TERM', pool.verdict == 'OPEN_TERM', 2),
              ('GD cosmetic', (pool.verdict == 'GENUINE_DEFECT') & (pool.materiality == 'cosmetic'), 2),
              ('GD material', (pool.verdict == 'GENUINE_DEFECT') & (pool.materiality == 'material'), 3)]
    rows = []
    for name, mask, n in strata:
        for r in pick(pool[mask], n, exclude=exclude).itertuples():
            rows.append(('Part 2', name, r.source_id))
    return rows


_P2 = None


def part2_page(fid):
    global _P2
    if _P2 is None:
        _P2 = p2load().set_index('source_id')
    q = _P2.loc[fid]
    m = pd.read_parquet(ROOT / 'out/part2_merged.parquet').set_index('source_id').loc[fid]
    claim = f"Lexifina reports a {q.kind} in {q.citation}: {clip(q.lexifina_explanation, 500)}"
    pw = q.provision_words_official if isinstance(q.provision_words_official, str) and q.provision_words_official else q.cx_source_words
    ow = q.cx_other_words if isinstance(q.cx_other_words, str) else ''
    sec_text = ''
    pid = str(q.citation)
    mc = re.match(r'(\d+) CFR ([0-9A-Za-z.\-]+?)(?:\(|$)', pid)
    mu = re.match(r'(\d+) U\.S\.C\. ([0-9A-Za-z\-]+?)(?:\(|$)', pid)
    if mc:
        sec_text = pk.cfr_text(f'/us/cfr/t{mc.group(1)}/s{mc.group(2)}')[1]
    elif mu:
        sec_text = pk.usc_text(f'/us/usc/t{mu.group(1)}/s{mu.group(2)}')[1]
    if sec_text and pw:
        texts = [f'**{q.citation}** (official text, from the flagged words on):', '',
                 '> ' + clip(pk.around(sec_text, str(pw)[:120], before=150, after=1400), 1700)]
    else:
        texts = [f'**{q.citation}** (official text):', '', '> ' + clip(pw, 1100)]
    if ow and not (sec_text and pk.ws(ow)[:80] in sec_text):
        texts += ['', '**The other provision, or the surrounding text** (official text):', '', '> ' + clip(ow, 900)]
    if isinstance(q.deciding_quote, str) and q.deciding_quote and m.verdict == 'RESOLVED_BY_RULE':
        texts += ['', f'**Deciding provision** ({q.deciding_citation}):', '', '> ' + clip(q.deciding_quote, 600)]
    links = [x for x in {m.official_url, q.cx_other_url if isinstance(q.cx_other_url, str) else ''} if x]
    return claim, texts, links, verdict_line(m.verdict, m.rule_code, m.subtype, m.materiality), m.reason


# ---------------- Parts 3-5
def p345_items(exclude, p2_ids):
    f = pd.read_csv(ROOT / 'out/p345_recheck.csv', dtype=str).fillna('')
    f = f[~f.item_id.str.contains('cycle-3')]  # the forfeiture-funds pair is a calibration item
    rows = []
    for kind, n in [('cycle', 4), ('authority', 4), ('drift', 2), ('material', 4)]:
        g = f[f.kind == kind]
        if kind == 'authority':
            g = g.drop_duplicates('part_key')
        if kind == 'material':
            g = g[~g.source_id.isin(p2_ids) & ~g.item_id.str.contains('drift')]
            g = g.drop_duplicates('places')
        for r in pick(g, n, key='item_id', exclude=exclude).itertuples():
            rows.append(({'cycle': 'Part 3', 'authority': 'Part 4', 'drift': 'Part 4', 'material': 'Part 5'}[kind], kind, r.item_id))
    return rows


def p345_page(item_id):
    f = pd.read_csv(ROOT / 'out/p345_recheck.csv', dtype=str).fillna('').set_index('item_id').loc[item_id]
    it = pd.read_csv(ROOT / 'review/merged/samples/p345_items.csv', dtype=str).fillna('').set_index('item_id').loc[item_id]
    claim = {'cycle': 'Two provisions each appear to claim priority over the other (a priority cycle).',
             'authority': f'The CFR part {f.part_key or it.places} is said to rest on statutory authority that has been repealed.',
             'drift': 'A regulation is said to print a number that differs from the number in the statute it implements.',
             'material': 'A provision is said to contain a defect that changes an obligation, amount, deadline or eligibility.'}[f.kind]
    places = it.places.replace(' | ', ' ').split()
    texts = [f'**Places:** {it.places}']
    frags = [x.strip() for x in re.split(r'(?:^|\s)[A-Z]: ', ' ' + it.words) if x.strip()]
    shown = False
    if f.kind in ('cycle', 'drift'):
        for i, pl in enumerate(places):
            frag = frags[i] if i < len(frags) else ''
            if pl.startswith('/us/usc/'):
                head, text, _ = pk.usc_text(pl)
                name = re.sub(r'/us/usc/t(\d+)/s', r'\1 U.S.C. ', pl)
            elif pl.startswith('/us/cfr/'):
                head, text = pk.cfr_text(pl)
                name = re.sub(r'/us/cfr/t(\d+)/s', r'\1 CFR ', pl)
            else:
                continue
            if text:
                texts += ['', f'**{name}** (official text):', '', '> ' + clip(pk.around(text, frag[:100], before=200, after=1000), 1400)]
                shown = True
    if not shown:
        texts += ['', '**Official words:**', '', '> ' + clip(it.words, 1500)]
    cites = re.findall(r'\d+ (?:U\.S\.C\.|CFR) (?:part )?[0-9A-Za-z.\-]+', it.places)
    if f.kind == 'authority':
        t, part = re.match(r'(\d+) CFR (?:part )?(\S+)', f.part_key or it.places).groups()
        parts = pd.read_parquet(ROOT / 'data/work/ecfr_parts.parquet')
        row = parts[(parts.title.astype(str) == t) & (parts.part.astype(str) == part)]
        if len(row):
            texts += ['', f'**Authority note of {t} CFR part {part}** (eCFR, 11 December 2026):', '',
                      '> ' + clip(row.iloc[0].auth, 900)]
        for c in sorted(set(re.findall(r'(\d+) U\.S\.C\. ([0-9A-Za-z\-]+)', it.words + ' ' + f.reason)))[:3]:
            head, _, status = pk.usc_text(f'/us/usc/t{c[0]}/s{c[1]}')
            notes = [tx for tp, _, tx in pk.usc_notes(f'/us/usc/t{c[0]}/s{c[1]}') if tp in ('removalDescription', 'transferOfFunctions', 'codification')][:1]
            texts += ['', f'**{c[0]} U.S.C. {c[1]}** in the US Code (release point 119-154): status {status or "n/a"}; '
                      f'heading: {clip(head, 200)}' + (f'; note: {clip(notes[0], 500)}' if notes else '')]
            cites.append(f'{c[0]} U.S.C. {c[1]}')
    links = [x for x in [link(p) for p in cites] if x]
    for p in places:
        mm = re.match(r'/us/usc/t(\d+)/s([^/]+)', p)
        if mm:
            links.append(usc_link(f'{mm.group(1)} U.S.C. {mm.group(2)}'))
        mm = re.match(r'/us/cfr/t(\d+)/s([^/]+)', p)
        if mm:
            links.append(cfr_link(f'{mm.group(1)} CFR {mm.group(2)}'))
    return claim, texts, sorted(set(links)), verdict_line(f.verdict, f.rule_code, f.subtype, f.materiality), f.reason


# ---------------- calibration (fixed: the brief's own examples and unambiguous texts)
def calibration():
    m = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    so = m[(m.cl_mech == 'official_compiler_so_in_original') & (m.verdict == 'GENUINE_DEFECT')]
    fr = m[m.settled_by == 'settled by reading (group: Federal Register publication speaks as of its date)']
    r5 = m[(m.settled_by == 'both branches') & (m.rule_code == 'R5') & m.reason.str.contains('103-272', na=False)]
    return [('Part 2', 'calibration', '2fda78c7c83a', 'SATISFIABLE', 'The brief\'s own example: the 5-day withdrawal period is the stricter and satisfies both'),
            ('Part 2', 'calibration', '8bf784b37077', 'RESOLVED_BY_RULE R10', 'The Federal Register amendment as adopted governs the eCFR compilation (FR 2025-19787)'),
            ('Part 3', 'calibration', 'A-override_cycle-3', 'OPEN_TERM', 'The brief: if an authority settles the order, the verdict is not D5; the Attorney General and the Secretary of the Treasury decide by agreement'),
            ('Part 1', 'calibration', pick(r5, 1).source_id.iloc[0], 'RESOLVED_BY_RULE R5', 'Pub. L. 103-272 s6(b) deems references, including in regulations, to refer to the corresponding new provision'),
            ('Part 1', 'calibration', pick(so, 1).source_id.iloc[0], 'GENUINE_DEFECT D1, cosmetic', 'The OLRC marks the error "So in original"; a court reads the intended reference'),
            ('Part 1', 'calibration', pick(fr, 1).source_id.iloc[0], 'MISREAD', 'The Federal Register document was accurate on the day it was published')]


def main():
    (OUT / 'pages').mkdir(parents=True, exist_ok=True)
    cal = calibration()
    cal_ids = {c[2] for c in cal}
    p1 = part1_items(cal_ids)
    p2 = part2_items(cal_ids)
    p3 = p345_items(cal_ids, {r[2] for r in p2})
    items = [(a, b, c, False) for a, b, c in p1 + p2 + p3] + [(a, b, c, True) for a, b, c, _, _ in cal]
    assert len(items) == 60, len(items)
    items.sort(key=lambda x: h('order' + x[2]))
    index, key = [], []
    for n, (part, stratum, iid, is_cal) in enumerate(items, 1):
        if part == 'Part 1':
            claim, texts, links, verdict, reason = part1_page(iid)
        elif part == 'Part 2':
            claim, texts, links, verdict, reason = part2_page(iid)
        else:
            claim, texts, links, verdict, reason = p345_page(iid)
        lines = [f'# Item {n:02d}', '', f'*{part}. Item id `{iid}`.*', '', '## Claim', '', claim, '', '## Texts', ''] + texts
        lines += ['', '## Links', ''] + [f'- {u}' for u in links]
        if is_cal:
            ans = next(c for c in cal if c[2] == iid)
            key.append(dict(item=n, item_id=iid, answer=ans[3], why=ans[4]))
            lines += ['', '## Verdict', '', '**Decide this item yourself before looking anything up.** Write the verdict '
                      '(Appendix A step and, where it applies, the rule code or defect subtype and materiality) on the '
                      'checklist. There is no published verdict on this page.']
        else:
            lines += ['', '## Published verdict', '', f'**{verdict}**', '', '## Reason', '', str(reason)]
        lines += ['', '---', '', 'Mark the checklist: agree / disagree / cannot tell from these texts, and a one-line note.']
        (OUT / 'pages' / f'{n:02d}.md').write_text('\n'.join(lines) + '\n')
        index.append(dict(item=n, part=part, stratum=stratum, item_id=iid, calibration=is_cal))
    pd.DataFrame(index).to_csv(OUT / 'items.csv', index=False)
    pd.DataFrame(key).to_csv(OUT / 'calibration_key.csv', index=False)
    ck = ['# Spot-check checklist', '',
          'Sixty items, about two minutes each. For each page: read the claim and the texts, then the verdict and reason.',
          'Mark **A** (agree), **D** (disagree) or **?** (cannot tell from these texts), with one line on why when not A.',
          'Six pages show no verdict: decide those yourself and write your verdict. Check them against',
          '`calibration_key.csv` only when you have finished all sixty.', '',
          'Reviewer: ______________________   Date: ____________   Time taken: ________', '',
          '| Item | A / D / ? (or your verdict) | Note | Item | A / D / ? (or your verdict) | Note |',
          '|---:|---|---|---:|---|---|']
    for i in range(1, 31):
        ck.append(f'| {i:02d} | | | {i + 30:02d} | | |')
    ck += ['', 'Scoring: agreement = A / (A + D) over the 54 pages with a verdict, reported with a Wilson interval; '
           '? is reported separately. Calibration: the share of the six blind items where your verdict matches the key '
           'at the Appendix A step.']
    (OUT / 'CHECKLIST.md').write_text('\n'.join(ck) + '\n')
    print(pd.DataFrame(index).groupby(['part', 'stratum']).size().to_string())


if __name__ == '__main__':
    main()
