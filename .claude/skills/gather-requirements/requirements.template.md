# <Name>: requirements

- **Size:** standard / critical
- **Last updated:** <date>

`Needed by` is the stage at which an answer is required; `!` means it must be confirmed, not assumed.
`Status` is `open`, `assumed`, `confirmed` or `n/a`. Every status except `open` needs an answer or reason.

## Business and scope
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| B1 | Which business problem does this solve, and which decisions will it drive? | design! |  | open |  |
| B2 | Who will use it: executives, analysts, data scientists, customers, applications? | design |  | open |  |
| B3 | How will success be measured? | design |  | open |  |
| B4 | Is it new, an extension, or a replacement of something? | design |  | open |  |
| B5 | What is in the first version, and what waits? | design! |  | open |  |
| B6 | Are there fixed deadlines, and why? | design |  | open |  |
| B7 | Which roles own the business logic, each source, and the output? | build |  | open |  |
| B8 | In which countries are the organisation, the people in the data, and the storage or access? | design! |  | open |  |

## Sources and ingestion
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| S1 | What are the sources, with their type, format and protocol? | design! |  | open |  |
| S2 | Is access ready: accounts, network, allowlists? Where are credentials kept? | build! |  | open |  |
| S3 | What are the source's limits: rate limits, paging, maintenance windows? | design |  | open |  |
| S4 | Could extraction slow down the source? Is there a replica? | design |  | open |  |
| S5 | How much history is needed, and does the source still have it? | design |  | open |  |
| S6 | What is the daily volume and average row size, and how high are the peaks? | design! |  | open |  |
| S7 | How are new, updated and deleted records detected? | design! |  | open |  |
| S8 | How often does the source schema change, and who gives notice? | build |  | open |  |
| S9 | How late can records arrive or change? | design |  | open |  |

## Freshness
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| F1 | How fresh must the data be, and what goes wrong if it is older? | design! |  | open |  |
| F2 | By what time, in which time zone and on which days must it be ready? | design |  | open |  |

## Rules and modeling
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| M1 | What does one row of the output represent? | design! |  | open |  |
| M2 | Where are the metric definitions and rules, and who approves them? | build! |  | open |  |
| M3 | How are duplicates, empty values, missing parents, time zones and currencies handled? | build |  | open |  |
| M4 | Which attributes need history? | design |  | open |  |
| M5 | Which spreadsheets, lookups or manual corrections must be included? | design |  | open |  |
| M6 | What are the main query patterns: filters, joins, aggregations, single lookups? | design |  | open |  |
| M7 | How long is data kept in fast storage, in archive, and until deletion? | build |  | open |  |

## Consumption
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| C1 | How is it consumed: dashboard, SQL, ML, API, export to an application? | design! |  | open |  |
| C2 | How many users and jobs query it at peak, and how fast must it respond? | design |  | open |  |
| C3 | Does the destination need a set format, semantic layer or summary tables? | design |  | open |  |
| C4 | For ML: what is predicted, at what moment, and what is known then? | design |  | open |  |

## Quality
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| Q1 | Which quality checks must never fail? | build! |  | open |  |
| Q2 | On failure: stop, quarantine the bad rows, or continue with a warning? | build |  | open |  |
| Q3 | Which trusted report or system is used for reconciliation, and what difference is acceptable? | build |  | open |  |

## Security and compliance
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| P1 | Does it contain personal, health, payment or confidential data? | design! |  | open |  |
| P2 | Which regulations or contracts apply, according to the responsible team? | design! |  | open |  |
| P3 | Must the data stay in a certain region or system? | design! |  | open |  |
| P7 | Which cloud region holds the main data, backups, logs and disaster recovery copy? | design! |  | open |  |
| P4 | Who may read or change it, down to rows and columns? | build |  | open |  |
| P5 | Must deletion requests reach history and backups? | design |  | open |  |
| P6 | Are there encryption or key management requirements? | build |  | open |  |

## Operations
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| O1 | Does it run on a schedule or on an event? | build |  | open |  |
| O2 | Must any past period be safe to rerun? (Default: yes) | design |  | open |  |
| O3 | Which retries, timeouts and stop conditions apply? | build |  | open |  |
| O4 | Who is alerted, where, and how quickly must they respond? | production! |  | open |  |
| O5 | How much data loss (RPO) and downtime (RTO) is acceptable? | production |  | open |  |

## Platform, cost and ownership
| ID | Question | Needed by | Answer | Status | Source or who can answer |
| --- | --- | --- | --- | --- | --- |
| T1 | Which cloud, warehouse, orchestration and transformation tools are approved? | design! |  | open |  |
| T2 | Which standards apply to Git, CI/CD, infrastructure and environments? | build |  | open |  |
| T3 | What is the monthly budget, and are cost tags required? | design |  | open |  |
| T4 | How much will data and use grow over 1 to 3 years? | design |  | open |  |
| T5 | Which role maintains it after launch? | production! |  | open |  |
| T6 | Which documents are needed at handover? | production |  | open |  |

## Later phases

## Risks and accepted gaps
| Risk or gap | Effect | Decision | Date |
| --- | --- | --- | --- |
