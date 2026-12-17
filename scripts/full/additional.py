"""Apply narrower crosswalks found in statutory notes and source-credit histories."""

import re
from pathlib import Path

import pandas as pd
from contexts import W, root


def apply():
    f = Path("full/addresses.parquet")
    a = pd.read_parquet(f).set_index("address_key")
    notes = pd.read_parquet(W / "usc_notes.parquet", columns=["section", "topic", "text"])

    def note(key, needle):
        return next(t for t in notes.loc[notes.section.eq("/us/usc/" + key), "text"] if needle in t)

    sections = pd.read_parquet(W / "usc_sections.parquet", columns=["identifier", "text"]).set_index(
        "identifier"
    )

    def carry(k, cid, dest, words="", editorial=False):
        a.loc[k, ["address_state", "clause_id", "new_address"]] = [
            "editorial" if editorial else "moved",
            cid,
            dest,
        ]
        if words:
            a.at[k, "address_evidence"] = words
        a.at[k, "search_record"] = ""

    for k, r in a.iterrows():
        sid = root(k)
        if r.action == "102-83" and "renumbered section" in r.address_evidence:
            carry(k, "102-83:5", r.new_address)
        if sid == "/us/usc/t38/s219":
            v = note("t38/s1116", "Agent Orange Study; Report to Congressional CommitteesPub. L. 96")
            carry(k, "", "38 USC 1116 note", v[:470], True)
            a.loc[k, ["action", "action_date"]] = ["", ""]
        if sid == "/us/usc/t19/s1303":
            carry(k, "103-465", "19 USC 1303 as of December 31, 1994")
        if sid == "/us/usc/t22/s1934":
            carry(k, "94-329", "22 USC 2778")
        if sid == "/us/usc/t22/s2399a":
            carry(k, "90-629", "22 USC 2753(a)(1)")
        if sid == "/us/usc/t7/s1005a":
            q = sections.at["/us/usc/t7/s1929", "text"]
            carry(k, "87-128", "7 USC 1929", r.address_evidence + " | " + q[:320])
        if k == "/us/usc/t22/s2291/i":
            carry(k, "102-583", "22 USC 2291(e)")
        if re.fullmatch("/us/usc/t50/s19[678]", sid):
            carry(k, "115-91", "46 USC " + str(56309 + int(sid[-1]) - 6))
        if re.fullmatch("/us/usc/t42/s275[1-6]", sid):
            new = "t20/s1087–5" + sid[-1]
            q = note(new, "later editorially transferred")
            carry(k, "90-575", "20 USC 1087-5" + sid[-1], q[:820], True)
            a.loc[k, ["action", "action_date"]] = ["90-575", "1968-10-16"]
    a.loc["/us/usc/t19/s1303#internal"] = a.loc["/us/usc/t19/s1303"]
    a.at["/us/usc/t19/s1303#internal", "clause_id"] = "1677"
    a.reset_index().to_parquet(f, index=False)


if __name__ == "__main__":
    apply()
