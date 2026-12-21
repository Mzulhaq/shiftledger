"""Descriptive evaluation helpers for the project's fixed synthetic experiment."""

from shiftledger.core import compare, reference


def calibrate(baseline, nominal_windows):
    if not nominal_windows:
        raise ValueError("At least one calibration window is required")
    scores = {"ks": [], "missing": [], "mean": []}
    for window in nominal_windows:
        report = compare(baseline, window["rows"])
        if not report["complete"]:
            raise ValueError("Calibration requires complete numeric comparisons")
        for feature in report["features"].values():
            for metric, field in [
                ("ks", "ks"),
                ("missing", "missing_delta"),
                ("mean", "mean_shift"),
            ]:
                scores[metric].append(feature[field])
    # Fixed margins declared before evaluating held-out scenarios; no label fitting.
    return {
        key: min(cap, max(scores[key]) + margin)
        for key, margin, cap in (("ks", 0.02, 1), ("missing", 0.05, 1), ("mean", 0.1, 100))
    }


def confusion(labels, alerts):
    counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    for label, alert in zip(labels, alerts, strict=True):
        counts[("t" if label == alert else "f") + ("p" if alert else "n")] += 1
    tp, tn, fp, fn = (counts[key] for key in ("tp", "tn", "fp", "fn"))
    return {
        **counts,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
    }


def evaluate(baseline, cases):
    baseline = reference(baseline)
    results = []
    for case in cases:
        report = compare(baseline, case["rows"])
        results.append(
            {
                "id": case["id"],
                "family": case["family"],
                "shifted": case["shifted"],
                "ks_missing": report["status"] == "alert",
                "mean_only": report["baseline_alert"],
                "complete": report["complete"],
                "max_ks": max(
                    (f["ks"] for f in report["features"].values() if f["ks"] is not None),
                    default=None,
                ),
                "max_missing_delta": max(f["missing_delta"] for f in report["features"].values()),
                "max_mean_shift": max(
                    (
                        f["mean_shift"]
                        for f in report["features"].values()
                        if f["mean_shift"] is not None
                    ),
                    default=None,
                ),
            }
        )
    methods = {
        name: confusion([r["shifted"] for r in results], [r[name] for r in results])
        for name in ("ks_missing", "mean_only")
    }
    families = {
        family: {
            "cases": sum(r["family"] == family for r in results),
            **{name: sum(r["family"] == family and r[name] for r in results) for name in methods},
        }
        for family in sorted({r["family"] for r in results})
    }
    return {
        "reference_name": baseline["name"],
        "thresholds": baseline["thresholds"],
        "case_count": len(results),
        "methods": methods,
        "families": families,
        "cases": results,
    }


def rounded(value):
    """Stable presentation precision; decisions always use original computed scores."""
    if isinstance(value, float):
        return round(value, 12)
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    return value
