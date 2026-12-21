"""Local file comparison; errors never echo input contents or filesystem paths."""

import argparse
import json
import sys

from shiftledger.core import MAX_BYTES, ContractError, compare, parse_json, reference


def read_json(path):
    with open(path, "rb") as stream:
        return parse_json(stream.read(MAX_BYTES + 1))


def main():
    parser = argparse.ArgumentParser(prog="shiftledger")
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("compare", help="Compare bounded numeric JSON files")
    local.add_argument("reference")
    local.add_argument("window")
    args = parser.parse_args()
    try:
        baseline = reference(read_json(args.reference))
        window = read_json(args.window)
        if not isinstance(window, dict) or set(window) != {"rows"}:
            raise ContractError("invalid_window")
        print(json.dumps(compare(baseline, window["rows"]), allow_nan=False))
    except ContractError as exc:
        print(json.dumps({"error": exc.code}), file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print(json.dumps({"error": "file_or_configuration_error"}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
