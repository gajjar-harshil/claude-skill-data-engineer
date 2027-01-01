---
name: prepare-ml-data
description: Builds ML data marts, meaning training, validation and scoring datasets and features for machine learning, including labels, point-in-time joins, leakage checks, splits and versioning. Use when the user wants a model training dataset, feature table, feature engineering, forecasting frame, or labelled data for text, images or LLM fine-tuning.
---

# Build an ML data mart

Load the `data-engineer` skill first if it isn't loaded. Request: $ARGUMENTS

This is a data mart whose user is a model. Reuse the cleaned tables, shared dimensions and confirmed definitions behind the reporting marts instead of rebuilding them from raw data. What differs is that each row may hold only what was known at the moment of prediction.

## 1. Define the prediction
Use the `gather-requirements` skill for a new dataset, and agree these before any feature work:
- **Decision:** what will someone do with the prediction?
- **One row:** the entity and the moment of prediction, such as customer and month end
- **Label:** exact definition and time window, and how long until it is known
- **Available data:** what is really known at the moment of prediction, allowing for loading delays
- **Success:** the metric, and a simple baseline to beat

Use the `data-readiness-analyst` agent to check that the history, volume and label quality are enough. If they aren't, say so before building.

## 2. Map and build
Use the `map-source-to-target` skill, with the training table as the destination. Then build in this order:
1. **Spine:** one row per entity and prediction time, including those where nothing happened. Leaving out inactive or lost entities makes results look better than they are.
2. **Label,** from data after the prediction time.
3. **Features,** each from data known at or before the prediction time.

Join on when a value became known, not when the event happened:

```sql
select s.entity_id, s.prediction_at, f.feature_value
from spine s
left join feature_history f
  on f.entity_id = s.entity_id
 and f.known_at <= s.prediction_at
qualify row_number() over (partition by s.entity_id, s.prediction_at order by f.known_at desc) = 1
```

Where `qualify` isn't supported, use a subquery. Add a tie-breaker when several rows share a time.

Use one definition of each feature for both training and scoring.

## 3. Prevent leakage
| Leak | Check |
| --- | --- |
| Future data in features | No `known_at` later than the prediction time |
| Today's attributes on past rows | Use history tables. If there are none, drop the attribute or state the risk |
| The label in disguise | Look hard at any feature that predicts almost perfectly |
| Learning from the test set | Fit scaling, imputation, encoding and selection on training rows only |
| Same entity or near copy on both sides | Split by entity or group |
| Overlapping time windows | Leave a gap between splits at least as long as the label window |

## 4. Split
- Predicting the future: split by time, with several rolling test periods for forecasts.
- Otherwise: split by entity, keeping rare classes in each part.
- Keep the final test set untouched until the end.
- Balance classes in training rows only, never in validation or test rows.

## 5. Text, images and other unstructured data
- Follow the unstructured guide in the `understand-data` skill, and remove near copies before splitting.
- Write labelling instructions with examples, have two people label a shared sample, and measure their agreement.
- For LLM fine-tuning and evaluation: keep a consistent format, check that no evaluation item appears in training, and keep the source and licence of each item.
- Follow the `data-governance` skill. Training is a new purpose, so run the `compliance` skill's assessment again. Confirm that personal or customer data may be used for training. Get approval before sending any to an outside service.

## 6. Check and deliver
Test with the `data-quality` skill:
- One row per entity and prediction time, and no missing labels in training
- Row counts, label rate and missing values by split and by period; sudden changes need an explanation
- No entity overlap between splits where that matters
- The same feature code gives the same values in training and scoring for sample rows

Give the user the dataset with a fixed version or snapshot date, the code version, and a data card in `knowledge/datasets/<name>.md`: purpose, row definition, label, period, features with meaning and availability, exclusions, splits, known bias and limits. Keep identifiers and information-only columns clearly marked as not features.

Use the `data-reviewer` agent for a last leakage check. Training, testing and monitoring the model follow in the `build-model` skill.

## Knowledge
Check `knowledge/INDEX.md` for use-case rules first: the right definition for a model often differs from the one used in reports. Save the label definition, exclusions and that difference with the `knowledge-base` skill.
