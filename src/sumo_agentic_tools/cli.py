"""Command-line entry points for developers and MCP hosts."""

import argparse
import json
import sys
from pathlib import Path

from . import network, options, runtime


def _workspace(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"Expected a workspace directory: {path}")
    return path.resolve()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sumo-agentic-tools")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Start the local stdio MCP server")
    serve.add_argument("--workspace", type=_workspace, required=True)
    commands.add_parser("doctor", help="Report native binary paths and versions")
    lookup = commands.add_parser("lookup-options", help="Search installed CLI options")
    lookup.add_argument("program", choices=("sumo", "netgenerate"))
    # Preserve leading dashes so a native flag such as --net-file is searchable.
    lookup.add_argument("query", nargs=argparse.REMAINDER, help="Flag or search text")
    inspect = commands.add_parser("inspect-network", help="Read a SUMO network summary")
    inspect.add_argument("path", help="Network file within the workspace")
    inspect.add_argument("--workspace", type=_workspace, default=Path.cwd())
    example = commands.add_parser("run-example", help="Run a three-vehicle simulation")
    example.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    try:
        if args.command == "serve":
            from .server import create_server

            create_server(args.workspace).run(transport="stdio")
            return 0
        if args.command == "doctor":
            result = runtime.doctor()
        elif args.command == "lookup-options":
            result = options.lookup_options(args.program, " ".join(args.query))
        elif args.command == "inspect-network":
            result = network.inspect_network(args.workspace, args.path)
        else:
            result = runtime.run_example(args.seed)
        print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
        return 1 if args.command == "doctor" and not result["ready"] else 0
    except (OSError, ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
