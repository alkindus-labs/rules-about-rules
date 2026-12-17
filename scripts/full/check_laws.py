import re
from functools import lru_cache

import pandas as pd
from contexts import W, load
from dates import law

d = load()


def flat(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


rows = []


@lru_cache(1000)
def plain(k):
    return flat(law(k))


for r in d[d.corpus == "pl"].sort_values("provision_id").itertuples():
    k = "/".join(r.provision_id.split("/")[3:5])
    target = flat(r.lex_words)
    full = plain(k)
    if target in full:
        continue
    section = r.target_id.split("/")[4][1:]
    if flat(section) in full:
        issue = "section number"
    else:
        issue = "absent"
    rows.append((r.source_id, k, r.citation, r.lex_words, r.target_id, issue))
z = pd.DataFrame(rows, columns=["source_id", "law", "citation", "lex_words", "target_id", "issue"])
z.to_csv(W / "plreview.csv", index=False)
print(z.issue.value_counts(), z.groupby("law").size().sort_values().tail(12))
