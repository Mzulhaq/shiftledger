import asyncio
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from shiftledger.api import create_app
from shiftledger.core import ContractError
from shiftledger.store import Database


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "monitor.db")
    database.initialize()
    return database


def payload(name="v1"):
    return {"name": name, "rows": [{"x": x} for x in range(30)]}


def test_immutable_reference_and_report_survive_restart(db):
    ref = db.register(payload())
    assert "rows" not in ref
    report = db.create_report(ref["id"], [{"x": x + 100} for x in range(20)])
    assert report["reference_id"] == ref["id"] and report["status"] == "alert"
    restarted = Database(db.path)
    restarted.initialize()
    assert restarted.get_report(report["id"]) == report
    assert restarted.get_reference(ref["id"]) == ref
    assert restarted.metrics() == {
        "references": 1,
        "reports": 1,
        "alerts": 1,
        "incomplete": 0,
        "ok": 0,
        "insufficient": 0,
    }
    with sqlite3.connect(db.path) as connection:
        stored = connection.execute("SELECT summary FROM reports").fetchone()[0]
        assert '"rows"' not in stored
    with pytest.raises(ContractError) as exc:
        db.register(payload())
    assert exc.value.status == 409


def test_concurrent_registration_has_single_winner(db):
    def attempt(_):
        try:
            return Database(db.path).register(payload())["id"]
        except ContractError as exc:
            return exc.status

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))
    assert sum(isinstance(result, str) for result in results) == 1
    assert results.count(409) == 7 and db.metrics()["references"] == 1


def test_actual_sqlite_abort_rolls_back_report(db):
    ref = db.register(payload())
    with sqlite3.connect(db.path) as connection:
        connection.execute(
            "CREATE TRIGGER fail_report BEFORE INSERT ON reports "
            "BEGIN SELECT RAISE(ABORT, 'private diagnostic'); END"
        )
    with TestClient(create_app(db)) as client:
        result = client.post(
            "/v1/reports", json={"reference_id": ref["id"], "rows": payload()["rows"]}
        )
        assert result.status_code == 503 and result.json() == {"error": "storage_unavailable"}
    assert db.metrics()["reports"] == 0


@pytest.mark.parametrize("version", [0, 2])
def test_unknown_or_unversioned_existing_database_rejected(tmp_path, version):
    path = tmp_path / "bad.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE references_table(x)")
        connection.execute(f"PRAGMA user_version={version}")
    with pytest.raises(ValueError):
        Database(path).initialize()


def test_http_contract_and_restart_lookup(db):
    ref = db.register(payload())
    with TestClient(create_app(db)) as client:
        assert client.get("/health").json() == {"status": "ok", "schema_version": 1}
        assert client.get("/v1/references/" + ref["id"]).json() == ref
        result = client.post(
            "/v1/reports", json={"reference_id": ref["id"], "rows": payload()["rows"]}
        )
        assert result.status_code == 201
        assert client.get("/v1/reports/" + result.json()["id"]).json() == result.json()
        assert client.get("/v1/metrics").json()["reports"] == 1
        assert client.get("/v1/reports/unknown").status_code == 404
        assert client.get("/v1/references/unknown").status_code == 404
        assert client.post("/v1/references", json=payload("new")).status_code == 404
        assert (
            client.post(
                "/v1/reports", json={"reference_id": "unknown", "rows": payload()["rows"]}
            ).status_code
            == 404
        )


@pytest.mark.parametrize(
    "content,status",
    [
        (b"{", 400),
        (b'{"rows":[],"rows":[]}', 400),
        (b'{"x":1e999}', 400),
        (b" " * 1_048_577, 413),
        (b"[]", 422),
        (b"{}", 422),
        (json.dumps({"reference_id": True, "rows": []}).encode(), 422),
    ],
)
def test_bad_http_payloads(db, content, status):
    with TestClient(create_app(db)) as client:
        response = client.post(
            "/v1/reports", content=content, headers={"Content-Type": "application/json"}
        )
        assert response.status_code == status
        assert set(response.json()) == {"error"}


def test_http_rejects_encoding_and_media_type(db):
    with TestClient(create_app(db)) as client:
        assert client.post("/v1/reports", content=b"{}").status_code == 415
        assert (
            client.post(
                "/v1/reports",
                content=b"{}",
                headers={"Content-Type": "application/json", "Content-Encoding": "gzip"},
            ).status_code
            == 415
        )


def test_database_lock_is_generic_and_health_checks_schema(db):
    ref = db.register(payload())
    # A short timeout makes an actual writer lock deterministic and inexpensive.
    db.timeout = 0.01
    with sqlite3.connect(db.path) as lock, TestClient(create_app(db)) as client:
        lock.execute("BEGIN EXCLUSIVE")
        response = client.post(
            "/v1/reports", json={"reference_id": ref["id"], "rows": payload()["rows"]}
        )
        assert response.status_code == 503 and response.json() == {"error": "storage_unavailable"}
        lock.rollback()
    with sqlite3.connect(db.path) as connection:
        connection.execute("PRAGMA user_version=99")
    with TestClient(create_app(db)) as client:
        assert client.get("/health").status_code == 503


def test_cli_register_analyze_lookup_and_duplicate(tmp_path):
    file = tmp_path / "reference.json"
    file.write_text(json.dumps(payload()))
    window = tmp_path / "window.json"
    window.write_text(json.dumps({"rows": payload()["rows"]}))
    path = tmp_path / "cli.db"

    def run(command, *args):
        return subprocess.run(
            [sys.executable, "-m", "shiftledger.cli", command, "--database", str(path), *args],
            capture_output=True,
            text=True,
            timeout=15,
        )

    created = run("register", str(file))
    assert created.returncode == 0
    duplicate = run("register", str(file))
    assert duplicate.returncode == 1 and json.loads(duplicate.stderr) == {
        "error": "reference_name_exists"
    }
    result = run("analyze", json.loads(created.stdout)["id"], str(window))
    assert result.returncode == 0
    report = json.loads(result.stdout)
    loaded = run("report", report["id"])
    assert loaded.returncode == 0 and json.loads(loaded.stdout) == report


def test_concurrent_report_inserts_have_unique_ids_and_consistent_totals(db):
    ref = db.register(payload())
    with ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(
            pool.map(
                lambda _: Database(db.path).create_report(ref["id"], payload()["rows"]), range(12)
            )
        )
    assert len({r["id"] for r in reports}) == 12
    assert db.metrics() == {
        "references": 1,
        "reports": 12,
        "alerts": 0,
        "incomplete": 0,
        "ok": 12,
        "insufficient": 0,
    }


def test_surrogate_reference_identifier_is_rejected(db):
    with TestClient(create_app(db), raise_server_exceptions=False) as client:
        response = client.post(
            "/v1/reports",
            content=json.dumps({"reference_id": "\ud800", "rows": payload()["rows"]}).encode(),
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422 and response.json() == {"error": "invalid_report"}


def test_schema_version_guard_applies_to_all_operations(db):
    ref = db.register(payload())
    with sqlite3.connect(db.path) as connection:
        connection.execute("PRAGMA user_version=99")
    with TestClient(create_app(db)) as client:
        assert client.get("/v1/metrics").status_code == 503
        assert (
            client.post(
                "/v1/reports", json={"reference_id": ref["id"], "rows": payload()["rows"]}
            ).status_code
            == 503
        )


def test_matching_column_names_without_constraints_are_not_our_schema(tmp_path):
    path = tmp_path / "unsafe.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE reference_versions(id,name,created_at,payload)")
        connection.execute(
            "CREATE TABLE reports(id,reference_id,created_at,status,complete,summary)"
        )
        connection.execute("PRAGMA user_version=1")
    with pytest.raises(sqlite3.DatabaseError):
        Database(path).initialize()


@pytest.mark.parametrize("broken", ["{", "[]", '{"name":"x"}'])
def test_corrupt_reference_is_generic_storage_error(db, broken):
    ref = db.register(payload())
    with sqlite3.connect(db.path) as connection:
        connection.execute("UPDATE reference_versions SET payload=?", (broken,))
    with TestClient(create_app(db), raise_server_exceptions=False) as client:
        response = client.get("/v1/references/" + ref["id"])
        assert response.status_code == 503 and response.json() == {"error": "storage_unavailable"}


def test_metrics_distinguish_alert_incomplete_from_insufficient(db):
    first = db.register(payload())
    sparse = db.register({"name": "sparse-v1", "rows": [{"x": 0}] * 20 + [{"x": None}] * 20})
    db.create_report(first["id"], [{"x": None}] * 20)
    db.create_report(sparse["id"], [{"x": 0}] * 10 + [{"x": None}] * 10)
    assert db.metrics() == {
        "references": 2,
        "reports": 2,
        "alerts": 1,
        "incomplete": 2,
        "ok": 0,
        "insufficient": 1,
    }


def test_cli_invalid_option_value_is_redacted():
    result = subprocess.run(
        [sys.executable, "-m", "shiftledger.cli", "serve", "--port", "private-file-name"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 2 and json.loads(result.stderr) == {"error": "invalid_arguments"}


def test_stream_limit_without_content_length_stops_reading_at_cap(db):
    app = create_app(db)
    consumed = []
    sent = []
    chunks = iter([b" " * 524288, b" " * 524288, b" ", b"must not read"])

    async def receive():
        chunk = next(chunks)
        consumed.append(len(chunk))
        return {"type": "http.request", "body": chunk, "more_body": True}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/v1/reports",
        "raw_path": b"/v1/reports",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
        "root_path": "",
    }
    asyncio.run(app(scope, receive, send))
    assert consumed == [524288, 524288, 1]
    assert sent[0]["status"] == 413
    assert json.loads(sent[1]["body"]) == {"error": "body_too_large"}
