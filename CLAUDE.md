# Data toolkit

This workspace holds reusable Claude Code skills, agents and hooks for any data project: engineering, analysis, science and business use. It contains no project of its own.

- Keep everything here generic. Project names, databases, business rules and people belong in that project's own `CLAUDE.md` and `knowledge/` folder, never here. Don't create a `knowledge/` folder in this workspace.
- Install into a project with `install.py`; see `README.md`.
- `.claude/skills/compliance/catalogue.json` is a dated summary of laws and standards. When updating an entry, read the official source, then change its `checked` date and `verified` basis. Never mark an entry as checked without doing so.
- Refresh `countries.json` with `.claude/skills/compliance/scripts/update_countries.py`, never by hand.
- Record every change to the toolkit in `CHANGELOG.md`, under "Unreleased".
- After any change, run `ruff check .`, `ruff format .` and `python3 -m unittest discover tests`.
- `CONTRIBUTING.md` holds the contribution rules and release steps. Change the version in `.claude-plugin/plugin.json` only as part of a release.
- Shared rules live in `.claude/skills/data-engineer/SKILL.md`, which every agent preloads. It keeps its name so that existing projects go on working. Change them there instead of repeating them.
