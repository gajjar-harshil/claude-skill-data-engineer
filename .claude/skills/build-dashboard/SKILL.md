---
name: build-dashboard
description: Designs, builds and checks a dashboard or recurring report, from the decisions it serves to layout, charts, filters, access and upkeep, in the project's BI tool or as a web page. Use when the user wants a dashboard, scorecard or regular report, or when an existing one is confusing, slow, wrong or unused.
---

# Build a dashboard

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

## 1. Decide what it is for
Ask who opens it, how often, and what they do differently after looking. Write three to seven questions it must answer, in order. A question asked once needs the `analyze-data` skill, not a dashboard. Look for an existing dashboard to extend first.

## 2. Get the data ready
Use tables from the `build-data-mart` skill, with each metric defined once and shared. Don't rebuild business rules inside the BI tool, where nobody can test them. If the mart is missing, build that first.

## 3. Agree a sketch
Show a rough layout with made-up numbers before building:
- **Top:** the few headline figures, each with a comparison such as target or last year
- **Middle:** what drives them
- **Bottom:** detail to act on
- **Always visible:** period covered, last refresh, and a warning when data is late or a check failed

| To show | Use | Avoid |
| --- | --- | --- |
| Change over time | Line | More than about five lines |
| Ranking or comparison | Sorted horizontal bars, from zero | Pie with many slices, 3D |
| Part of a whole | Stacked bar, or a single percentage | Several pies side by side |
| Spread | Histogram or box plot | An average alone |
| Relationship | Scatter | Two vertical axes |
| Exact values | Table | Labels on every point |

Titles state the question or the measure with its unit. Use colour for meaning, the same one throughout, never colour alone. Mark incomplete periods. Show "no data" differently from zero.

## 4. Build
Use the project's BI tool, and keep its definition in Git where the tool allows. If Claude can't operate the tool, deliver the tables, the metric formulas and a build sheet with each chart's fields, filters and sorting. Without a BI tool, a static web page may do, but say that it doesn't refresh by itself and has no access control.

Keep filters few, with useful defaults. Limit what loads first: last complete period, aggregated.

## 5. Check before sharing
1. Each headline figure equals a direct query on the mart, and a trusted source with the `reconcile` skill
2. Totals hold under every filter, including ones that return nothing
3. Someone without access sees only what they should, in exports and subscriptions too
4. It opens fast enough with the largest allowed selection
5. Someone from the audience can answer the questions from step 1 without help. Watch where they hesitate.

Publishing or sending it needs the user's approval.

## 6. Keep it alive
Name an owner role. Add a guide with the `data-product` skill, alert on late data with the `set-up-alerts` skill, and record changes to metrics in the changelog. Review usage each quarter and propose retiring what nobody opens.

## Knowledge
Check `knowledge/INDEX.md` for metric definitions first. Save the questions served, targets and the audience's decisions with the `knowledge-base` skill.
