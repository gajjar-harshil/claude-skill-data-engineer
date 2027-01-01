---
name: build-data-mart
description: Designs and builds data marts for any use, including metric definitions and dashboard-ready tables for tools such as Power BI, Tableau, Looker or Metabase, and decides whether a reporting mart, an ML mart or both are needed. Use when the user wants a data mart, KPI, reporting layer, semantic model, or data ready for a dashboard or business insight.
---

# Build a data mart

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

## Which kind of mart?
A mart is cleaned data shaped for one purpose. All marts share the same cleaned layer, dimensions and definitions, then differ in shape:

| | Reporting mart | ML mart |
| --- | --- | --- |
| Used by | People and dashboards | Training and scoring |
| One row | A business event or summary | An entity at a moment of prediction |
| Shape | Facts and dimensions | One wide table of features and a label |
| Attributes | Current or historical, as the report needs | Only as known at that moment |
| Main risk | Totals that don't agree | Leakage of future data |

- **Reporting:** continue below.
- **ML:** follow the `prepare-ml-data` skill, reusing existing facts and dimensions.
- **Both:** design the shared facts and dimensions once, then build each mart from them. An ML mart reads the detailed facts with their history, not the dashboard summaries.
- **Export or application:** use the steps below, with the receiving system's contract in place of step 4.

## 1. Start from decisions
Use the `gather-requirements` skill for a new mart. This step deepens its business section.

Ask who will use it, what they decide with it and how often. Turn each need into a question, such as "which customers are buying less than last quarter?" If a number would change nobody's action, leave it out.

When the user wants growth ideas rather than a set report, suggest questions the profiled data can answer, for example on:

| Area | Questions |
| --- | --- |
| Revenue | What drives the change: price, volume, mix or customers? |
| Customers | Who is new, returning, slipping away, or most valuable? |
| Products | What sells together, earns most, or is fading? |
| Operations | Where are the delays, stock-outs, returns and waste? |
| Marketing and sales | Which channels and stages convert, and at what cost? |

Say which ones the data supports now and what the others lack. Ask the user to pick.

## 2. Define each metric once
Save each in the `knowledge-base` skill as a `rule`: name, plain meaning, exact formula, unit, date used, filters and exclusions, grain at which it is valid, and owner. If two teams define it differently, give them two names rather than one blended number.

## 3. Design
- Use the `map-source-to-target` skill to get from the sources to the mart.
- Use the `data-modeler` agent for a star schema: facts at the lowest useful grain and shared dimensions, so that marts agree with each other.
- Add summary or wide tables only for speed or a tool's limits, and build them from the facts.
- One mart serves one business area. Keep cleaning in earlier layers.

## 4. Make it ready for visualisation
- Clear business names, with labels beside codes and a sort column where the order isn't alphabetical
- A complete date table, with fiscal periods if used, so periods without activity show as zero instead of disappearing
- Ratios stored as numerator and denominator, so that they total correctly at any level
- Comparison periods, targets and a flag for the incomplete current period
- "Unknown" members instead of blank dimension values
- The last refresh time and data status, for display on the dashboard
- Row and column access following the `data-governance` skill, and a minimum group size where small totals could identify someone
- Aggregation done in the warehouse, and fast enough for the filters people will use

## 5. Build and check
Build with the `build-pipeline` skill. Before publishing:
1. Reconcile the main totals with a report the business trusts, using the `reconcile` skill, and explain differences.
2. Check that totals stay the same when sliced by each dimension. A change means join fan-out or dropped rows.
3. Answer each question from step 1 with a query on the mart. If one needs a complicated query, the design isn't ready.

## 6. Hand over
Give the question-to-table guide, metric definitions, refresh schedule, and a suggested chart for each question: trend as a line, ranking as sorted bars, part of a whole as stacked bars, relationship as a scatter. For the dashboard itself use the `build-dashboard` skill.

State findings as what the data shows. Two things moving together doesn't prove that one causes the other, so suggest the `run-experiment` skill before a costly decision.

## Knowledge
Check `knowledge/INDEX.md` for existing metrics and exceptions first. Save definitions, targets and the questions each mart answers.
