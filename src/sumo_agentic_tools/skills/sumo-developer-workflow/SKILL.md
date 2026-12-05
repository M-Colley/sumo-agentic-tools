---
name: sumo-developer-workflow
description: Check an Eclipse SUMO installation, find supported command-line options, inspect a road network, or verify headless simulation with a reproducible example.
---

# Work with a SUMO installation

Use `doctor` when a task depends on native programs. It reports each executable's path and version independently. If one is missing, use its diagnostic to identify the installation the MCP host sees. Network inspection also works on machines without SUMO.

For a configuration or command-line question, call `lookup_options` with the program and flag, alias or search term. Quote the canonical name and default from the matching entry. Read the `description` field before interpreting an empty default. If a broad query returns more matches than entries, narrow the query.

For a network question, pass the workspace-relative network filename to `inspect_network`. The lane-length sum counts each lane separately and excludes lanes on internal edges, crossings and walking areas. Multiple signal programs can refer to the same controller.

To verify that the native programs work together, call `run_example` with seed 42. Compare `vehicles_departed` and `vehicles_arrived` with the three scheduled departures. Report the seed and SUMO version with the result. The trip duration, waiting time and time loss describe this generated grid. Analysis of a user's traffic scenario requires that scenario's inputs and outputs.

Direct CLI equivalents are `sumo-agentic-tools doctor`, `sumo-agentic-tools lookup-options sumo -n`, `sumo-agentic-tools inspect-network FILE --workspace DIR` and `sumo-agentic-tools run-example --seed 42`.

## Find the flag that loads a configuration

Ask your agent, “I have `city.sumocfg`. Does SUMO load it with `-c` or `-C`?” Call `lookup_options` twice with `program="sumo"`, preserving each flag’s case. These commands perform the same lookups in a terminal.

```sh
sumo-agentic-tools lookup-options sumo -c
sumo-agentic-tools lookup-options sumo -C
```

Read the first match from each result. SUMO 1.29.0 maps `-c` to `configuration-file`, which loads an existing configuration. It maps `-C` to `save-configuration`, which writes the current configuration to a file. The command to run the scenario is `sumo -c city.sumocfg`.
