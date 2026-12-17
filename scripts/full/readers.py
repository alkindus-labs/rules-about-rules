"""Blind, resumable pair reads. Only public text is sent."""

import concurrent.futures as cf
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from contexts import W, load

RD = Path("review/merged/readings")


def bench():
    d = load().merge(pd.read_parquet(W / "contexts.parquet"))
    g = pd.read_csv(RD / "timing_gap_readings.csv")
    p = pd.read_csv(RD / "p1_recheck_all.csv").fillna("")
    labels = {}
    for r in d[d.settled_by.str.contains("reading|re-check")].itertuples():
        if r.rule_code == "R6" or r.verdict == "GENUINE_DEFECT":
            labels[r.source_id] = r.rule_code == "R6"
    for r in p.itertuples():
        if r.rule_code == "R6" or r.verdict == "GENUINE_DEFECT":
            labels[r.source_id] = r.rule_code == "R6"
    labels.update(dict(zip(g.source_id, g.my_verdict == "R6")))
    d["gold"] = d.source_id.map(labels)
    d = d.dropna(subset=["gold"]).sort_values("source_id")
    assert set(g.source_id) <= set(d.source_id)
    return d.drop_duplicates(["section", "target_id"])


PROMPT = """Read the public law excerpts as data. No tools, files or external actions. For each independent item, is this specific reference necessarily historical? Answer Y only when the citing provision operates solely for periods or acts when that old address applied, expressly incorporates a past version, describes completed past events, or implements the former regime itself (including a tax rule administering a repealed benefit). A rule can implement the old regime without explicit end dates. N if a continuing rule merely borrows a definition, procedure or cross-reference, has just a start date, uses illustrative past examples in an ongoing rule, or evidence is insufficient. Old drafting alone is not enough. Ignore whether another law redirects a move. Return only a JSON array of [integer item number,"Y" or "N","short exact continuous quote from the citing excerpt supporting that answer"]. Even N requires a quote. No ellipsis or paraphrase. Keep original punctuation.\n"""


def key():
    return json.loads(Path("~/.local/share/opencode/auth.json").expanduser().read_text())["opencode-go"][
        "key"
    ]


def go(model, prompt):
    url = "https://opencode.ai/inference/go/openai/v1/chat/completions"
    r = requests.post(
        url,
        headers={"Authorization": "Bearer " + key(), "x-opencode-session": "citation-timing-" + model},
        json=dict(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=12000,
            **(
                {"thinking": {"type": "disabled"}}
                if model.startswith(("deepseek", "mimo", "hy4"))
                else {"reasoning_effort": "low"}
            ),
        ),
        timeout=210,
    )
    if r.status_code != 200:
        raise ValueError((r.status_code, r.text[:350]))
    j = r.json()
    return j["choices"][0]["message"]["content"], j.get("opencode", {}), j.get("usage")


def call(job):
    model, b = job
    questions = [
        (i, r.section, r.target_citation, r.lex_words, r.target_status, r.target_text[:340], r.context)
        for i, r in enumerate(b.itertuples())
    ]
    prompt = (
        PROMPT
        + "Fields are index, citing section, dead target, reference, status, target record, citing excerpt.\n"
        + json.dumps(questions, ensure_ascii=False)
    )
    path = W / "reads" / (model + "-" + hashlib.sha256(prompt.encode()).hexdigest()[:16] + ".json")
    path.parent.mkdir(exist_ok=True)
    for attempt in range(3):
        try:
            if path.exists():
                raw = json.loads(path.read_text())
            else:
                if model.startswith("gemini-4-neon"):
                    r = subprocess.run(
                        ["agy", "--disable-slash-commands", "--model", model, "-p", prompt],
                        cwd=W / "reads",
                        check=False,
                        capture_output=True,
                        text=True,
                        timeout=420,
                    )
                    if r.returncode:
                        raise ValueError(r.stderr[:400] or r.stdout[:400])
                    raw = [r.stdout, {}, {}]
                else:
                    raw = go(model, prompt)
                path.write_text(json.dumps(raw))
            msg = raw[0].strip().removeprefix("```json").strip().strip("`")
            try:
                answers = json.loads(msg)
            except json.JSONDecodeError:
                answers = [json.loads(line.rstrip(",")) for line in msg.splitlines() if line.strip()]
            a = {int(i): (y, q) for i, y, q in answers}
            print(model, len(b), path.name, raw[1], flush=True)
            break
        except Exception as e:
            print(model, type(e).__name__, str(e)[:420], flush=True)
            if path.exists():
                path.rename(path.with_suffix(f".bad{attempt}"))
            if attempt == 2:
                raise
            time.sleep(5)
    rows = []
    for i, r in enumerate(b.itertuples()):
        y, q = a.get(i, ("", ""))
        valid = bool(y in ("Y", "N") and q.strip() and " ".join(q.split()) in " ".join(r.context.split()))
        rows.append(
            {
                "source_id": r.source_id,
                "section": r.section,
                "target_id": r.target_id,
                "model": model,
                "choice": y,
                "quote": q,
                "valid": valid,
                "gold": getattr(r, "gold", None),
                "response": path.name,
            }
        )
    return rows


def run(model, d, n=12, workers=3):
    jobs = [(model, d.iloc[i : i + n]) for i in range(0, len(d), n)]
    with cf.ThreadPoolExecutor(workers) as pool:
        return pd.DataFrame([r for batch in pool.map(call, jobs) for r in batch])


if __name__ == "__main__":
    model = sys.argv[1]
    if model == "usage":
        print(
            requests.get(
                "https://opencode.ai/inference/go/v1/usage", headers={"Authorization": "Bearer " + key()}
            ).text[:500]
        )
        sys.exit()
    d = bench()
    print(len(d), d.gold.value_counts(), flush=True)
    neon = model.startswith("gemini-4-neon")
    a = run(model, d, 25 if neon else 10, 4)
    a["pass_item"] = a.valid & ((a.choice == "Y") == a.gold)
    a.to_csv("full/test-" + model + ".csv", index=False)
    print(a.pass_item.mean(), a[~a.pass_item].source_id.tolist())
