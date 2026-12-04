import pytest

from sumo_agentic_tools.options import lookup_options


def test_sumo_short_flag_and_bounded_results():
    result = lookup_options("sumo", "-n")
    first = result["options"][0]
    assert result["program"] == "sumo"
    assert result["query"] == "-n"
    assert result["version"]
    assert first["name"] == "net-file"
    assert "n" in first["aliases"]
    assert first["type"] == "FILE"
    assert first["default"] == ""
    assert first["group"] == "input"
    assert first["description"]
    assert result["total_matches"] > len(result["options"]) == 12


@pytest.mark.parametrize(
    "query, expected", [("-c", "configuration-file"), ("-C", "save-configuration")]
)
def test_short_aliases_preserve_case(query, expected):
    assert lookup_options("sumo", query)["options"][0]["name"] == expected


def test_native_grid_option():
    option = lookup_options("netgenerate", "--grid.x-number")["options"][0]
    assert option["name"] == "grid.x-number"
    assert option["type"] == "INT"
    assert option["default"] == "5"


def test_group_and_description_lookup():
    grouped = lookup_options("netgenerate", "grid_network")
    assert any(item["name"] == "grid" for item in grouped["options"])
    described = lookup_options("sumo", "road network description")
    assert any(item["name"] == "net-file" for item in described["options"])


def test_no_matching_option():
    result = lookup_options("sumo", "xyz-fictitious-option")
    assert result["total_matches"] == 0
    assert result["options"] == []


@pytest.mark.parametrize("query", ["", "  ", "--", "a" * 129])
def test_invalid_query(query):
    with pytest.raises(ValueError, match="query"):
        lookup_options("sumo", query)


def test_unknown_executable_rejected():
    with pytest.raises(ValueError, match="program"):
        lookup_options("python", "--version")
