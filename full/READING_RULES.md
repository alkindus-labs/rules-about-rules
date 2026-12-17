## Reading rules

Answer `falls` or `stands`.

**falls** means the problem isn't there. Say which reason applies:
- `TEXT_MISMATCH`: the quoted words aren't in the law.
- `MISREAD`: the claim gets wrong what the law says.
- `NO_OVERLAP`: the two rules never apply to the same case.
- `SATISFIABLE`: a person can obey both. With two minimum waits, the longer one satisfies both.
- `RESOLVED_BY_RULE`: the law says which one controls. Give the rule code: R1 express priority words, R2 specific over general, R3 later over earlier, R4 higher over lower, R5 a sentence redirecting old references, R6 effective dates, R7 an interpretation statute, R8 positive-law status, R9 an official editorial move, R10 another rule (name it).
- `OPEN_TERM`: the text names an official and gives them the power to decide this exact question.

**stands** means the law is broken as written. Say whether it is:
- `material`: it changes what someone must do, pay or receive, or when; or
- `cosmetic`: anyone can see what was meant.

Four rules settle the cases where earlier readers drifted:
1. **If you're unsure, it stands.** Close calls go against our thesis.
2. **A wrong address, name, number or date is an error.** It stands, usually as cosmetic, even if a person could work around it.
3. **"The specific beats the general" needs words.** It counts only when the narrower rule's own words carve its cases out of the broader one. Quote them.
4. **A rule whose time has passed is judged as of when it applied.** Add `spent: true`.

For every item give one JSON line with: `id`, `answer` (`falls` or `stands`), `reason_code` if it falls, `rule_code` if there is one, `materiality` if it stands (`material` or `cosmetic`), `spent`, `quote` (the exact words that decide it), `why` (one plain sentence), and, if it stands and is material, `who_it_hurts` (one plain sentence).
