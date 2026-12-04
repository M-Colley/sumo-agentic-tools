---
name: sumo-verify-arrivals
description: Use a two-vehicle route and TraCI's per-step events to verify which vehicles depart and arrive on a SUMO grid.
---

# Verify arrivals with TraCI

Use this example when an agent needs to verify that individual vehicles completed a route. Install the examples extra with `python -m pip install ".[sumo,examples]"` from the checkout. In a new, empty scenario directory, run these commands. If you already generated `one.net.xml` with the network comparison skill, reuse it and run the second command.

```sh
netgenerate --grid --grid.number 2 --grid.length 100 --alphanumerical-ids true --default.lanenumber 1 --output-file one.net.xml
python -m sumo_agentic_tools.examples.verify_arrivals one.net.xml
```

The bundled `grid.rou.xml` schedules `veh0` and `veh1` at 0 and 5 seconds on edges `A0A1 A1B1`. At each simulation step, `verify_arrivals.py` records departures and arrivals. Check the two ID lists and `complete`. A successful run reports both IDs in each list. A departure by itself establishes that the vehicle entered the network.

To try another compatible route file, pass its path as the second argument. The driver uses seed 42 and stops after 120 one-second steps by default. MCP hosts can read the inputs and driver at `sumo://examples/grid.rou.xml` and `sumo://examples/verify_arrivals.py`.

## Diagnose an unfinished run

An agent receives an empty arrival list. Can it tell whether a vehicle entered the network? Reuse the grid and end the observation after one second.

```sh
python -m sumo_agentic_tools.examples.verify_arrivals one.net.xml --max-steps 1
```

The driver exits with status 1 and reports `departed: ["veh0"]`, `arrived: []`, `simulation_time_s: 1.0` and `complete: false`. At that point `veh0` has entered the network and `veh1` is scheduled for second 5. Run the same command with `--max-steps 120`. Both IDs should appear in `arrived`, and the exit status should be 0.
