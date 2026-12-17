"""Check paragraph paths and distinguish legislative changes from editorial moves."""

import pickle
import re
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from addresses import calendar, event, paragraph_note
from contexts import W, norm, root
from dates import law, paragraph

A = Path("full/addresses.parquet")


def notes():
    keys = {
        "/us/usc/t16/s1612": "102–381, title III, § 322",
        "/us/usc/t22/s1171...1195": "Section 1192, R.S. §§ 1726",
        "/us/usc/t31/s3321": "107–300, Nov. 26",
        "/us/usc/t42/s1395b": "100–360, title IV, § 421",
        "/us/usc/t48/s353a...362": "Section 357b, act May",
        "/us/usc/t50/s3025": "A prior section 103 of act July 26, 1947, ch. 343, title I, as added",
        "/us/usc/t31/s9701": "31:483a.",
        "/us/usc/t49/s13301": "Provisions similar to those in this section were contained in section 10321",
        "/us/usc/t50/s4305": "Section was formerly classified to section 5 of the former Appendix",
    }
    found = {}
    for batch in pq.ParquetFile(W / "usc_notes.parquet").iter_batches(12000, columns=["section", "text"]):
        for k, v in batch.to_pandas().itertuples(index=False):
            if k not in keys or keys[k] not in v:
                continue
            part = v[v.index(keys[k]) :]
            if k.endswith("/s1395b") and "was repealed" not in part[:540]:
                continue
            found[k[8:]] = part[:900]
    return found


def refine():
    a = pd.read_parquet(A).set_index("target_id")
    marks = pickle.loads((W / "labels.bin").read_bytes())
    n = notes()

    def change(k, state, words, act="", dt="", dest="", clause=""):
        a.loc[
            k, ["address_state", "action", "action_date", "new_address", "clause_id", "address_evidence"]
        ] = [state, act, dt or calendar(act), dest, clause, words]

    for k, r in a.iterrows():
        sid = root(k)
        path = k.split("/")[5:]
        if r.index_status == "live_section_missing_subdiv" and sid != "/us/usc/t50/s5":
            # A (1) inside (a) is not a top-level (1). Check XML numbering through every parent.
            hit = marks.get(norm(sid), {}).get(norm(k), "")
            if hit:
                change(k, "live", hit)
            elif r.address_state == "live":
                old, dest = paragraph_note(norm(sid), path)
                if old:
                    change(k, "moved" if dest else "gone", old, event(old), dest=dest)
                else:
                    change(k, "paragraph absent", "Nested label only: " + r.address_evidence)
        if r.index_status == "missing_para":
            hit = paragraph(marks.get(norm(sid), []), path)
            if hit:
                change(k, "live", hit)
        if r.address_state == "editorial":
            txt = r.address_evidence
            move = re.search(
                r"(?:was|were) (?:transferred to [^;]{1,120} and |subsequently )?(?:renumbered|redesignated|transferred [^;]{0,100} by Pub\. L\.)(.{0,330})",
                txt,
            )
            if move and "editorial" not in move[0]:
                by = re.search(r"by Pub\. L\. ([\d-]+)", norm(move[0]))
                act = by[1] if by else ""
                change(k, "moved", txt, act, dest=r.new_address)
            if "was subsequently omitted" in txt:
                change(k, "gone", txt, event(txt.split("was subsequently omitted")[-1]))
        if sid == "/us/usc/t8/s1251":
            change(k, "moved", r.address_evidence, "104-208", "1997-04-01", "8 USC 1227", "104-208")
        if sid == "/us/usc/t10/s2401":
            change(
                k,
                "moved",
                r.address_evidence,
                "116-283",
                "2021-01-01",
                "10 USC 3674" if path else "10 USC chapter 257",
                "116-283",
            )
        if sid == "/us/usc/t50/s451":
            change(k, "moved", r.address_evidence, "102-484", "1992-10-23", "10 USC 2535(a), later 4881")
        if sid == "/us/usc/t50/s404i-1":
            change(
                k,
                "gone",
                r.address_evidence
                + " | § 3051. Repealed. Pub. L. 111–259, title III, § 347(c), Oct. 7, 2010, 124 Stat. 2698",
                "111-259",
                "2010-10-07",
            )
        if sid == "/us/usc/t16/s470":
            if path:
                change(k, "paragraph absent", r.address_evidence)
            else:
                change(
                    k,
                    "editorial",
                    r.address_evidence,
                    "113-287",
                    "2014-12-19",
                    "54 USC 100101 note (short title only)",
                )
        if sid == "/us/usc/t49/s10321":
            change(k, "moved", n["t49/s13301"].split(").")[0] + ").", "104-88", "1995-12-29", "49 USC 13301")
        if k == "/us/usc/t50/s403-3/c/6":
            change(
                k,
                "moved",
                n["t50/s3025"].split("Another prior")[0],
                "108-458",
                "2004-12-17",
                "50 USC 3024(h)(1)",
            )
        if k == "/us/usc/t43/s1241/b":
            change(
                k,
                "no record",
                r.address_evidence + " | 43 USC 2701 does not supply the cited cargo preference provision.",
            )
        if k == "/us/usc/t22/s1192":
            change(k, "editorial", n["t22/s1171...1195"].split(" Section 1193")[0], dest="22 USC 4212")
        if k == "/us/usc/t48/s357b":
            change(k, "gone", n["t48/s353a...362"].split(" Section 358")[0], "92-203", "1971-12-18")
        if k == "/us/usc/t31/s483":
            change(
                k,
                "no record",
                "No match for section 483(a) as printed. Compare the source for 9701: " + n["t31/s9701"][:57],
            )
        if k == "/us/usc/t33/s1221":
            change(k, "gone", r.address_evidence, "115-282", "2018-12-04")
        if k in ("/us/usc/t29/s2811", "/us/usc/t29/s2914"):
            change(k, "gone", r.address_evidence, "113-128", "2014-07-22")
    for k, sec, act, dt in [
        ("102/381/s322", "t16/s1612", "113-79", "2014-02-07"),
        ("107/300", "t31/s3321", "116-117", "2020-03-02"),
        ("100/360/s421", "t42/s1395b", "101-234", "1989-12-13"),
    ]:
        change("/us/pl/" + k, "gone", n[sec][:690], act, dt)
    v = law("116/283")
    i = v.index("Effective January 1, 2020, the Comprehensive Peace")
    change("/us/pl/108/497", "gone", v[i : v.index("is repealed.", i) + 12], "116-283", "2020-01-01")
    # These two locators denote distinct enactments despite sharing a parsed section key.
    for key in ("/us/usc/t31/s483", "/us/usc/t10/s2371"):
        a.loc[key + "#specific"] = a.loc[key]
    change(
        "/us/usc/t31/s483#specific",
        "moved",
        n["t31/s9701"][:57],
        "97-258",
        "1982-09-13",
        "31 USC 9701",
        "97-258",
    )
    v = law("114/92")
    i = v.index(
        "Section 845 of the National Defense Authorization Act for Fiscal Year 1994 (Public Law 103-160; 10 U.S.C. 2371 note) is hereby repealed"
    )
    change("/us/usc/t10/s2371#specific", "gone", v[i : i + 352], "114-92", "2015-11-25")
    a.at["/us/usc/t10/s2371#specific", "address_url"] = (
        "https://www.govinfo.gov/content/pkg/PLAW-114publ92/html/PLAW-114publ92.htm"
    )
    a.at["/us/usc/t31/s483#specific", "address_url"] = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title31-section9701"
    )
    a.index.name = "address_key"
    a.reset_index().to_parquet(A, index=False)


if __name__ == "__main__":
    refine()
