from __future__ import annotations

import argparse
import sys
from pathlib import Path

from server_recette_contract import (
    ContractError,
    add_retry,
    close_event,
    load_json,
    mark_finished,
    render_feedback,
    scaffold,
    scaffold_tag_results,
    validate,
    write_json_atomic,
)
from server_recette_report import ReportError, build_report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scaffold, validate, close, and report GTM Server Preview recette results."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="Create a working result from a compact specification")
    init.add_argument("specification")
    init.add_argument("output")

    tags = commands.add_parser("scaffold-tags", help="Create the frozen in-scope tag matrices")
    tags.add_argument("results")
    tags.add_argument("--output")

    retry = commands.add_parser("add-retry", help="Retain an attempt and add a linked retry")
    retry.add_argument("results")
    retry.add_argument("--case-id", required=True)
    retry.add_argument("--attempt-id", required=True)
    retry.add_argument("--retry-of", required=True)
    retry.add_argument("--output")

    check = commands.add_parser("validate", help="Validate the normalized contract")
    check.add_argument("results")
    check.add_argument("--final", action="store_true")

    close = commands.add_parser(
        "close-event", help="Compute and emit one plan-ordered event verdict"
    )
    close.add_argument("results")
    close.add_argument("--event-id", required=True)
    close.add_argument("--output")

    feedback = commands.add_parser("feedback", help="Render event feedback from normalized results")
    feedback.add_argument("results")
    feedback.add_argument("--event-id")

    report = commands.add_parser("report", help="Build and reload-validate the detailed XLSX")
    report.add_argument("results")
    report.add_argument("output")
    report.add_argument("--strict", action="store_true")

    finish = commands.add_parser("finish", help="Finalize JSON and build a strict workbook")
    finish.add_argument("results")
    finish.add_argument("workbook")
    finish.add_argument("--output-results")
    return parser


def _same_path(first: str | Path, second: str | Path) -> bool:
    return Path(first).resolve() == Path(second).resolve()


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "init":
            if _same_path(args.specification, args.output):
                raise ContractError("Specification and output paths must differ")
            result = scaffold(load_json(args.specification))
            write_json_atomic(args.output, result)
            print(f"Initialized {args.output}")
            return 0

        data = load_json(args.results)
        if args.command == "scaffold-tags":
            output = args.output or args.results
            updated = scaffold_tag_results(data)
            write_json_atomic(output, updated)
            print(f"Scaffolded tag matrices in {output}")
            return 0
        if args.command == "add-retry":
            output = args.output or args.results
            updated = add_retry(data, args.case_id, args.attempt_id, args.retry_of)
            write_json_atomic(output, updated)
            print(f"Added attempt {args.attempt_id} to {output}")
            return 0
        if args.command == "validate":
            errors = validate(data, final=args.final)
            if errors:
                print("Validation failed:", file=sys.stderr)
                for error in errors:
                    print(f"- {error}", file=sys.stderr)
                return 1
            print("Validation passed")
            return 0
        if args.command == "close-event":
            output = args.output or args.results
            updated, feedback = close_event(data, args.event_id)
            write_json_atomic(output, updated)
            print(feedback)
            return 0
        if args.command == "feedback":
            print(render_feedback(data, args.event_id))
            return 0
        if args.command == "report":
            if _same_path(args.results, args.output):
                raise ContractError("Results and workbook paths must differ")
            build_report(data, args.output, strict=args.strict)
            print(f"Built and verified {args.output}")
            return 0
        if args.command == "finish":
            output_results = args.output_results or args.results
            if _same_path(output_results, args.workbook):
                raise ContractError("Results and workbook paths must differ")
            finished = mark_finished(data)
            build_report(finished, args.workbook, strict=True)
            write_json_atomic(output_results, finished)
            print(render_feedback(finished))
            print(f"Built and verified {args.workbook}")
            return 0
        raise ContractError(f"Unsupported command: {args.command}")
    except (ContractError, ReportError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
