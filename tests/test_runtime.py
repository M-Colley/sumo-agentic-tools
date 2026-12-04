import os
import shutil
import subprocess
from importlib import metadata
from pathlib import Path

import pytest

from sumo_agentic_tools import runtime


@pytest.mark.parametrize("seed", [-1, 2147483648, True, 2.5, "42"])
def test_invalid_seed_fails_before_binary_discovery(seed, monkeypatch):
    monkeypatch.setattr(
        runtime, "_binary", lambda name: pytest.fail("seed was accepted")
    )
    with pytest.raises(ValueError, match="seed"):
        runtime.run_example(seed)


def test_doctor_reports_each_binary(monkeypatch):
    def inspect(name):
        if name == "sumo":
            return {"path": "/some/bin/sumo", "version": "Eclipse SUMO"}
        raise FileNotFoundError("Cannot find netgenerate.")

    monkeypatch.setattr(runtime, "_inspect", inspect)
    report = runtime.doctor()
    assert not report["ready"]
    assert report["binaries"]["sumo"]["version"] == "Eclipse SUMO"
    assert "netgenerate" in report["binaries"]["netgenerate"]["error"]


def _executable(directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    binary = directory / (name + ".exe" if os.name == "nt" else name)
    binary.touch()
    binary.chmod(0o755)
    return binary


@pytest.mark.parametrize("name", ["sumo", "sumoD"])
def test_prefers_configured_installation(tmp_path, monkeypatch, name):
    monkeypatch.delenv("SUMO_BINARY", raising=False)
    monkeypatch.setenv("SUMO_HOME", str(tmp_path))
    binary = _executable(tmp_path / "bin", name)
    assert runtime._binary("sumo") == binary


@pytest.mark.parametrize("name", ["sumo", "netgenerate"])
def test_binary_override_accepts_paths_with_spaces(tmp_path, monkeypatch, name):
    monkeypatch.setenv("SUMO_HOME", str(tmp_path))
    _executable(tmp_path / "bin", name)
    binary = _executable(tmp_path / "local build", name + "D")
    monkeypatch.setenv(name.upper() + "_BINARY", str(binary))
    assert runtime._binary(name) == binary


def test_invalid_explicit_binary_reports_error_without_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("SUMO_HOME", str(tmp_path))
    _executable(tmp_path / "bin", "sumo")
    monkeypatch.setenv("SUMO_BINARY", str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError, match="SUMO_BINARY.*unset"):
        runtime._binary("sumo")


def test_packaged_unix_directory_layout(tmp_path, monkeypatch):
    monkeypatch.delenv("SUMO_BINARY", raising=False)
    home = tmp_path / "share" / "sumo"
    home.mkdir(parents=True)
    monkeypatch.setenv("SUMO_HOME", str(home))
    binary = _executable(tmp_path / "bin", "sumo")
    assert runtime._binary("sumo") == binary


@pytest.mark.parametrize("data_path", ["data", "share/sumo/data"])
def test_child_uses_installed_data_when_home_is_stale(tmp_path, monkeypatch, data_path):
    data = tmp_path / data_path
    data.mkdir(parents=True)
    monkeypatch.setenv("SUMO_HOME", str(tmp_path / "missing"))

    def check_home(command, **kwargs):
        assert kwargs["env"]["SUMO_HOME"] == str(data.parent)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(subprocess, "run", check_home)
    runtime._execute(tmp_path / "bin" / "sumo", "--version")
    assert os.environ["SUMO_HOME"] == str(tmp_path / "missing")


def test_reports_timeout(tmp_path, monkeypatch):
    def timeout(command, **kwargs):
        assert kwargs["timeout"] > 0
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(RuntimeError, match="time limit"):
        runtime._execute(tmp_path / "sumo", "--version")


def test_reports_binary_diagnostic_on_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, "", "missing DLL"),
    )
    with pytest.raises(RuntimeError, match="code 1.*missing DLL"):
        runtime._execute(tmp_path / "sumo", "--version")


def test_native_example_is_reproducible_and_cleans_files(tmp_path, monkeypatch):
    try:
        metadata.version("eclipse-sumo")
    except metadata.PackageNotFoundError:
        if not (os.environ.get("SUMO_HOME") or shutil.which("sumo")):
            pytest.skip(
                "Install eclipse-sumo or supply native SUMO for the integration test."
            )
    monkeypatch.setattr(runtime.tempfile, "tempdir", str(tmp_path))
    report = runtime.doctor()
    assert report["ready"], report
    result = runtime.run_example(42)
    assert result == runtime.run_example(42)
    assert result["sumo_version"] == report["binaries"]["sumo"]["version"]
    assert result["netgenerate_version"] == report["binaries"]["netgenerate"]["version"]
    assert result["vehicles_departed"] == result["vehicles_arrived"] == 3
    assert result["scheduled_departures_s"] == [0, 5, 10]
    assert 0 < result["mean_trip_duration_s"] < result["simulation_end_s"]
    assert result["mean_waiting_time_s"] >= 0
    assert result["mean_time_loss_s"] >= 0
    assert list(Path(tmp_path).iterdir()) == []
