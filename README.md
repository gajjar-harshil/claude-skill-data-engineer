# Data Toolkit for Claude Code

[![CI](https://github.com/gajjar-harshil/claude-skill-data-engineer/actions/workflows/ci.yml/badge.svg)](https://github.com/gajjar-harshil/claude-skill-data-engineer/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

![You share the purpose and domain knowledge and approve the plan; the toolkit studies the data, builds, tests, documents and monitors; you approve going live and get a running pipeline, dashboard and data for models](assets/banner.svg)

**You share the purpose and domain knowledge. It does the data engineering.**

Skills, agents and safety hooks that help [Claude Code](https://claude.com/claude-code) do data work properly, from the first look at a source to a pipeline, dashboard, experiment or model in production.

It is for data engineers, analysts, data scientists and business users, and isn't tied to one warehouse or tool.

```text
/magicrun I want to see each day which shops are losing sales, using these Excel files
```

You say what it is for, explain how your business works, and approve the plan. Claude handles the technical work: studying the data, designing, building, testing, reconciling, documenting and setting up alerts. Nothing goes live until you say so.

## Contents

- [Why use it](#why-use-it)
- [Quick start](#quick-start)
- [Where to start](#where-to-start)
- [How it works](#how-it-works)
- [Skills](#skills)
- [Agents](#agents)
- [Safety](#safety)
- [What it adds to your project](#what-it-adds-to-your-project)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [Data sources](#data-sources)
- [License](#license)

## Why use it

- **Understands before building.** Data is profiled and requirements are agreed before any design.
- **Remembers your rules.** Say "in our case, returns count as demand" once, and it is saved with your project and applied from then on.
- **Proves results.** Totals are reconciled with the source, pipelines are tested for reruns, crashes and bad input, and models must beat a simple baseline.
- **Protects production.** Hooks block writes to databases you mark as read-only and ask before risky commands.
- **Leaves a trail.** Each change is logged with its reason, its effect on numbers and who approved it.

## Quick start

**You need**

- [Claude Code](https://claude.com/claude-code)
- Python 3.10 or newer, available as `python3`
- PyYAML, for data contracts and the tests: `python3 -m pip install pyyaml`
- To query a database: a client that is already signed in (`psql`, `snow`, `bq`, `dbt` or `duckdb`)

**Install as a plugin**

Type this in Claude Code:

```text
/plugin install data-toolkit --marketplace gajjar-harshil/claude-skill-data-engineer
```

On versions before 2.1.275, use two commands:

```text
/plugin marketplace add gajjar-harshil/claude-skill-data-engineer
/plugin install data-toolkit@data-toolkit
```

Plugin skills carry the plugin's name, so `/magicrun` becomes `/data-toolkit:magicrun`. The rest of this README uses the short names.

**Or copy the files into a project**

Choose this to edit the skills, or to commit them with your project so your team gets them too.

```bash
git clone https://github.com/gajjar-harshil/claude-skill-data-engineer.git
cd claude-skill-data-engineer
python3 install.py /path/to/your/project    # one project
```

To copy them for every project on your computer, use `python3 install.py --global` instead.

Use only one of these methods for each project: plugin, project copy or global copy. Otherwise the hooks run twice and skills appear twice.

**Start**

Open a new Claude Code session in your project and run:

```text
/setup-project
```

It finds your tools and environments, and asks which databases must never be changed.

**Update**

For the plugin, run these in a terminal, then start a new session:

```bash
claude plugin marketplace update data-toolkit
claude plugin update data-toolkit@data-toolkit
```

For copied files:

```bash
git pull
python3 install.py /path/to/your/project --update
```

Without `--update`, files you have changed are left alone. With it, your version is kept beside the new one as `.bak`, `.bak2` and so on. Your existing Claude Code settings are merged, not replaced.

## Where to start

| You are | Start with | Then |
| --- | --- | --- |
| Business user, or unsure | `/magicrun` | |
| Data analyst | `/analyze-data` | `/build-dashboard`, `/run-experiment`, `/share-report` |
| Analytics engineer | `/understand-data` | `/build-data-mart`, `/data-quality`, `/data-product` |
| Data engineer | `/gather-requirements`, `/understand-data` | `/map-source-to-target`, `/build-pipeline`, `/test-pipeline`, `/set-up-alerts` |
| Data scientist or ML engineer | `/understand-data`, `/prepare-ml-data` | `/build-model`, `/run-experiment` |
| Data or platform lead | `/review-platform` | `/data-governance`, `/compliance`, `/manage-environments` |

You don't have to remember the names. Describe what you want, and Claude picks the skill:

```text
Why did sales drop in May?
Profile the customers table and tell me what looks wrong.
These two reports show different revenue. Find out why.
What breaks if I rename orders.status?
What changed in the sales pipeline since October?
```

## How it works

```mermaid
flowchart LR
    A[Requirements] --> B[Understand<br/>the data]
    B --> C[Map source<br/>to target]
    C --> D[Build and test<br/>the pipeline]
    D --> E[Data mart]
    E --> F[Analysis]
    E --> G[Dashboard]
    E --> H[Model]
    K[(Knowledge base<br/>and changelog)] -.-> A & B & C & D & E
```

- **Skills** are the workflows. Each holds the steps, checks and scripts for one kind of work.
- **Agents** are specialists that skills call for focused work, such as an independent review.
- **Hooks** run automatically to protect data, catch syntax errors and load what is known about your project.

## Skills

`/magicrun`, `/deploy` and `/backfill` run only when you type them. Claude can start the others when they fit your request.

### Guided and shared

| Skill | Use it to |
| --- | --- |
| `/magicrun` | Get from a goal in plain words to a tested result, with your approval at each important step |
| `/setup-project` | Prepare a project the first time |
| `/knowledge-base` | Save and look up what your data means, and keep the changelog |
| `/share-report` | Turn findings into a web page, or build a documentation site |
| `/data-engineer` | Load the shared standards and safety rules. Other skills do this for you. |

### Plan and understand

| Skill | Use it to |
| --- | --- |
| `/gather-requirements` | Collect requirements and track open questions |
| `/understand-data` | Profile tables, files, documents, images and logs |
| `/query-data` | Run read-only SQL |
| `/map-source-to-target` | Work out every transformation between a source and a destination |
| `/impact-analysis` | See what a change would break |

### Build and change

| Skill | Use it to |
| --- | --- |
| `/build-pipeline` | Build batch, streaming or document pipelines |
| `/build-data-mart` | Create data marts and define KPIs |
| `/prepare-ml-data` | Create training and scoring data without leakage |
| `/change-data-logic` | Change a rule or metric safely |
| `/migrate-data` | Move platforms or replace a legacy pipeline |
| `/review-data-code` | Review SQL, dbt, Spark and DAG code |

### Analyse and predict

| Skill | Use it to |
| --- | --- |
| `/analyze-data` | Answer a business question, or explain why a number changed |
| `/build-dashboard` | Design, build and check a dashboard |
| `/run-experiment` | Plan and read A/B tests |
| `/build-model` | Build, judge and monitor a predictive model |

### Test and trust

| Skill | Use it to |
| --- | --- |
| `/test-pipeline` | Test logic, reruns, crashes, bad input, volume and rollback |
| `/data-quality` | Add data checks, and decide whether a table can be used today |
| `/reconcile` | Prove that two sides match, or explain why they don't |
| `/data-contract` | Agree schemas and promises between teams, and find breaking changes |

### Release and run

| Skill | Use it to |
| --- | --- |
| `/manage-environments` | Separate dev, QA, UAT and production |
| `/deploy` | Release to one environment |
| `/backfill` | Reprocess history in controlled steps |
| `/set-up-alerts` | Be told when something fails, never starts, is late or looks wrong |
| `/debug-pipeline` | Find the cause of failures, slowness or wrong numbers |
| `/maintain-pipelines` | Plan upkeep, upgrades, incidents and retirement |
| `/review-platform` | Review cost, usage and clutter |

### Govern and publish

| Skill | Use it to |
| --- | --- |
| `/data-governance` | Classify data, and set access, retention and ownership |
| `/compliance` | Find which laws and standards may apply, by country, and track their controls |
| `/data-product` | Give consumers a guide to a published table |

## Agents

| Agent | Role |
| --- | --- |
| `data-profiler` | Profiles new data |
| `data-modeler` | Designs tables and load patterns |
| `pipeline-builder` | Implements an agreed design |
| `data-quality-engineer` | Writes and runs tests and checks |
| `data-reviewer` | Reviews data code independently |
| `analysis-reviewer` | Checks conclusions, figures and models independently |
| `data-readiness-analyst` | Judges whether data is fit for a purpose |
| `data-tracer` | Follows one record or number through every layer |
| `pipeline-debugger` | Finds root causes |
| `pipeline-ops` | Reports on pipeline health |
| `docs-keeper` | Brings documentation back in line with the code |

## Safety

| Hook | What it does |
| --- | --- |
| `guard.py` | Blocks writes to read-only databases and reading credential files. Asks before commands that delete data, deploy or touch production. |
| `check_file.py` | Reports syntax errors after each edit |
| `detect_stack.py` | Tells Claude at the start of a session which data tools the project uses, and what is already known |

Your protected databases are listed in `.claude/data-guard.json`, which `/setup-project` writes:

```json
{"read_only": ["SOURCE_DB"], "production": ["prod", "ANALYTICS_PROD"]}
```

> [!IMPORTANT]
> The guard is a safety net, not a security boundary. It reads commands and the SQL files they name, but can't see SQL that a program builds while running. Give Claude a database role that can't write to production.

## What it adds to your project

```text
your-project/
├── CLAUDE.md                 project facts: platform, environments, commands
├── .claude/                  your protected databases and environments; also the skills, agents and hooks if you copied them
└── knowledge/                created as you work
    ├── INDEX.md              what is known, loaded in every session
    ├── changelog.md          what changed, why, and the effect on numbers
    ├── requirements/
    ├── profiles/
    ├── mappings/
    └── ...
```

Commit `knowledge/` so your team shares it. The files are plain Markdown and CSV, and you can edit them by hand. Check them before making a repository public, as they describe your data and business rules.

## Limitations

- The scripts and hooks have automated tests. The workflows haven't yet been proven on a wide range of real projects and platforms, so review what Claude proposes.
- `/compliance` is a starting point, not legal advice. Its summaries are dated, and some weren't checked against the official text. Confirm with your legal or compliance team.
- Claude can't operate every BI tool. Where it can't, you get the tables, formulas and a build sheet.
- The experiment script covers standard two-group tests only.
- Developed and tested on Linux. macOS and Windows are untested.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers setup, rules, checks and releases. Report security problems privately, as described in [SECURITY.md](SECURITY.md).

Versions follow [Semantic Versioning](https://semver.org/), and [CHANGELOG.md](CHANGELOG.md) lists what has changed.

## Data sources

The country list behind `/compliance` contains facts drawn from two public sources, last retrieved on 2027-01-01:

- [CNIL open data](https://www.data.gouv.fr/datasets/5728c163c751df28b64e291f/), published under the Licence Ouverte
- The [Digital Privacy Regulations](https://digitalprivacyregs.com/) register, run by Agency Echelon

This is an independent project. It isn't made or endorsed by Anthropic or by the sources above.

## License

[MIT](LICENSE). The country data listed under [Data sources](#data-sources) remains subject to the terms of its sources.
