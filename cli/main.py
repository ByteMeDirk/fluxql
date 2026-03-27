"""CLI entry point for FluxQL.

Provides ``fluxql run <file.flx>`` and ``fluxql repl`` commands.
"""

from __future__ import annotations

import argparse
import os
import sys


def _run_file(path: str) -> None:
    """Execute a FluxQL script file.

    Args:
        path: Path to the .flx file.
    """
    from fluxql.interpreter import run

    if not os.path.isfile(path):
        print(f"Error: file not found: {path}", file=sys.stderr)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        source = f.read()

    working_dir = os.path.dirname(os.path.abspath(path))
    try:
        run(source, working_dir=working_dir)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def _repl() -> None:
    """Start the interactive FluxQL REPL."""
    from fluxql.errors import FluxQLRuntimeError, FluxQLSyntaxError
    from fluxql.interpreter import Interpreter
    from fluxql.parser import parse

    interp = Interpreter()
    print("FluxQL REPL v0.1.0 — type 'exit' or Ctrl-D to quit")

    while True:
        try:
            line = input("flx> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if line.strip() in ("exit", "quit"):
            break

        if not line.strip():
            continue

        # Support multiline: if line ends with |>, keep reading
        while line.rstrip().endswith("|>"):
            try:
                continuation = input("...> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            line += "\n" + continuation

        try:
            ast = parse(line)
            result = interp.execute(ast)
            if result is not None:
                print(result)
        except (FluxQLSyntaxError, FluxQLRuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)


def main() -> None:
    """Main CLI entry point using argparse."""
    parser = argparse.ArgumentParser(
        prog="fluxql",
        description="FluxQL — A functional DSL for composable data pipelines",
    )
    subparsers = parser.add_subparsers(dest="command")

    # run command
    run_parser = subparsers.add_parser("run", help="Execute a FluxQL script")
    run_parser.add_argument("file", help="Path to the .flx script file")

    # repl command
    subparsers.add_parser("repl", help="Start the interactive REPL")

    args = parser.parse_args()

    if args.command == "run":
        _run_file(args.file)
    elif args.command == "repl":
        _repl()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
