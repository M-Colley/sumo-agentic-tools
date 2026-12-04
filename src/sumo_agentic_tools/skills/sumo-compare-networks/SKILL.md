---
name: sumo-compare-networks
description: Generate one-lane and two-lane SUMO grids and compare their edge counts, lane counts and total lane lengths.
---

# Compare one lane with two lanes

Create an empty scenario directory inside the configured workspace and run the commands there. Use `lookup_options` with program `netgenerate` and query `--default.lanenumber` to check the installed option. The first command performs the same lookup in the CLI.

```sh
sumo-agentic-tools lookup-options netgenerate --default.lanenumber
netgenerate --grid --grid.number 2 --grid.length 100 --alphanumerical-ids true --default.lanenumber 1 --output-file one.net.xml
netgenerate --grid --grid.number 2 --grid.length 100 --alphanumerical-ids true --default.lanenumber 2 --output-file two.net.xml
sumo-agentic-tools inspect-network one.net.xml
sumo-agentic-tools inspect-network two.net.xml
```

For the MCP equivalent, pass each network's workspace-relative path to `inspect_network`. SUMO 1.29.0 reports four non-internal junctions and eight normal edges in each network. Increasing the lane count from one to two per edge changes the total from eight lanes to 16. Their lengths sum to 748.8 m and 1,395.2 m, respectively.
