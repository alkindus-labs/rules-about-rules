"""Grouped timing questions. Only the text of public provisions is transmitted."""

import concurrent.futures as cf
import hashlib
import json
import pickle
import re
import subprocess
import sys
import time

import pandas as pd
from contexts import W, load, window
from score import score

from readers import PROMPT, go

models = ["hy4-flash", "gemini-4-neon-low"]
cache = W / "paired"
cache.mkdir(exist_ok=True)


def plan(path):
    return json.loads(path.read_text())


def prepare(extra=False, delta=False):
    d = load().merge(
        pd.read_parquet(W / "filtered.parquet").query("needs_read"), on=["source_id", "target_id"]
    )
    if extra:
        reused, done = plan(W / "jobs.json")
        if delta:
            prior, jobs = plan(W / "extra_jobs.json")
            reused.extend(prior)
            done.extend(jobs)
        already = {q[0] for job in done for _, qs, _ in job for q in qs} | {r[0] for r in reused}
        d = d[~d.pair.isin(already)]
    bodies = pickle.loads((W / "bodies.bin").read_bytes())
    control = pd.read_csv("full/benchmark.csv").set_index("source_id")
    reused = []
    sections = []
    for key, group in d.groupby("section", sort=True):
        questions = []
        snippets = []
        body = bodies.get(key, "")
        if body:
            snippets.append(body[:350])
        for pair, part in group.groupby("pair"):
            item = part.iloc[0]
            matches = control[(control.section == key) & (control.target_id == item.target_id)]
            if len(matches) == 1 and part.target_id.nunique() == 1:
                x = matches.iloc[0]
                for model, col in zip(models, ["hy4", "low"]):
                    reused.append(
                        [pair, model, x[col], x[col + "_quote"], bool(x[col + "_valid"]), "benchmark"]
                    )
                continue
            refs = list(dict.fromkeys(part.lex_words))
            questions.append(
                [
                    pair,
                    item.dead_section,
                    list(dict.fromkeys(part.target_citation)),
                    refs,
                    item.index_status if "index_status" in part else item.target_status,
                    item.target_text[:280],
                ]
            )
            for r in part.itertuples():
                snippets.append(window(r.quote, r.lex_words, 335))
                if r.signal:
                    snippets.append(r.signal)
        if not questions:
            continue
        for m in list(
            re.finditer(
                "(?i)applicability date|specific effective dates|this section applies|as in effect (?:on|before)",
                body,
            )
        )[-2:]:
            snippets.append(body[m.start() : m.end() + 490])
        excerpt = " … ".join(dict.fromkeys(x for x in snippets if x))
        if body and len(body) < len(excerpt) and all(x in body for x in snippets):
            excerpt = body
        sections.append([key, questions, excerpt])
    jobs = []
    current = []
    n = chars = 0
    for item in sections:
        size = len(json.dumps(item, ensure_ascii=False).encode())
        if current and (n + len(item[1]) > 25 or chars + size > 70000):
            jobs.append(current)
            n = chars = 0
            current = []
        current.append(item)
        chars += size
        n += len(item[1])
    if current:
        jobs.append(current)
    (W / ("delta_jobs.json" if delta else "extra_jobs.json" if extra else "jobs.json")).write_text(
        json.dumps([reused, jobs], ensure_ascii=False)
    )
    sizes = [len(json.dumps(x, ensure_ascii=False)) for x in jobs]
    print(
        "Pairs by tax status",
        d.groupby("tax").pair.nunique().to_dict(),
        "reused",
        len(reused) // 2,
        "new",
        sum(len(x[1]) for x in sections),
        "sections",
        len(sections),
        "batches per reader",
        len(jobs),
        "mean chars",
        sum(sizes) // max(1, len(sizes)),
        "max chars",
        max(sizes, default=0),
    )


def prompt(job):
    items = []
    keys = []
    for section, qs, excerpt in job:
        data = []
        for pair, *fields in qs:
            data.append([len(keys), *fields])
            keys.append((pair, excerpt))
        items.append([section, data, excerpt])
    p = (
        PROMPT
        + """Each group = [citing section, questions, shared citing excerpt]. Each question = [index, dead section, targets, references, target status, target record]. Answer once per index, not per group. If references share a dead section, answer Y only if all are confined to that old regime. Quote from the shared excerpt, at most 18 words. Examples of required format: [[0,"N","exact phrase"],[1,"Y","exact phrase"]].\n"""
    )
    return p + json.dumps(items, ensure_ascii=False), keys


def parse(msg, keys):
    # An omitted item or a failed quote is a split. Never send a case to a referee.
    dec = json.JSONDecoder()
    answers = {}
    for match in re.finditer(r"\[\s*\d+\s*,", msg):
        try:
            (i, y, q), _ = dec.raw_decode(msg[match.start() :])
            if type(i) == int and type(q) == str:
                answers[i] = (y, q) if i not in answers else ("", "")
        except (ValueError, TypeError):
            continue
    result = []
    for i, (pair, excerpt) in enumerate(keys):
        y, q = answers.get(i, ("", ""))
        valid = y in ("Y", "N") and bool(q.strip()) and " ".join(q.split()) in " ".join(excerpt.split())
        result.append((pair, y, q, valid))
    return result


def request(task):
    model, job = task
    p, keys = prompt(job)
    digest = hashlib.sha256(p.encode()).hexdigest()[:20]
    path = cache / f"{model}-{digest}.json"
    if not path.exists():
        for i in range(3):
            try:
                if (cache / "pause").exists():
                    return []
                if model == models[1]:
                    r = subprocess.run(
                        ["agy", "--disable-slash-commands", "--model", model, "-p", p],
                        cwd=cache,
                        check=False,
                        capture_output=True,
                        text=True,
                        timeout=360,
                    )
                    if r.returncode:
                        raise RuntimeError((r.stderr or r.stdout)[:280])
                    raw = [r.stdout, {}, {}]
                else:
                    raw = go(model, p)
                if not raw[0] or not re.search(r"\[\s*\d+\s*,", raw[0]):
                    raise RuntimeError("no usable completion")
                path.write_text(json.dumps(raw))
                break
            except (
                OSError,
                RuntimeError,
                ValueError,
                subprocess.SubprocessError,
                IndexError,
                KeyError,
            ) as exc:
                print("request failed", path.name, str(exc)[:220], flush=True)
                if re.search("quota|rate.limit|429|allowance|usage limit", str(exc), re.IGNORECASE):
                    (cache / "pause").touch()
                    return []
                if i == 2:
                    return []
                time.sleep(10 * (i + 1))
    msg = json.loads(path.read_text())[0]
    rows = parse(msg, keys)
    print(path.name, len(rows), sum(x[-1] for x in rows), flush=True)
    return [(pair, model, y, q, v, path.name) for pair, y, q, v in rows]


def main():
    delta = "--delta" in sys.argv
    extra = delta or "--extra" in sys.argv
    if "--prepare" in sys.argv:
        return prepare(extra, delta)
    reused, jobs = plan(W / ("delta_jobs.json" if delta else "extra_jobs.json" if extra else "jobs.json"))
    if "--run" in sys.argv:
        if score()[2] < 0.95:
            raise RuntimeError("Precision below threshold")
        model = sys.argv[2]
        assert model in models
        with cf.ThreadPoolExecutor(int(sys.argv[3])) as pool:
            list(pool.map(request, [(model, j) for j in jobs]))
    if "--collect" in sys.argv:
        if not extra and (W / "extra_jobs.json").exists():
            more, extra_jobs = plan(W / "extra_jobs.json")
            reused.extend(more)
            jobs.extend(extra_jobs)
        if not extra and (W / "delta_jobs.json").exists():
            more, extra_jobs = plan(W / "delta_jobs.json")
            reused.extend(more)
            jobs.extend(extra_jobs)
        excerpts = {pair: excerpt for job in jobs for _, qs, excerpt in job for pair, *_ in qs}
        original = pd.read_parquet(W / "contexts.parquet").set_index("source_id")
        bench = pd.read_csv("full/benchmark.csv", keep_default_na=False).set_index(["section", "target_id"])
        facts = (
            pd.read_parquet(W / "filtered.parquet")
            .query("needs_read")
            .drop_duplicates("pair")
            .set_index("pair")
        )
        for pair, *_ in reused:
            if pair not in facts.index:
                continue
            row = facts.loc[pair]
            sid = bench.at[(row.section, row.target_id), "source_id"]
            excerpts[pair] = original.at[sid, "context"]
        pd.Series(excerpts, name="excerpt").rename_axis("pair").to_frame().to_parquet(W / "excerpts.parquet")
        rows = reused[:]
        for job in jobs:
            p, keys = prompt(job)
            for model in models:
                path = cache / f"{model}-{hashlib.sha256(p.encode()).hexdigest()[:20]}.json"
                if not path.exists():
                    continue
                rows.extend(
                    (pair, model, y, q, v, path.name)
                    for pair, y, q, v in parse(json.loads(path.read_text())[0], keys)
                )
        a = pd.DataFrame(rows, columns=["pair", "model", "choice", "quote", "valid", "response"])
        print(a.groupby("model").valid.agg(["sum", "size"]))
        a.to_parquet(W / "answers.parquet", index=False)


if __name__ == "__main__":
    main()
