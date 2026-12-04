import gzip

import pytest

from sumo_agentic_tools import network

SAMPLE = b"""<net version="1.20">
  <type id="urban"><lane index="0"/></type>
  <edge id="east"><lane id="east_0" length="20.5"/><lane id="east_1" length="20.5"/></edge>
  <edge id="west" function="normal"><lane id="west_0" length="10.25"/></edge>
  <edge id=":J_0" function="internal"><lane length="5"/></edge>
  <edge id="cross" function="crossing"><lane length="5"/></edge>
  <edge id="walk" function="walkingarea"><lane length="5"/></edge>
  <edge id="link" function="connector"><lane length="5"/></edge>
  <tlLogic id="signal" programID="weekdays"/>
  <tlLogic id="signal" programID="weekends"/>
  <junction id="J" type="traffic_light"/>
  <junction id=":J_1" type="internal"/>
  <junction id="K" type="dead_end"/>
</net>"""


@pytest.mark.parametrize("compressed", [False, True])
def test_network_summary(tmp_path, compressed):
    subdir = tmp_path / "my scenarios"
    subdir.mkdir()
    source = subdir / ("example.net.xml.gz" if compressed else "example.net.xml")
    source.write_bytes(gzip.compress(SAMPLE) if compressed else SAMPLE)
    relative = source.relative_to(tmp_path).as_posix()

    assert network.inspect_network(tmp_path, relative) == {
        "path": relative,
        "network_version": "1.20",
        "normal_edges": 2,
        "normal_edge_lanes": 3,
        "normal_edge_lane_length_m": 51.25,
        "non_internal_junctions": 2,
        "traffic_light_programs": 2,
    }


def test_workspace_boundary(tmp_path):
    workspace = tmp_path / "root"
    workspace.mkdir()
    outside = tmp_path / "outside.net.xml"
    outside.write_bytes(SAMPLE)
    for path in (str(outside), "../outside.net.xml", ".", "missing.net.xml"):
        with pytest.raises(ValueError):
            network.inspect_network(workspace, path)
    wrong_extension = workspace / "routes.rou.xml"
    wrong_extension.write_bytes(SAMPLE)
    with pytest.raises(ValueError, match="Expected a .net.xml"):
        network.inspect_network(workspace, wrong_extension.name)


def test_symlink_leaving_workspace(tmp_path):
    workspace = tmp_path / "root"
    workspace.mkdir()
    outside = tmp_path / "outside.net.xml"
    outside.write_bytes(SAMPLE)
    link = workspace / "linked.net.xml"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Creating symlinks requires host permission")
    with pytest.raises(ValueError, match="inside the workspace"):
        network.inspect_network(workspace, link.name)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"<routes/>", "<net>"),
        (b"<net>", "Invalid network XML"),
        (b"<!DOCTYPE net><net/>", "Invalid network XML"),
        (b"<net><edge><lane/></edge></net>", "numeric length"),
        (b'<net><edge><lane length="NaN"/></edge></net>', "finite"),
    ],
)
def test_invalid_xml(tmp_path, payload, message):
    source = tmp_path / "bad.net.xml"
    source.write_bytes(payload)
    with pytest.raises(ValueError, match=message):
        network.inspect_network(tmp_path, source.name)


def test_size_limit_on_plain_and_inflated_files(tmp_path, monkeypatch):
    limit = 1024
    monkeypatch.setattr(network, "MAX_XML_BYTES", limit)
    for compressed in (False, True):
        source = tmp_path / ("big.net.xml.gz" if compressed else "big.net.xml")
        for size in (limit, limit + 1):
            xml = b"<net/>".ljust(size)
            source.write_bytes(gzip.compress(xml) if compressed else xml)
            if size == limit:
                assert (
                    network.inspect_network(tmp_path, source.name)["normal_edges"] == 0
                )
            else:
                with pytest.raises(ValueError, match="size limit"):
                    network.inspect_network(tmp_path, source.name)


def test_truncated_gzip(tmp_path):
    source = tmp_path / "truncated.net.xml.gz"
    source.write_bytes(gzip.compress(SAMPLE)[:-8])
    with pytest.raises(ValueError, match="gzip"):
        network.inspect_network(tmp_path, source.name)
