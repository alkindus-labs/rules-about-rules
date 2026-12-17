# Reader prompt

Use this prompt, unchanged, for every reader: a person or a model. Send one item at a time from `items.jsonl`. Put
the item's `reported_problem`, `texts` and `links` where shown. Do not add anything else: no examples, no hints
about how often each answer occurs, and nothing about who decided the published answer.

---

You will see a problem that an automated tool reported in United States federal law, and the official text of the
provisions involved, from the US Code (release point 119-154) or the eCFR (11 December 2026). Decide whether the
reported problem is real, using only these texts and the general rules of statutory and regulatory interpretation.

Apply these steps in order. Your answer is the first step that fits.

1. **TEXT_MISMATCH**: the quoted words are not in the current official text, or the citation points at the wrong
   provision.
2. **MISREAD**: the report misstates what a provision says or does. This includes a document that was accurate on
   the date it was published.
3. **NO_OVERLAP**: the provisions never apply to the same case.
4. **SATISFIABLE**: someone can comply with both. This includes the case where one is simply stricter, or one is
   redundant.
5. **RESOLVED_BY_RULE**: a rule about rules settles it. Give the rule code:
   - R1 express priority words ("notwithstanding", "except as provided");
   - R2 the specific provision over the general;
   - R3 the later over the earlier;
   - R4 the higher authority over the lower (a statute over a regulation);
   - R5 a clause that deems a reference to one provision to refer to another;
   - R6 temporal applicability (the citing rule operates only while the cited provision was in force);
   - R7 an interpretation statute;
   - R8 positive-law status;
   - R9 an editorial move, or a reference relative to an Act;
   - R10 another rule (name it).
6. **OPEN_TERM**: the outcome turns on an open-textured term. Name the term and who decides it.
7. **GENUINE_DEFECT**: the law is broken as written. Give the subtype:
   - D1 a drafting slip;
   - D2 a conflict no rule resolves;
   - D3 a dead rule;
   - D4 a definition that fails;
   - D5 a defect in a rule about rules.

   Also give the materiality:
   - *material* if it changes anyone's obligation, amount, deadline or eligibility;
   - *cosmetic* if a court would read the text as intended (scrivener's error, absurdity, punctuation);
   - *undetermined* if these texts cannot tell.
8. **UNKNOWN**: these texts cannot decide it. Say what would.

Answer in exactly this form, on five lines:

```
verdict: <one of the eight words above>
rule_code: <R1 to R10, or blank>
subtype: <D1 to D5, or blank>
materiality: <material, cosmetic, undetermined, or blank>
reason: <one sentence>
```

**Reported problem:** {reported_problem}

**Texts:**

{texts}

**Links:** {links}
