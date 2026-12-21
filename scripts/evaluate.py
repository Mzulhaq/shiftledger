"""Evaluate fixed fixtures; --check verifies the recorded result without rewriting it."""

import argparse
import json
from pathlib import Path

from shiftledger.evaluation import calibrate, evaluate, rounded

DATA = Path(__file__).resolve().parents[1] / "data"


def run():
    baseline = json.loads((DATA / "reference.json").read_text(encoding="utf-8"))
    calibration = json.loads((DATA / "calibration.json").read_text(encoding="utf-8"))
    cases = json.loads((DATA / "evaluation.json").read_text(encoding="utf-8"))
    if baseline["thresholds"] != calibrate(baseline, calibration):
        raise ValueError("Reference thresholds differ from calibration-only policy")
    return rounded({"calibration_windows": len(calibration), **evaluate(baseline, cases)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.check and args.write:
        parser.error("Choose --check or --write")
    result = run()
    if args.check and result != json.loads((DATA / "results.json").read_text(encoding="utf-8")):
        raise SystemExit("Recorded evaluation differs")
    if args.write:
        (DATA / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}, indent=2))


if __name__ == "__main__":
    main()
