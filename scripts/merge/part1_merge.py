"""Part 1 merge: one settled verdict per reference fault.

Order of precedence for each Lexifina reference fault id:
  1. an item-level reading recorded under review/merged/readings/ (settled by reading the local excerpts);
  2. a group settlement (a disagreement pattern settled by reading the deciding provision once and checking every item
     in the group against it; see GROUPS below);
  3. a pipeline-bug fix (FIXES below), applied to single-branch items the same bug touched;
  4. agreement of both branches (verdict level; where the rule codes differ the code is settled in CODE_FIX);
  5. the single branch that decided it;
  6. otherwise UNKNOWN.

Writes out/part1_merged.parquet and out/part1_merged.csv, and prints the agreement table measured before
settlement (both branches decided, verdict level)."""
import re
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/merge'))
CL = ROOT / 'data/inputs/a/out/part1_reference_faults.parquet'
CX = ROOT / 'data/inputs/b/out/references.parquet'
RD = ROOT / 'review/merged/readings'

B_VERDICT = {'A1': 'TEXT_MISMATCH', 'A2': 'MISREAD', 'A3': 'NO_OVERLAP', 'A4': 'SATISFIABLE', 'A8': 'UNKNOWN'}

# Group settlements. Each: (name, mask(m) -> bool Series, verdict, code, subtype, materiality, reason)
GROUPS = [
    ('codification references clause',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_code == 'R5'),
     'RESOLVED_BY_RULE', 'R5', '', '',
     'The old address was replaced by a positive-law codification (titles 31, 40, 41, 46, 49, 51, 54) or redesignated by '
     'Pub. L. 116-283 title XVIII; each Act deems references, including in regulations, to refer to the corresponding new '
     'provision; the new section\'s Revision Notes table lists the old address (429 of 443 matched automatically, 14 by hand).'),
    ('Federal Register publication speaks as of its date',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_verdict == 'MISREAD'),
     'MISREAD', '', '', '',
     'The citing text is a 2019-2022 Federal Register document that described E.O. 13891 while it was in force or reported '
     'its revocation by E.O. 13992; a dated publication is not a standing provision that relies on the revoked order.'),
    ('EEOC part 1613 replaced by part 1614',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_code == 'R10') & m.target_citation.str.contains('1613', na=False),
     'GENUINE_DEFECT', '', 'D1', 'cosmetic',
     'Agency section 504 rules still send employment complaints to 29 CFR part 1613, which EEOC removed in 1995 (60 FR 43371: '
     '"Part 1614 replaced the complaint process located at 29 CFR part 1613"). No clause redirects the address; the slip is '
     'cosmetic because 29 CFR 1614.103(a) governs these complaints by its own terms.'),
    ('Indian tribe definition: 25 U.S.C. 450B',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_code == 'R9') & m.lex_words.str.contains('450B', na=False),
     'RESOLVED_BY_RULE', 'R9', '', '',
     'The rule names the Indian Self-Determination and Education Assistance Act; "450B" is 25 U.S.C. 450b, which the '
     'Revision Counsel moved editorially to 25 U.S.C. 5304 (OLRC note at former 450b).'),
    ('title 10 redesignation cited in an uncodified law',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_code == 'R9') & m.target_citation.str.match(r'10 U\.S\.C\. 235[89]', na=False),
     'RESOLVED_BY_RULE', 'R5', '', '',
     'Pub. L. 116-283 s1883(b)(1): "a reference to a source section, including a reference in a regulation, order, or other '
     'law, is deemed to refer to the corresponding redesignated section"; 2358 became 4001 and 2359 became 4007.'),
    ('Act-relative reference to the 1935 Historic Sites Act',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_code == 'R9') & (m.source_id == '437c51cf7bd8'),
     'RESOLVED_BY_RULE', 'R9', '', '',
     'The References in Text note to 16 U.S.C. 396d identifies the Act of Aug. 21, 1935 and its restatement in title 54.'),
    ('citing provision no longer in the official text',
     lambda m: (m.cl_verdict == 'GENUINE_DEFECT') & (m.cx_verdict == 'TEXT_MISMATCH'),
     'TEXT_MISMATCH', '', '', '',
     'Either the citing CFR section was removed effective Dec. 7 or Dec. 11, 2026 (absent from the eCFR of 2026-12-11), or '
     'the cited public-law provision is an amendment instruction that does not contain the quoted words.'),
    ('format example in 1 CFR part 21',
     lambda m: (m.cl_code == 'R5') & (m.cx_verdict == 'NO_OVERLAP'),
     'NO_OVERLAP', '', '', '',
     '1 CFR 21.45 shows how to format an authority citation ("For example:"); an illustration does not operate as a reference.'),
]

# Same verdict, different rule code: settle the code.
CODE_FIX = [
    ('statutory transfer within title 14',
     lambda m: (m.cl_code == 'R9') & (m.cx_code == 'R10'),
     'R10', True,
     'Congress, not the Revision Counsel, moved 14 U.S.C. 503 to 502(b) (Pub. L. 119-60 s7201(d)), so R9 (editorial move) '
     'does not fit; both branches resolve it. Whether a statutory transfer without a references clause repairs the old '
     'address is put to open_questions.md.'),
]


def load():
    c = pd.read_parquet(CL)
    x = pd.read_parquet(CX).rename(columns={'id': 'source_id'})
    c = c.rename(columns={'verdict': 'cl_verdict', 'rule_code': 'cl_code', 'mechanism': 'cl_mech', 'reason': 'cl_reason',
                          'defect_subtype': 'cl_subtype', 'materiality': 'cl_materiality', 'confidence': 'cl_confidence'})
    x = x.rename(columns={'verdict': 'cx_verdict', 'rule_code': 'cx_code', 'mechanism': 'cx_mech', 'reason': 'cx_reason',
                          'materiality': 'cx_materiality', 'confidence': 'cx_confidence', 'method': 'cx_method'})
    x['cx_code'] = x.cx_code.where(x.cx_code.str.match(r'R\d+', na=False), '')
    keep_c = ['source_id', 'kind', 'basis', 'corpus', 'citation', 'provision_id', 'lex_words', 'target_citation', 'target_id',
              'target_status', 'citing_url', 'cl_verdict', 'cl_code', 'cl_mech', 'cl_reason', 'cl_subtype', 'cl_materiality',
              'cl_confidence']
    keep_x = ['source_id', 'kind', 'basis', 'corpus', 'citation', 'provision_id', 'source_words', 'target_citation',
              'target_id', 'target_status', 'source_url', 'cx_verdict', 'cx_code', 'cx_mech', 'cx_reason', 'cx_materiality',
              'cx_confidence', 'cx_method', 'destination']
    m = c[keep_c].merge(x[keep_x], on='source_id', how='outer', suffixes=('', '_x'))
    for a in ['kind', 'basis', 'corpus', 'citation', 'provision_id', 'target_citation', 'target_id', 'target_status']:
        m[a] = m[a].fillna(m[a + '_x'])
    m['lex_words'] = m.lex_words.fillna(m.source_words)
    m['citing_url'] = m.citing_url.fillna(m.source_url)
    m = m.drop(columns=[k for k in m.columns if k.endswith('_x')] + ['source_words', 'source_url'])
    for k in ['cl_verdict', 'cx_verdict']:
        m[k] = m[k].fillna('ABSENT')
    for k in ['cl_code', 'cx_code', 'cl_subtype', 'cl_materiality', 'cx_materiality']:
        m[k] = m[k].fillna('')
    return m


def decided(v):
    return v not in ('UNKNOWN', 'ABSENT')


def fixes(m):
    """Pipeline-bug fixes for A-only items, from data rebuilt in this merge. Returns {source_id: (verdict, code, reason, tag)}."""
    out = {}
    rv = pd.read_parquet(ROOT / 'data/merge/revision_map.parquet')
    rv_keys = {}
    for r in rv.itertuples():
        rv_keys.setdefault((r.old_title, r.old_section), set()).add(r.new_section_id)
    POS = {'5': '89-554', '31': '97-258', '40': '107-217', '41': '111-350', '46': '109-304 / 98-89', '49': '103-272 / 97-449',
           '51': '111-314', '54': '113-287', '36': '105-225', '10': '84-1028', '28': '80-773', '18': '80-772', '37': '87-649',
           '32': '84-1028', '14': '81-207', '4': '80-278'}
    for r in m.itertuples():
        if r.cl_verdict not in ('GENUINE_DEFECT', 'UNKNOWN') or decided(r.cx_verdict):
            continue
        mm = re.match(r'/us/usc/t(\d+)a?/s([0-9A-Za-z\-–]+)', str(r.target_id))
        if not mm or r.target_status != 'no_such_section':
            continue
        news = rv_keys.get((mm.group(1), mm.group(2)))
        if not news:
            continue
        nt = sorted({re.match(r'/us/usc/t([^/]+)/', n).group(1) for n in news})
        out[r.source_id] = ('RESOLVED_BY_RULE', 'R5',
                            f'The old address {r.target_citation} is listed as a source in the Revision Notes of '
                            f'{"; ".join(sorted(news)[:3])}; the codification Act for title {"/".join(nt)} deems references, '
                            f'including in regulations, to refer to the corresponding new provision.',
                            'bugfix: revision-notes map')
    # Pub. L. 116-283 title XVIII renumberings (renumber index keyed them to the amending Pub. L. 117-81)
    t10 = pd.read_csv(ROOT / 'review/merged/samples/p1_title10_redesig_hits.csv', dtype=str)
    for r in t10.itertuples():
        row = m.loc[m.source_id == r.source_id].iloc[0]
        if decided(row.cx_verdict):
            continue
        out[r.source_id] = ('RESOLVED_BY_RULE', 'R5',
                            f'{row.target_citation} was renumbered {r.new.replace("/us/usc/t10/s", "10 U.S.C. ")} by Pub. L. '
                            f'116-283 title XVIII; s1883(b)(1) deems references, including in regulations, to refer to the '
                            f'redesignated section.', 'bugfix: title 10 redesignation keyed to amending law')
    return out


AGREED = ('both branches', 'both branches; code settled')


def dated_rules(m):
    """Rules applied by code from dates fetched by scripts/merge/fr_dates.py (review/merged/fr_dates/).

    1. A Federal Register document speaks as of its publication date. Where the cited order or section was still in force
       on that date, the reference was accurate when made: MISREAD. Single-branch items are overruled; where both
       branches decided otherwise the item is kept and flagged as an open question.
    2. An executive order that cites the order it revokes is an executed revocation, not reliance on the revoked order.
    3. B-only 'capital asset renumbering' items (26 U.S.C. 1221(1)-(4) redesignated 1221(a)(1)-(4) in 1999 with no
       references clause) are flagged as an open question; the read sample overrules the read items (see readings()).
    """
    fd = ROOT / 'review/merged/fr_dates'
    fr = pd.read_csv(fd / 'fr_items.csv', dtype=str).fillna('')
    fr = fr[fr.in_force_at_publication == 'yes'].set_index('source_id')
    n_over = n_oq = 0
    for sid, r in fr.iterrows():
        s = m.source_id == sid
        cur = m.loc[s].iloc[0]
        if cur.verdict in ('MISREAD', 'UNKNOWN', 'TEXT_MISMATCH'):
            continue
        if cur.settled_by in AGREED:
            m.loc[s, 'open_question'] = True
            n_oq += 1
            continue
        reason = (f'Federal Register document {r.document_number} was published {r.pub_date}; {r.target_citation} stayed in '
                  f'force until {r.target_end} ({r.end_source}). A dated publication speaks as of its date.')
        m.loc[s, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason', 'settled_by']] = [
            'MISREAD', '', '', '', reason, 'rule by code: Federal Register publication speaks as of its date']
        n_over += 1
    pr = pd.read_csv(fd / 'pres_items.csv', dtype=str).fillna('')
    pr = pr[pr.citing_order_revoked_target == 'yes']
    n_pres = 0
    for r in pr.itertuples():
        s = m.source_id == r.source_id
        if m.loc[s, 'settled_by'].iloc[0] in AGREED:
            m.loc[s, 'open_question'] = True
            continue
        m.loc[s, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason', 'settled_by']] = [
            'MISREAD', '', '', '', f'E.O. {r.citing_eo} is the order that revoked E.O. {r.target_eo} ({r.target_disposition}); '
            'it names the order in revoking it.', 'rule by code: executed revocation']
        n_pres += 1
    s = (m.cx_mech == 'capital asset renumbering') & (m.settled_by == 'B only')
    m.loc[s, 'open_question'] = True
    print(f'dated rules: FR overruled {n_over}, FR open questions {n_oq}; executed revocations {n_pres}; '
          f'1221 flagged {s.sum()}')


def readings():
    out = {}
    t = pd.read_csv(RD / 'timing_disagreements_settled.csv', dtype=str)
    for r in t.itertuples():
        if r.settled == 'OPEN_QUESTION':
            continue
        out[r.source_id] = (r.settled, r.rule if isinstance(r.rule, str) else '', '', '', r.reason, 'settled by reading')
    g = pd.read_csv(RD / 'timing_gap_readings.csv', dtype=str)
    for r in g.itertuples():
        if r.my_verdict == 'R6':
            continue  # agrees with the single branch; kept as that branch's verdict, counted in the precision sample
        sub = 'D1'
        mat = 'cosmetic'
        out[r.source_id] = ('GENUINE_DEFECT', '', sub, mat, r.reason, 'single-branch re-check (overruled)')
    for f in [RD / 'p1_recheck_all.csv']:
        k = pd.read_csv(f, dtype=str).fillna('')
        for r in k.itertuples():
            if r.agrees != 'no':
                continue  # agrees, or could not be read from local text: the branch verdict stands
            out[r.source_id] = (r.verdict, r.rule_code, r.subtype, r.materiality, r.reason, 'single-branch re-check (overruled)')
    # Every item either branch called material was read again (Parts 3-5 re-check); the reading sets materiality.
    k = pd.read_csv(ROOT / 'review/merged/readings/p1_material_recheck.csv', dtype=str).fillna('')
    for r in k.itertuples():
        out[r.source_id] = (r.verdict, r.rule_code, r.subtype, r.materiality, r.reason, 'material re-check')
    return out


def main():
    m = load()
    # agreement before settlement
    both = m[m.cl_verdict.map(decided) & m.cx_verdict.map(decided)]
    agree = (both.cl_verdict == both.cx_verdict)
    print(f'both decided {len(both)}; verdict-level agreement {agree.sum()} ({100*agree.mean():.1f}%)')
    m['verdict'] = ''
    m['rule_code'] = ''
    m['defect_subtype'] = ''
    m['materiality'] = ''
    m['reason'] = ''
    m['settled_by'] = ''
    m['open_question'] = False
    # 5/4: single branch or agreement
    cl_d = m.cl_verdict.map(decided)
    cx_d = m.cx_verdict.map(decided)
    sel = cl_d & cx_d & (m.cl_verdict == m.cx_verdict)
    m.loc[sel, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason']] = m.loc[sel, ['cl_verdict', 'cl_code', 'cl_subtype', 'cl_materiality', 'cl_reason']].values
    m.loc[sel, 'settled_by'] = 'both branches'
    sel = cl_d & ~cx_d
    m.loc[sel, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason']] = m.loc[sel, ['cl_verdict', 'cl_code', 'cl_subtype', 'cl_materiality', 'cl_reason']].values
    m.loc[sel, 'settled_by'] = 'A only'
    sel = cx_d & ~cl_d
    m.loc[sel, 'verdict'] = m.loc[sel, 'cx_verdict']
    m.loc[sel, 'rule_code'] = m.loc[sel, 'cx_code']
    m.loc[sel, 'defect_subtype'] = m.loc[sel, 'cx_verdict'].map(lambda v: 'D1' if v == 'GENUINE_DEFECT' else '')
    m.loc[sel, 'materiality'] = m.loc[sel, 'cx_materiality']
    m.loc[sel, 'reason'] = m.loc[sel, 'cx_reason']
    m.loc[sel, 'settled_by'] = 'B only'
    sel = ~cl_d & ~cx_d
    m.loc[sel, 'verdict'] = 'UNKNOWN'
    m.loc[sel, 'settled_by'] = 'neither'
    # code fixes on agreement
    for name, mask, code, oq, reason in CODE_FIX:
        s = mask(m) & (m.settled_by == 'both branches')
        m.loc[s, 'rule_code'] = code
        m.loc[s, 'reason'] = reason
        m.loc[s, 'open_question'] = oq
        m.loc[s, 'settled_by'] = 'both branches; code settled'
    # group settlements on disagreements
    for name, mask, v, code, sub, mat, reason in GROUPS:
        s = mask(m) & cl_d & cx_d & (m.cl_verdict != m.cx_verdict)
        m.loc[s, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason']] = [v, code, sub, mat, reason]
        m.loc[s, 'settled_by'] = f'settled by reading (group: {name})'
        print(f'group {name}: {s.sum()}')
    # remaining same-verdict R6/R10 and R9/R10 are handled above or by readings
    fx = fixes(m)
    for sid, (v, code, reason, tag) in fx.items():
        s = m.source_id == sid
        m.loc[s, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason', 'settled_by']] = [v, code, '', '', reason, tag]
    print('bug fixes applied:', pd.Series([t for *_, t in fx.values()]).value_counts().to_dict())
    dated_rules(m)
    m['verdict_before_reading'] = m.verdict
    m['settled_before_reading'] = m.settled_by
    rd = readings()
    for sid, (v, code, sub, mat, reason, tag) in rd.items():
        s = m.source_id == sid
        m.loc[s, ['verdict', 'rule_code', 'defect_subtype', 'materiality', 'reason', 'settled_by']] = [v, code, sub, mat, reason, tag]
    # open question: 1.263A-1 (both resolve; this reading finds no rule)
    s = m.source_id == '6b0c5ca77d59'
    m.loc[s, ['verdict', 'rule_code', 'open_question', 'settled_by']] = ['RESOLVED_BY_RULE', 'R10', True, 'both branches; code settled']
    m.loc[s, 'reason'] = ('Both branches resolve it by rule. Pub. L. 106-170 s532(a) redesignated 1221(1) as 1221(a)(1) in 1999 '
                          'without a references clause; whether that repairs the regulation\'s address is put to open_questions.md.')
    left = m[(m.verdict == '')]
    assert left.empty, left[['source_id', 'cl_verdict', 'cx_verdict']].head()
    out = ROOT / 'out'
    m.to_parquet(out / 'part1_merged.parquet', index=False)
    m.drop(columns=['cl_reason', 'cx_reason']).to_csv(out / 'part1_merged.csv', index=False)
    print(m.settled_by.value_counts().to_string())
    print(pd.crosstab(m.verdict, m.basis.isin(['proved'])).to_string())


if __name__ == '__main__':
    main()
