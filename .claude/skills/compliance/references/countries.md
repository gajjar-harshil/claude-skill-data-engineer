# Countries

## Three different questions
| Ask | Why it matters | Key in `facts.json` |
| --- | --- | --- |
| Where is the organisation established, including branches that use the data? | Its home law and regulators | `organisation` |
| Where are the people the data is about, whom you serve or monitor? | Privacy laws often follow the person, even when the company is elsewhere | `people` |
| Where is data stored, processed, or reached from, including vendors and support staff? | Location and transfer rules | `storage` |

One project can have several answers to each. A company in India serving customers in Germany from a US cloud region touches all three.

Use two-letter country codes (`GB` for the United Kingdom) and `unknown` where not settled.

## Two levels of cover
**Every country:** `countries.json` lists 217 countries and territories with the main privacy law, its year and status, the authority, whether the EU treats it as adequate, and a link. Look one up with:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/compliance.py" country JP brazil
```

If that path isn't filled in, use the `compliance` skill's own folder.

It combines open data from CNIL, the French authority, with an independent register run by a consultancy. Entries marked `NOT CONFIRMED BY BOTH SOURCES` differ between them or appear in one only, often because a law is new. It is a starting point: it doesn't give deadlines, consent rules or location rules, and lists no sector rules.

**Detailed entries** exist for the following:
- **India, EU/EEA, United Kingdom:** general privacy law, plus the listed Indian sector rules
- **United States:** HIPAA and California only. Other states have their own laws, and so do sectors such as banking, education and children's services. Ask which states.
- **EU members:** national additions exist, for example on health data, employees, age of consent and retention.
- **Every other country:** a common starting set of controls is added when the country has a privacy law. The `status` check fails until its law has been read at the source. "No general law found" doesn't mean no rules: constitutions, telecom, banking, health and consumer laws may still apply.

## For a country without a detailed entry
1. Start from the listed law and authority. Find the official text or the regulator's guidance: general privacy law, sector rules, location rules, breach deadline, children, and retention. Prefer the regulator over law-firm summaries, and both over vendors.
2. Say clearly what was confirmed at the source, what comes from commentary, and what wasn't found.
3. Map the duties to the existing controls. Add to the register any that are needed.
4. Record it under `other_laws` in `facts.json`, for example:
   ```json
   {"BR": {"finding": "LGPD applies; controls C01 to C09 and C11 added", "source": "https://...", "checked": "2027-01-15"}}
   ```
5. Have the responsible role confirm it.

## Other things that change by country
Ask about these for the pipeline itself: time zone and daylight saving, currency and tax, fiscal year start, public holidays and weekend days, date and number formats, address and phone formats, name order, scripts and languages, and national ID formats. Save the answers with the `knowledge-base` skill.

## Keeping the list current
In the toolkit workspace, run `update_countries.py --dry-run` every quarter, review what changed, then run it without the option, run the tests and reinstall. For each project in an affected country, run `assess` again.
