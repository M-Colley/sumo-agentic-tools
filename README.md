# SUMO Agentic Tools

A developer can ask “What does `-n` mean in my SUMO version?” or “Did all three vehicles reach their destination?” This package answers the first question from the installed executable's option template and the second from a headless simulation. The same operations are available as JSON command-line output and as tools in a local [Model Context Protocol](https://modelcontextprotocol.io/) (MCP) server.

This is an independent community project for [Eclipse SUMO](https://eclipse.dev/sumo/).

## Install and try it

Use Python 3.10 or newer in a virtual environment. Run these commands from a checkout of the implementation.

```sh
python -m pip install ".[sumo]"
sumo-agentic-tools doctor
sumo-agentic-tools lookup-options sumo -n
sumo-agentic-tools run-example --seed 42
```

The `sumo` extra installs the official Eclipse SUMO binary distribution on supported platforms. To use an existing installation, install with `python -m pip install .`. Set `SUMO_BINARY` or `NETGENERATE_BINARY` to an executable path to select an exact build. Automatic discovery checks `SUMO_HOME`, the Python environment's packaged binaries and scripts directory, then the system search path. It also recognizes debug builds. `doctor` reports the selected paths and versions. For a native installation, see the [SUMO downloads](https://sumo.dlr.de/docs/Downloads.html).

| MCP tool | CLI command | Result |
| --- | --- | --- |
| `doctor` | `doctor` | Path and version or a diagnostic for each of `sumo` and `netgenerate`. The CLI exits with status 1 if either is unavailable. |
| `lookup_options` | `lookup-options netgenerate --grid.x-number` | Up to 12 matches with canonical names, aliases, types, default values and help from the installed binary. Exact flag matches come first. |
| `inspect_network` | `inspect-network city.net.xml.gz --workspace .` | Normal edges, their lanes and summed lane length in meters, non-internal junctions and traffic-light programs. Reads plain or gzip-compressed SUMO network XML up to 64 MiB on disk and after decompression. |
| `run_example` | `run-example --seed 42` | Seed, versions, inputs, departure and arrival counts, and mean trip duration, waiting time and time loss in seconds. |

Prefix each CLI command with `sumo-agentic-tools`. The example generates a 3 by 2 grid, schedules departures at 0, 5 and 10 seconds, and simulates 120 seconds. A complete run reports three departures and three arrivals. Each run uses a separate temporary directory and removes its files on completion. To inspect your own network, pass its name to `inspect-network`. That command also works without a SUMO installation.

## Connect an MCP host

Configure a stdio server with the installed command and an existing workspace directory. Replace both paths with absolute paths on the machine that runs your MCP host. On Windows the executable in a virtual environment is `.venv\Scripts\sumo-agentic-tools.exe`.

```json
{
  "mcpServers": {
    "sumo": {
      "command": "/absolute/path/to/.venv/bin/sumo-agentic-tools",
      "args": ["serve", "--workspace", "/absolute/path/to/scenarios"]
    }
  }
}
```

Try this request in your MCP host. “Check my SUMO version, find the option for loading a road network, then run the example with seed 42 and report how many vehicles arrived.” Hosts can discover the tools directly and read the workflow at `sumo://skills/developer-workflow`. Network inspection resolves file paths inside the configured directory. The two native programs receive predefined command lines. The server communicates over standard input and output. [Read the bundled workflow](src/sumo_agentic_tools/skills/sumo-developer-workflow/SKILL.md).

## Worked examples

An MCP host can discover these skills through its resource list. Each example also runs from a terminal. The network and arrival examples share a four-junction grid.

| Ask your agent | What to verify |
| --- | --- |
| “Does `-c` or `-C` load my SUMO configuration?” | Look up both flags. Lowercase `-c` loads the file. Uppercase `-C` writes the current configuration. [Look up configuration flags](src/sumo_agentic_tools/skills/sumo-developer-workflow/SKILL.md#find-the-flag-that-loads-a-configuration) |
| “Compare a one-lane grid with a two-lane version. Did any edges change?” | Both networks contain eight normal edges. The normal-edge lane count increases from eight to 16. [Compare networks](src/sumo_agentic_tools/skills/sumo-compare-networks/SKILL.md) |
| “Which vehicles finished this route, and what would I see if I stopped early?” | Observe two vehicles with TraCI. Compare the departure and arrival IDs after one second and after the full run. [Verify arrivals](src/sumo_agentic_tools/skills/sumo-verify-arrivals/SKILL.md) |

For the TraCI example, install `python -m pip install ".[sumo,examples]"` from the checkout. The package includes the [route file](src/sumo_agentic_tools/examples/grid.rou.xml) and [Python driver](src/sumo_agentic_tools/examples/verify_arrivals.py).

## Development

```sh
python -m pip install --upgrade pip
python -m pip install -e ".[sumo,examples]" --group dev
python -m ruff check .
python -m ruff format --check .
python -m pytest
```

The integration test launches a separate MCP server process, reads the packaged workflow, looks up an option, inspects a network and runs the native simulation. The GitHub Actions workflow runs the suite on Linux, macOS and Windows.

## Related work

[CARLA Agentic Tools](https://github.com/carla-simulator/carla-agentic-tools) inspired the discoverable workflow and direct command-line access. Other SUMO integrations include [AgentSUMO](https://github.com/urban-ai-institute/kra35-prismx-agentsumo) and [SUMO Agent Tools](https://github.com/ai4mobility/sumo-agent-tools).
