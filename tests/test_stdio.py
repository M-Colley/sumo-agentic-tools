import asyncio
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


def test_developer_workflow_over_stdio(tmp_path: Path) -> None:
    network = tmp_path / "sample.net.xml"
    network.write_text(
        """<net version="1.20">
<edge id="west" from="a" to="b" priority="1">
  <lane id="west_0" index="0" speed="13.9" length="100" shape="100,0 0,0"/>
</edge>
<junction id="a" type="dead_end" x="100" y="0" incLanes="" intLanes="" shape="100,0"/>
<junction id="b" type="dead_end" x="0" y="0" incLanes="west_0" intLanes="" shape="0,0"/>
</net>""",
        encoding="utf-8",
    )
    asyncio.run(check_workflow(tmp_path, network.name))


async def check_workflow(workspace: Path, network_name: str) -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "sumo_agentic_tools", "serve", "--workspace", str(workspace)],
        cwd=workspace,
        env={"SUMO_HOME": os.environ["SUMO_HOME"]} if "SUMO_HOME" in os.environ else {},
    )
    async with Client(server, read_timeout_seconds=60) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert {"doctor", "lookup_options", "inspect_network", "run_example"} <= tools

        resources = {
            str(item.uri): item for item in (await client.list_resources()).resources
        }
        resource_terms = {
            "sumo://skills/developer-workflow": ("doctor", "lookup_options"),
            "sumo://skills/compare-networks": (
                "inspect_network",
                "--default.lanenumber",
            ),
            "sumo://skills/verify-arrivals": ("verify_arrivals.py", "grid.rou.xml"),
            "sumo://examples/verify_arrivals.py": (
                "simulationStep",
                "getArrivedIDList",
            ),
            "sumo://examples/grid.rou.xml": ("<route ", "<vehicle "),
        }
        assert resource_terms.keys() <= resources.keys()
        for uri, terms in resource_terms.items():
            if uri.startswith("sumo://skills/"):
                assert resources[uri].mime_type == "text/markdown"
            result = await client.read_resource(uri)
            (content,) = result.contents
            assert str(content.uri) == uri
            for term in terms:
                assert term in content.text, (uri, term)

        doctor = await client.call_tool("doctor")
        assert not doctor.is_error, doctor.content
        assert doctor.structured_content["ready"] is True

        lookup = await client.call_tool(
            "lookup_options", {"program": "sumo", "query": "-n"}
        )
        assert not lookup.is_error, lookup.content
        assert lookup.structured_content["options"][0]["name"] == "net-file"

        missing = await client.call_tool("inspect_network", {"path": "missing.net.xml"})
        assert missing.is_error
        assert missing.content

        inspected = await client.call_tool("inspect_network", {"path": network_name})
        assert not inspected.is_error, inspected.content
        assert inspected.structured_content["path"] == network_name
        assert inspected.structured_content["normal_edge_lane_length_m"] == 100

        example = await client.call_tool("run_example")
        assert not example.is_error, example.content
        result = example.structured_content
        assert result["seed"] == 42
        assert result["vehicles_departed"] == result["vehicles_arrived"] == 3
