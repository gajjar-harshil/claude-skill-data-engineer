---
name: run-experiment
description: Plans, checks and reads A/B tests and other experiments, including sample size, assignment, duration, stopping rules and honest results, and says what to do when a real experiment isn't possible. Use when the user asks whether a change worked, wants an A/B test or pilot, or needs to know if a difference is real.
---

# Run an experiment

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

## Before: write the plan
Save it as `knowledge/experiments/<date>-<name>.md` before it starts:
- **Decision:** what happens if it wins, loses or is unclear
- **Change** tested, and who can enter
- **One main measure,** defined as in the knowledge base, and two or three that must not get worse, such as returns or complaints
- **Smallest change worth acting on,** decided by value, not by what is easy to detect
- **Unit:** customer, shop or order. Use the level at which people could influence each other or see both versions.
- **Size and duration** from the script, in whole weeks. If it would take too long, test a bolder change or a more frequent measure, or don't test.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/experiment.py size --baseline 0.10 --change 0.01 --per-day 2000
```

Check who must approve a test on people, and the `compliance` skill where health, credit, prices or children are involved.

Assign at random by a stable ID, and record the group and time **when it happens**. First run both groups without any change: they should not differ.

## During
Check daily that data arrives, group sizes match the plan, and nothing is being harmed. Don't stop early because it looks good: looking repeatedly and stopping at a good moment produces false wins. Stop early only for harm, or with a method planned for repeated looks.

## After
1. Freeze the data once the planned time and any delayed outcomes are complete.
2. Count everyone as assigned, including those who never saw the change.
3. Use one row per unit. Several orders from one customer aren't independent.
4. Read it:
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/experiment.py compare --a 1000/10000 --b 1100/10000
   ```
   It refuses to judge when group sizes don't fit the plan, which means assignment or tracking is broken.
5. Judge the range against the smallest change worth acting on, not only the p-value.
6. Slices you didn't plan are ideas for the next test, not results.

Report the plan, result, range, side effects, decision and limits, and report losses and unclear results too.

## When you can't assign at random
Say that the evidence is weaker, then choose the best available:
| Situation | Compare |
| --- | --- |
| Some regions or shops changed | Their change over time against similar ones that didn't, which moved alike before |
| Everyone changed on one day | The trend before and after, allowing for season and other events |
| People chose for themselves | Matched similar people; the choice itself may still explain the gap |

A before-and-after comparison alone doesn't prove anything. Have the `analysis-reviewer` agent check it.

## Knowledge
Look in `knowledge/experiments/` for earlier tests of the same idea. Save the outcome and what was learned with the `knowledge-base` skill.
