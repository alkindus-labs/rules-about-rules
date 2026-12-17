"""Static figures for the findings (PNG, light surface). Every bar is a count of items checked. Writes figures/*.png."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'figures'
BLUE, ORANGE, GREY = '#257de0', '#f47230', '#c9c9c9'
INK, INK2, GRID, SURF = '#191919', '#666666', '#e7e7e7', '#ffffff'
plt.rcParams.update({'font.size': 10, 'text.color': INK, 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK,
                     'axes.edgecolor': GRID, 'figure.facecolor': SURF, 'axes.facecolor': SURF})


def title(fig, head, sub):
    fig.text(0.02, 0.955, head, ha='left', va='center', fontsize=13, color=INK, fontweight='bold')
    fig.text(0.02, 0.895, sub, ha='left', va='center', fontsize=9.5, color=INK2)


def fig_citations():
    n = pd.read_parquet(ROOT / 'full/citations.parquet').answer.value_counts()
    bars = [('Still points at law in force', 'still good', BLUE), ('Right when written', 'right when written', BLUE),
            ('Misread by Lexifina', 'misreported', BLUE), ('No record of the address', 'broken: no record', GREY),
            ('Paragraph missing', 'broken: paragraph missing', GREY), ('Repealed', 'broken: repealed', GREY),
            ('Moved, with no redirect', 'broken: moved', GREY), ('Typo', 'broken: typo', GREY)]
    assert sum(int(n[k]) for _, k, _ in bars) == 24471
    fig, ax = plt.subplots(figsize=(8, 4.4))
    for i, (_, k, col) in enumerate(bars):
        ax.barh(i, n[k], height=0.62, color=col)
        ax.text(n[k] + 50, i, f'{n[k]:,}', va='center', color=INK, fontsize=9.5)
    ax.set_yticks(range(len(bars)), [b[0] for b in bars])
    ax.invert_yaxis()
    ax.set_xlim(0, 6600)
    ax.axhline(2.5, color=GRID, linewidth=1)
    ax.text(6560, 1, 'Not broken\n9,947', ha='right', va='center', color=INK, fontsize=10, fontweight='bold')
    ax.text(6560, 5, 'Broken\n14,524', ha='right', va='center', color=INK, fontsize=10, fontweight='bold')
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.tick_params(length=0)
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    title(fig, "Lean proved 24,471 citations broken. At least 9,947 are not.", 'What happened to each citation, all of them checked')
    fig.savefig(OUT / 'citations.png', dpi=200)


def fig_contradictions():
    d = pd.read_csv(ROOT / 'full/contradictions.csv')
    t = pd.crosstab(d.lexifina_status, d.result)
    order = [('stands behind', 'Lexifina stands behind'), ('cured', 'Lexifina counts as cured'), ('withdrew or set aside', 'Lexifina withdrew or set aside')]
    cols = [('real', 'Both readers: a real mistake', BLUE), ('readers disagree', 'Readers disagree', GREY), ('no problem', 'Both readers: no problem', ORANGE)]
    assert int(t.values.sum()) == 1516
    fig, ax = plt.subplots(figsize=(8, 3.5))
    for i, (k, _) in enumerate(order):
        left = 0
        for c, lab, col in cols:
            v = int(t.loc[k, c])
            ax.barh(i, v, left=left, height=0.58, color=col, edgecolor=SURF, linewidth=2, label=lab if i == 0 else None)
            if v >= 40:
                ax.text(left + v / 2, i, f'{v:,}', ha='center', va='center', fontsize=9.5, color=SURF if col == BLUE else INK)
            else:
                ax.text(left + v + 8, i, f'{v:,}', ha='left', va='center', fontsize=9.5, color=INK)
            left += v
    ax.set_yticks(range(3), [x[1] for x in order])
    ax.invert_yaxis()
    ax.set_xlim(0, 950)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.tick_params(length=0)
    ax.legend(frameon=False, loc='upper left', bbox_to_anchor=(-0.02, -0.02), ncol=3, fontsize=9, handlelength=1.1, columnspacing=1.6)
    fig.tight_layout(rect=(0, 0, 1, 0.85))
    title(fig, 'Most of the 1,516 logic faults are real mistakes in the law', 'Two readers, each blind to the other, grouped by what Lexifina now says')
    fig.savefig(OUT / 'contradictions.png', dpi=200)


def fig_phrase():
    """Needs audit B's word counts (audits/b/out/flow_laws.parquet in the dataset); skipped when they are not here."""
    src = ROOT / 'data/inputs/b/out/flow_laws.parquet'
    if not src.exists():
        print('phrase figure kept as it is: no local word counts')
        return
    f = pd.read_parquet(src).groupby('congress')[['literal', 'words']].sum()
    f = f[(f.index >= 104) & (f.index <= 118)]  # the 119th Congress is in progress: not shown
    rate = f.literal / f.words * 1e5
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(rate.index, rate.values, color=BLUE, linewidth=2, marker='o', markersize=5, markeredgecolor=SURF, markeredgewidth=1.5)
    for c in (rate.index.min(), int(rate.idxmax()), rate.index.max()):
        ax.annotate(f'{rate[c]:.1f}', (c, rate[c]), textcoords='offset points', xytext=(0, 8), ha='center', color=INK, fontsize=9)
    ax.set_ylim(0, rate.max() * 1.2)
    ax.set_xticks(list(rate.index))
    ax.set_xlabel('Congress')
    ax.set_ylabel('Per 100,000 words')
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.grid(axis='y', color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_title('"Notwithstanding any other provision of law" in new public laws, 104th-118th Congress', loc='left', fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / 'notwithstanding_by_congress.png', dpi=200)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    fig_citations()
    fig_contradictions()
    fig_phrase()
