# ScoreDelta

### A better score deserves a better explanation.

Your evaluation loss dropped. Did the predictions improve, did someone revise the labels, or did the difficult cases disappear?

ScoreDelta compares two CSV snapshots and turns that question into a local, shareable report. It reconciles the full score change into four accounting components, so you can see what a single metric hides.

[Try it](#try-it-in-a-minute) · [Your data](#bring-your-own-snapshots) · [The math](docs/method.md) · [Limits](#read-this-before-making-a-model-claim)

![Synthetic ScoreDelta report](docs/screenshots/report.png)

*The screenshot uses invented examples. It does not represent real model performance.*

## The mystery: 6 became 1

The included demo reports a five point improvement in mean absolute error. Here is where it comes from:

| Accounting component | Change in MAE |
| :--- | ---: |
| Restrict old snapshot to shared cases | −2.000000 |
| Prediction changes on shared cases | −2.000000 |
| Label revisions on shared cases | −0.666667 |
| Expand shared cases to new snapshot | −0.333333 |
| **Total** | **−5.000000** |

Only two points are assigned to changed predictions on the shared cases. Calling the whole five points a model improvement would miss the changed benchmark.

## Try it in a minute

Python 3.10 or newer. No runtime dependencies, API keys, accounts or data uploads.

Clone the repository, then install and try the demo:

```bash
git clone https://github.com/waleedsid/ScoreDelta.git
cd ScoreDelta
python -m pip install .
scoredelta demo
```

Open `scoredelta-demo/report.html` in your browser. The folder also contains both synthetic CSV snapshots and the machine readable JSON report. Running `python -m scoredelta demo` directly from the source checkout works without installation.

## Bring your own snapshots

Export one row per evaluation case, with a stable identifier, observed target and prediction:

```csv
case_id,actual,prediction
order_001,10,14
order_002,20,24
```

Create an old and a new file, then compare them:

```bash
scoredelta compare old.csv new.csv --metric mae --output comparison.html --json comparison.json
```

Custom column names work too:

```bash
scoredelta compare before.csv after.csv --id sample --target observed --prediction estimate --metric rmse
```

| Metric | What to pass | Units |
| :--- | :--- | :--- |
| `mae` | Numeric targets and predictions | Target units |
| `mse` | Numeric targets and predictions | Squared target units |
| `rmse` | Numeric targets and predictions | Target units |
| `brier` | Binary targets 0 or 1, probabilities in [0, 1] | Squared probability error |

All four are losses: lower is better. Each snapshot is scored on its own rows, with equal weight per row. Repeated entities must have unique case IDs, such as an entity and prediction timestamp combined. This release does not accept sample weights, multiclass scores or ranking metrics.

For a second synthetic example with unchanged labels and cases, run:

```bash
scoredelta compare examples/binary_old.csv examples/binary_new.csv --metric brier --output binary-report.html
```

The Brier loss falls from 0.146667 to 0.0366667. All of the −0.11 change is allocated to predictions, because this example keeps the evaluation labels and membership fixed.

IDs are matched as exact strings. `001` differs from `1`, and surrounding spaces are preserved. Duplicate IDs, blank IDs, nonfinite numbers, malformed records and snapshots without any shared IDs are rejected. Files must be UTF8 CSV; a byte order mark is accepted. Extra columns are ignored. The default row limit is one million per file; `--max-rows` changes it. Both snapshots and their shared ID sets are held in memory, so large inputs require available RAM. No large scale throughput benchmark is claimed.

## A guard for your evaluation pipeline

```bash
scoredelta compare old.csv new.csv --fail-on-confounding --output review.html --json review.json
```

| Exit code | Meaning |
| :--- | :--- |
| `0` | Comparison succeeded and any requested guard passed |
| `1` | Requested guard found revised labels, added cases or removed cases; reports were written |
| `2` | Invalid input, unsupported comparison or file operation failed |

The guard checks whether the benchmark changed, not whether the model improved. Prediction changes alone pass even if loss gets worse. Without the flag, a valid comparison exits zero even when labels or membership changed.

Existing output files are protected unless you provide `--force`. An output cannot replace an input, even with that flag. Files are written through temporary files followed by replacement. Each file is replaced atomically; multiple output files are not a single transaction. Check the process exit code before consuming results. Concurrent writers to the same destination are not supported.

## Python API

```python
from scoredelta import compare, read_snapshot

old = read_snapshot("old.csv")
new = read_snapshot("new.csv")
result = compare(old, new, metric="mae")
print(result["components"])
```

The API also accepts dictionaries mapping string IDs to `(actual, prediction)` pairs. JSON uses `schema_version: 1` and includes case counts, four shared population counterfactual scores, component values and interpretation notes. [The method guide](docs/method.md) explains those fields and the arithmetic.

## Local by design

The comparison and report make no network requests. Reports contain aggregate values and counts by default, with no paths, case IDs, targets or predictions. Optional `--include-ids --evidence-limit 10` adds bounded ID examples for each change category. IDs are escaped in HTML, but can still be sensitive. Aggregate results can also disclose information, especially for tiny groups. Review any output before sharing it.

## Read this before making a model claim

The decomposition is an accounting identity, not a causal effect estimate or a significance test. Prediction changes may come from features, preprocessing or postprocessing as well as model changes. The tool cannot tell which caused them.

You must ensure the IDs refer to the same cases, targets retain the same meaning and units, and each target remains comparable across snapshots. A changed target definition makes a neat reconciliation scientifically misleading. The overlap may be unrepresentative of either full population. Small overlap deserves particular caution.

The two label and prediction terms average both update orders. Population terms use the overlap as their reference. Other references can produce different allocations. The method does not establish freedom from leakage, fairness, calibration or future production performance. There are no uncertainty intervals in this release.

## Open the engine

```bash
python -m unittest discover -s tests -v
python -m scoredelta demo --directory reports/demo --force
```

Tests cover known decompositions, randomized reconciliation and reversal checks, all four metrics, label and population changes, hostile HTML evidence, CSV validation, output protection and CLI exit behavior. CI runs tests and the installed command on Linux and Windows with Python 3.10 and 3.12. CI status is determined by actual workflow runs; the configuration alone is not evidence of passing.

The implementation uses Python's standard library. The two factor symmetric allocation follows established order averaging ideas; this project does not claim to invent attribution mathematics or to be the first tool addressing score comparisons.

MIT licensed. Contributions with reproducible examples and tests are welcome. A useful issue includes small synthetic snapshots, the command you ran and the expected accounting result. Please do not upload private evaluation data.
