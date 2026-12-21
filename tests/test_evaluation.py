import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from statistics import correlation

import pytest

from shiftledger.evaluation import calibrate, confusion, evaluate


def test_confusion_counts_and_zero_denominators():
    assert confusion([False, False, True, True], [False, True, True, False]) == {
        "tp": 1,
        "tn": 1,
        "fp": 1,
        "fn": 1,
        "precision": 0.5,
        "recall": 0.5,
        "false_positive_rate": 0.5,
    }
    assert confusion([False], [False]) == {
        "tp": 0,
        "tn": 1,
        "fp": 0,
        "fn": 0,
        "precision": None,
        "recall": None,
        "false_positive_rate": 0,
    }
    with pytest.raises(ValueError):
        confusion([True], [])


def test_calibration_uses_nominal_windows_and_preserves_input():
    ref = {"name": "unit-v1", "rows": [{"x": 0}] * 20}
    original = deepcopy(ref)
    thresholds = calibrate(ref, [{"rows": [{"x": 0}] * 20}])
    assert thresholds == {"ks": 0.02, "missing": 0.05, "mean": 0.1}
    assert ref == original


def test_known_spread_and_missingness_cases_compare_against_mean_only():
    ref = {"name": "unit-v1", "rows": [{"x": 0}] * 20}
    cases = [
        {"id": "nominal", "family": "nominal", "shifted": False, "rows": [{"x": 0}] * 20},
        {
            "id": "spread",
            "family": "spread",
            "shifted": True,
            "rows": [{"x": -10}] * 10 + [{"x": 10}] * 10,
        },
        {"id": "missing", "family": "missing", "shifted": True, "rows": [{"x": None}] * 20},
    ]
    result = evaluate(ref, cases)
    assert result["methods"]["ks_missing"]["tp"] == 2
    assert result["methods"]["mean_only"]["fn"] == 2
    assert result["methods"]["ks_missing"]["fp"] == 0
    assert result["cases"][2]["complete"] is False


def test_frozen_fixture_split_and_dependence_only_invariant():
    data = Path(__file__).resolve().parents[1] / "data"
    calibration = json.loads((data / "calibration.json").read_text())
    cases = json.loads((data / "evaluation.json").read_text())
    assert len(calibration) == 20 and len(cases) == 60
    assert {w["seed"] for w in calibration}.isdisjoint({w["seed"] for w in cases})
    for case in cases:
        if case["family"] != "dependence":
            continue
        nominal = next(c for c in cases if c["seed"] == case["seed"] and c["family"] == "nominal")
        for key in ("x", "y"):
            assert sorted(r[key] for r in case["rows"]) == sorted(r[key] for r in nominal["rows"])

        def corr(rows):
            return correlation([r["x"] for r in rows], [r["y"] for r in rows])

        assert corr(nominal["rows"]) > 0.95 and corr(case["rows"]) < -0.95


@pytest.mark.parametrize("script", ["generate_fixtures.py", "evaluate.py"])
def test_recorded_fixtures_and_results_reproduce(script):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "scripts" / script), "--check"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
