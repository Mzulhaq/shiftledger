"""One connection per operation, immutable versions and atomic report inserts."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from shiftledger.core import ContractError, compare, reference

SCHEMA = {
    "reference_versions": "CREATE TABLE reference_versions ("
    "id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL, "
    "payload TEXT NOT NULL)",
    "reports": "CREATE TABLE reports ("
    "id TEXT PRIMARY KEY, reference_id TEXT NOT NULL "
    "REFERENCES reference_versions(id), created_at TEXT NOT NULL, "
    "status TEXT NOT NULL, complete INTEGER NOT NULL, summary TEXT NOT NULL)",
    "reports_reference": "CREATE INDEX reports_reference ON reports(reference_id)",
}


def check_schema(connection):
    if connection.execute("PRAGMA user_version").fetchone()[0] != 1:
        raise sqlite3.DatabaseError("Unsupported database schema")
    for name, expected in SCHEMA.items():
        row = connection.execute("SELECT sql FROM sqlite_master WHERE name=?", (name,)).fetchone()
        if row is None or row[0] != expected:
            raise sqlite3.DatabaseError("Unsupported database schema")


def stored_reference(data):
    try:
        return reference(json.loads(data))
    except (ValueError, TypeError, ContractError, RecursionError) as exc:
        raise sqlite3.DatabaseError("Invalid stored reference") from exc


def timestamp():
    return datetime.now(UTC).isoformat()


class Database:
    def __init__(self, path, timeout=5):
        if str(path) == ":memory:":
            raise ValueError("A file-backed database is required")
        self.path = Path(path)
        self.timeout = timeout

    @contextmanager
    def connection(self, *, initialize=False):
        connection = sqlite3.connect(self.path, timeout=self.timeout)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                if not initialize:
                    check_schema(connection)
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.connection(initialize=True) as connection:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if version == 0 and not tables:
                for statement in SCHEMA.values():
                    connection.execute(statement)
                connection.execute("PRAGMA user_version=1")
            elif version != 1:
                raise ValueError("Unsupported database schema")
            check_schema(connection)

    def health(self):
        with self.connection():
            pass
        return {"status": "ok", "schema_version": 1}

    @staticmethod
    def metadata(row):
        payload = stored_reference(row["payload"])
        return {
            "id": row["id"],
            "name": row["name"],
            "created_at": row["created_at"],
            "row_count": len(payload["rows"]),
            "features": sorted(payload["rows"][0]),
            "thresholds": payload["thresholds"],
        }

    def register(self, payload):
        payload = reference(payload)
        identifier, created = str(uuid4()), timestamp()
        with self.connection() as connection:
            try:
                connection.execute(
                    "INSERT INTO reference_versions VALUES (?,?,?,?)",
                    (identifier, payload["name"], created, json.dumps(payload, allow_nan=False)),
                )
            except sqlite3.IntegrityError as exc:
                if exc.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE":
                    raise ContractError("reference_name_exists", 409) from exc
                raise
        return self.get_reference(identifier)

    def get_reference(self, identifier):
        with self.connection() as connection:
            row = connection.execute(
                "SELECT * FROM reference_versions WHERE id=?", (identifier,)
            ).fetchone()
        if row is None:
            raise ContractError("reference_not_found", 404)
        return self.metadata(row)

    def create_report(self, identifier, rows):
        with self.connection() as connection:
            row = connection.execute(
                "SELECT payload FROM reference_versions WHERE id=?", (identifier,)
            ).fetchone()
        if row is None:
            raise ContractError("reference_not_found", 404)
        report = compare(stored_reference(row["payload"]), rows)
        report.update(id=str(uuid4()), reference_id=identifier, created_at=timestamp())
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO reports VALUES (?,?,?,?,?,?)",
                (
                    report["id"],
                    identifier,
                    report["created_at"],
                    report["status"],
                    int(report["complete"]),
                    json.dumps(report, allow_nan=False),
                ),
            )
        return report

    def get_report(self, identifier):
        with self.connection() as connection:
            row = connection.execute(
                "SELECT summary FROM reports WHERE id=?", (identifier,)
            ).fetchone()
        if row is None:
            raise ContractError("report_not_found", 404)
        try:
            result = json.loads(row["summary"])
            if not isinstance(result, dict) or result.get("id") != identifier:
                raise ValueError("Invalid stored report")
            return result
        except (ValueError, TypeError, RecursionError) as exc:
            raise sqlite3.DatabaseError("Invalid stored report") from exc

    def metrics(self):
        with self.connection() as connection:
            # One read transaction gives a coherent snapshot across both queries.
            connection.execute("BEGIN")
            refs = connection.execute("SELECT COUNT(*) FROM reference_versions").fetchone()[0]
            counts = connection.execute(
                "SELECT COUNT(*),COALESCE(SUM(status='alert'),0),"
                "COALESCE(SUM(complete=0),0),COALESCE(SUM(status='ok'),0),"
                "COALESCE(SUM(status='insufficient'),0) FROM reports"
            ).fetchone()
        return dict(
            zip(
                ("references", "reports", "alerts", "incomplete", "ok", "insufficient"),
                (refs, *counts),
                strict=True,
            )
        )
