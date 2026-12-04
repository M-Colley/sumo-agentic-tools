import json
import subprocess
import sys
from importlib import resources
from xml.etree import ElementTree as ET

import pytest

from sumo_agentic_tools.runtime import doctor


@pytest.fixture
def network(tmp_path):
    path = tmp_path / "grid network.net.xml"
    binary = doctor()["binaries"]["netgenerate"]
    assert "path" in binary, binary
    subprocess.run(
        [
            binary["path"],
            "--grid",
            "--grid.number",
            "2",
            "--grid.length",
            "100",
            "--alphanumerical-ids",
            "true",
            "--default.lanenumber",
            "1",
            "--output-file",
            str(path),
        ],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        timeout=30,
    )
    return path


@pytest.mark.parametrize(
    "late_departure", [False, True], ids=["arrivals", "step-limit"]
)
def test_traci_example_from_another_directory(tmp_path, network, late_departure):
    routes = resources.files("sumo_agentic_tools.examples").joinpath("grid.rou.xml")
    command = [
        sys.executable,
        "-m",
        "sumo_agentic_tools.examples.verify_arrivals",
        str(network),
    ]
    if late_departure:
        tree = ET.parse(routes)
        tree.find("vehicle[@id='veh1']").set("depart", "150")
        routes = tmp_path / "late.rou.xml"
        tree.write(routes, encoding="utf-8")
        command.append(str(routes))
    before = (network.read_bytes(), routes.read_bytes())
    cwd = tmp_path / "working directory"
    cwd.mkdir()
    proc = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == (1 if late_departure else 0), proc.stderr
    report = json.loads(proc.stdout)
    expected = ["veh0"] if late_departure else ["veh0", "veh1"]
    assert report["departed"] == expected
    assert sorted(report["arrived"]) == expected
    assert report["seed"] == 42
    assert report["complete"] == (not late_departure)
    assert 0 < report["simulation_time_s"] <= 120
    if late_departure:
        assert report["simulation_time_s"] == 120
    assert (network.read_bytes(), routes.read_bytes()) == before
    assert list(cwd.iterdir()) == []
