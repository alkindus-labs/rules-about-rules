"""Small lookups over the pinned official texts (OLRC USLM 119-154, eCFR 2026-12-11), via the derived indexes in
data/work (rebuilt by the audit A scripts index_usc.py / index_ecfr.py from data/raw)."""
import re
from functools import lru_cache
from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq
import pyarrow.compute as pc

ROOT = Path(__file__).resolve().parents[2]
W = ROOT / "data/work"


@lru_cache(None)
def _t(name, cols=None):
    return pq.read_table(W / f"{name}.parquet", columns=list(cols) if cols else None)


def _filter(name, col, val, cols=None):
    t = _t(name)
    return t.filter(pc.equal(t[col], val)).to_pandas() if cols is None else t.filter(pc.equal(t[col], val)).select(list(cols)).to_pandas()


def usc_section(ident):
    """ident like /us/usc/t28/s524"""
    return _filter("usc_sections", "identifier", ident)


def usc_notes(ident):
    return _filter("usc_notes", "section", ident)


def usc_subdiv(ident):
    return _filter("usc_subdivs", "identifier", ident)


def cfr_section(title, section):
    t = _t("ecfr_sections")
    m = t.filter(pc.and_(pc.equal(t["title"], str(title)), pc.equal(t["section"], str(section))))
    return m.to_pandas()


def cfr_paras(section_ident):
    return _filter("ecfr_paras", "section", section_ident)


def usc_url(title, sec):
    return f"https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title{title}-section{sec}&num=0&edition=prelim"


def ecfr_url(title, sec):
    return f"https://www.ecfr.gov/on/2026-12-11/title-{title}/section-{sec}"


def window(text, needle, before=300, after=900):
    i = text.find(needle)
    if i < 0:
        return ""
    return text[max(0, i - before): i + after]
