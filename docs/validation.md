# Validation evidence

Recorded December 21, 2026. This file reports observed commands and outcomes, not performance benchmarks. The local machine uses Windows and Python 3.11.9. Docker is not installed locally; its build, nonroot network-disabled demo and evaluation were verified successfully on the GitHub Actions Linux runner in run 50821113042.

## Local implementation checks

| Command / check | Observed result |
| --- | --- |
| `python -m venv .venv`; install `requirements.lock`; `pip install --no-deps -e .` | Clean setup succeeded |
| `python -m pip check` | No broken requirements |
| `python -m pytest --cov=shiftledger --cov-report=term-missing` | 70 tests passed; 75% parent-process package statement coverage (345 statements, 85 missed) |
| `python -m ruff check .`; `python -m ruff format --check .` | Passed |
| `shiftledger compare examples/reference.json examples/window.json` | Alert, KS distance 1.0; baseline also alerts |
| `python scripts/generate_fixtures.py --check` | Three frozen fixture files reproduced exactly |
| `python scripts/evaluate.py --check` | Recorded thresholds, 60 case scores/outcomes and aggregate results reproduced |
| `python scripts/demo.py` | Three versions, eight reports, six error statuses, restart lookups and cleanup verified |
| `python -m build` | Wheel and source archive built |
| Fresh `.verify` venv; runtime lock install; wheel install with `--no-deps`; pip check; demo and evaluation | Passed; application imported from fresh site-packages |
| Source archive inspection | Scripts, fixtures/results, examples, tests and docs included; local environments/databases excluded |

CLI and fixture subprocesses are exercised by tests but their coverage is not merged into the parent process, so the coverage number is deliberately reported with that limitation. No latency, throughput, production traffic, deployment, user-count or business-impact measurement is claimed.

The suite includes hand-computed KS distances/ties and strict threshold checks; malformed, duplicate-key, nonfinite, oversize and streamed requests; missingness/insufficiency distinctions; immutable reference names under concurrency; concurrent report inserts; actual SQLite abort rollback and lock errors; reference/report reads after restart; unknown schema rejection; corrupt stored data and invalid identifier errors; fixture seed isolation, marginal-preserving dependence shifts and reproducible results. A demo control failure verifies cleanup.

Independent AI review reproduced identifier, schema compatibility, corrupt-data handling and status-counter issues. Regression tests were added and fixes verified before milestone 2. A separate numerical audit recomputed calibration scores and all 60 evaluation results with an alternative ECDF calculation and direct means/variances. See [evaluation](evaluation.md) for all counts and limitations.

Final review found that optimized Python could omit demo verification expressed as assertions. A failing regression reproduced skipped health/storage/restart requests; explicit checks replaced those assertions. The demo now executes those requests and checks under `python -O`, with a passing subprocess regression.

## Incremental remote evidence

- Foundation `590d5c9`: 35 local tests; [CI run 50818185117](https://github.com/Mzulhaq/shiftledger/actions/runs/50818185117) passed all three platform jobs.
- Persistence/API `f3029dd`: 60 local tests and real CLI/HTTP smoke; [CI run 50819165001](https://github.com/Mzulhaq/shiftledger/actions/runs/50819165001) passed all three jobs.
- Frozen evaluation `9f2bd3b`: 66 local tests; [CI run 50819844586](https://github.com/Mzulhaq/shiftledger/actions/runs/50819844586) passed all three jobs.
- Demo/distribution `bfda220`: 70 local tests, clean runtime wheel checks and final review fixes passed. [CI run 50821113042](https://github.com/Mzulhaq/shiftledger/actions/runs/50821113042) passed all four jobs: Linux Python 3.11, Linux Python 3.13, Windows Python 3.11, and container. The platform jobs checked dependencies, lint, formatting, tests, fixture/result reproduction, real HTTP demo and distribution builds. The container job built the image and ran both the demo and evaluation as UID 10001 with `--network none`.
- Final evidence commit: this documentation records the verified implementation run above. Its own exact-SHA CI result and remote/local match are checked after pushing and recorded in the local ledger and public Actions history before the automation marks completion.

Each milestone was implemented, tested, committed and pushed before work on the next milestone. Actual push times, SHAs, checks and final completion state are retained in the local portfolio ledger. Commit dates are genuine; no history was fabricated to simulate elapsed development time. Final exact-commit results are also visible in public Actions history.
