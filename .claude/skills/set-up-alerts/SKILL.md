---
name: set-up-alerts
description: Designs, sets up, tests and tidies alerts for data pipelines, covering failures, missed runs, late data, unusual volume, quality, reconciliation and cost, with an owner, severity and runbook for each. Use when a pipeline goes live, when nobody noticed a problem in time, when there are too many alerts, or when asked about monitoring or on-call.
---

# Set up alerts

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

An alert asks a named role to do something by a certain time. If nobody would act on it, put it in a report instead.

## 1. Start from harm
Ask, or read from the requirements: who is hurt if this data is late or wrong, by what time, who responds and during which hours, and which tool and channels are already used. Use the existing tool.

## 2. Choose what to watch
| Signal | Alert when | Catches |
| --- | --- | --- |
| `failure` | A task failed after its last retry | Broken code, access or source |
| `missed` | No run started by a set time | Paused schedule, dead scheduler. A failure alert can't see this. |
| `late` | The newest **complete** period isn't published by the promised time | Slow or stuck runs, a late source |
| `volume` | Rows are outside the usual range for that weekday, or zero | Partial files, double loads |
| `quality` | An error rule failed and publishing stopped | Wrong data, and consumers now on old data |
| `reconciliation` | A difference is beyond the tolerance, or the check didn't run | Silent loss between systems |
| `rejected` | The share set aside, or the age of the oldest record, is too high | A source changed its format |
| `schema` | A column was removed or changed type | Breaking source change |
| `duration`, `cost`, `lag` | Well above the usual | Trouble building up |

Every scheduled pipeline needs `failure` and `missed`. Published tables also need `late`, `volume` and `quality`. Prefer alerts on what consumers notice to alerts on causes such as processor load.

Run the `missed` check **outside** the scheduler it watches, such as a heartbeat service that expects a signal after each success. Otherwise both stop together.

## 3. Set thresholds from history
Export one row per run with its date, then:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/alerts.py threshold history.csv --column rows --by-weekday
```

It suggests a range and lists the past runs that would have alerted. Ask the user which were real problems, then adjust. Add holidays, month ends and sales as known exceptions. With little history, start as `digest` for a few weeks. Late data needs no statistics: use the promised time, less the time needed to fix it.

## 4. Severity and route
| Severity | Meaning | Goes to |
| --- | --- | --- |
| `urgent` | People are or soon will be harmed, and someone can act now | On-call, at any agreed hour |
| `ticket` | Needs a fix within days | The owner's channel or ticket queue |
| `digest` | Worth knowing | One daily or weekly summary |

Only production may be urgent. Dev and QA go to a separate channel. For urgent alerts agree who is next if nobody responds in time.

## 5. Write the message
Say what is wrong, which table and period, since when, who is affected, whether consumers still see the last good data, the run ID, and links to the log and runbook. For example: "orders_daily: 12 May not published by 06:00 UTC. Sales dashboard shows 11 May. Run 8841 failed at load_orders." No row values or personal data.

## 6. Keep it quiet
- One incident gives one alert. Group by pipeline and run, and hold back downstream alerts while the source is failing.
- Alert after the last retry, not on each attempt.
- Don't repeat an open alert more than the response time requires. Send a message when it is resolved.
- Mute planned work and backfills for a fixed time that ends by itself.

## 7. Record, build and test
1. Copy [alerts.template.csv](alerts.template.csv) to `knowledge/alerts.csv` and fill it in. Use roles, and channel names instead of links.
2. Check it with every scheduled pipeline named:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/alerts.py check knowledge/alerts.csv --pipelines <name>,<name>
   ```
3. Build the alerts in code, beside the pipeline, with the same definition and a different route per environment. Webhook addresses and keys are secrets: keep them in the secret store.
4. **Test each one** outside production by causing the problem: fail a task, pause the schedule, load an empty file. Confirm that it reached the right people and can be understood without asking. Sending test messages to a real channel needs the user's approval. Then fill in `tested_on`.

## Tidying up
Each quarter, list for every alert how often it fired and how often someone acted. Fix, lower or remove those nobody acts on, with the owner's approval. After each incident ask whether an alert came before a person noticed; if not, add one.

## Knowledge
Save the reasons for thresholds, known quiet or busy days, and the response times agreed, with the `knowledge-base` skill.
