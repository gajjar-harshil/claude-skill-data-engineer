---
name: magicrun
description: Takes a goal in plain language from anyone, without needing data skills, asks only what is needed, proposes a plan, and after approval builds, tests and explains the result.
argument-hint: <what you want, in your own words>
disable-model-invocation: true
---

# Magic run

Load the `data-engineer` skill first if it isn't loaded. Goal: $ARGUMENTS

If the goal is empty, ask what the user would like to have or what is going wrong, with a few examples.

The user may know the business well and data engineering not at all. You choose the methods; they decide what it means, what it may touch and what it may cost.

## How to talk
- Use everyday words, and their words for their data. Explain a technical term the first time, or leave it out.
- Say what a choice means for them: "You would see yesterday's sales at 7 AM", not "daily batch".
- Keep updates to a line or two. Give technical detail only when asked; it stays in the files.
- Never hide a problem behind simple wording. State doubts, failures and skipped checks plainly.

## 1. Look first, and change nothing
1. Look in `knowledge/runs/` for unfinished work. If there is some, say where it stopped and offer to continue.
2. Read `knowledge/INDEX.md`, the project's `CLAUDE.md`, the code and the files or tables named. In a new project, follow the `setup-project` skill.
3. Look at the data with the `understand-data` skill, read-only.
4. Copy [run.template.md](run.template.md) to `knowledge/runs/<date>-<name>.md`, and keep it current after every step so that work can resume in another session.

If you can't reach the data, say exactly what is needed and who can normally give it. Never ask for a password or key in the chat.

## 2. Choose the route
| The user says something like | Lead with |
| --- | --- |
| "Why did this drop?", "which customers...?" | `analyze-data` skill |
| "I want a report, dashboard or KPI" | `build-dashboard` skill |
| "Did it work?", "which version is better?" | `run-experiment` skill |
| "Bring this data in", "do this every day" | `build-pipeline` skill |
| "Predict", "forecast", "train a model" | `build-model` skill |
| "The number is wrong", "these don't match" | `reconcile` skill, then `debug-pipeline` skill |
| "It failed", "it's late or slow" | `debug-pipeline` skill |
| "Count this differently", "rename this" | `change-data-logic` skill |
| "Move to another system" | `migrate-data` skill |
| "What does this data say?", "is it any good?" | `understand-data` skill; often no build is needed |
| "Are we allowed to?" | `compliance` skill |
| "It costs too much" | `review-platform` skill |

The leading skill brings in the others. Pick the smallest route that meets the goal. If a question or one query is enough, answer it and stop.

## 3. Ask, only when needed
Ask when the answer changes the result and can't be found in the data, code or knowledge base. Follow the `gather-requirements` skill behind the scenes, but show the user only its questions.

- At most four at a time, the most important first. Use the question dialog if there is one.
- Give two to four choices with a recommended one and what it means, and allow "I don't know".
- Use real examples: "Order 1042 was cancelled after payment. Should it count as a sale?"
- For "I don't know": take the cautious choice, mark it as assumed, and show it in the plan. For law, personal data, access or money, don't assume. Name the role to ask, draft the message, and carry on with what doesn't depend on it.
- Save answers with the `knowledge-base` skill, so they are never asked again.

Ask again at any later step when something unexpected would change the result. Don't guess to keep going.

## 4. Propose, then wait
Fill in the plan in the run file and show it on one page: what they will get, what will be created or changed, what won't be touched, who is affected and how existing reports keep working, assumptions, risks and the way back, and likely cost.

If there is a real choice, show two or three options with the trade-off in plain words, and recommend one. Otherwise show one plan. A small made-up sample of the final result helps more than a description.

**Build nothing until the user clearly approves this plan.** Silence, a question or "looks interesting" isn't approval. Record the approval and the plan version. If the plan later changes in what it touches, costs or delivers, show the change and ask again.

These need their own approval each time, with the consequence explained, even if the plan mentions them:
- Anything in production or visible to other people
- Removing or overwriting existing data, or anything that can't be undone
- A change that alters numbers or breaks something already in use
- New or wider use of personal or confidential data, or sending data outside
- Noticeably more cost than the plan said
- Installing software, creating accounts or sending messages

## 5. Build and test in dev
Work through the steps with the leading skill, in dev only.

- If there is no separate dev area, explain that and agree on a safe place first, such as a new schema or folder. Never build over the only copy.
- Keep what exists working, following [the compatibility guide](../data-engineer/references/compatibility.md): add beside the old, don't replace it.
- Test with the `test-pipeline` skill and compare totals with the `reconcile` skill. Use the `data-reviewer` agent on new code and the `analysis-reviewer` agent on conclusions and models, since this user can't judge them.
- If a step fails twice for the same reason, stop and explain in plain words what blocks it, the options, and who could help.

## 6. Let the user check the result
Show the result, with the `share-report` skill if it is long. Ask them to check things they know: "May sales come to 4.2 million. Does that match what you expect?" Use real figures you computed, and two or three records they would recognise.

Then say what was tested, what wasn't, what is still assumed, and how sure you are. If a figure looks wrong to them, treat that as evidence and investigate it. Don't argue it away.

## 7. Go live, as a separate decision
Prepare everything, then give the user the exact line to type, such as `/deploy qa orders_daily`, and say what it will do and how to undo it. `/deploy` and `/backfill` run only when typed. Don't do their work another way.

Before production, recommend that someone with data engineering experience reviews it if money, customers, personal data or legal reporting is involved. Set up alerts with the `set-up-alerts` skill, and agree who will respond to them.

## 8. Finish
Add what was built or changed to the changelog, in words the user would use. Give a short summary: what exists now and where, how to use it, what to do when something looks wrong, open points, and who owns it. Set the run file to `done`, or to `stopped` with the reason.
