"""Attach dated source credits, final dispositions and the scope of negative searches."""

import pickle
from pathlib import Path

import pandas as pd
from contexts import W, norm, root

F = Path("full")


def annotate():
    a = pd.read_parquet(F / "addresses.parquet").set_index("address_key")
    sections = pd.read_parquet(
        W / "usc_sections.parquet", columns=["identifier", "heading", "source_credit", "status"]
    )
    sections.index = sections.identifier.map(norm)
    _, notes = pickle.loads((W / "extra.bin").read_bytes())

    # A version occupying a number today need not be the provision named in the old note.
    def update(k, act, dt, words, dest="", state="moved"):
        a.loc[k, ["action", "action_date", "address_state", "new_address", "address_evidence"]] = [
            act,
            dt,
            state,
            dest,
            words,
        ]
        if state != "moved":
            a.at[k, "clause_id"] = ""

    for k, r in a.iterrows():
        key = root(k)
        if r.clause_id == "EOIR":
            a.loc[k, ["action", "action_date"]] = ["68 FR 9831", "2003-02-28"]
        if r.action and not r.action_date:
            dates = {
                "119-21": "2025-07-04",
                "115-278": "2018-11-16",
                "108-276": "2004-07-21",
                "101-647": "1990-11-29",
                "88-467": "1964-08-20",
                "93-353": "1974-07-23",
                "102-583": "1992-11-02",
                "109-482": "2007-01-15",
                "116-113": "2020-01-29",
                "89-10": "1965-04-11",
                "94-455": "1976-10-04",
                "98-24": "1983-04-26",
                "99-339": "1986-06-19",
            }
            if r.action in dates:
                a.at[k, "action_date"] = dates[r.action]
        if key == "/us/usc/t10/s2400":
            a.at[k, "new_address"] = "/us/usc/t10/s4231"
        if key == "/us/usc/t10/s2223a":
            update(
                k,
                "119-60",
                "2025-12-18",
                r.address_evidence + " | § 4571. " + sections.at["/us/usc/t10/s4571", "heading"],
                state="gone",
            )
        if key in ("/us/usc/t37/s404a", "/us/usc/t37/s407", "/us/usc/t37/s411k", "/us/usc/t37/s554"):
            update(
                k,
                "117-81",
                "2021-12-27",
                r.address_evidence
                + " | "
                + ("§§ 471 to 474b." if key.endswith("404a") else "§§ 475a to 490.")
                + " Repealed. Pub. L. 117–81, div. A, title VI, § 604(a), Dec. 27, 2021, 135 Stat. 1767",
                state="gone",
            )
        if key == "/us/usc/t26/s44C":
            txt = next(v for t, v in notes["/us/usc/t26/s23"] if t == "priorProvisions" and "44C" in v)
            i = txt.index("A prior section 23, added Pub. L. 95")
            update(k, "101-508", "1990-11-05", txt[i : txt.index("1388–520.", i) + 9], state="gone")
        if key == "/us/usc/t26/s44G":
            credit = sections.at[r.new_address, "source_credit"]
            update(k, "98-369", "1984-07-18", credit[:720], r.new_address)
        if key == "/us/usc/t42/s6042":
            update(
                k,
                "106-402",
                "2000-10-30",
                r.address_evidence
                + " | § 15042. "
                + sections.at["/us/usc/t42/s15042", "heading"]
                + " "
                + sections.at["/us/usc/t42/s15042", "source_credit"],
                "42 USC 15042",
            )
        if key in ("/us/usc/t23/s409", "/us/usc/t5/s4706", "/us/usc/t34/s20709c", "/us/usc/t42/s287c-32"):
            dest, act, dt = {
                "/us/usc/t23/s409": ("/us/usc/t23/s407", "117-58", "2021-11-15"),
                "/us/usc/t5/s4706": ("/us/usc/t5/s4705", "105-362", "1998-11-10"),
                "/us/usc/t34/s20709c": ("/us/usc/t34/s20714", "117-347", "2023-01-05"),
                "/us/usc/t42/s287c-32": ("/us/usc/t42/s285t-1", "111-148", "2010-03-23"),
            }[key]
            credit = sections.at[dest, "source_credit"]
            update(k, act, dt, r.address_evidence + " | " + credit[-340:], dest)
        if r.address_state == "moved" and r.new_address.lower().startswith("see notes under"):
            update(k, r.action, r.action_date, r.address_evidence, state="gone")
    a["search_record"] = ""
    for k, r in a.iterrows():
        if r.address_state not in ("no record", "paragraph absent"):
            continue
        if r.address_state == "paragraph absent":
            a.at[k, "search_record"] = (
                "Searched current section text and paragraph labels along the full path " + k
            )
        elif k.startswith("/us/cfr/"):
            a.at[k, "search_record"] = (
                "No matching current eCFR section or dated removal in the version records searched for "
                + root(k)
            )
        else:
            a.at[k, "search_record"] = (
                "No matching provision established by OLRC section, disposition or derivation records for "
                + root(k)
            )
    a.reset_index().to_parquet(F / "addresses.parquet", index=False)


if __name__ == "__main__":
    annotate()
