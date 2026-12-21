"""Real loopback HTTP demo with temporary storage, restart verification and cleanup."""

import http.client
import json
import socket
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import uvicorn

from shiftledger.api import create_app
from shiftledger.core import MAX_BYTES
from shiftledger.store import Database

DATA = Path(__file__).resolve().parents[1] / "data"


def require(condition):
    if not condition:
        raise AssertionError("Demo verification failed")


@contextmanager
def running_server(app):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config(app, log_level="error", access_log=False, lifespan="off")
        )
        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [listener]},
            name="shiftledger-demo-server",
            daemon=True,
        )
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Demo server startup failed")
                time.sleep(0.01)
            yield port
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            if thread.is_alive():
                server.force_exit = True
                thread.join(timeout=5)
                if thread.is_alive():
                    raise RuntimeError("Demo server shutdown failed")


def request(port, method, path, payload=None, *, raw=None, media="application/json", expected=200):
    body = json.dumps(payload).encode() if payload is not None else raw
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body=body, headers={"Content-Type": media})
        response = connection.getresponse()
        data = json.loads(response.read())
        if response.status != expected:
            raise AssertionError(f"Expected HTTP {expected}, received {response.status}")
        return data
    finally:
        connection.close()


def run():
    baseline = json.loads((DATA / "reference.json").read_text(encoding="utf-8"))
    cases = json.loads((DATA / "evaluation.json").read_text(encoding="utf-8"))[:5]
    with tempfile.TemporaryDirectory(prefix="shiftledger-demo-") as directory:
        db = Database(Path(directory) / "monitor.db")
        db.initialize()
        first = db.register(baseline)
        second = db.register(
            {**baseline, "name": "synthetic-v2", "thresholds": {"ks": 1, "missing": 1, "mean": 100}}
        )
        sparse = db.register({"name": "sparse-v1", "rows": [{"x": 0}] * 20 + [{"x": None}] * 20})
        reports = []
        with running_server(create_app(db)) as port:
            require(request(port, "GET", "/health")["status"] == "ok")
            metadata = request(port, "GET", "/v1/references/" + first["id"])
            require("rows" not in metadata and metadata["row_count"] == 256)
            for case in cases:
                report = request(
                    port,
                    "POST",
                    "/v1/reports",
                    {"reference_id": first["id"], "rows": case["rows"]},
                    expected=201,
                )
                require(
                    (report["status"] == "alert")
                    == (case["family"] not in ("nominal", "dependence"))
                )
                reports.append(report)
            incomplete = request(
                port,
                "POST",
                "/v1/reports",
                {"reference_id": first["id"], "rows": [{"x": None, "y": None}] * 20},
                expected=201,
            )
            require(incomplete["status"] == "alert" and incomplete["complete"] is False)
            reports.append(incomplete)
            insufficient = request(
                port,
                "POST",
                "/v1/reports",
                {"reference_id": sparse["id"], "rows": [{"x": 0}] * 10 + [{"x": None}] * 10},
                expected=201,
            )
            require(insufficient["status"] == "insufficient")
            reports.append(insufficient)
            versioned = request(
                port,
                "POST",
                "/v1/reports",
                {"reference_id": second["id"], "rows": cases[1]["rows"]},
                expected=201,
            )
            require(versioned["status"] == "ok" and versioned["reference_id"] == second["id"])
            require(reports[1]["status"] == "alert" and reports[1]["reference_id"] == first["id"])
            reports.append(versioned)
            request(port, "POST", "/v1/reports", raw=b'{"rows":[],"rows":[]}', expected=400)
            request(port, "GET", "/v1/reports/unknown", expected=404)
            request(port, "POST", "/v1/reports", raw=b" " * (MAX_BYTES + 1), expected=413)
            request(port, "POST", "/v1/reports", raw=b"{}", media="text/plain", expected=415)
            request(
                port,
                "POST",
                "/v1/reports",
                {"reference_id": first["id"], "rows": [{"x": True, "y": 0}] * 20},
                expected=422,
            )
            with db.connection() as connection:
                connection.execute(
                    "CREATE TRIGGER fail_demo BEFORE INSERT ON reports "
                    "BEGIN SELECT RAISE(ABORT,'synthetic-storage-failure'); END"
                )
            require(
                request(
                    port,
                    "POST",
                    "/v1/reports",
                    {"reference_id": first["id"], "rows": cases[0]["rows"]},
                    expected=503,
                )
                == {"error": "storage_unavailable"}
            )
            with db.connection() as connection:
                connection.execute("DROP TRIGGER fail_demo")
                require(
                    all(
                        "rows" not in json.loads(row[0])
                        for row in connection.execute("SELECT summary FROM reports")
                    )
                )
            counts = request(port, "GET", "/v1/metrics")
            require(
                counts
                == {
                    "references": 3,
                    "reports": 8,
                    "alerts": 4,
                    "incomplete": 2,
                    "ok": 3,
                    "insufficient": 1,
                }
            )
        restarted = Database(db.path)
        restarted.initialize()
        with running_server(create_app(restarted)) as port:
            for report in reports:
                require(request(port, "GET", "/v1/reports/" + report["id"]) == report)
            require(request(port, "GET", "/v1/metrics") == counts)
        return {
            "counts": counts,
            "persistence_verified": True,
            "errors_verified": [400, 404, 413, 415, 422, 503],
            "raw_windows_stored": False,
        }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
