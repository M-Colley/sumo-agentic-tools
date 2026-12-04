"""Expose SUMO operations and their developer workflow over local MCP stdio."""

from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.resources import TextResource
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
            "List resources under sumo://skills/ for installation checks, a "
            "network comparison and a worked TraCI example."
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

    package = files("sumo_agentic_tools")
    for folder in sorted(
        package.joinpath("skills").iterdir(), key=lambda path: path.name
    ):
        skill = folder.joinpath("SKILL.md")
        if skill.is_file():
            slug = folder.name.removeprefix("sumo-")
            document = skill.read_text(encoding="utf-8")
            title = next(
                (line[2:] for line in document.splitlines() if line.startswith("# ")),
                slug,
            )
            server.add_resource(
                TextResource(
                    uri=f"sumo://skills/{slug}",
                    name=slug.replace("-", "_"),
                    title=title,
                    mime_type="text/markdown",
                    text=document,
                )
            )
    for filename, mime_type in (
        ("grid.rou.xml", "application/xml"),
        ("verify_arrivals.py", "text/x-python"),
    ):
        server.add_resource(
            TextResource(
                uri=f"sumo://examples/{filename}",
                name=filename,
                mime_type=mime_type,
                text=package.joinpath("examples", filename).read_text(encoding="utf-8"),
            )
        )

    return server
