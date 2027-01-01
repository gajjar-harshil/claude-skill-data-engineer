---
name: build-model
description: Builds and evaluates a predictive model, such as a forecast, score, classification or recommendation, from baseline through training, honest testing, fairness and explanation to launch and monitoring. Use when the user wants to predict, forecast, score or classify something, train or compare models, judge whether a model is good enough, or check a model that is already running.
---

# Build a model

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

For a model already running, go to [operate.md](operate.md).

## 1. Is a model the right answer?
Agree the decision it supports, what a wrong prediction costs in each direction, and the smallest improvement worth having. A clear rule, a report or an average is often enough, and cheaper to run. Say so when it is.

For decisions about people, such as credit, hiring, health or prices, use the `compliance` skill before starting. Some uses are restricted or need a person in the decision.

## 2. Prepare the data
Follow the `prepare-ml-data` skill for the label, features known at prediction time, leakage checks and splits. Lock the final test set away now.

## 3. Baseline first
Score a simple method on the validation rows: last year's value, the average, the most common class, or the rule used today. Every later result is compared with it.

## 4. Train, simple to complex
1. Start with a linear or logistic model, or for a forecast a seasonal method. Then try gradient-boosted trees for tables. Use deep learning or a language model only when the data is text, images or sound, or the gain justifies the cost.
2. Choose between models on validation rows, across several periods or folds. Prefer the simpler one when scores are close.
3. Fit every preparation step on training rows only.
4. Record each run: data version, features, settings, seed, scores. Use the project's tracking tool, or a CSV.
5. Look at the largest errors by hand. They show more than another round of tuning.

Results that look too good are usually leakage. Check before celebrating.

## 5. Test once, honestly
Run the chosen model on the locked test set **once**, and save predictions with the baseline beside them:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/evaluate.py predictions.csv --kind number --baseline last_year --group region
```

- Choose the measure by the cost of errors. With rare cases, accuracy means little: look at how many cases are found and how many alarms are false.
- Set the threshold from those costs, on validation rows.
- Check that probabilities are true: of cases scored 70%, about 70% should happen.
- Compare groups that matter, including people who could be treated unfairly. Report gaps.
- Give a range, not a single score, when test rows are few.
- If you tune after seeing the test result, it is no longer a test. Get new unseen data.

Use the `analysis-reviewer` agent before recommending launch.

## 6. Explain it
Show which inputs matter and a few real cases in plain words. Importance shows what the model uses, not what causes the outcome.

Write `knowledge/models/<name>.md`: purpose and uses to avoid, data and period, label, method, results against the baseline and by group, threshold and reason, known limits, owner, and date for review.

## 7. Launch and watch
Follow [operate.md](operate.md). Going live needs the user's approval. A good test score is a forecast of its value; use the `run-experiment` skill to prove it where you can.

## Knowledge
Check `knowledge/INDEX.md` for label and metric rules. Save what was tried and didn't work too, with the `knowledge-base` skill.
