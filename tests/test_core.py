import json
import subprocess
import sys

import pytest

from shiftledger.core import ContractError, compare, ks_distance, parse_json, reference


def ref(values=None, **extra):
    values = list(range(20)) if values is None else values
    return reference({"name": "example-v1", "rows": [{"x": x} for x in values], **extra})


@pytest.mark.parametrize(
    "a,b,distance",
    [
        ([0, 0, 1, 1], [0, 1, 1, 2], 0.25),
        ([0, 0], [1, 1], 1),
        ([3, 1, 2], [1, 2, 3], 0),
        ([0, 0, 1], [0, 1], 1 / 6),
    ],
)
def test_hand_computed_ks_ties_and_symmetry(a, b, distance):
    assert ks_distance(a, b) == pytest.approx(distance)
    assert ks_distance(b, a) == pytest.approx(distance)


def test_identical_window_and_location_shift():
    baseline = ref()
    same = compare(baseline, baseline["rows"])
    assert same["status"] == "ok" and same["complete"] and not same["baseline_alert"]
    moved = compare(baseline, [{"x": x + 100} for x in range(20)])
    assert moved["status"] == "alert" and moved["features"]["x"]["ks"] == 1
    assert moved["baseline_alert"]


def test_spread_shift_with_unchanged_mean_exposes_baseline_limit():
    report = compare(ref([0] * 20), [{"x": x} for x in [-10] * 10 + [10] * 10])
    assert report["features"]["x"]["ks"] == 0.5
    assert report["status"] == "alert" and not report["baseline_alert"]


def test_exact_ks_threshold_does_not_alert_and_baseline_is_separate():
    report = compare(ref([0] * 20), [{"x": x} for x in [0] * 16 + [1] * 4])
    assert report["features"]["x"]["ks"] == 0.2
    assert report["status"] == "ok" and report["baseline_alert"]


def test_missingness_threshold_and_insufficient_values_are_distinct():
    report = compare(ref([0] * 40), [{"x": x} for x in [0] * 36 + [None] * 4])
    assert report["features"]["x"]["missing_delta"] == 0.1
    assert report["status"] == "ok"
    sparse = compare(ref(), [{"x": None}] * 20)
    assert sparse["status"] == "alert" and not sparse["complete"]
    assert sparse["features"]["x"]["ks"] is None
    assert sparse["features"]["x"]["mean_shift"] is None
    assert not sparse["baseline_alert"]
    insufficient = compare(ref([0] * 20 + [None] * 20), [{"x": x} for x in [0] * 10 + [None] * 10])
    assert insufficient["status"] == "insufficient" and not insufficient["complete"]


@pytest.mark.parametrize(
    "value", [True, "1", float("nan"), float("inf"), 1_000_001, -1_000_001, {}]
)
def test_invalid_numeric_values_are_rejected(value):
    with pytest.raises(ContractError):
        ref([value] * 20)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [{"x": 1}] * 19,
        [{"x": 1}] * 1001,
        [{"x": None}] * 20,
        [{"X": 1}] * 20,
        [{"x": 1}, {"y": 1}] * 10,
        [{str(i): i for i in range(9)}] * 20,
    ],
)
def test_bad_reference_shapes(rows):
    with pytest.raises(ContractError):
        reference({"name": "v1", "rows": rows})


@pytest.mark.parametrize(
    "thresholds",
    [
        {"ks": 0.2},
        {"ks": True, "missing": 0.1, "mean": 1},
        {"ks": 1.1, "missing": 0.1, "mean": 1},
        {"ks": 0.2, "missing": 0.1, "mean": float("nan")},
        {"ks": 0.2, "missing": 0.1, "mean": 1, "extra": 1},
    ],
)
def test_invalid_thresholds(thresholds):
    with pytest.raises(ContractError):
        ref(thresholds=thresholds)


def test_feature_schema_cannot_change_between_reference_and_window():
    with pytest.raises(ContractError):
        compare(ref(), [{"y": 1}] * 20)


@pytest.mark.parametrize("data", [b'{"a":1,"a":2}', b"NaN", b"Infinity", b"\xff", b"{"])
def test_strict_json(data):
    with pytest.raises(ContractError) as exc:
        parse_json(data)
    assert exc.value.code == "invalid_json"


def test_body_limit_and_valid_json():
    assert parse_json(b'{"a":null}') == {"a": None}
    with pytest.raises(ContractError) as exc:
        parse_json(b" " * (1_048_576 + 1))
    assert exc.value.status == 413


def test_cli_compare_and_redacted_bad_path(tmp_path):
    reference_file, window_file = tmp_path / "ref.json", tmp_path / "window.json"
    reference_file.write_text(json.dumps(ref()))
    window_file.write_text(json.dumps({"rows": [{"x": x} for x in range(20)]}))
    result = subprocess.run(
        [sys.executable, "-m", "shiftledger.cli", "compare", str(reference_file), str(window_file)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0 and json.loads(result.stdout)["status"] == "ok"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "shiftledger.cli",
            "compare",
            str(tmp_path / "private-name.json"),
            str(window_file),
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 1 and "private-name" not in result.stderr
    assert json.loads(result.stderr)["error"] == "file_or_configuration_error"
