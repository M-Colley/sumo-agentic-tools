"""Search the option template supplied by an installed SUMO executable."""

from pathlib import Path
from typing import Literal
from xml.etree import ElementTree as ET

from .runtime import _execute, _inspect


def lookup_options(program: Literal["sumo", "netgenerate"], query: str) -> dict:
    """Return the first 12 matching CLI options and the total number of matches."""
    if program not in ("sumo", "netgenerate"):
        raise ValueError("program must be sumo or netgenerate.")
    if not isinstance(query, str) or len(query) > 128:
        raise ValueError("query must be a string of at most 128 characters.")
    term = query.strip().lstrip("-")
    if not term:
        raise ValueError("query must contain a flag name, group, or search term.")
    folded = term.casefold()
    binary = _inspect(program)
    template = _execute(Path(binary["path"]), "--save-template", "-")
    try:
        root = ET.fromstring(template)
    except ET.ParseError as exc:
        raise RuntimeError(
            f"Cannot read the option template from {program}: {exc}"
        ) from exc

    matches = []
    for group in root:
        for option in group:
            aliases = option.get("synonymes", "").split()
            names = [option.tag, *aliases]
            description = option.get("help", "")
            # Short aliases are case sensitive: -c loads a configuration and -C saves it.
            if term in names:
                rank = 0
            elif any(folded in name.casefold() for name in names):
                rank = 1
            elif folded in group.tag.casefold():
                rank = 2
            elif folded in description.casefold():
                rank = 3
            else:
                continue
            matches.append(
                (
                    rank,
                    {
                        "name": option.tag,
                        "aliases": aliases,
                        "type": option.get("type", ""),
                        "default": option.get("value", ""),
                        "description": description,
                        "group": group.tag,
                    },
                )
            )
    matches.sort(key=lambda item: item[0])
    return {
        "program": program,
        "version": binary["version"],
        "query": query,
        "total_matches": len(matches),
        "options": [option for _, option in matches[:12]],
    }
