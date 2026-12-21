# ShiftLedger

**In progress — milestone 2.** Numeric input monitoring with strict contracts, empirical KS distance, missingness checks and a mean-shift baseline. Immutable SQLite references and persisted HTTP reports are implemented; frozen evaluation, a full demo and packaging verification follow in later milestones. See [design](docs/design.md) and [plan](docs/plan.md).

Python 3.11 or 3.13. From the repository root:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m pip check
shiftledger compare examples/reference.json examples/window.json
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The example compares 20 numeric observations with a fixed reference and prints a JSON report. Distances and operational thresholds are not p-values. An input shift does not establish model degradation; no model is trained or invoked. Synthetic data only. Substantial AI assistance contributed to design, code, tests, documentation and review. No production/business-impact or unaided-authorship claim. MIT licensed.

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
