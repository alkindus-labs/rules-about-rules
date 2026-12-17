"""Follow transfers through the destination's notes. Preserve original citations and scope limits."""

import pickle
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from contexts import W, index, norm
from dates import law

A = Path("full/addresses.parquet")


def extra():
    a = pd.read_parquet(A)
    needed = set(re.findall(r"/us/usc/t[^/ ]+/s[\w-]+", " ".join(a.new_address)))
    targets = {
        "/us/usc/t34/s60532",
        "/us/usc/t50/s3042",
        "/us/usc/t50/s3025",
        "/us/usc/t7/s136i",
        "/us/usc/t22/s4209",
        "/us/usc/t41/s8102",
        "/us/usc/t41/s8501",
        "/us/usc/t31/s9304",
        "/us/usc/t28/s524",
        "/us/usc/t46/s70051",
        "/us/usc/t50/s4305",
        "/us/usc/t16/s396d",
        "/us/usc/t16/s403-3",
        "/us/usc/t46/s53501",
        "/us/usc/t46/s56701",
        "/us/usc/t25/s5304",
        "/us/usc/t2/s143a",
        "/us/usc/t49/s6301",
    }
    needed.update(targets)
    sections = index("usc_sections", needed, ["heading", "status", "source_credit"])
    notes = defaultdict(list)
    for b in pq.ParquetFile(W / "usc_notes.parquet").iter_batches(4000, columns=["section", "topic", "text"]):
        for s, k, v in b.to_pandas().itertuples(index=False):
            if norm(s) in needed and k in (
                "amendments",
                "codification",
                "historicalAndRevision",
                "removalDescription",
                "referencesInText",
                "priorProvisions",
            ):
                notes[norm(s)].append((k, v))
    with open(W / "extra.bin", "wb") as f:
        pickle.dump(({k: v._asdict() for k, v in sections.items()}, dict(notes)), f)


if __name__ == "__main__" and not (W / "extra.bin").exists():
    extra()


def upgrade():
    from dates import usc_end

    a = pd.read_parquet(A).set_index("target_id")
    s, n = pickle.loads((W / "extra.bin").read_bytes())

    def note(k, topic):
        return next((v for t, v in n.get(k, []) if t == topic), "")

    def apply(k, state, act, dt, new, clause, words, url=""):
        for field, value in zip(
            (
                "address_state",
                "action",
                "action_date",
                "new_address",
                "clause_id",
                "address_evidence",
                "address_url",
            ),
            (state, act, dt, new, clause, words, url),
        ):
            if value or field != "address_url":
                a.loc[k, field] = value

    for k, r in a.iterrows():
        old = k.split("/")[4][1:]
        new = r.new_address.split(" | ")[0].split(";")[0]
        if r.address_state == "moved" and new in n:
            for t, v in n[new]:
                if t != "amendments":
                    continue
                m = re.search(
                    r"(?:renumbered|redesignated) (?:former )?section "
                    + re.escape(old)
                    + r" (?:of this title )?as this section",
                    v,
                )
                if not m:
                    continue
                i = v.rfind("Pub. L.", 0, m.start())
                quote = v[max(i, m.start() - 240) : m.end() + 1]
                if "renumbered" not in r.address_evidence.lower() or len(r.address_evidence) < 110:
                    a.loc[k, "address_evidence"] = quote
                if "116–283" in quote and k.startswith("/us/usc/t10/") and "§ 18" in quote:
                    a.loc[k, ["action", "clause_id", "action_date"]] = ["116-283", "116-283", "2021-01-01"]
                break
        if r.action == "96-465" and "§ 2205(1)" in r.address_evidence:
            dest = {"889": "22 USC 3968", "1136": "22 USC 4081"}.get(
                old, "Foreign Service Act of 1980, corresponding provision"
            )
            apply(k, "moved", "96-465", "1980-10-17", dest, "96-465", r.address_evidence)
        if r.address_state == "editorial":
            m = re.search(
                r"(?:reclassified as|transferred to|classified to) section ([\w–-]+) of (?:Title (\d+)|this title)",
                r.address_evidence,
            )
            if m:
                target = "/us/usc/t" + (m[2] or k.split("/")[3][1:]) + "/s" + norm(m[1])
                end = s.get(target, {}).get("heading", "")
                if "Repealed." in end:
                    act = re.search(r"Pub. L. ([\d-]+)", norm(end))
                    apply(
                        k,
                        "gone",
                        act[1] if act else "",
                        usc_end(end),
                        target,
                        "",
                        r.address_evidence + " | " + end,
                    )
        if k.startswith("/us/usc/t7/s136b") and k.split("/")[4] == "s136b":
            apply(
                k,
                "moved",
                "100-532",
                "1988-10-25",
                "7 USC 136i(a)–(c)",
                "",
                note("/us/usc/t7/s136i", "codification")[:560],
            )
        if k == "/us/usc/t5/s341":
            apply(
                k,
                "moved",
                "89-554",
                "1966-09-06",
                "28 USC 524",
                "89-554",
                note("/us/usc/t28/s524", "historicalAndRevision")[:360],
            )
        if k == "/us/usc/t49/s111":
            apply(k, "moved", "112-141", "2012-07-06", "49 USC chapter 63", "112-141", r.address_evidence)
        if k == "/us/usc/t50/s191":
            apply(
                k,
                "moved",
                "115-282",
                "2018-12-04",
                "46 USC 70051",
                "115-282:46",
                note("/us/usc/t46/s70051", "codification")[:780],
            )
        if k in ("/us/usc/t16/s1-4", "/us/usc/t16/s461-467"):
            organic = k.endswith("/s1-4")
            txt = note("/us/usc/t16/s403-3" if organic else "/us/usc/t16/s396d", "referencesInText")
            if not organic:
                txt = txt[txt.find("1935") - 28 :]
            apply(
                k,
                "moved",
                "113-287",
                "2014-12-19",
                "54 USC 100101 et seq." if organic else "54 USC chapter 3201",
                "113-287",
                txt[:750],
            )
        if k == "/us/usc/t40/s486nt":
            apply(
                k,
                "editorial",
                "107-217",
                "2002-08-21",
                "40 USC 121 note",
                "",
                "Pub. L. 104–52, title VI, § 636, Nov. 19, 1995, 109 Stat. 507",
            )
        if k == "/us/usc/t48/s358":
            apply(
                k,
                "live",
                "",
                "",
                "25 USC 495 (omitted)",
                "",
                "Section 358, act Mar. 3, 1891, ch. 561, § 15, 26 Stat. 1101, which reserved the Annette Islands for the Metlakahtla Indians, was transferred to section 495 of Title 25, Indians, prior to omission from the Code as being of special and not general application.",
            )
        if k == "/us/usc/t46/s1114":
            apply(
                k,
                "gone",
                "109-304",
                "2006-10-06",
                "",
                "",
                "June 29, 1936 • ch. 858 • § 204 • 49 Stat. 1987 • 1114",
                "https://www.govinfo.gov/content/pkg/PLAW-109publ304/html/PLAW-109publ304.htm",
            )
        if k in ("/us/pl/102/1", "/us/pl/107/243"):
            body = law("119/60")
            i = body.rfind("SEC. 8370.")
            apply(k, "gone", "119-60", "2025-12-18", "", "", body[i : i + 465])
        if k.startswith("/us/pres/eo/"):
            orders = {
                "10450": (
                    "13764",
                    "2017-01-17",
                    "Executive Order 13381 of June 27, 2005, as amended, and Executive Order 10450 of April 27, 1953, as amended, are revoked.",
                    "https://www.govinfo.gov/content/pkg/FR-2017-01-23/html/2017-01623.htm",
                ),
                "11264": (
                    "12363",
                    "1982-05-21",
                    "Revoked by: EO 12363, May 21, 1982",
                    "https://www.archives.gov/federal-register/executive-orders/1965.html",
                ),
                "11735": (
                    "12777",
                    "1991-10-18",
                    "Revoked by: EO 12777, October 18, 1991",
                    "https://www.archives.gov/federal-register/executive-orders/1973.html",
                ),
                "12856": (
                    "13148",
                    "2000-04-21",
                    "Executive Order No. 12856",
                    "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap116.htm",
                ),
                "13547": (
                    "13840",
                    "2018-06-19",
                    "Executive Order No. 13547",
                    "https://www.govinfo.gov/content/pkg/USCODE-2024-title33/html/USCODE-2024-title33-chap17.htm",
                ),
            }
            if k.split("/")[-1] in orders:
                eo, dt, txt, url = orders[k.split("/")[-1]]
                apply(k, "gone", "Revoked by EO " + eo, dt, "", "", txt, url)
    for old, new in [("t41/s701-707", "t41/s8102"), ("t41/s46-48c", "t41/s8501"), ("t6/s6-13", "t31/s9304")]:
        a.loc["/us/usc/" + old, "address_evidence"] = note("/us/usc/" + new, "historicalAndRevision")[:390]
    a.reset_index().to_parquet(A, index=False)


if __name__ == "__main__":
    upgrade()
