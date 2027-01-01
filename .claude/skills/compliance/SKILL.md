---
name: compliance
description: Works out which privacy, security and sector rules may apply to a data project, such as DPDP, GDPR, HIPAA, PCI DSS, RBI, ISO or SOC 2, turns them into pipeline controls, and keeps those controls checked over time. Use when asked whether a law or standard applies, for audits, data residency, consent, erasure or compliance reviews, and at the start of any project with personal, health, payment or regulated data.
---

# Compliance

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

This finds likely rules and keeps proof. It isn't legal advice: the legal, privacy or security role decides what applies and whether it is met. Never tell the user that they are "compliant". Say which controls are in place, with what evidence.

## 1. Which countries?
Rules differ by country, so settle this before anything else. First look for hints:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/find_countries.py" .
```

Also check the knowledge base, project documents, and country columns in profiled data. Hints are never the answer: a Mumbai region doesn't prove that the customers are Indian. **Always confirm with the user,** using what you found:

> I found a storage region in India and amounts in INR. Please confirm: (1) Where is the organisation based? (2) In which countries are the people in the data? (3) Is data stored, processed or accessed anywhere else, including by vendors?

Don't infer it from the user's name, language or email address. [references/countries.md](references/countries.md) explains the three questions, the list of privacy laws for every country, and what to do where only the basics are listed.

**Then ask for the storage region,** before anything is created, since moving later means copying data, downtime and cost:

> In which cloud region should the data be stored? My suggestion is <region>, because <reason>. Should backups, logs and disaster recovery stay in the same country?

Suggest a region in this order: what the law or a contract requires, where existing systems and sources are, where users are, which services are available there, then cost. Cover primary storage, backup, logs, disaster recovery, processing, and vendors or AI services. Agree it for every environment: a test environment with real data follows the same rules.

## 2. Does anything apply?
Besides countries, rules depend on the kind of data and sector. Run from the project root:

```bash
C="${CLAUDE_SKILL_DIR}/scripts/compliance.py"
python3 "$C" questions
```

If that path isn't filled in, look under `.claude/skills/compliance/` in the project, your home folder or the plugin's folder.

Answer what you can from the profile, requirements and knowledge base, and ask the user the rest in plain words. Write `knowledge/compliance/facts.json`:

```json
{
  "countries": {"organisation": ["IN"], "people": ["IN", "DE"], "storage": ["IN"]},
  "regions": [
    {"use": "primary", "region": "ap-south-1", "country": "IN"},
    {"use": "backup", "region": "ap-south-2", "country": "IN"},
    {"use": "logs", "region": "ap-south-1", "country": "IN"}
  ],
  "answers": {"personal_data": "yes", "card_data": "no"},
  "other_laws": {}, "confirmed_by_role": "", "confirmed_on": ""
}
```

The script works out the country facts for India, the EU and the UK from `countries`. Use `unknown` rather than guessing. Then run `assess`:

| Result | Meaning | Do |
| --- | --- | --- |
| Likely applies | The facts match | Build the controls |
| Unclear | A fact is missing | Get the answer before design |
| Watch | Draft or proposed | Note the likely effect. Don't present it as a duty. |
| Does not apply | A fact rules it out | Keep the answer as the reason |

If nothing applies, record that and stop. Don't add controls for rules that don't apply, but keep the normal protections of the `data-governance` skill.

## 3. Check the source
The catalogue is a dated summary, and it says how each entry was checked. Before relying on an entry marked `CONFIRM AT SOURCE`, look up the current official text. If it has changed, tell the user and save the finding with the `knowledge-base` skill, including source and date. Then have the responsible role confirm the list, and fill in `confirmed_by_role` and `confirmed_on` only when they have.

## 4. Turn rules into controls
Run `register`. It adds each needed control to `knowledge/compliance/register.csv` once, however many rules ask for it. For each:
1. Find out what already exists before building anything.
2. Where rules differ, meet the strictest. Where they conflict, such as a duty to erase and a duty to keep, don't choose: ask the responsible role, and record the answer.
3. Design it with the matching guide:
   - [references/protection.md](references/protection.md): classes, and which technique to use in which layer
   - [references/retention-residency.md](references/retention-residency.md): keeping, erasing, location
   - [references/review-checklist.md](references/review-checklist.md): reviewing code
4. Fill in status, evidence, owner role and dates. `implemented` needs proof that someone else could repeat, not a statement.

Accepting a gap is a decision for the responsible role. Record the reason, the role and an end date in the note.

## 5. Check the code
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/lint_privacy.py" models infra
```
It compares regions in the code with the agreed ones in `facts.json`. Judge each finding. Passing proves little, since it only reads names, so also use the review checklist. Add it to CI once the false alarms are dealt with.

## 6. Keep it up
Run `status`. It fails on gaps, missing owners or proof, overdue checks and an out-of-date confirmation.

| When | Do |
| --- | --- |
| Every release | `status` and the code check |
| New country, source, purpose, vendor or ML use | Update the facts, then `assess` and `register` again |
| When a check falls due | Repeat the test, renew the evidence and dates |
| Every quarter | Access review, and look for changes in drafts and dates being watched |
| Every year | Responsible role reconfirms what applies; breach and erasure rehearsals |
| An incident | Tell the user and the responsible role at once, since some deadlines are only hours long |

Old evidence isn't overwritten: keep it in git or the audit tool, without personal data in it.

## Knowledge
Check `knowledge/INDEX.md` first. Save interpretations by the responsible role, conflicts and their resolution, and changes in the law with the `knowledge-base` skill.
