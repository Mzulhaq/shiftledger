# Fixed synthetic evaluation

This evaluates detection of deliberately injected **input shifts**, not prediction accuracy, downstream model harm or production performance. There is no trained model. The standard-library detector calculates descriptive empirical two-sample KS distance plus absolute missing-rate change, and compares them with operational thresholds. No p-values or significance claim are made.

## Reproduce

After the README setup, run:

```bash
python scripts/generate_fixtures.py --check
python scripts/evaluate.py --check
```

These commands read and verify the checked-in fixtures/results. `python scripts/generate_fixtures.py` regenerates the three input files; `python scripts/evaluate.py --write` explicitly replaces recorded results after an intentional experiment change. Never rewrite results merely to make a failed verification pass.

## Protocol fixed before evaluating

The generator creates original synthetic data with `random.Random`: x is Gaussian with mean 50 and standard deviation 10; y is 2x plus independent Gaussian noise with standard deviation 2. Values are rounded to three decimal places. These feature names are arbitrary and have no domain/medical interpretation. Seed 100 supplies the 256-row reference. Seeds 200–219 supply 20 nominal calibration windows of 128 rows each. Seeds 1000–1011 supply twelve held-out base windows, each transformed into five paired scenarios (60 windows total).

Before generating any held-out windows, calibrate one shared cutoff per metric using the maximum nominal calibration score across both features plus a predeclared margin: 0.02 for KS, 0.05 for missingness and 0.1 for standardized mean shift. Clamp to the allowed metric threshold range. Freeze that policy inside `data/reference.json`. This conservative maximum-plus-margin rule is simple and explainable, but is not a statistically calibrated false-alarm guarantee. Both methods receive the same reference, calibration windows, held-out windows and labels. Evaluation never changes thresholds.

Actual thresholds: KS **0.16453125**, missingness **0.05**, mean baseline **0.311888664860** (display rounded). The detector alerts if any feature exceeds KS or missingness cutoff. The mean-only baseline alerts if any absolute mean shift divided by max(reference population standard deviation, 1e-9) exceeds its cutoff. Each method uses its own calibration score scale; this is a transparent comparison, not an optimized baseline study.

## Observed results

Recorded on December 21, 2026 with Python 3.11; checked against `data/results.json`.

| Held-out family | Windows | KS + missingness alerts | Mean-only alerts |
| --- | ---: | ---: | ---: |
| Nominal | 12 | 0 | 0 |
| Location: x +25, y +50 | 12 | 12 | 12 |
| Spread: 2.5x around each window's mean | 12 | 12 | 0 |
| Missing: every third x / fourth y becomes null | 12 | 12 | 0 |
| Dependence: opposite association, same marginal values | 12 | 0 | 0 |

The 48 shifted windows count as positive labels and the 12 nominal windows as negative labels. KS + missingness: TP 36, TN 12, FP 0, FN 12; precision 1.00, recall 0.75. Mean-only: TP 12, TN 12, FP 0, FN 36; precision 1.00, recall 0.25. Both have 0/12 nominal false alerts in this fixture only. Undefined rates use JSON null; per-case scores and outcomes are retained. Scores are rounded to twelve decimals for stable output **after** decisions are made.

## Error analysis and limits

Every missed KS/missingness case is a dependence-only shift: sorting x ascending and y descending preserves both observed marginal samples but reverses their association. Tests check matching marginal multisets and correlations above 0.95 before and below -0.95 after transformation. A univariate detector cannot observe this change. The mean-only baseline additionally misses all spread and missingness cases here. These failures are retained rather than tuning thresholds on held-out data.

Scenarios sharing a seed are paired transformations, so the 60 windows are not independent draws. The sample is small, shifts are intentionally strong, and the reference/nominal data share a simple Gaussian generator. No confidence interval, broad accuracy claim, multiple-comparison correction, sample-size correction, production latency benchmark or hiring outcome is inferred. Different reference sizes, features, drift magnitudes, correlations or missingness mechanisms can change false alerts and recall. Missingness is compared separately; numeric comparisons require at least 20 observed values and may be incomplete. For a real system, assess domain cost, temporal leakage, representative reference selection, drift magnitude, multivariate changes and downstream labeled outcomes separately.

## Attribution

Data and scenario code were created for this project with substantial AI assistance; no third-party dataset was copied. The statistic follows the established [NIST two-sample KS definition](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/ks2samp.htm). [SciPy's official two-sample documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html) distinguishes the distance statistic from inference; SciPy is not a runtime dependency. Code/data are covered by the repository MIT license.
