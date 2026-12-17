"""GovInfo carries some part-years in plain text only."""

import concurrent.futures as cf

import requests
from fetch import base, fetch, jobs


def recover(j):
    path, url, _ = j
    if "annual" not in str(path) or path.exists():
        return
    for fmt in ["html", "pdf"]:
        u = url.replace("link-type=xml", "link-type=" + fmt)
        try:
            res = requests.get(u, timeout=40)
            if res.ok and (
                "<pre" in res.text[:2000].lower() if fmt == "html" else res.content.startswith(b"%PDF")
            ):
                path.with_suffix("." + fmt).write_bytes(res.content)
                path.with_suffix(".url").write_text(res.url)
                print(path, res.url, flush=True)
                break
        except requests.RequestException as exc:
            print(exc)


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(5) as pool:
        list(pool.map(recover, sorted(set(jobs()))))


def alternate():
    for y, t, v, p in [(1996, 40, 12, 230), (2001, 24, 5, 3500), (2007, 17, 2, 228)]:
        name = f"CFR-{y}-title{t}-vol{v}"
        url = f"https://www.govinfo.gov/content/pkg/{name}/html/{name}-part{p}.htm"
        path = base / f"annual/{y}-{t}-{p}.html"
        fetch((path, url, b"<PRE"))
        path.with_suffix(".url").write_text(url)


if __name__ == "__main__":
    alternate()
