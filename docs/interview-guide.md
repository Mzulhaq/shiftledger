# ShiftLedger interview guide

ShiftLedger is a local Python portfolio project for monitoring numeric input distributions. Substantial AI assistance contributed to its design, implementation, tests, documentation and review. Use this guide to reproduce the results, understand the implementation and practice explaining decisions in your own words.

## Architecture walkthrough

1. `src/shiftledger/cli.py` registers a reference from a bounded JSON file. `src/shiftledger/core.py` validates its numeric features, missing values and thresholds. A unique name and generated UUID identify the immutable reference version.
2. `src/shiftledger/api.py` accepts a report request on `POST /v1/reports`. It bounds the streamed request body to 1 MiB, validates its content type and shape, and moves the synchronous computation and database work to a thread pool.
3. `core.py` compares the incoming rows with the selected reference. Each feature receives an empirical two-sample KS distance, absolute missing-rate change and mean-shift score. Thresholds and observation sufficiency determine the returned flags and report status.
4. `src/shiftledger/store.py` reads the frozen reference from SQLite and atomically inserts a report summary with its own UUID, timestamp and reference foreign key. GET endpoints return stored reports, reference metadata, aggregate counts and readiness.
5. `src/shiftledger/evaluation.py` and the scripts calibrate on nominal synthetic windows and compare the detector with the mean-only baseline on separate, frozen held-out scenarios. The [evaluation report](evaluation.md) records outcomes and limitations.

## Practice questions

### 1. What does KS distance measure, and how is it calculated?

The empirical cumulative distribution function (ECDF) is the proportion of observed values at or below a point. KS distance is the largest absolute difference between the reference and incoming ECDFs. `ks_distance` sorts the two samples and walks their combined distinct values, consuming all ties before comparing cumulative counts. For sample sizes `n` and `m` and cumulative counts `i` and `j`, the difference is `abs(i*m - j*n)/(n*m)`. Integer count products avoid subtraction artifacts at common boundaries. The sort costs O(n log n + m log m), and the subsequent sweep is O(n + m). A distance of zero means identical empirical distributions, and one means maximal separation. Here the distance has an operational cutoff, with no p-value or significance test.

### 2. Why monitor missingness independently, and how is incomplete data handled?

Numeric comparisons exclude null values. This can conceal a change if observations disappear while the remaining distribution stays similar. The missingness score compares the absolute difference in the proportion of null values. With fewer than 20 observed window values, the KS and mean scores are null and numeric sufficiency is false. Missingness can still raise an alert. An overall report is `alert` if any KS or missingness threshold is exceeded, otherwise `insufficient` if any numeric comparison is unavailable, otherwise `ok`. The `complete` flag separately records sufficiency. Equality to a computed cutoff is allowed, and only strictly greater scores trigger the corresponding alert.

### 3. Why compare against a mean-only baseline?

It provides a simple alternative based on absolute mean change divided by the reference population standard deviation, with a `1e-9` scale floor. A feature with a constant reference needs that floor to avoid division by zero. Symmetric spread changes can keep the mean stable while altering the ECDF. In `test_spread_shift_with_unchanged_mean_exposes_baseline_limit`, the reference is all zeros and the incoming observations are split evenly between -10 and +10. The KS distance is 0.5, and the mean-shift score is zero. The baseline alert is measured independently of the primary detector.

### 4. How are reference versions and database consistency handled?

Every report names a reference UUID. Registration validates the reference and stores the samples and thresholds under a unique name. The database rejects duplicate names, including concurrent registration attempts. Report creation reads and computes against that frozen payload, then inserts the complete summary in a short transaction that uses a foreign key. Each operation uses its own connection and checks the application schema version and definitions. The tests exercise restart persistence, concurrent inserts and an actual SQLite trigger abort. A failed insert returns a generic 503 and leaves no partial report. Reference immutability is an application contract, and direct SQLite file access requires operator trust.

### 5. How does the API handle malformed input and retries?

The request body must be uncompressed JSON, and streaming rejects oversized input. The parser rejects duplicate object keys, invalid UTF-8 and non-finite numbers. The data contract requires 20–1,000 rows, one to eight consistently named features and bounded finite numeric values or nulls. Booleans are rejected. Fixed error codes distinguish malformed JSON, oversized payloads, invalid shapes, missing records and storage failures without echoing payloads or paths. Each accepted report POST creates a new analytical run, so retrying it can create another report. A future idempotency mechanism would require explicit request identity and conflict handling.

### 6. How was the comparison calibrated and evaluated?

Twenty nominal calibration windows use seeds separate from the twelve held-out base seeds. The fixed calibration rule chooses the maximum nominal score across features plus a specified margin for each metric. The thresholds are stored in `data/reference.json` before held-out evaluation. The twelve base windows each generate five paired scenarios, giving 60 windows, including 48 injected shifts and 12 nominal controls. KS plus missingness detected 36/48 shifts and the mean-only baseline detected 12/48. Both produced zero alerts on the 12 nominal windows. The corresponding recalls are 75% and 25% on this fixture. The 70-test suite includes deterministic fixture regeneration and result checks. Reproduce with `python scripts/generate_fixtures.py --check`, `python scripts/evaluate.py --check` and `python -m pytest -q`.

### 7. What important changes can this detector miss?

All 12 dependence-only held-out shifts were missed by both methods. The scenario reverses the association between two features while preserving their marginal samples. Because the detector scores each feature independently, those scores remain unchanged. Measuring model degradation requires predictions and appropriate labeled outcomes. The synthetic experiment deliberately uses strong changes, a small number of paired scenarios and simple generated distributions. It supplies evidence about those fixtures only. A bivariate monitor could investigate changes in dependence separately.

### 8. What would need to change for broader use?

The application currently serves a local unauthenticated endpoint bound to loopback, with manual reference registration and report retention. Production deployment would require authentication and authorization, reference access controls, rate and resource limits, retention procedures, operational monitoring and a deployment plan. SQLite suits a bounded local service. Distributed writers or higher concurrency would require reassessing the database architecture. Thresholds for real-world input monitoring would need representative temporal samples and domain-specific tolerances for misses and false alerts. Each of those expansions needs its own validation and tests.

## Hands-on exercise — report history filtering

Add `GET /v1/references/{identifier}/reports` to retrieve a bounded list of recent report metadata for one registered reference. Return report ID, reference ID, creation timestamp, status and completeness. Accept an optional `status` query parameter (`alert`, `ok` or `insufficient`) and `limit` (default 20, range 1–100). Order by creation timestamp descending and report ID descending to break ties. Use bound SQL parameters and the existing `Database` connection context. Keep report history read-only and use the existing foreign-key column and index.

Practice writing the following tests before implementation.

- Register two references, create reports for both and verify only the requested reference appears.
- Create alerting and nominal reports and test the status filter, ordering and limit.
- Verify an unknown reference returns 404, invalid status or limit returns a fixed validation error, and an existing reference with no reports returns an empty list.
- Reopen the database to confirm query results persist and verify the existing report-creation behavior and frozen evaluation checks still pass.

Once the tests pass, explain the SQL query, how the index helps, and how the API keeps the response bounded. This exercise is a proposed extension.

## AI-assisted resume drafts

Adapt these two drafts only after you can reproduce the results, explain the implementation and accurately describe your own contribution. Disclose substantial AI assistance where appropriate.

- Developed an AI-assisted Python/FastAPI input-monitoring portfolio service with strict numeric JSON validation, immutable SQLite reference versions, transactional report persistence and 70 automated tests covering statistics, API behavior, restart recovery and concurrency.
- Evaluated empirical KS distance plus missingness against a standardized mean-shift baseline on 60 frozen synthetic scenario windows. Detected 36/48 injected shifts versus 12/48 for the baseline, with 0/12 nominal false alerts for both, and documented the 12 missed dependence-only shifts.
