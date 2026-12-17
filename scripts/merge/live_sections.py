"""Count live US Code sections straight from the USLM XML (OLRC release 119-154), to settle 50,994 / 51,003 / 51,010.

A live section: a <section> element with a /us/usc/ identifier, no status attribute, and not inside quoted
content, notes or another section (a model agreement printed inside 25 U.S.C. 5329 is part of that section). Sections
that Congress enacted twice under one number are counted twice. Writes out/live_sections.csv (one row per title).
"""
from pathlib import Path
import re
from lxml import etree
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NS = '{http://xml.house.gov/schemas/uslm/1.0}'
EXACT = re.compile(r'notwithstanding\s+any\s+other\s+provision\s+of\s+law\b', re.I)
LAWWIDE = re.compile(r'\bnotwithstanding\s+(?:any\s+)?(?:other\s+)?(?:provisions?\s+of\s+)?(?:any\s+)?(?:other\s+)?(?:Federal\s+)?law\b', re.I)
SKIP = {'notes', 'note', 'sourceCredit', 'quotedContent', 'num', 'heading'}


def body_text(sec):
    out = []

    def walk(el):
        if etree.QName(el).localname in SKIP:
            if el.tail:
                out.append(el.tail)
            return
        if el.text:
            out.append(el.text)
        for c in el:
            walk(c)
        if el.tail and el is not sec:
            out.append(el.tail)
    for c in sec:
        walk(c)
    return re.sub(r'\s+', ' ', ' '.join(out))


DEAD = re.compile(r'^\W*(repealed|transferred|omitted|renumbered|reserved|vacant)\b', re.I)


def main():
    rows = []
    for fn in sorted((ROOT / 'data/raw/usc/xml').glob('usc*.xml')):
        root = etree.parse(str(fn)).getroot()
        n = quoted = dead_word = exact = lawwide = 0
        ids = []
        for sec in root.iter(NS + 'section'):
            sid = sec.get('identifier') or ''
            if not sid.startswith('/us/usc/') or sec.get('status'):
                continue
            p, inq = sec.getparent(), False
            while p is not None:
                if etree.QName(p).localname in ('quotedContent', 'note', 'notes', 'section'):
                    inq = True
                    break
                p = p.getparent()
            if inq:
                quoted += 1
                continue
            n += 1
            ids.append(sid)
            t = body_text(sec)
            exact += len(EXACT.findall(t))
            lawwide += len(LAWWIDE.findall(t))
            h = sec.find(NS + 'heading')
            if DEAD.match(''.join(h.itertext()) if h is not None else ''):
                dead_word += 1
        rows.append(dict(file=fn.name, live_sections=n, unique_identifiers=len(set(ids)),
                         nested_or_quoted_excluded=quoted, live_with_dead_word_heading=dead_word,
                         exact_phrase_notwithstanding_any_other_provision_of_law=exact,
                         lawwide_notwithstanding_b_pattern=lawwide))
    t = pd.DataFrame(rows)
    t.loc[len(t)] = dict(file='TOTAL', **t.drop(columns='file').sum().to_dict())
    t.to_csv(ROOT / 'out/live_sections.csv', index=False)
    print(t.tail(1).to_string(index=False))


if __name__ == '__main__':
    main()
