# Contributing

Issues and pull requests are welcome. By contributing, you agree that your work is published under the [MIT licence](LICENSE), and to follow the [code of conduct](CODE_OF_CONDUCT.md).

Report security problems privately, as described in [SECURITY.md](SECURITY.md).

## Set up

You need Python 3.10 or newer.

```bash
git clone https://github.com/gajjar-harshil/claude-skill-data-engineer.git
cd claude-skill-data-engineer
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
```

Open the folder in Claude Code to try your changes: its skills, agents and hooks are active there.

## Where things are

```text
.claude/skills/     one folder per skill: SKILL.md, guides, templates, scripts
.claude/agents/     one file per agent
.claude/hooks/      safety and session hooks
.claude-plugin/     plugin and marketplace manifests, which point to the folders above
install.py          installer for copying the files into a project
tests/              automated tests, one file per area
```

## Rules

1. Keep everything generic. Leave out company names, database names, credentials and real data.
2. Put shared rules in `.claude/skills/data-engineer/SKILL.md` rather than repeating them.
3. Prefer improving an existing skill to adding a new one.
4. Skill scripts use the Python standard library only, unless there is no reasonable way round it.
5. Add a test for each script you add or change.
6. List a new skill or agent in `README.md`, and a new agent or hook in `.claude-plugin/plugin.json`.
7. Record the change in [CHANGELOG.md](CHANGELOG.md) under "Unreleased".

## Before you open a pull request

```bash
ruff check .
ruff format .
python3 -m unittest discover tests
```

GitHub runs the same checks on every pull request. Keep each pull request to one subject, and say what it changes and why.

## Releases

Versions follow [Semantic Versioning](https://semver.org/). Breaking means that a project with the toolkit installed stops working as before, for example because a skill is renamed or a file format changes.

To release:

1. In `CHANGELOG.md`, move the "Unreleased" lines under a new heading with the version and date.
2. Set the same version in `.claude-plugin/plugin.json`. Plugin users receive changes only when this version changes.
3. Merge, wait for the checks to pass, then tag the commit, for example `v1.2.0`, and publish a GitHub release with the changelog lines.
