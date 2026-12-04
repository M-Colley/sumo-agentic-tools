"""Expose SUMO operations and their developer workflow over local MCP stdio."""

from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import network, options, runtime


@contextmanager
def _tool_errors():
    try:
        yield
    except (OSError, ValueError, RuntimeError) as error:
        raise ToolError(str(error)) from error


def create_server(workspace: Path) -> MCPServer:
    server = MCPServer(
        "sumo-agentic-tools",
        instructions=(
            "Use doctor to check the SUMO installation and lookup_options to find "
            "flags supported by that installation. inspect_network reads from the "
            "configured workspace. run_example simulates a built-in scenario. "
            "Read sumo://skills/developer-workflow for a worked procedure."
        ),
    )
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    server.add_tool(runtime.doctor, annotations=read_only)

    @server.tool(annotations=read_only)
    def inspect_network(path: str) -> dict[str, Any]:
        """Summarize a .net.xml or .net.xml.gz file in the configured workspace."""
        with _tool_errors():
            return network.inspect_network(workspace, path)

    @server.tool(annotations=read_only)
    def lookup_options(
        program: Literal["sumo", "netgenerate"],
        query: Annotated[str, Field(min_length=1, max_length=128)],
    ) -> dict[str, Any]:
        """Find up to 12 CLI options, aliases and defaults in the installed binary."""
        with _tool_errors():
            return options.lookup_options(program, query)

    @server.tool(
        annotations=ToolAnnotations(destructive_hint=False, open_world_hint=False)
    )
    def run_example(
        seed: Annotated[int, Field(strict=True, ge=0, le=2147483647)] = 42,
    ) -> dict[str, Any]:
        """Simulate three vehicles on a generated grid in a temporary directory."""
        with _tool_errors():
            return runtime.run_example(seed)

    @server.resource("sumo://skills/developer-workflow", mime_type="text/markdown")
    def developer_workflow() -> str:
        """Check an installation, look up flags, inspect a network and verify a run."""
        return (
            files("sumo_agentic_tools")
            .joinpath("skills", "sumo-developer-workflow", "SKILL.md")
            .read_text(encoding="utf-8")
        )

    return server
