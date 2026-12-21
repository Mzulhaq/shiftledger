# ShiftLedger

**In progress — milestone 1.** A file-based numeric distribution monitor with strict contracts, empirical KS distance, missingness checks and a mean-shift baseline. Durable reports, HTTP integration and frozen evaluation follow in later milestones. See [design](docs/design.md) and [plan](docs/plan.md).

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
