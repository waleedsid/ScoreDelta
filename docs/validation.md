# Validation record

Local verification on December 1, 2026, Windows with the bundled Python 3.12 runtime. This record describes executed checks, not hosted CI results.

## Tests

`python -m unittest discover -s tests -v` ran 30 tests: 29 passed and one skipped because the local filesystem environment did not permit the hard link setup. That test remains in the suite for environments with hard link support. The skipped case is not reported as passed.

Coverage includes independently specified MAE, MSE, RMSE and binary Brier values, prediction only and label only changes, changing membership, 120 seeded randomized comparisons across four metrics, component reversal and reconciliation, rejection of malformed CSV, exact string IDs, nonfinite input rejection, extreme finite arithmetic, escaped HTML evidence, protected input files and command exit behavior.

An initial demo run exposed a Windows console encoding failure in a Unicode arrow. The console output now uses ASCII, and a cp1252 regression test passes. A second numerical check exposed potential overflow in an intermediate sum of large finite differences. Scaling each difference before addition avoids that overflow; a 1e308 MAE regression test passes.

## Reproduced examples

```bash
python -m scoredelta demo --directory reports/demo --force
python -m scoredelta compare examples/binary_old.csv examples/binary_new.csv --metric brier --output reports/local/binary.html --json reports/local/binary.json
```

The synthetic MAE example produces old loss 6, new loss 1 and component sum −5. The four terms are −2, −2, −2/3 and −1/3. The Brier example produces 0.146666667 and 0.036666667, with a prediction component of −0.11 and all other components zero.

The installable wheel was built without runtime dependency installation, installed into a separate directory, and invoked from outside the source checkout. Both `python -m scoredelta` and the installed `scoredelta` console entry point executed successfully. The installed MAE demo and JSON comparison reproduced 6 to 1. Installed RMSE comparison reproduced 6.9282032303 to 1.4142135624. The installed benchmark change guard wrote its report and returned exit code 1. No test or example uses private data.

## Visual and network checks

The generated demo HTML was opened in a fresh headless Chrome context and inspected at widths 1280 and 390 pixels. The desktop chart has readable component labels and values. The phone layout uses the full component table in place of the wide chart. Body width equaled the 390 pixel viewport. Browser request observation recorded only the local HTML file, with no external requests. The screenshot in the README is taken from that actual synthetic report.

## Publication status

Published to [waleedsid/ScoreDelta](https://github.com/waleedsid/ScoreDelta) in implementation commit [85039dd](https://github.com/waleedsid/ScoreDelta/commit/85039dd57e0901943f6e464ea10a2e74cf109a66). All 21 published file hashes independently matched the reviewed local files, with no extra files.

[GitHub Actions run 46749905543](https://github.com/waleedsid/ScoreDelta/actions/runs/46749905543) completed successfully on December 1, 2026. All four jobs passed on Ubuntu and Windows with Python 3.10 and 3.12. Each job passed all 30 tests with no skips, including the hard link protection test that the local filesystem could not run. Each job also installed the package, ran the synthetic demo and verified the installed command and benchmark change guard from a separate temporary directory. These are actual executed hosted checks.

## Limits and learning

All included examples are synthetic. This release is not a production deployment or a large data performance benchmark. It provides no inference, causal identification or uncertainty intervals. Stable case identity and comparable target semantics remain user responsibilities.

Learning takeaway: a metric difference combines measurement changes with prediction changes. Matching cases and explicitly allocating label interactions makes that distinction visible, but does not make it causal.
