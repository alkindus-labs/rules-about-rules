"""Complete dates in grouped notes and pre-numbered session laws."""

import re
from pathlib import Path

import pandas as pd
from contexts import W, norm, root
from dateutil.parser import parse


def complete():
    p = Path("full/addresses.parquet")
    a = pd.read_parquet(p).set_index("address_key")
    n = pd.read_parquet(W / "usc_notes.parquet", columns=["section", "topic", "text"])

    def text(k, needle):
        return next(v for v in n.loc[n.section.eq("/us/usc/" + k), "text"] if needle in v)

    acts = {
        "t12/s462": ("89-597", "1966-09-21"),
        "t16/s1187": ("98-129", "1983-10-14"),
        "t19/s261": ("103-66", "1993-08-10"),
        "t20/s848": ("91-230", "1970-04-13"),
        "t26/s3323": ("100-647", "1988-11-10"),
        "t42/s3259": ("94-580", "1976-10-21"),
        "t50/s456": ("93-155", "1973-11-16"),
        "t7/s15": ("111-203", "2010-07-21"),
        "t7/s2668": ("97-98", "1981-12-22"),
        "t45/s228b": ("93-445", "1974-10-16"),
        "t45/s228j": ("93-445", "1974-10-16"),
    }

    def set_record(k, state, txt, act="", date="", dest=""):
        a.loc[
            k, ["address_state", "address_evidence", "action", "action_date", "new_address", "clause_id"]
        ] = [state, txt, act, date, dest, ""]
        if state == "no record":
            a.at[k, "search_record"] = "The grouped disposition does not identify the printed address " + k

    for k, r in a.iterrows():
        sid = root(k)[8:]
        if r.index_status == "repealed" and not r.action_date:
            m = re.search(r"Repealed\. ([A-Z][a-z]+\.? \d{1,2}, \d{4}), ch\. (\d+)", r.address_evidence)
            if m:
                a.loc[k, ["action", "action_date"]] = [
                    "Act of " + m[1] + ", ch. " + m[2],
                    parse(m[1]).date().isoformat(),
                ]
        if sid in acts:
            a.loc[k, ["action", "action_date"]] = acts[sid]
        if sid in ["t42/s1402", "t42/s1409", "t42/s1410", "t42/s1416", "t42/s1421", "t42/s1421a"]:
            a.loc[k, ["action", "action_date"]] = ["93-383", "1974-08-22"]
        if sid in ["t22/s1193", "t22/s1194", "t21/s90"]:
            num = sid.split("/s")[1]
            v = text("t21/s71...92" if num == "90" else "t22/s1171...1195", "Section " + num + ",")
            part = "Section " + num + "," + v.split("Section " + num + ",")[1].split(" Section ")[0]
            if num == "90":
                set_record(k, "editorial", part, dest="21 USC 622")
            else:
                set_record(k, "editorial", part, dest="22 USC " + str(int(num) + 3020))
        if sid == "t20/s2612a":
            set_record(k, "gone", r.address_evidence)
        if sid == "t42/s8701":
            set_record(
                k,
                "gone",
                r.address_evidence
                + " | "
                + text("t42/s8791...8793", "Termination of United States Synthetic Fuels CorporationPub.")[
                    :138
                ],
                "99-272",
                "1986-04-07",
            )
        if k == "/us/usc/t31/s731/d":
            t = text("t31/s731", "2008—Subsec. (d)")
            i = t.index("2008—Subsec. (d)")
            set_record(k, "gone", t[i : i + 298], "110-323", "2008-09-22")
        if k == "/us/usc/t38/s3715/b":
            set_record(k, "gone", r.address_evidence[:510], "102-83", "1991-08-06")
        if sid == "t42/s1409s":
            set_record(k, "no record", "")
        if sid == "t42/s1410g":
            ev = text("t42/s1406c...1411a", "Section 1410,")
            i = ev.index("Section 1410,")
            set_record(k, "gone", ev[i : i + 270] + " | " + ev[:205], "93-383", "1974-08-22")
        if sid == "t42/s229b-21":
            set_record(
                k, "no record", "The statute pairs the printed number with [42 U.S.C. 299b–21 et seq.]"
            )
        if sid == "t48/s355a-355d":
            t = text("t48/s353a...362", "Section 355a,")
            i = t.index("Section 355a,")
            set_record(k, "gone", t[i : i + 1170], "94-579", "1976-10-21")
        if sid == "t7/s522":
            set_record(k, "gone", r.address_evidence, "Act of Aug. 6, 1953, ch. 335", "1953-08-06")
        if sid == "t42/s1857H":
            t = text("t42/s1857g...1857k", "Section 1857h,")
            part = "Section 1857h," + t.split("Section 1857h,")[1].split(" Section ")[0]
            set_record(k, "editorial", part, dest="42 USC 7602")
        if r.address_state == "gone" and not r.action and r.index_status == "omitted":
            m = re.search(
                r"(?:was omitted|was repealed|was eliminated|general (?:amendment|revision))[^.]{0,105}by Pub\. L\. ([\d-]+),.{0,70}?([A-Z][a-z]+\.? \d+, \d{4})",
                norm(r.address_evidence),
            )
            if m:
                a.loc[k, ["action", "action_date"]] = [m[1], parse(m[2]).date().isoformat()]
    a.reset_index().to_parquet(p, index=False)


if __name__ == "__main__":
    complete()
