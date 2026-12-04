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
    ("late_departure", "max_steps"),
    [(False, None), (True, None), (False, 1)],
    ids=["arrivals", "future-departure", "in-transit"],
)
def test_traci_example_from_another_directory(
    tmp_path, network, late_departure, max_steps
):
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
    if max_steps is not None:
        command.extend(["--max-steps", str(max_steps)])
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
    complete = not late_departure and max_steps is None
    assert proc.returncode == (0 if complete else 1), proc.stderr
    report = json.loads(proc.stdout)
    assert report["departed"] == (["veh0", "veh1"] if complete else ["veh0"])
    assert sorted(report["arrived"]) == ([] if max_steps == 1 else report["departed"])
    assert report["seed"] == 42
    assert report["complete"] == complete
    assert 0 < report["simulation_time_s"] <= 120
    if late_departure:
        assert report["simulation_time_s"] == 120
    if max_steps is not None:
        assert report["simulation_time_s"] == max_steps
    assert (network.read_bytes(), routes.read_bytes()) == before
    assert list(cwd.iterdir()) == []
