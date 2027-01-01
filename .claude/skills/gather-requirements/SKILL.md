---
name: gather-requirements
description: Collects the business, source, modeling, governance and operations requirements for a data pipeline, data mart or ML dataset before design, and tracks what is still unanswered. Use at the start of any new data project, pipeline or migration, when scope is unclear, or when the user asks what to ask stakeholders.
---

# Gather requirements

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

The goal is a shared, written understanding with the fewest possible questions to the user.

## 1. Choose the size
| Size | When | Do |
| --- | --- | --- |
| Small | One-off, or a small change to something that exists | Ask only about purpose, grain and anything risky. No document needed. |
| Standard | A new pipeline, mart or dataset | Full process below |
| Critical | Regulated, customer-facing, financial, or costly if wrong | Full process, with owners confirming their own sections |

If in doubt between two, say which you chose and why.

## 2. Start the record
Copy [requirements.template.md](requirements.template.md) to `knowledge/requirements/<name>.md`. Keep the IDs and the `Needed by` column unchanged. Add project-specific rows at the end of a section with new IDs.

## 3. Answer what you can yourself
Look in this order, and note where each answer came from:
1. `knowledge/` and the project's `CLAUDE.md`, including platform and company standards
2. The code: existing pipelines, schedules, tests, infrastructure and access setup
3. The data: volume, growth, change tracking, late rows and personal data, with the `understand-data` skill

Facts seen in code or data are `confirmed`. What you infer about intent is `assumed`. How things work today doesn't prove what the user wants next.

## 4. Ask the rest in rounds
- At most five questions a round, those that would change the design most first. Group them by who can answer.
- Give a recommended answer with its effect, so that the user can simply agree: "Daily by 7 AM is my suggestion. Hourly would cost more and need change capture."
- Use plain business words with business people. Ask "if this number were a day old, what would go wrong?" rather than "what is your SLA?"
- Skip what doesn't apply and mark it `n/a` with the reason.
- If the user says "you decide", choose the sensible default and mark it `assumed`.
- For someone who isn't here, write a short message with their questions that the user can send.

Record answers after every round, so that work can resume in another session.

For B8 and P1 to P7, use the `compliance` skill to find which rules may apply. "None" is a valid answer once confirmed.

## 5. Look for trouble
Raise these as soon as you see them, each with a suggestion:
- Freshness that costs far more than the decision needs
- History the source no longer has
- No way to detect updates or deletes
- Two sources or teams giving different answers to the same question
- Personal data without a stated purpose, or moving to another region
- No owner after launch
- A deadline that doesn't fit the scope: propose a smaller first version
- Estimated volume and cost above the budget. Get sizes from the volume guide and its estimator in the `data-engineer` skill, and label them estimates.
- Sensitive columns nobody needs: suggest leaving them out

## 6. Check before moving on
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check_requirements.py" knowledge/requirements/<name>.md --stage design
```
If that path isn't filled in, look under `.claude/skills/gather-requirements/` in the project, your home folder or the plugin's folder.

| Stage | Passes when |
| --- | --- |
| `design` | Nothing needed for design is open, and the critical answers, marked `!`, are confirmed |
| `build` | The same, including rules, quality and security |
| `production` | The same, including alerts, recovery, ownership and cost |

If it fails, ask for the missing answers. If the user chooses to go ahead anyway, record that decision and the risk, and continue. Questions about personal data and source access can't be skipped this way.

## 7. Summarise
Give the user one page: purpose, first version and what is left for later, sources and destination, freshness, main rules, risks, assumptions to confirm, and open questions with who should answer them.

When scope changes later, update the record, and say what it does to design, cost and dates before doing the work.

## Knowledge
Save facts that outlive this pipeline, such as meanings, metric definitions, source owners and source limits, with the `knowledge-base` skill, and link to them here. Put company-wide standards in `CLAUDE.md`, so they are never asked again. Use roles, not people's names. Never record credentials, only where they are kept.
