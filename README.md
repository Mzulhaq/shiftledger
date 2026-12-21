# ShiftLedger

**Verified portfolio project.** Numeric input monitoring with strict contracts, empirical KS distance, missingness checks and a mean-shift baseline. All 70 tests, the frozen evaluation, real HTTP demo, distribution builds and nonroot container checks passed in [cross-platform CI](https://github.com/Mzulhaq/shiftledger/actions/runs/50821113042). See [design](docs/design.md), [validation](docs/validation.md) and [implementation plan](docs/plan.md).

An API can keep accepting valid JSON while its numeric inputs change. ShiftLedger compares each window with a named, immutable reference and stores a report tied to that exact version. It demonstrates Python backend engineering and input-monitoring evaluation without paid services, external datasets or model downloads.

## Run locally

Python 3.11 or 3.13. From the repository root:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m pip check
shiftledger compare examples/reference.json examples/window.json
python scripts/demo.py
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The example compares 20 numeric observations with a fixed reference and prints a JSON report. Distances and operational thresholds are not p-values. An input shift does not establish model degradation; no model is trained or invoked. Synthetic data only. Substantial AI assistance contributed to design, code, tests, documentation and review. No production/business-impact or unaided-authorship claim. MIT licensed.

The demo runs a real loopback HTTP server on an OS-assigned port and a temporary SQLite database. It registers three versions, creates eight reports (four alert, three ok, one insufficient; two are numerically incomplete), checks HTTP 400/404/413/415/422/503 paths, stops the server, then restarts it and reads every report back. It cleans up servers and temporary files and prints a JSON summary. It needs no persistent configuration and can be rerun. A deliberate test failure also verifies server cleanup.

## Architecture and tradeoffs

```mermaid
flowchart LR
    CLI[Trusted registration CLI] --> Contract[Numeric contract]
    HTTP[Bounded HTTP request] --> Core[KS + missingness / mean baseline]
    Contract --> DB[(SQLite reference versions)]
    DB --> Core
    Core --> Reports[(Atomic report summaries)]
    Reports --> Read[GET report / metrics]
    Fixtures[Frozen synthetic fixtures] --> Eval[Calibration + evaluation]
    Eval --> Core
```

The pure statistics module is independent of HTTP and storage. Synchronous compute/SQLite work runs in a thread pool, keeping it off the API event loop. Each database operation owns and closes its connection, checks application schema compatibility, enables foreign keys and uses a five-second busy timeout. Immutable names and UUIDs make a report's reference explicit. SQLite is a manageable local default; a multi-host service would need a different operational design. Reports retain summaries but omit raw incoming windows, reducing storage and retaining evidence of scores; exact re-computation later requires the caller to retain its own original window.

Default thresholds are illustrative. Fitted thresholds belong to one reference version, and the mean-only baseline is evaluated independently of the main alert. Univariate KS finds distribution changes beyond mean shifts, but cannot find dependence-only changes with stable marginals. Every statistical and operational limit is recorded in [design](docs/design.md) and [evaluation](docs/evaluation.md).

## Persistence and HTTP

```bash
shiftledger register --database shiftledger.db examples/reference.json
# Copy the returned id into REFERENCE_ID below:
shiftledger analyze --database shiftledger.db REFERENCE_ID examples/window.json
# Copy the returned report id into REPORT_ID:
shiftledger report --database shiftledger.db REPORT_ID
shiftledger serve --database shiftledger.db --port 8000
```

The server binds to 127.0.0.1. Open http://127.0.0.1:8000/docs for read endpoints. Send `POST /v1/reports` with `Content-Type: application/json` and exactly `{"reference_id":"REFERENCE_ID","rows":[...]}`; rows follow the example format. POST returns 201 with a stored summary. GET `/v1/reports/{id}`, `/v1/references/{id}`, `/v1/metrics` and `/health` expose results, metadata, aggregate counts and schema readiness. Reference creation is CLI-only. Re-registering a name returns a conflict; use a new name for a new immutable version. Repeated report POSTs create separate analytical runs; there is no idempotency key.

The HTTP body limit is 1 MiB, 20–1,000 rows and 1–8 numeric/null features. Compressed requests are rejected. Fewer than 20 observed values per feature yields null numeric metrics; missingness can still alert. Database failures return a generic 503 and do not leave a partial report. Raw incoming windows are not retained. Reference samples and report summaries are in the SQLite file, which requires local access control. This unauthenticated local demo has no connection-rate limit, retention policy, scheduler, migrations or multi-host support.

Feature names match `[a-z][a-z0-9_]{0,31}` and must match the reference exactly. Values are finite numbers in ±1,000,000 or null; booleans are rejected. Duplicate JSON keys and nonfinite JSON numbers fail parsing. Reference files contain exactly `name`, `rows` and optional complete `thresholds` (`ks`, `missing`, `mean`). The default database is `shiftledger.db`; override with `--database` or `SHIFTLEDGER_DATABASE`. `.env.example` documents configuration; `.env` files are not automatically loaded. The process does not log request bodies and disables HTTP access logs.

## Reproducible evaluation

```bash
python scripts/generate_fixtures.py --check
python scripts/evaluate.py --check
```

Thresholds are frozen from 20 nominal calibration windows before generating 60 held-out paired scenarios. KS + missingness detected 36/48 injected shifts; the mean-only baseline detected 12/48. Both had 0/12 nominal false alerts, and both missed all 12 dependence-only changes that preserve individual feature distributions. These are fixed synthetic outcomes, not model accuracy or production guarantees. The [evaluation protocol, per-family results and error analysis](docs/evaluation.md) explain the comparison; [data/results.json](data/results.json) retains every case. Inputs and means use ordinary binary64 precision; see the numerical limits in [design](docs/design.md).

## Tests and distribution

```bash
python -m pytest --cov=shiftledger --cov-report=term-missing
python -m ruff check .
python -m ruff format --check .
python -m pip check
python -m build
```

The wheel contains the installable application and CLI. The source archive also includes scripts, fixtures, tests and documentation. To verify the wheel in a fresh environment on PowerShell:

```powershell
python -m venv .verify
.\.verify\Scripts\python -m pip install -r requirements-runtime.lock
.\.verify\Scripts\python -m pip install --no-deps dist/shiftledger-0.1.0-py3-none-any.whl
.\.verify\Scripts\python -m pip check
.\.verify\Scripts\python scripts/demo.py
.\.verify\Scripts\python scripts/evaluate.py --check
```

On Linux/macOS, substitute `.verify/bin/python` for `.\.verify\Scripts\python`. Runtime and development dependency locks pin the tested versions. Build isolation and the Docker base image may receive updates; bit-for-bit artifact reproducibility is not claimed.

With Docker installed:

```bash
docker build -t shiftledger .
docker run --rm --network none shiftledger
docker run --rm --network none shiftledger python scripts/evaluate.py --check
```

The container runs the self-contained demo as UID 10001 with temporary storage and requires only loopback networking. It is a demo image, not a published production deployment. CI tests Linux Python 3.11/3.13 and Windows Python 3.11, fixture/result reproduction, the real demo, distribution builds, and nonroot network-disabled containers. Actual outcomes and local limitations are tracked in [validation](docs/validation.md).

## Learn and adapt

The [interview guide](docs/interview-guide.md) includes a code walkthrough, answer notes, a bounded report-history exercise and two draft resume bullets. Review and understand the AI-assisted work before adapting any claims. [Career fit](docs/career-fit.md) maps concrete skills to employer postings checked on December 21, 2026, without claiming eligibility or hiring outcomes.
