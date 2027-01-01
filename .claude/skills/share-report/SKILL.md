---
name: share-report
description: Turns findings into a clear web page, or builds a browsable documentation site from a project's knowledge, contracts and docs. Use when a profile, review, incident, quality status or comparison is long or meant for other people, or when the user asks for a report, page, portal or something to share.
---

# Share a report

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

Short answers stay in the chat. Make a page when the result has several sections or tables, or others will read it.

## One page
1. Write the content in Markdown, in the scratch folder.
2. Convert it, into the project's place for reports, or `reports/<date>-<topic>.html`:
   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/report.py" page findings.md --out reports/2027-01-15-orders-quality.html
   ```
   If that path isn't filled in, look under `.claude/skills/share-report/` in the project, your home folder or the plugin's folder.
3. In the chat, give the conclusion in two or three sentences, and the path.

Every report has the same order, so that readers learn where to look:

1. **Title,** naming the subject and period
2. **Verdict** in one or two sentences, and the action needed
3. **Key numbers** in a small table, with period and filters
4. **Findings,** worst first: what, evidence, effect, recommendation
5. **Details**
6. **Basis:** sources, time of the data, what wasn't checked, what is assumed

In tables, use the same status words everywhere, alone in the cell: `PASS`, `WARN`, `FAIL` for checks; `SAFE`, `CARE`, `STOP` for whether a table may be used.

## Documentation site
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/report.py" site --out data-docs
```
It turns `knowledge/`, `contracts/` and `docs/` into linked pages with an index. Never edit the pages: change the source and build again, for example after each release. Leave the output folder out of git unless the project publishes it from there.

## Before sharing
Read it as the audience would. Remove credentials, personal data, and internal details that readers shouldn't see. The site includes governance and compliance registers, so check who may see it. This skill only writes files: sending or publishing needs the user's request.
