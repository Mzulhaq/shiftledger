# ShiftLedger implementation plan

**Goal:** A reproducible numeric-data monitor with durable version/report lineage.
**Architecture:** Pure validation/statistics core; file-backed immutable SQLite store; FastAPI and CLI adapters; separate fixture/evaluation/demo scripts.
**Stack:** Python 3.11/3.13, FastAPI, SQLite, pytest, Ruff, Docker and Actions.
**Spec:** [design.md](design.md). User delegated implementation and incremental publishing.

Global constraints: 1 MiB input, 20–1,000 rows, 1–8 identical features, ±1,000,000 finite numeric values/null, minimum 20 observed reference/window values for numeric comparison. Preserve fixed version thresholds, strict alert boundaries, no raw window persistence and no p-value/model-degradation claims.

Review focus: tied ECDF samples, threshold equality, all-missing windows, concurrent duplicate version registration, rollback when report storage fails, test-set leakage during calibration, and implied multivariate/model claims.

## 1. Pure contract and runnable comparison

Files: core.py, cli.py, tests/test_core.py, package/locks/CI, examples and README.
Interfaces: parse_json(bytes)->object; reference(payload)->normalized dict; compare(reference, rows)->report dict; ks_distance(observed_a, observed_b)->float.
- [x] Write failing tests for hand-computed KS cases/ties/symmetry, equal threshold, missingness-only alerts, numeric insufficiency, contract boundaries and redacted CLI errors.
- [x] Implement strict bounded parsing, numeric comparisons and `shiftledger compare reference.json window.json`; validate known example outputs.
- [x] Run suite/Ruff/setup/CLI; scan, verify identity, create repository and push foundation. Record CI.

## 2. Persistence and HTTP

Files: store.py, api.py, expanded cli.py, tests/test_store.py/test_api.py.
Interfaces: Database.initialize/register/get_reference/create_report/get_report/metrics; create_app(db).
- [x] Test immutable names/UUID references, restart persistence, independent-connection conflict, actual SQLite abort rollback, malformed/oversized HTTP and sanitized database failures.
- [x] Implement CLI register/analyze/report/serve and bounded streamed HTTP POST. Persist exact reference provenance with each complete report.
- [x] Validate real CLI/HTTP integration; scan, push and record CI.

## 3. Calibration and evaluation

Files: scripts/generate_fixtures.py, scripts/evaluate.py, data/reference.json/calibration.json/evaluation.json/results.json, tests/test_evaluation.py, docs/evaluation.md.
- [x] Build fixed separate-seed reference/calibration/held-out fixtures with paired nominal/location/spread/missing/dependence scenarios.
- [x] Freeze thresholds from nominal calibration only; evaluate both methods without tuning on outcomes. Validate exact counts, reproducibility and known dependence limitation.
- [x] Independent review, failing regressions for material findings, full checks, scan/push/CI.

## 4. Demo and distribution

Files: scripts/demo.py, tests/test_demo.py, Dockerfile/MANIFEST, docs/interview-guide.md/validation.md and README.
- [x] Real HTTP demo over a temporary DB proves version registration/report persistence, valid/alert/insufficient/error paths and cleanup.
- [x] Build/install clean wheel; run documented setup/demo/evaluation; test nonroot container in CI; finish walkthrough, limits, exercise and two AI-disclosed resume drafts.
- [x] Review, validate, scan/push; wait for complete implementation CI.

## 5. Final evidence

Document actual remote outcomes, push evidence, verify exact final CI and local/remote commit match with a clean tree, then complete the local portfolio ledger. The final commit and post-push result are recorded there and in public Actions history.
