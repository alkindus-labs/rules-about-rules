"""Locate session laws and presidential documents by official metadata."""

import concurrent.futures as cf
import subprocess

import pandas as pd
import requests
from fetch import base, fetch
from lxml import etree as ET

D = base / "docs"
d = pd.read_parquet("out/part1_merged.parquet").query("basis=='proved'")
pl = {"/".join(x.split("/")[3:5]) for x in [*d.provision_id, *d.target_id] if x.startswith("/us/pl/")}


def mods(v):
    path = D / f"{v}.xml"
    fetch((path, f"https://www.govinfo.gov/metadata/pkg/STATUTE-{v}/mods.xml", b"<MODS"))
    if not path.exists():
        return []
    doc = ET.parse(str(path))
    rows = []
    for x in doc.findall('.//{*}relatedItem[@type="constituent"]'):
        info = x.find("{*}extension")
        if info is None or info.findtext("{*}granuleClass") != "PUBLICLAW":
            continue
        k = info.findtext("{*}congress", "") + "/" + info.findtext("{*}number", "")
        if k in pl:
            url = x.findtext('.//{*}url[@displayLabel="PDF rendition"]')
            rows.append((k, info.findtext("{*}granuleDate"), url))
    return rows


def pdf(r):
    k, _dt, url = r
    if int(k.split("/")[0]) >= 104:
        return
    path = D / (k.replace("/", "-") + ".pdf")
    fetch((path, url, b"%PDF"))
    if path.exists():
        subprocess.run(["pdftotext", str(path), str(path.with_suffix(".txt"))], check=True)


def fr(params):
    r = requests.get("https://www.federalregister.gov/api/v1/documents.json", params=params, timeout=90)
    r.raise_for_status()
    return r.json()["results"]


def presidential(pool):
    need = {"/".join(x.split("/")[3:5]) for x in d.provision_id if x.startswith("/us/pres/")}
    out = []

    def add(k, r):
        if k in need:
            out.append(
                (
                    k,
                    r["document_number"],
                    r.get("signing_date") or r["publication_date"],
                    r["publication_date"],
                )
            )

    for typ, field in [("executive_order", "eo"), ("proclamation", "proc")]:
        for page in range(1, 7):
            rows = fr(
                {
                    "conditions[presidential_document_type]": typ,
                    "per_page": 1000,
                    "page": page,
                    "fields[]": ["document_number", "publication_date", "signing_date", typ + "_number"],
                }
            )
            for r in rows:
                add(field + "/" + str(r.get(typ + "_number")), r)
            if len(rows) < 1000:
                break
    for k in sorted(need):
        if k.split("/")[0] in ["proc", "eo"]:
            continue
        r = requests.get(
            "https://www.federalregister.gov/api/v1/documents/" + k.split("/")[1] + ".json", timeout=60
        )
        if r.ok:
            add(k, r.json())
    pd.DataFrame(out, columns=["id", "doc", "date", "publication"]).to_csv(D / "pres.csv", index=False)
    print("missing pres", need - {x[0] for x in out}, flush=True)
    list(
        pool.map(
            fetch,
            [
                (D / (doc + ".htm"), f"https://www.govinfo.gov/content/pkg/FR-{pub}/html/{doc}.htm", b"<PRE")
                for _, doc, _, pub in out
            ],
        )
    )


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(5) as pool:
        rows = [x for batch in pool.map(mods, range(71, 140)) for x in batch]
        print("missing pl", pl - {x[0] for x in rows}, flush=True)
        pd.DataFrame(rows, columns=["id", "date", "url"]).to_csv(D / "pl.csv", index=False)
        tasks = [pool.submit(pdf, r) for r in rows]
        presidential(pool)
        for task in tasks:
            task.result()
    from bs4 import BeautifulSoup

    for num in ["11281", "11390", "11919", "12188"]:
        url = f"https://www.archives.gov/federal-register/codification/executive-order/{num}.html"
        res = requests.get(url, timeout=50)
        res.raise_for_status()
        (D / f"eo{num}.txt").write_text(" ".join(BeautifulSoup(res.content, "html.parser").stripped_strings))
