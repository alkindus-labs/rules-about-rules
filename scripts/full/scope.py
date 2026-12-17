"""Scan citing text, not a document's enactment date, for indications of temporal scope."""

import pickle
import re
from functools import lru_cache

from contexts import W, load, norm, root, sources
from dates import D
from lxml import etree as ET


@lru_cache(500)
def frtype(num):
    raw = (D / (num + ".htm")).read_text(errors="replace")
    if "[Notices]" in raw[:560]:
        return "notice"
    action = re.search(r"(?im)^ACTION:\s*(.{1,300})", raw)
    if action and re.search(r"(?i)guidance|interpretive (?:rule|statement)|policy statement", action[1]):
        return "guidance"
    return "rule"


def body_cache():
    d = load()
    sec = sources(d)
    result = {}
    for k, obj in sec.items():
        if k not in result:
            result[k] = obj if isinstance(obj, str) else obj.heading + " " + obj.text
    for _, el in ET.iterparse(str(W.parent / "raw/ecfr/title-48.xml"), tag="DIV9", huge_tree=True):
        name = el.get("N", "")
        if name.startswith(("Appendix H to Chapter 2", "Appendix J to Chapter 7")):
            result["/us/cfr/t48/pNone/app-" + name.replace(" ", "-")] = " ".join(
                "".join(el.itertext()).split()
            )
        el.clear()
    with open(W / "bodies.bin", "wb") as f:
        pickle.dump(result, f)


if __name__ == "__main__":
    body_cache()
# Four digits alone in a section number are not a calendar year.
DATE = r"(?<![\w.$§-])(?:18|19|20)\d{2}(?![\w.(\-])|(?:fiscal|model|taxable|program) years?|(?:Jan(?:uary)?|Feb(?:ruary)?|March|Apr(?:il)?|May|June|July|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? +\d{1,2}\b"
PAST = r"as (?:then |so )?in effect|former(?:ly)?|prior to|before (?:the |its )?(?:effective|enactment|repeal|amendment)|previously|transitional|grandfather|(?:determined|made available|granted|issued|received|awarded|incurred|paid|transferred|authorized|established|entered into|designated|approved|enacted|provided|allocated|identified|subject to review) (?:by [^.;]{0,65} )?(?:before|under|pursuant to)|effective date|date of (?:enactment|transfer)|in transit when|when (?:the )?statute becomes effective|receipt of (?:any |a )?(?:grant|funds)|has been made available|functions and authority conferred|demonstration program|(?:was|were) subject to"
SIGN = re.compile(r"\b(?:" + DATE + "|" + PAST + r")\b", re.IGNORECASE)


def section_key(r):
    if r.corpus == "pl":
        m = re.match(r"^(.+?/s[^/]+)", r.provision_id)
        return m[1] if m else r.provision_id
    if r.corpus in ("pres", "fr"):
        return "/".join(r.provision_id.split("/")[:6])
    return norm(root(r.provision_id))


def sign(body):
    body = re.sub(
        r"(?i)\[[^\]]{0,60}\bFR \d+[^\]]*\]|Link to an amendment published at [^\n]+|\(Approved by the Office of Management and Budget[^)]*\)",
        " ",
        body,
    )
    for m in SIGN.finditer(body):
        if m[0].isdigit() and re.search(
            r"(?:§§?|sections?|U\.S\.C\.|CFR|part|title)\s*$",
            body[max(0, m.start() - 16) : m.start()],
            re.IGNORECASE,
        ):
            continue
        return body[max(m.start() - 55, 0) : m.end() + 85]
    return ""
