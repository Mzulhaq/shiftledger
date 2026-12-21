"""Original synthetic observations. No downloaded data or private records."""

import argparse
import json
import random
from pathlib import Path
from statistics import fmean

from shiftledger.evaluation import calibrate

DATA = Path(__file__).resolve().parents[1] / "data"


def observations(seed, count=128):
    rng = random.Random(seed)
    rows = []
    for _ in range(count):
        x = rng.gauss(50, 10)
        rows.append({"x": round(x, 3), "y": round(2 * x + rng.gauss(0, 2), 3)})
    return rows


def fixtures():
    baseline = {"name": "synthetic-v1", "rows": observations(100, 256)}
    calibration = [
        {"id": f"cal-{seed}", "seed": seed, "rows": observations(seed)} for seed in range(200, 220)
    ]
    # Intentionally completed before held-out data is even generated.
    baseline["thresholds"] = calibrate(baseline, calibration)
    cases = []
    for seed in range(1000, 1012):
        rows = observations(seed)
        means = {key: fmean(row[key] for row in rows) for key in ("x", "y")}
        variants = {
            "nominal": rows,
            "location": [{"x": round(r["x"] + 25, 3), "y": round(r["y"] + 50, 3)} for r in rows],
            "spread": [
                {key: round(means[key] + 2.5 * (r[key] - means[key]), 3) for key in means}
                for r in rows
            ],
            "missing": [
                {"x": None if i % 3 == 0 else r["x"], "y": None if i % 4 == 0 else r["y"]}
                for i, r in enumerate(rows)
            ],
            "dependence": [
                {"x": x, "y": y}
                for x, y in zip(
                    sorted(r["x"] for r in rows),
                    sorted((r["y"] for r in rows), reverse=True),
                    strict=True,
                )
            ],
        }
        for family, window in variants.items():
            cases.append(
                {
                    "id": f"{seed}-{family}",
                    "family": family,
                    "seed": seed,
                    "shifted": family != "nominal",
                    "rows": window,
                }
            )
    return {"reference.json": baseline, "calibration.json": calibration, "evaluation.json": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = fixtures()
    if args.check:
        for name, value in generated.items():
            if json.loads((DATA / name).read_text(encoding="utf-8")) != value:
                raise SystemExit(f"Fixture mismatch: {name}")
        print("All three frozen fixture files reproduce exactly")
    else:
        DATA.mkdir(exist_ok=True)
        for name, value in generated.items():
            (DATA / name).write_text(
                json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
        print("Generated reference, calibration and held-out fixtures")


if __name__ == "__main__":
    main()
