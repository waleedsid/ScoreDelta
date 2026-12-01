# What the four numbers mean

Let O and N be the old and new ID sets, and S their nonempty intersection. L is one chosen loss function applied to the whole indicated set, with equal row weights.

For shared IDs, compute all four combinations of targets and predictions:

| Symbol | JSON field | Targets | Predictions |
| :--- | :--- | :--- | :--- |
| a | shared_old_labels_old_predictions | Old | Old |
| b | shared_old_labels_new_predictions | Old | New |
| c | shared_new_labels_old_predictions | New | Old |
| d | shared_new_labels_new_predictions | New | New |

Let u = L(O) with old targets and predictions, and v = L(N) with new targets and predictions. The four components are:

```text
Old population to shared cases:    a − u
Prediction changes on shared:     ((b − a) + (d − c)) / 2
Label changes on shared:          ((c − a) + (d − b)) / 2
Shared cases to new population:    v − d
```

Their sum is `v − u`. The two middle terms sum to `d − a` because their cross terms cancel. The outer terms complete the telescoping identity. Values can be positive or negative; negative means a lower loss.

The two middle terms average two paths: update predictions then targets, and update targets then predictions. This is the symmetric allocation for two factors, often expressed using the Shapley value. It shares any interaction equally. It is an allocation convention, not evidence that a target intervention or a model change caused the corresponding amount.

For RMSE the full square root is recomputed for each counterfactual. Components are in RMSE units; they are not averages of per row absolute errors. For MSE and Brier the full mean squared loss is recomputed. Brier here is binary squared probability error without a factor of two.

`old_population_to_shared` measures the change when removing old only rows, holding all surviving old values fixed. `shared_to_new_population` measures the change when adding new only rows, holding the shared new values fixed. These terms depend on the overlap reference. They do not identify the performance of either model on cases for which its prediction was never supplied.

Floating point calculations are checked for reconciliation using relative tolerance 1e-9 and absolute tolerance 1e-10. Intermediate nonfinite loss is rejected rather than silently serialized as infinity. Very large values should be rescaled to meaningful units. The API requires finite numbers and does not silently drop rows.

## Practical interpretation

A prediction term of −2 MAE units means changing predictions received that allocation on the shared cases under the symmetric convention. It does not establish that the new model will improve by two units on a future population.

A population term of −2 can occur when hard cases disappear from the benchmark. It may also occur for legitimate sampling reasons. Inspect the case selection process before interpreting that number.

The method provides no confidence interval, significance claim, causal identification or adjustment for dependence between repeated cases. Future inference would need an explicit sampling design, often including clustering by entity or time.
