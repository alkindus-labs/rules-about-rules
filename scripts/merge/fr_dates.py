"""Was the cited target in force when the citing Federal Register document was published?

A Federal Register document speaks as of its publication date. For every Part 1 item whose citing text is a Federal
Register document, this script finds (a) the document's publication date (Federal Register API), and (b) the date the
cited target stopped being in force:
  - an executive order: the signing date of the order that revoked or superseded it (Federal Register disposition notes);
  - a U.S. Code section: the date of the law that repealed, transferred or renumbered it (the Code's status line);
  - a CFR section: the first eCFR version dated on or after 2017-01-03 that marks it removed or reserved (eCFR versioner).
Writes review/merged/fr_dates/fr_items.csv with: source_id, pub_date, target_end, end_source, in_force_at_publication
(yes / no / unknown). Fetched tables are cached in review/merged/fr_dates/ so the run is reproducible offline.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'review/merged/fr_dates'
MON = {m: i + 1 for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'June', 'July', 'Aug', 'Sept', 'Oct', 'Nov', 'Dec'])}
MON.update({'Jun': 6, 'Jul': 7, 'Sep': 9})
LONGMON = {m: i + 1 for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                                             'September', 'October', 'November', 'December'])}


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'rules-audit/1.0'}), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            time.sleep(2 + 3 * k)
            err = e
    raise err


def fr_pub_dates(nums):
    f = OUT / 'fr_publication_dates.csv'
    have = pd.read_csv(f, dtype=str) if f.exists() else pd.DataFrame(columns=['document_number', 'publication_date'])
    need = sorted(set(nums) - set(have.document_number))
    rows = []
    for i in range(0, len(need), 20):
        b = need[i:i + 20]
        url = 'https://www.federalregister.gov/api/v1/documents/' + ','.join(b) + '.json?fields[]=document_number&fields[]=publication_date'
        j = get(url)
        res = j.get('results', [j]) if isinstance(j, dict) else j
        for d in res:
            if d.get('document_number'):
                rows.append((d['document_number'], d['publication_date']))
        for e in j.get('errors', {}).get('not_found', []) if isinstance(j, dict) else []:
            rows.append((e, ''))
    have = pd.concat([have, pd.DataFrame(rows, columns=['document_number', 'publication_date'])]).drop_duplicates('document_number')
    have.to_csv(f, index=False)
    return dict(zip(have.document_number, have.publication_date))


def all_eos():
    """Every executive order the Federal Register API holds (1994 on), with signing date and disposition notes."""
    f = OUT / 'eo_all.csv'
    if f.exists():
        return pd.read_csv(f, dtype=str).fillna('')
    rows, page = [], 1
    while True:
        j = get('https://www.federalregister.gov/api/v1/documents.json?per_page=1000&page=%d&conditions[presidential_document_type]='
                'executive_order&fields[]=executive_order_number&fields[]=signing_date&fields[]=disposition_notes' % page)
        for d in j.get('results', []):
            rows.append((str(d.get('executive_order_number') or ''), d.get('signing_date') or '',
                         (d.get('disposition_notes') or '').replace('\r', ' ').replace('\n', ' ')))
        if page >= j.get('total_pages', 1):
            break
        page += 1
    t = pd.DataFrame(rows, columns=['eo', 'signing_date', 'disposition_notes'])
    t.to_csv(f, index=False)
    return t


def eo_ends(eos=None):
    """{eo: (end date, how)} from the order's own 'Revoked by' note, or, for orders before 1994, from a later order's
    'Revokes:' note (the later order's signing date)."""
    t = all_eos()
    sign = dict(zip(t.eo, t.signing_date))
    rev = {}
    for r in t.itertuples():
        for m in re.finditer(r'(Revoked|Superseded)( in part)? by:?\s*EO (\d+),?\s*([A-Z][a-z]+ \d{1,2}, \d{4})?', r.disposition_notes):
            if m.group(2):
                continue
            dt = sign.get(m.group(3), '')
            if not dt and m.group(4):
                mo, dd, yy = re.match(r'([A-Z][a-z]+) (\d{1,2}), (\d{4})', m.group(4)).groups()
                dt = f'{yy}-{LONGMON.get(mo, 0):02d}-{int(dd):02d}'
            rev.setdefault(r.eo, (dt, f'{m.group(1)} by E.O. {m.group(3)}'))
    for r in t.itertuples():
        for m in re.finditer(r'(Revokes|Supersedes)( in part)?:?\s*((?:EO \d+[^;A-Z]*?(?:, [A-Z][a-z]+ \d{1,2}, \d{4})?[;,]?\s*)+)', r.disposition_notes):
            if m.group(2):
                continue
            for n in re.findall(r'EO (\d+)', m.group(3)):
                rev.setdefault(n, (r.signing_date, f'{"Revoked" if m.group(1) == "Revokes" else "Superseded"} by E.O. {r.eo}'))
    return rev


def usc_end(status_text):
    m = re.search(r'Pub\. L\. [\d–\-]+.*?, ([A-Z][a-z]+)\.? (\d{1,2}), (\d{4})', status_text or '')
    if not m:
        return ''
    mo = MON.get(m.group(1)[:4].rstrip('.'), MON.get(m.group(1)[:3], 0))
    return f'{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}' if mo else ''


def cfr_ends(parts):
    f = OUT / 'cfr_removals.csv'
    have = pd.read_csv(f, dtype=str).fillna('') if f.exists() else pd.DataFrame(columns=['title', 'part', 'section', 'first_seen', 'removed_on'])
    done = set(zip(have.title, have.part))
    rows = []
    for t, p in sorted(set(parts) - done):
        try:
            j = get(f'https://www.ecfr.gov/api/versioner/v1/versions/title-{t}.json?part={p}')
        except Exception:  # noqa: BLE001
            rows.append((t, p, '', '', ''))
            continue
        vs = {}
        for v in j.get('content_versions', []):
            if v.get('type') != 'section':
                continue
            s = vs.setdefault(v['identifier'], [])
            s.append((v['date'], v.get('removed', False), v.get('name', '')))
        if not vs:
            rows.append((t, p, '', '', ''))
        for sid, s in vs.items():
            s.sort()
            rem = ''
            for d, removed, name in s:
                if removed or re.search(r'\[Reserved\]', name):
                    rem = d
                    break
            rows.append((t, p, sid, s[0][0], rem))
        time.sleep(0.3)
    have = pd.concat([have, pd.DataFrame(rows, columns=['title', 'part', 'section', 'first_seen', 'removed_on'])])
    have.to_csv(f, index=False)
    return have


def main():
    p = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    fr = p[p.corpus == 'fr'].copy()
    fr['docnum'] = fr.citation.str.extract(r'FR Doc\. ([0-9A-Z\-]+)')[0]
    pub = fr_pub_dates(fr.docnum.dropna().unique())
    fr['pub_date'] = fr.docnum.map(pub).fillna('')
    eo = fr.target_id.str.extract(r'^/us/pres/eo/(\d+)')[0]
    rev = eo_ends()
    us = pd.read_parquet(ROOT / 'data/work/usc_sections.parquet', columns=['identifier', 'heading', 'status'])
    us_head = dict(zip(us.identifier, us.heading))
    cf = fr.target_id.str.extract(r'^/us/cfr/t(\d+)/s(\d+[A-Za-z]?)\.([0-9A-Za-z\-]+)')
    cfr_tab = cfr_ends(set(zip(cf[0].dropna(), cf[1].dropna())))
    cfr_rem = {(r.title, r.section): (r.first_seen, r.removed_on) for r in cfr_tab.itertuples() if r.section}
    cfr_parts_seen = {(r.title, r.part) for r in cfr_tab.itertuples() if r.section}
    out = []
    for r, e, c0, c1, c2 in zip(fr.itertuples(), eo, cf[0], cf[1], cf[2]):
        end, src = '', ''
        if isinstance(e, str):
            end, src = rev.get(e, ('', ''))
            if not src:
                src = 'no revocation found in disposition notes'
        elif str(r.target_id).startswith('/us/usc/'):
            sec = re.match(r'(/us/usc/t\w+/s[^/]+)', r.target_id)
            if r.target_status in ('repealed', 'renumbered', 'transferred', 'omitted'):
                end = usc_end(us_head.get(sec.group(1), '')) if sec else ''
                src = 'U.S. Code status line'
            else:
                src = f'not dated by code ({r.target_status})'
        elif isinstance(c0, str):
            fs, rm = cfr_rem.get((c0, f'{c1}.{c2}'), ('', ''))
            if rm and r.target_status in ('no_section', 'reserved_section'):
                end, src = rm, 'eCFR versioner (removed or reserved on)'
            elif r.target_status in ('no_section', 'reserved_section') and (c0, c1) in cfr_parts_seen and not fs:
                src = 'section absent from every eCFR version since 2017'
            else:
                src = f'not dated by code ({r.target_status})'
        ok = 'unknown'
        if r.pub_date and end:
            ok = 'yes' if r.pub_date < end else 'no'
        elif r.pub_date and src == 'section absent from every eCFR version since 2017' and r.pub_date >= '2017-01-03':
            ok = 'no'
        out.append((r.source_id, r.docnum, r.pub_date, r.target_citation, end, src, ok))
    o = pd.DataFrame(out, columns=['source_id', 'document_number', 'pub_date', 'target_citation', 'target_end', 'end_source',
                                   'in_force_at_publication'])
    o.to_csv(OUT / 'fr_items.csv', index=False)
    print(o.in_force_at_publication.value_counts())
    print(o.groupby('end_source').in_force_at_publication.value_counts().unstack(fill_value=0))


if __name__ == '__main__' and len(sys.argv) == 1:
    main()


def pres_items():
    """Executive orders that cite the order they revoke: an executed revocation, not reliance on the revoked order."""
    p = pd.read_parquet(ROOT / 'out/part1_merged.parquet')
    pr = p[p.corpus == 'pres'].copy()
    pr['citing_eo'] = pr.citation.str.extract(r'Executive Order (\d+)')[0]
    pr['target_eo'] = pr.target_id.str.extract(r'^/us/pres/eo/(\d+)')[0]
    rev = eo_ends()
    d = all_eos()
    notes = dict(zip(d.eo, d.disposition_notes))
    rows = []
    for r in pr.itertuples():
        how = rev.get(r.target_eo, ('', ''))[1] if isinstance(r.target_eo, str) else ''
        by = re.search(r'E\.O\. (\d+)', how)
        cites_own = bool(by and by.group(1) == r.citing_eo)
        # also: the citing order's own disposition notes say it revokes the target
        rows.append((r.source_id, r.citing_eo, r.target_eo, how, 'yes' if cites_own else 'no'))
    o = pd.DataFrame(rows, columns=['source_id', 'citing_eo', 'target_eo', 'target_disposition', 'citing_order_revoked_target'])
    o.to_csv(OUT / 'pres_items.csv', index=False)
    print(o.citing_order_revoked_target.value_counts())


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'pres':
    pres_items()
