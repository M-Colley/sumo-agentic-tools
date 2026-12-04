"""Observe vehicle departures and arrivals through TraCI for a bounded run."""

import argparse
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import traci

from sumo_agentic_tools.runtime import doctor


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network", type=Path)
    parser.add_argument(
        "routes", type=Path, nargs="?", default=Path(__file__).with_name("grid.rou.xml")
    )
    parser.add_argument(
        "--max-steps",
        type=int,
        default=120,
        help="Maximum one-second steps (default: 120)",
    )
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    binary = doctor()["binaries"]["sumo"]
    if "error" in binary:
        parser.exit(1, binary["error"] + "\n")
    seed = 42
    command = [
        binary["path"],
        f"--net-file={args.network}",
        f"--route-files={args.routes}",
        f"--seed={seed}",
        "--step-length=1",
        "--route-steps=0",
        "--no-step-log",
    ]
    departed, arrived = [], []
    with redirect_stdout(sys.stderr):
        traci.start(command, numRetries=3, stdout=sys.stderr)
    try:
        for _ in range(args.max_steps):
            traci.simulationStep()
            departed.extend(traci.simulation.getDepartedIDList())
            arrived.extend(traci.simulation.getArrivedIDList())
            remaining = traci.simulation.getMinExpectedNumber()
            if remaining == 0:
                break
        time_s = traci.simulation.getTime()
    finally:
        traci.close()
    complete = bool(departed) and remaining == 0 and set(departed) == set(arrived)
    report = {
        "seed": seed,
        "departed": departed,
        "arrived": arrived,
        "simulation_time_s": time_s,
        "complete": complete,
    }
    print(json.dumps(report))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
