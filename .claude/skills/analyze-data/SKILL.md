---
name: analyze-data
description: Answers a business question from data, such as why a number changed, how groups compare, what drives a result or what is likely next, with checked figures, honest uncertainty and a recommendation. Use when the user asks why, how much, which, who or what if about their data, or wants insights, trends, segments or an exploratory analysis.
---

# Analyse data

Load the `data-engineer` skill first if it isn't loaded. Question: $ARGUMENTS

## 1. Sharpen the question
State who will decide what with the answer, the measure, the population, the period and the comparison. Ask only if a different reading would change the answer. Write down what result would change the decision **before** looking, so that the data can disagree.

Use metric definitions in `knowledge/INDEX.md`. If there is none, agree one and save it.

## 2. Check the data can answer it
Use the `understand-data` skill, or a current profile, and query with the `query-data` skill. Check the grain, the last complete period, missing groups, and dates when a system or definition changed. Agree one headline total with a figure the user trusts before going further.

If the data can't answer the question, say so, and say what could.

## 3. Choose the method
| Question | Start with |
| --- | --- |
| What happened? | Trend with the same period last year, complete periods only |
| Why did it change? | Break the change into parts that add up to it: volume, price, mix, new and lost customers. Then find the slices that carry it. |
| How do groups differ? | Distributions and medians, not only averages; group sizes; like with like |
| Who stays or leaves? | Cohorts by start date, compared at the same age |
| Where do people drop out? | Funnel with one definition of the user and a time limit |
| What goes with what? | Scatter first, then regression with the obvious other causes included |
| Did it cause this? | `run-experiment` skill. Without an experiment, a comparison group and a clear warning. |
| What will happen? | A simple forecast with a range; the `build-model` skill if it must run regularly |
| Which segments exist? | Simple rules people can act on, before clustering |

Use the simplest method that answers it.

## 4. Try to prove yourself wrong
- **Mix:** does the result hold inside each main group? An overall change can come only from a shift between groups.
- **Selection:** who is missing? Closed accounts, failed orders and non-responders don't appear.
- **Size:** how many cases, and would a few large ones change the answer?
- **Chance:** you looked at many slices, and some will stand out by luck. Say how many, and check the finding on another period.
- **Timing:** season, holidays, price changes, late data.
- **Query:** row counts before and after each join; parts add up to the total.

For a costly or public decision, give the `analysis-reviewer` agent the question, queries and findings.

## 5. Report
1. The answer in one or two sentences, with the size of the effect in units people care about
2. The evidence: one chart or small table for each point
3. How sure, and why: range, sample size, what could overturn it
4. What to do, and what it is likely worth
5. Basis: period, filters, definitions, what wasn't checked

Separate what the data **shows**, what it **suggests**, and what you **assume**. Say "goes with", not "causes", unless the design supports it. If nothing meaningful was found, say that: it is a result.

Use the `share-report` skill for other readers. Save the queries with the analysis, in the project's place for them or `analysis/<date>-<topic>/`, so that it can be rerun. A notebook must run from top to bottom in a clean session.

If the same question returns each week, suggest a mart or dashboard with the `build-dashboard` skill.

## Knowledge
Save new definitions, known breaks in the data and findings that will matter again with the `knowledge-base` skill.
