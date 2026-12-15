import argparse
import json
from pathlib import Path
import sys

from . import Limits, load_plan, read_json, verify


def main():
    parser = argparse.ArgumentParser(description="Check reviewed Cerune cases on HIR, MIR, SSA and VM.")
    parser.add_argument("command", choices=["list", "verify", "replay"])
    parser.add_argument("plan", type=Path)
    parser.add_argument("--compiler", type=Path, help="trusted Cerune executable")
    parser.add_argument("--case")
    parser.add_argument("--record", type=Path)
    parser.add_argument("--timeout-ms", type=int, default=5000)
    parser.add_argument("--memory-mib", type=int, default=512)
    parser.add_argument("--output-bytes", type=int, default=65536)
    args = parser.parse_args()
    try:
        cases = load_plan(args.plan)
        if args.command == "list":
            print(json.dumps(sorted(cases)))
            return 0
        if not args.compiler or args.case not in cases or (args.command == "replay" and not args.record):
            parser.error("supply a compiler, a registered case and, for replay, a record")
        limits = Limits(args.timeout_ms, args.memory_mib, args.output_bytes)
        saved = read_json(args.record) if args.command == "replay" else None
        if args.command == "replay" and not isinstance(saved, dict):
            raise ValueError("invalid record")
        result = verify(args.compiler, cases[args.case], limits, saved)
        data = json.dumps(result, indent=2)
        if args.command == "verify" and args.record:
            with args.record.open("x", encoding="utf-8") as stream:
                print(data, file=stream)
        print(data)
        return 0 if result["passed"] else 1
    except (OSError, ValueError, RecursionError):
        print("Check the plan, reviewed hashes, limits, compiler and record.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
