"""Exact accounting on matched cases; no causal or significance claims."""
import csv
import math
from pathlib import Path

METRICS = ("mae", "mse", "rmse", "brier")


class SnapshotError(ValueError):
    """An input cannot support a valid snapshot comparison."""


def read_snapshot(path, *, id_column="case_id", target_column="actual",
                  prediction_column="prediction", max_rows=1_000_000):
    columns = (id_column, target_column, prediction_column)
    if len(set(columns)) != 3:
        raise SnapshotError("ID, target and prediction columns must be distinct.")
    if max_rows < 1:
        raise SnapshotError("The row limit must be positive.")
    records = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        if not header or len(set(header)) != len(header) or any(not h.strip() for h in header):
            raise SnapshotError("Expected unique, nonblank CSV headers.")
        if not set(columns).issubset(header):
            raise SnapshotError("A configured required column is missing.")
        for position, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise SnapshotError(f"Ragged CSV record near line {position}.")
            key = row[id_column]
            if not key.strip():
                raise SnapshotError(f"Blank case ID near line {position}.")
            if key in records:
                raise SnapshotError(f"Duplicate case ID near line {position}; IDs must be unique.")
            try:
                values = (float(row[target_column]), float(row[prediction_column]))
            except (ValueError, TypeError):
                raise SnapshotError(f"Nonnumeric target or prediction near line {position}.") from None
            if not all(math.isfinite(v) for v in values):
                raise SnapshotError(f"Nonfinite target or prediction near line {position}.")
            records[key] = values
            if len(records) > max_rows:
                raise SnapshotError("Input exceeds the configured row limit.")
    if not records:
        raise SnapshotError("Snapshots must contain at least one case.")
    return records


def _validate(records, metric):
    if not records:
        raise SnapshotError("Snapshots must be nonempty.")
    for key, pair in records.items():
        if not isinstance(key, str) or not key.strip():
            raise SnapshotError("Case IDs must be nonblank strings.")
        if not isinstance(pair, (tuple, list)) or len(pair) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in pair):
            raise SnapshotError("Each case needs a finite numeric (target, prediction) pair.")
        if metric == "brier" and (pair[0] not in (0, 1) or not 0 <= pair[1] <= 1):
            raise SnapshotError("Brier requires binary 0/1 targets and probabilities from 0 to 1.")


def _score(pairs, metric):
    errors = [abs(y-p) for y, p in pairs]
    if not errors or not all(math.isfinite(e) for e in errors):
        raise SnapshotError("Empty or numerically overflowing error vector.")
    largest = max(errors)
    if largest == 0:
        return 0.0
    scaled = math.fsum((e/largest)**2 for e in errors)/len(errors)
    if metric == "mae":
        value = math.fsum(e/len(errors) for e in errors)
    elif metric == "rmse":
        value = largest*math.sqrt(scaled)
    else:
        value = largest*(largest*scaled)
    if not math.isfinite(value):
        raise SnapshotError("Metric exceeds floating point range; rescale the input units.")
    return value


def compare(old, new, *, metric="mae", include_ids=False, evidence_limit=20):
    """Compare mappings of stable IDs to (target, prediction) numeric pairs.

    All metrics are losses: a negative delta means a lower reported loss.
    IDs are exact strings, without trimming or numeric coercion.
    """
    if metric not in METRICS:
        raise SnapshotError("Unsupported metric.")
    if evidence_limit < 0:
        raise SnapshotError("Evidence limit must be nonnegative.")
    _validate(old, metric)
    _validate(new, metric)
    common = sorted(old.keys() & new.keys())
    if not common:
        raise SnapshotError("No shared case IDs; matched-case attribution is unavailable.")
    changed_labels = [k for k in common if old[k][0] != new[k][0]]
    changed_predictions = [k for k in common if old[k][1] != new[k][1]]
    m00 = _score([old[k] for k in common], metric)
    m01 = _score([(old[k][0], new[k][1]) for k in common], metric)
    m10 = _score([(new[k][0], old[k][1]) for k in common], metric)
    m11 = _score([new[k] for k in common], metric)
    before, after = _score(list(old.values()), metric), _score(list(new.values()), metric)
    components = {
        "old_population_to_shared": m00-before,
        "prediction_changes_on_shared": .5*(m01-m00)+.5*(m11-m10),
        "label_changes_on_shared": .5*(m10-m00)+.5*(m11-m01),
        "shared_to_new_population": after-m11,
    }
    delta = after-before
    reconciled = math.fsum(v/4 for v in components.values())*4
    if not math.isclose(reconciled, delta, rel_tol=1e-9, abs_tol=1e-10):
        raise SnapshotError("Numerical reconciliation failed; rescale input units.")
    result = {
        "schema_version": 1, "metric": metric, "direction": "lower_is_better",
        "counts": {"old": len(old), "new": len(new), "shared": len(common),
                   "removed": len(old)-len(common), "added": len(new)-len(common),
                   "revised_labels_on_shared": len(changed_labels),
                   "changed_predictions_on_shared": len(changed_predictions)},
        "scores": {"old_full": before, "new_full": after, "delta": delta,
                   "shared_old_labels_old_predictions": m00,
                   "shared_old_labels_new_predictions": m01,
                   "shared_new_labels_old_predictions": m10,
                   "shared_new_labels_new_predictions": m11},
        "components": components, "reconciled_delta": reconciled,
        "interpretation": [
            "Accounting decomposition, not causal attribution or a significance test.",
            "Prediction and label terms average both change orders on shared IDs.",
            "Population terms use shared cases as the reference; another reference can allocate them differently.",
            "Stable IDs, comparable units and target meaning are supplied by the caller, not verified here.",
            "A clean comparison does not prove absence of training leakage or correctness of labels.",
        ],
        "case_ids_included": bool(include_ids),
    }
    if include_ids:
        result["evidence"] = {name: {"ids": ids[:evidence_limit], "total": len(ids)}
                              for name, ids in [
                                  ("removed", sorted(old.keys()-new.keys())),
                                  ("added", sorted(new.keys()-old.keys())),
                                  ("revised_labels", changed_labels),
                                  ("changed_predictions", changed_predictions)]}
    return result
