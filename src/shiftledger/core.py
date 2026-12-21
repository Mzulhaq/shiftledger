"""Bounded numeric contracts and descriptive two-sample statistics (no p-values)."""

import json
import math
import re
from statistics import fmean, pstdev

MAX_BYTES = 1_048_576
DEFAULT_THRESHOLDS = {"ks": 0.2, "missing": 0.1, "mean": 1.0}


class ContractError(Exception):
    def __init__(self, code="invalid_input", status=422):
        self.code, self.status = code, status
        super().__init__(code)


def parse_json(data: bytes):
    if len(data) > MAX_BYTES:
        raise ContractError("body_too_large", 413)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    def constant(_):
        raise ValueError("nonfinite")

    def number(value):
        result = float(value)
        if not math.isfinite(result):
            raise ValueError("nonfinite")
        return result

    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=pairs,
            parse_constant=constant,
            parse_float=number,
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ContractError("invalid_json", 400) from exc


def numeric(value, limit=1_000_000):
    return type(value) in (int, float) and -limit <= value <= limit and math.isfinite(value)


def validate_rows(rows, schema=None):
    if not isinstance(rows, list) or not 20 <= len(rows) <= 1000:
        raise ContractError("invalid_rows")
    first = rows[0]
    if not isinstance(first, dict) or not 1 <= len(first) <= 8:
        raise ContractError("invalid_rows")
    keys = sorted(first)
    if any(not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", key) for key in keys):
        raise ContractError("invalid_features")
    if schema is not None and keys != sorted(schema):
        raise ContractError("schema_mismatch")
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(keys):
            raise ContractError("schema_mismatch")
        if any(value is not None and not numeric(value) for value in row.values()):
            raise ContractError("invalid_number")
    return keys


def reference(payload):
    if not isinstance(payload, dict) or set(payload) not in (
        {"name", "rows"},
        {"name", "rows", "thresholds"},
    ):
        raise ContractError("invalid_reference")
    name = payload["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise ContractError("invalid_name")
    keys = validate_rows(payload["rows"])
    if any(sum(row[key] is not None for row in payload["rows"]) < 20 for key in keys):
        raise ContractError("insufficient_reference")
    thresholds = payload.get("thresholds", DEFAULT_THRESHOLDS)
    if not isinstance(thresholds, dict) or set(thresholds) != set(DEFAULT_THRESHOLDS):
        raise ContractError("invalid_thresholds")
    for key, value in thresholds.items():
        if not numeric(value, 100 if key == "mean" else 1) or value < 0:
            raise ContractError("invalid_thresholds")
    return {"name": name, "rows": payload["rows"], "thresholds": dict(thresholds)}


def ks_distance(a, b):
    """Maximum ECDF distance, grouping ties and using integer count products."""
    if not a or not b:
        raise ValueError("empty sample")
    a, b = sorted(a), sorted(b)
    i = j = largest = 0
    while i < len(a) or j < len(b):
        value = min(a[i] if i < len(a) else math.inf, b[j] if j < len(b) else math.inf)
        while i < len(a) and a[i] == value:
            i += 1
        while j < len(b) and b[j] == value:
            j += 1
        largest = max(largest, abs(i * len(b) - j * len(a)))
    return largest / (len(a) * len(b))


def compare(baseline, rows):
    baseline = reference(baseline)
    keys = validate_rows(rows, baseline["rows"][0])
    thresholds = baseline["thresholds"]
    features = {}
    for key in keys:
        a = [row[key] for row in baseline["rows"] if row[key] is not None]
        b = [row[key] for row in rows if row[key] is not None]
        n, m = len(baseline["rows"]), len(rows)
        missing = abs((n - len(a)) * m - (m - len(b)) * n) / (n * m)
        sufficient = len(b) >= 20
        ks = ks_distance(a, b) if sufficient else None
        mean = abs(fmean(b) - fmean(a)) / max(pstdev(a), 1e-9) if sufficient else None
        features[key] = {
            "reference_observed": len(a),
            "window_observed": len(b),
            "reference_missing_rate": (n - len(a)) / n,
            "window_missing_rate": (m - len(b)) / m,
            "missing_delta": missing,
            "ks": ks,
            "mean_shift": mean,
            "numeric_status": "ok" if sufficient else "insufficient",
            "ks_alert": sufficient and ks > thresholds["ks"],
            "missing_alert": missing > thresholds["missing"],
            "mean_alert": sufficient and mean > thresholds["mean"],
        }
    complete = all(f["numeric_status"] == "ok" for f in features.values())
    alert = any(f["ks_alert"] or f["missing_alert"] for f in features.values())
    return {
        "reference_name": baseline["name"],
        "reference_rows": len(baseline["rows"]),
        "window_rows": len(rows),
        "thresholds": thresholds,
        "features": features,
        "status": "alert" if alert else "ok" if complete else "insufficient",
        "complete": complete,
        "baseline_alert": any(f["mean_alert"] for f in features.values()),
    }
