"""Print focused windows of official local text for reading: show.py 'CFR|USC' title section needle [needle...]"""
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lawtext import cfr_section, usc_section  # noqa: E402


def text(kind, title, sec):
    if kind == 'CFR':
        t = cfr_section(title, sec)
        return '' if t.empty else t.text.iloc[0]
    t = usc_section(f'/us/usc/t{title}/s{sec}')
    if t.empty:
        t = usc_section(f'/us/usc/t{title}/s{sec.replace("-", "–")}')
    return '' if t.empty else t.text.iloc[0]


def show(spec, width=700):
    kind, title, sec, *needles = spec
    t = re.sub(r'\s+', ' ', text(kind, title, sec))
    out = [f'== {kind} {title} {sec} ({len(t)} chars)']
    for n in needles:
        i = t.find(n)
        out.append(f'  [{n}] ' + (t[max(0, i - 150): i + width] if i >= 0 else 'NOT FOUND'))
    print('\n'.join(out))


if __name__ == '__main__':
    import json
    for spec in json.loads(sys.argv[1]):
        show(spec)
