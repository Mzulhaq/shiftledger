"""Local file comparison; errors never echo input contents or filesystem paths."""

import argparse
import json
import os
import sqlite3
import sys

from shiftledger.core import MAX_BYTES, ContractError, compare, parse_json, reference
from shiftledger.store import Database


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, json.dumps({"error": "invalid_arguments"}) + "\n")


def read_json(path):
    with open(path, "rb") as stream:
        return parse_json(stream.read(MAX_BYTES + 1))


def main():
    parser = Parser(prog="shiftledger")
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("compare", help="Compare bounded numeric JSON files")
    local.add_argument("reference")
    local.add_argument("window")
    for command in ("register", "analyze", "report", "serve"):
        sub = commands.add_parser(command)
        sub.add_argument(
            "--database", default=os.environ.get("SHIFTLEDGER_DATABASE", "shiftledger.db")
        )
        if command == "register":
            sub.add_argument("reference")
        elif command == "analyze":
            sub.add_argument("reference_id")
            sub.add_argument("window")
        elif command == "report":
            sub.add_argument("report_id")
        else:
            sub.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        if args.command != "compare":
            db = Database(args.database)
            db.initialize()
            if args.command == "register":
                result = db.register(read_json(args.reference))
            elif args.command == "report":
                result = db.get_report(args.report_id)
            elif args.command == "serve":
                import uvicorn

                from shiftledger.api import create_app

                if not 1 <= args.port <= 65535:
                    raise ValueError("Invalid port")
                uvicorn.run(create_app(db), host="127.0.0.1", port=args.port, access_log=False)
                return 0
            else:
                window = read_json(args.window)
                if not isinstance(window, dict) or set(window) != {"rows"}:
                    raise ContractError("invalid_window")
                result = db.create_report(args.reference_id, window["rows"])
            print(json.dumps(result, allow_nan=False))
            return 0
        baseline = reference(read_json(args.reference))
        window = read_json(args.window)
        if not isinstance(window, dict) or set(window) != {"rows"}:
            raise ContractError("invalid_window")
        print(json.dumps(compare(baseline, window["rows"]), allow_nan=False))
    except ContractError as exc:
        print(json.dumps({"error": exc.code}), file=sys.stderr)
        return 1
    except sqlite3.Error:
        print(json.dumps({"error": "storage_unavailable"}), file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print(json.dumps({"error": "file_or_configuration_error"}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
