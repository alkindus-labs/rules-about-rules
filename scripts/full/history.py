"""Resolve collapsed USLM identifiers and prior-provision notes outside the target section."""

import pickle
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from contexts import W, norm, root
from dates import usc_end
from lxml import etree as ET

A = Path("full/addresses.parquet")


def build():
    a = pd.read_parquet(A)
    missing = {
        root(x) for x in a[a.address_state.eq("no record") & a.target_id.str.startswith("/us/usc/")].target_id
    }
    out = defaultdict(list)
    for batch in pq.ParquetFile(W / "usc_notes.parquet").iter_batches(
        6000, columns=["section", "topic", "text"]
    ):
        for section, topic, v in batch.to_pandas().itertuples(index=False):
            if topic not in ("priorProvisions", "removalDescription", "codification") or not section:
                continue
            for m in re.finditer(r"\b[Ss]ection ([\w–-]+)\b", v):
                k = "/".join(section.split("/")[:4]) + "/s" + norm(m[1])
                if k in missing:
                    out[k].append((section, topic, v, m.start()))
    (W / "priors.bin").write_bytes(pickle.dumps(dict(out)))


def main():
    a = pd.read_parquet(A).set_index("target_id")
    if not (W / "priors.bin").exists():
        build()
    prior = pickle.loads((W / "priors.bin").read_bytes())
    s = pd.read_parquet(W / "usc_sections.parquet", columns=["identifier", "heading", "status"]).fillna("")
    grouped = {
        norm(k): r
        for r in s[s.identifier.str.contains(" /us/usc/")].itertuples()
        for k in r.identifier.split()
    }
    laws = {}
    for path in sorted((W / "docs").glob("*.xml")):
        for n in ET.parse(str(path)).findall('.//{*}relatedItem[@type="constituent"]/{*}extension'):
            if n.findtext("{*}granuleClass") == "PUBLICLAW":
                laws[n.findtext("{*}congress", "") + "-" + n.findtext("{*}number", "")] = n.findtext(
                    "{*}granuleDate", ""
                )

    def update(k, status, words, dest="", event="", date="", cid=""):
        act = event or next(iter(re.findall(r"Pub\. L\. (\d+-\d+)", norm(words))), "")
        a.loc[
            k, ["address_state", "action", "action_date", "new_address", "address_evidence", "clause_id"]
        ] = [status, act, date or laws.get(act, "") or usc_end(words), dest, words, cid]

    for k, r in a.iterrows():
        sid = root(k)
        if r.address_state == "no record" and sid in grouped:
            target = grouped[sid]
            if target.status in ("repealed", "omitted", "reserved"):
                update(k, "gone", target.heading)
        if r.address_state == "no record" and sid not in grouped:
            for section, topic, v, i in prior.get(sid, []):
                if topic != "priorProvisions":
                    continue
                p = re.split(r"(?:Another prior|A prior|\.) [Ss]ection [\w–-]+[, ]", v[i:])[0]
                if not re.match(r"[Ss]ection [\w–-]+(?:,| of this title| was )", p):
                    continue
                m = re.search(
                    r"(?i)(?:prior to (?:the )?(?:general revision|general amendment|repeal)|was repealed|were repealed|was omitted)[^.;]{0,85}by Pub\. L\. (\d+–\d+)",
                    p,
                )
                if m:
                    dest = re.search(r"See section ([\w–-]+) of this title", p)
                    state = "moved" if dest else "gone"
                    addr = dest[0] if dest else ""
                    if "similar to" in p and "this section" in p:
                        addr, state = section, "moved"
                    update(
                        k,
                        state,
                        p[:100] + " … " + p[max(100, m.start() - 110) : m.end() + 140]
                        if m.start() > 270
                        else p[:470],
                        addr,
                        norm(m[1]),
                    )
                    break
                if (
                    re.match(r"Prior ProvisionsPrior sections? ", v)
                    and re.search("were (?:repealed|omitted)", v[:340])
                    and re.match(r"Section [\w–-]+,", p)
                ):
                    update(k, "gone", v[:330] + " … " + p[:170])
                    break
        if not r.action_date and r.action in laws and r.address_state != "editorial":
            a.at[k, "action_date"] = laws[r.action]
    for k, r in a.iterrows():
        sid = root(k)
        if sid == "/us/usc/t49/s10321":
            update(
                k,
                "moved",
                "Provisions similar to those in this section were contained in section 10321 of this title prior to the general amendment of this subtitle by Pub. L. 104–88, § 102(a).",
                "49 USC 13301",
            )
        if sid == "/us/usc/t49/s5317":
            update(
                k,
                "gone",
                "Chapter 53 of title 49, United States Code, is amended by striking sections 5308, 5316, 5317, 5320, and 5328.",
                event="112-141",
            )
        if sid == "/us/usc/t49/s70113":
            update(k, "moved", "Section 70113 is renumbered 50915.", "51 USC 50915", "111-314", cid="111-314")
        if sid == "/us/usc/t40/s486nt":
            a.at[k, "new_address"] = "40 USC 3101 note"
        if sid == "/us/usc/t50/s5" and k.endswith("/b"):
            update(
                k,
                "editorial",
                "Section was formerly classified to section 5 of the former Appendix to this title prior to editorial reclassification and renumbering as this section.",
                "50 USC 4305(b)",
            )
        if sid == "/us/usc/t16/s461-467":
            a.at[k, "address_evidence"] = r.address_evidence.removeprefix("e 54. ")
        if sid == "/us/usc/t16/s79":
            update(k, "moved", r.address_evidence, "54 USC 100902(a)", "113-287", cid="113-287")
        if sid == "/us/usc/t31/s483":
            update(k, "moved", "31:483a.", "31 USC 9701", "97-258", cid="97-258")
        if r.address_state == "editorial" and "and was subsequently repealed" in r.address_evidence:
            a.at[k, "address_state"] = "gone"
    s, n = pickle.loads((W / "extra.bin").read_bytes())
    for k, r in a[a.address_evidence.eq("") & a.address_state.eq("moved")].iterrows():
        for topic, v in n.get(r.new_address, []):
            old = norm(root(k).split("/s")[-1])
            if topic == "historicalAndRevision" and old in norm(v):
                pos = norm(v).find(old)
                a.at[k, "address_evidence"] = v[max(0, pos - 70) : pos + 225]
                break
    a.reset_index().to_parquet(A, index=False)


if __name__ == "__main__":
    main()
