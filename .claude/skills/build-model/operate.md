# Running a model

## Before it goes live
- **Scoring** uses the same feature code as training. Score a past day both ways and compare.
- **Way in:** run it silently beside today's process first, then for a small share, then for all.
- **Way back:** keep the previous version ready, and a simple rule for when the model or its input is missing.
- **Versions:** store the model with its code, data snapshot, settings and test results. Every prediction records the model version and time.
- **People:** say who may override it, and how someone affected can question a decision.

Scoring is a pipeline like any other: use the `test-pipeline`, `set-up-alerts` and `manage-environments` skills.

## Watch
| What | Compare | When results are late |
| --- | --- | --- |
| Inputs | Missing values, ranges and new codes against training data | Seen at once |
| Predictions | Distribution and share flagged against launch | Seen at once |
| Results | Error against the baseline, by main group | Only once the real outcome is known; say how long that takes |
| Use | How often people follow or override it | |

Changed inputs don't always mean worse results, so investigate before retraining. Once people act on predictions, outcomes change because of them: keep a small untouched group where that is acceptable, or results can't be judged.

## Retrain
Retrain on a measured drop or a planned date, never automatically into production. Test the new version against the live one **and** the baseline on recent unseen data. Record it in the changelog.

## Retire
Retire it when it no longer beats the baseline, nobody uses it, or its purpose has ended.
