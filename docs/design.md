# ShiftLedger design — December 21, 2026

Build a compact statistical input-monitoring service for the Python/backend portfolio. Prior projects cover transactional APIs, queues, retrieval, inference and service resilience. This project adds immutable reference versions, numeric distribution monitoring and reproducible comparative evaluation. It is a local learning tool, not a trained model or proof of model degradation.

## Data and statistical contract

Python 3.11/3.13, FastAPI, standard-library SQLite/statistics, pytest, Ruff and GitHub Actions. No paid service or model download. JSON input is UTF-8, at most 1 MiB, with duplicate keys/nonfinite constants rejected. Reference input contains exactly name, rows and optional thresholds. Name is 1–64 ASCII letters/digits/underscore/hyphen. Rows contain 1–8 feature names matching [a-z][a-z0-9_]{0,31}, 20–1,000 rows, identical feature sets, and finite numbers in ±1,000,000 or null; booleans and unknown fields are invalid. A reference needs at least 20 observed values per feature. An incoming window can have fewer observed values and must report that limitation.

Thresholds are fixed with each reference: ks in [0,1], missing in [0,1], mean in [0,100]. Defaults are 0.2, 0.1 and 1.0, respectively. They are illustrative operational cutoffs, not universal statistical critical values. Alert comparisons are strictly greater than the cutoff; equality does not alert. Partial threshold objects and extra keys are rejected.

JSON fractional values normalize to Python binary64 floats before bounds checks and calculations. Very small values can round to zero and near-boundary decimals can round onto the boundary. Mean and standard-deviation calculations also have ordinary floating-point error. Equality refers to computed values, not arbitrary-precision decimal arithmetic; this tool is unsuitable for exact monetary or scientific-significance decisions.

For each feature, compute the maximum absolute difference between the two empirical CDFs (the established two-sample KS distance). Group ties before comparing and use integer count products to avoid subtractive boundary artifacts. Compare missing-rate changes separately using absolute rate difference. Compute a mean-shift baseline as absolute mean difference divided by max(reference population standard deviation, 1e-9). The scale floor prevents unstable division and is an explicit baseline choice.

KS and mean comparison require at least 20 observed values in the window. If fewer, those metrics are null and numeric_status is insufficient; missingness comparison still runs. A report is alert if any KS/missingness signal fires; otherwise insufficient if any numeric comparison is unavailable; otherwise ok. A separate complete flag records numeric sufficiency. The mean-only baseline has its own alert field and does not participate in the main detector's status. Missingness alone can therefore raise an alert on an incomplete window. No p-values, significance guarantees, multiple-testing correction, multivariate sensitivity, causal claim or automatic retraining.

## Durable API contract

References are registered through a trusted CLI, are immutable and have unique version names and UUIDs. An existing name conflicts rather than overwriting. SQLite stores the normalized reference samples and thresholds; HTTP reads expose metadata and counts, not raw reference samples. Every report explicitly selects a reference UUID, so reference changes cannot silently alter a run. Reports retain computed summaries, reference ID and timestamps, not incoming raw rows. The SQLite file still contains reference data and derived summaries; it needs operator access control.

POST /v1/reports accepts exactly reference_id and rows, creates an immutable report and returns 201. GET /v1/reports/{id} reads it. GET /v1/references/{id} returns reference metadata; GET /health checks connectivity/schema; GET /v1/metrics returns reference/report/status counts. Writes use a short transaction and reports reference an existing version by foreign key. Compute against an immutable loaded version, then insert the whole report atomically. Database failures become a fixed 503; validation errors expose fixed codes, not raw values or paths. Report POST is intentionally not idempotent: retries can create duplicate analytical runs, documented explicitly.

File-backed SQLite, one connection per operation, foreign keys on, explicit transactions, five-second busy timeout, schema version 1. Unknown/unversioned existing application tables fail closed. No deletion/mutation HTTP endpoints, migrations, PostgreSQL implementation or multi-host database claim. CLI binds 127.0.0.1 and disables access logs. No authentication or deployment; request size limits do not cap inbound connections. Retention is manual and there is no scheduler.

Each database operation checks the version and exact application-created table/index definitions, including constraints. Hand-created lookalike schemas are rejected. The file is operator-owned: these checks are compatibility guards, not protection against an operator modifying stored data or changing the schema concurrently with an operation. No tamper-evidence claim is made.

## Evaluation

Check in original synthetic reference, nominal calibration windows and held-out scenario windows, with fixed seeds and rounded numeric values. Use separate seed ranges; evaluation windows are paired transformations, not independent production samples. Freeze thresholds from nominal calibration scores before running evaluation. Compare the KS-plus-missingness detector against the mean-only baseline using identical inputs and frozen thresholds. Report confusion counts, rates and every case outcome; do not tune on held-out outcomes.

Scenarios cover nominal sampling, location shift, spread shift, increased missingness and dependence-only shift preserving marginals. Label injected changes, not actual harm to a model. Dependence-only cases deliberately expose a univariate monitor's blind spot. Document false alerts and missed cases rather than claiming universal detection. All metrics are actual reproducible results. No synthetic result represents production traffic, accuracy of a trained model, or business impact.

## Actual incremental milestones

1. Strict data contract, KS/missingness/mean comparison and runnable file CLI, tests and minimal CI; validate, scan and publish.
2. Immutable references, persisted reports, HTTP/CLI integration, transaction/error/concurrency tests; validate and push.
3. Frozen synthetic calibration/evaluation, baseline comparison and error analysis; independent review and corrections; validate and push.
4. Real HTTP demo, packaging/container CI, setup/tradeoffs, interview guide, exercise and honest resume drafts; validate and push.
5. Record verified remote evidence, push final documentation, verify exact final commit/CI and complete the local ledger.

Keep each pushed scope runnable and marked in progress until verified. Record actual push time/scope/commit/evidence in the local ledger. User has authorized continuous execution and public repository creation. Substantial AI assistance is disclosed; no fabricated timestamps or unaided-authorship claim.
