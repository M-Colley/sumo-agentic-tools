"""Discover SUMO executables and run a reproducible headless example."""

import os
import shutil
import subprocess
import sysconfig
import tempfile
from importlib import metadata
from pathlib import Path
from xml.etree import ElementTree as ET


def _binary(name: str) -> Path:
    suffix = ".exe" if os.name == "nt" else ""
    variable = name.upper() + "_BINARY"
    if variable in os.environ:
        selected = Path(os.environ[variable]).expanduser()
        if suffix and selected.suffix.lower() != suffix:
            selected = Path(str(selected) + suffix)
        if selected.is_file() and os.access(selected, os.X_OK):
            return selected.resolve()
        raise FileNotFoundError(
            f"{variable} does not select an executable file: {os.environ[variable]!r}. "
            f"Set {variable} to the executable path or unset it to enable discovery."
        )

    directories = []
    if home := os.environ.get("SUMO_HOME"):
        installation = Path(home).expanduser()
        directories.append(installation / "bin")
        # Unix packages may install data in PREFIX/share/sumo and binaries in PREFIX/bin.
        if installation.name == "sumo" and installation.parent.name == "share":
            directories.append(installation.parent.parent / "bin")
    # Wheel console scripts launch a second process. Calling the packaged native
    # executable directly lets subprocess.run terminate it on timeout.
    try:
        wheel = metadata.distribution("eclipse-sumo")
    except metadata.PackageNotFoundError:
        pass
    else:
        directories.append(Path(wheel.locate_file("sumo/bin")))
    directories.append(Path(sysconfig.get_path("scripts")))
    filenames = [name + suffix, name + "D" + suffix]
    for directory in directories:
        for filename in filenames:
            candidate = directory / filename
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return candidate.resolve()
    for filename in filenames:
        if found := shutil.which(filename):
            return Path(found).resolve()
    raise FileNotFoundError(
        f"Cannot find {name}. Install eclipse-sumo in this Python environment, "
        "set SUMO_HOME to a SUMO installation, or add its bin directory to PATH."
    )


def _execute(binary: Path, *args: str, cwd: Path | None = None) -> str:
    env = os.environ.copy()
    home = env.get("SUMO_HOME")
    if home and (Path(home).expanduser() / "data").is_dir():
        env["SUMO_HOME"] = str(Path(home).expanduser().resolve())
    elif binary.parent.name == "bin":
        # Supply the wheel or installation's data when the inherited location is stale.
        prefix = binary.parent.parent
        for candidate in (prefix, prefix / "share" / "sumo"):
            if (candidate / "data").is_dir():
                env["SUMO_HOME"] = str(candidate)
                break
    try:
        process = subprocess.run(
            [str(binary), *args],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{binary.name} exceeded the 15-second time limit.") from exc
    if process.returncode:
        detail = (process.stderr.strip() or process.stdout.strip())[-2000:]
        raise RuntimeError(
            f"{binary.name} exited with code {process.returncode}. {detail}"
        )
    return process.stdout


def _inspect(name: str) -> dict:
    binary = _binary(name)
    lines = _execute(binary, "--version").strip().splitlines()
    if not lines:
        raise RuntimeError(f"{binary} returned no version information.")
    return {"path": str(binary), "version": lines[0]}


def doctor() -> dict[str, object]:
    """Report whether SUMO and netgenerate can each execute in this environment."""
    binaries = {}
    for name in ("sumo", "netgenerate"):
        try:
            binaries[name] = _inspect(name)
        except (OSError, RuntimeError) as exc:
            binaries[name] = {"error": str(exc)}
    return {
        "ready": all("version" in info for info in binaries.values()),
        "binaries": binaries,
    }


def run_example(seed: int = 42) -> dict:
    """Generate a grid and simulate three vehicles on one route for 120 seconds."""
    if type(seed) is not int or not 0 <= seed <= 2147483647:
        raise ValueError("seed must be an integer between 0 and 2147483647.")
    netgenerate = _inspect("netgenerate")
    sumo = _inspect("sumo")
    columns, rows, edge_length_m = 3, 2, 100
    route_edges = ["A0B0", "B0C0"]
    departures = [0, 5, 10]
    end_s, step_s = 120, 1

    with tempfile.TemporaryDirectory(prefix="sumo-example-") as directory:
        work = Path(directory)
        _execute(
            Path(netgenerate["path"]),
            "--grid",
            "--grid.x-number",
            str(columns),
            "--grid.y-number",
            str(rows),
            "--grid.length",
            str(edge_length_m),
            "--alphanumerical-ids",
            "true",
            "--seed",
            str(seed),
            "--output-file",
            "grid.net.xml",
            cwd=work,
        )
        routes = ET.Element("routes")
        ET.SubElement(routes, "route", id="across", edges=" ".join(route_edges))
        for index, depart in enumerate(departures):
            ET.SubElement(
                routes, "vehicle", id=f"veh{index}", route="across", depart=str(depart)
            )
        ET.ElementTree(routes).write(work / "routes.rou.xml", encoding="utf-8")
        _execute(
            Path(sumo["path"]),
            "--net-file",
            "grid.net.xml",
            "--route-files",
            "routes.rou.xml",
            "--end",
            str(end_s),
            "--step-length",
            str(step_s),
            "--seed",
            str(seed),
            "--no-step-log",
            "--duration-log.statistics",
            "--statistic-output",
            "stats.xml",
            cwd=work,
        )
        try:
            stats = ET.parse(work / "stats.xml")
            vehicles = stats.find("vehicles")
            trips = stats.find("vehicleTripStatistics")
            if vehicles is None or trips is None:
                raise ValueError("missing vehicles or vehicleTripStatistics element")
            metrics = {
                "vehicles_departed": int(vehicles.attrib["inserted"]),
                "vehicles_arrived": int(trips.attrib["count"]),
                "mean_trip_duration_s": float(trips.attrib["duration"]),
                "mean_waiting_time_s": float(trips.attrib["waitingTime"]),
                "mean_time_loss_s": float(trips.attrib["timeLoss"]),
            }
        except (ET.ParseError, OSError, ValueError, KeyError) as exc:
            raise RuntimeError(f"Cannot read SUMO statistic output: {exc}") from exc
    return {
        "seed": seed,
        "sumo_version": sumo["version"],
        "netgenerate_version": netgenerate["version"],
        "network": {
            "type": "grid",
            "columns": columns,
            "rows": rows,
            "edge_length_m": edge_length_m,
        },
        "route_edges": route_edges,
        "scheduled_departures_s": departures,
        "simulation_end_s": end_s,
        "step_length_s": step_s,
        **metrics,
    }
