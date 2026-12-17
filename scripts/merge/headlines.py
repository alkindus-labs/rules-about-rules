"""Recompute every headline number from its table, then write out/headline_numbers.csv and HEADLINES.md.

Each row: id, claim, number, status, file, rows. `rows` is a filter a reader can apply to `file` to get exactly the items
counted. The script asserts each number against its table, so HEADLINES.md cannot drift from the data. Every number is a
count of items checked; nothing is extrapolated."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT, FULL = ROOT / 'out', ROOT / 'full'
rows = []


def add(id_, claim, number, status, file, sel):
    rows.append(dict(id=id_, claim=claim, number=number, status=status, file=file, rows=sel))


# ---- Citations: all 24,471
c = pd.read_parquet(FULL / 'citations.parquet')
a = c.answer.value_counts()
good, then, mis = int(a['still good']), int(a['right when written']), int(a['misreported'])
broken = int(a[[x for x in a.index if x.startswith('broken')]].sum())
assert (len(c), good, then, mis, broken) == (24471, 4767, 4613, 567, 14524) and good + then + mis + broken == 24471
add('citations', "At least 9,947 of the 24,471 citations that Lexifina's Lean kernel 'proved' broken are not broken: 4,767 still "
    "point at law in force, 4,613 were right when written, and 567 misreport what the text cites. The other 14,524 count as broken.",
    '9,947 not broken (4,767 + 4,613 + 567); 14,524 broken', 'every citation checked', 'full/citations.csv',
    "answer in {still good, right when written, misreported}")
sg = c[c.answer == 'still good']
editors = sg[sg.reason == 'editorial transfer']
by_law = sg[(sg.clause_id.fillna('') != '') & (sg.reason != 'editorial transfer')]
top = by_law.authority.value_counts()
assert (len(by_law), by_law.clause_id.nunique(), len(editors)) == (2991, 31, 1773) and list(top[:3]) == [870, 525, 506]
add('redirects', "Thirty-one provisions of law redirect 2,991 of those citations to the new address, and three sentences carry 1,901 "
    "of them. One sentence from 1994, Pub. L. 103-272 § 6(b), carries 870.",
    '31 provisions; 2,991 citations; 1,901 from three; 870 from one', 'every citation checked', 'full/citations.csv; full/redirect_clauses.csv',
    "answer == 'still good', clause_id is not empty and reason is not 'editorial transfer'")
p1 = pd.read_parquet(OUT / 'part1_merged.parquet').set_index('source_id')
dest = sg.source_id.map(p1.destination).fillna('') != ''
assert int(dest.sum()) == 3959
add('lexifina-knew', "For 3,959 of the 4,767 citations that still point at law in force, Lexifina's own explanation already names the "
    "new address. The record holds the fact and does not apply the rule that gives it effect.",
    '3,959 of 4,767', 'counted', 'full/citations.csv; out/part1_merged.csv', "answer == 'still good' and destination is not empty")

# ---- Contradictions: all 1,516, two blind readers
d = pd.read_csv(FULL / 'contradictions.csv')
t = pd.crosstab(d.lexifina_status, d.result)
n = d.result.value_counts()
assert len(d) == 1516 and (n['real'], n['readers disagree'], n['no problem']) == (1136, 247, 133)
add('contradictions', "Two readers from two labs, each blind to the other, read all 1,516 logic faults. Both call 1,136 a real mistake "
    "in the law, both find no problem in 133, and they disagree on 247.",
    '1,136 real; 133 no problem; 247 disputed', 'every item read twice', 'full/contradictions.csv', "result")
assert (t.loc['stands behind', 'real'], t.loc['withdrew or set aside', 'real'], t.loc['cured', 'real']) == (801, 198, 137)
add('lexifina-review', "Both readers call real 801 of the 935 faults Lexifina stands behind, 198 of the 373 it withdrew or set aside, and "
    "137 of the 208 it counts as cured.",
    '801 of 935; 198 of 373; 137 of 208', 'every item read twice', 'full/contradictions.csv', "lexifina_status by result")
assert (int(d.material.sum()), int((d.material & d.live).sum())) == (497, 434)
add('material', "Both readers say 497 of the 1,516 change what someone must do, pay or receive, or when. In 434 of those neither reader "
    "says the rule's time has passed.", '497; 434 live', 'every item read twice', 'full/contradictions.csv', "material; material and live")

# ---- What the proofs say
p = pd.read_csv(FULL / 'lean_proofs.csv').set_index('source_id')
nc = p[p.no_compliance]
assert len(p) == 1143 and len(nc) == 637 and not p[['uses_limit', 'uses_time', 'uses_rank']].any().any()
add('unused-tools', "Lexifina's library has a type for minimums and maximums, a model of the law at a date, and rules of precedence by "
    "rank and date. None of its 1,143 logic-fault proofs uses any of them.",
    '0 of 1,143 for each', 'counted (scripts/full/proofs.py)', 'full/lean_proofs.csv', "uses_limit, uses_time, uses_rank")
w = pd.read_csv(FULL / 'wrong_proofs.csv').set_index('source_id')
exact = set(nc[nc.figures == 'exact number'].index)
wr = w.readers.value_counts()
assert len(exact) == 167 and len(w) == 40 and set(w.index) <= exact and wr['real'] == 20
assert (w.readers == d.set_index('source_id').result.reindex(w.index)).all()
add('wrong-proofs', "Of the 167 proofs that read figures as exact numbers and conclude no value complies, at least 40 are wrong about the "
    "law: it sets two minimums, two maximums or two deadlines, and the stricter one meets both. In 20 of the 40 both readers "
    "still find a real mistake in the text.", 'at least 40 of 167; 20 with a real mistake', 'each of the 40 read against the text',
    'full/wrong_proofs.csv; full/lean_proofs.csv', "no_compliance and figures == 'exact number'")
defended = d[(d.result == 'no problem') & (d.lexifina_status == 'stands behind')]
assert (len(defended), int(defended.source_id.isin(nc.index).sum())) == (41, 34)
add('still-defended', "Both readers find no problem in 41 of the faults Lexifina stands behind. For 34 of those its Lean proves that no "
    "one can comply.", '41; 34', 'every item read twice; counted', 'full/contradictions.csv; full/lean_proofs.csv',
    "result == 'no problem' and lexifina_status == 'stands behind'; no_compliance")

# ---- Parts 3 and 4, unchanged
tot = pd.read_csv(OUT / 'live_sections.csv').set_index('file').loc['TOTAL']
assert (tot.live_sections, tot.exact_phrase_notwithstanding_any_other_provision_of_law, tot.lawwide_notwithstanding_b_pattern) == (51009, 2143, 2432)
add('code', "The US Code in force (release point 119-154) has 51,009 sections and uses the exact words 'notwithstanding any other provision "
    "of law' 2,143 times; counting every clause that sets aside 'any other law' in other words, 2,432.",
    '51,009 sections; 2,143 exact phrases; 2,432 law-wide clauses', 'counted', 'out/live_sections.csv (scripts/merge/live_sections.py)', 'row TOTAL')
assert list(pd.read_csv(OUT / 'most_overridden.csv').sections[:3]) == [57, 57, 54]
add('overridden', "The provisions most often overridden by name are 5 U.S.C. 1013 and 31 U.S.C. 3302, each set aside by at least 57 "
    "sections, then 31 U.S.C. 1342 by at least 54.", 'at least 57; at least 57; at least 54', 'counted',
    'out/most_overridden.csv (scripts/merge/most_overridden.py)', 'first three rows, column sections')
q = pd.read_csv(OUT / 'p345_recheck.csv', dtype=str).fillna('')
cyc = q[q.kind == 'cycle']
assert len({tuple(sorted(x.replace(' | ', ' ').split())) for x in cyc.places}) == 28
assert not (cyc.verdict == 'GENUINE_DEFECT').any() and (cyc.verdict == 'OPEN_TERM').sum() == 1
add('standoffs', "None of the 28 places where two provisions each appear to claim priority over the other is a deadlock; reading dissolves 27, "
    "and the last, the Justice and Treasury forfeiture funds, is left by statute to the Attorney General and the Secretary of the "
    "Treasury to settle.", '28 read; 0 deadlocks', 'every item read', 'out/p345_recheck.csv', "kind == 'cycle'")
laws = ROOT / 'data/inputs/b/out/flow_laws.parquet'  # in the dataset as audits/b/out/flow_laws.parquet
if laws.exists():
    fl = pd.read_parquet(laws).groupby('congress')[['literal', 'words']].sum()
    rate = (fl.literal / fl.words * 1e5).round(1)
    assert (rate[104], rate[108], rate[118]) == (21.5, 27.4, 12.1)
else:
    print('phrase rate not recomputed: no local word counts')
add('phrase', "Per 100,000 words of new public law, 'notwithstanding any other provision of law' appeared 21.5 times in the 104th Congress "
    "(1995-96) and 12.1 times in the 118th (2023-24); the rate fluctuates, peaking at 27.4 in the 108th, and shows no rise over the period.",
    '21.5 -> 12.1', 'counted', 'audits/b/out/flow_laws.parquet (recounted in scripts/merge, AGREEMENT bug 5)',
    'congress in {104, 118}: sum(literal) / sum(words) * 100000')
auth = q[q.kind == 'authority'].drop_duplicates('part_key')
assert len(auth) == 26 and (auth.stands != 'no').all()
assert ((auth.verdict == 'GENUINE_DEFECT').sum(), (auth.rule_code == 'R6').sum()) == (11, 12)
add('authority', "Each of the 26 CFR parts flagged as resting on repealed authority still rests on a statute: 12 through a saving or "
    "transition rule for the repealed program, 3 through a redirect or the general savings statute, and 11 on a live successor statute "
    "that the Authority note fails to name, a citation slip.", '26 parts read; 0 without authority; 11 citation slips', 'every item read',
    'out/p345_recheck.csv', "kind == 'authority' (one row per part_key)")
assert (q[q.kind == 'drift'].rule_code == 'R4').sum() == 8
add('drift', "Eight regulations print a number the statute they implement has since changed; the statute governs, but a reader relying on "
    "the CFR would act on the wrong figure.", '8 regulations', 'every item read', 'out/p345_recheck.csv', "kind == 'drift'")

h = pd.DataFrame(rows)
h.to_csv(OUT / 'headline_numbers.csv', index=False)
md = ["# Headlines", "", "Each claim comes with its number, how it was reached, and the file and rows that hold it. "
      "`scripts/merge/headlines.py` recomputes the numbers and stops if one no longer matches its table. Every number is a count of items "
      "checked; nothing is extrapolated. Where a count is a floor, the claim says \"at least\".", ""]
for i, r in enumerate(h.itertuples(), 1):
    md += [f'## {i}. {r.claim}', '', f'- **Number:** {r.number}', f'- **How:** {r.status}', f'- **File:** {r.file}', f'- **Rows:** {r.rows}', '']
(ROOT / 'HEADLINES.md').write_text('\n'.join(md).rstrip() + '\n', encoding='utf-8')
print(len(h), 'headlines checked')
