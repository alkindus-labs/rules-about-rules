"""Cache only needed CFR part-years and citing FR documents."""

import concurrent.futures as cf
import time
from pathlib import Path

import pandas as pd
import requests

base = Path("data/work")


def fetch(job):
    path, url, tag = job
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return
    for i in range(4):
        try:
            r = requests.get(url, timeout=50)
            if r.ok and tag in r.content.upper():
                path.write_bytes(r.content)
                return
            why = r.status_code, str(r.url)[:125]
            if r.status_code == 404:
                break
        except requests.RequestException as e:
            why = str(e)
        time.sleep(i + 1)
    print(path, why, flush=True)


def jobs():
    items = pd.read_parquet("out/part1_merged.parquet").query("basis=='proved' and corpus=='fr'")
    fr = items.merge(pd.read_csv("review/merged/fr_dates/fr_items.csv"), on="source_id", validate="1:1")
    for r in fr.itertuples():
        year = r.pub_date[:4]
        if r.target_id.startswith("/us/cfr/") and r.in_force_at_publication == "unknown":
            title, section = r.target_id.split("/")[3:5]
            t, p = title[1:], section[1:].split(".")[0]
            yield (
                base / f"annual/{year}-{t}-{p}.xml",
                f"https://www.govinfo.gov/link/cfr/{t}/{p}?year={year}&link-type=xml",
                b"<CFR",
            )
        yield (
            base / f"docs/{r.document_number}.htm",
            f"https://www.govinfo.gov/content/pkg/FR-{r.pub_date}/html/{r.document_number}.htm",
            b"<PRE",
        )


if __name__ == "__main__":
    tasks = sorted(set(jobs()))
    print(len(tasks), sum("annual" in str(j[0]) for j in tasks), flush=True)
    with cf.ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, tasks))
