"""Inspect SUMO road networks using a streaming XML parser."""

import gzip
import math
import zlib
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import DefusedXMLParser

MAX_XML_BYTES = 64 * 1024 * 1024


class _NetworkCounts:
    """XML parser target that retains only counters and the current depth."""

    def __init__(self):
        self.depth = 0
        self.normal_edge = False
        self.version = None
        self.edges = self.lanes = self.junctions = self.programs = 0
        self.lane_length = 0.0

    def start(self, tag, attributes):
        self.depth += 1
        if self.depth == 1:
            if tag != "net":
                raise ValueError("Expected a SUMO network with a <net> root.")
            self.version = attributes.get("version")
            if self.version is not None and len(self.version) > 64:
                raise ValueError("The network version is too long.")
        elif self.depth == 2:
            self.normal_edge = (
                tag == "edge" and attributes.get("function", "normal") == "normal"
            )
            if self.normal_edge:
                self.edges += 1
            elif tag == "junction" and attributes.get("type") != "internal":
                self.junctions += 1
            elif tag == "tlLogic":
                self.programs += 1
        elif self.depth == 3 and self.normal_edge and tag == "lane":
            try:
                length = float(attributes["length"])
            except (KeyError, ValueError) as error:
                raise ValueError(
                    "Expected a numeric length in meters for each normal-edge lane."
                ) from error
            if not math.isfinite(length) or length < 0:
                raise ValueError(
                    "Expected a finite, nonnegative lane length in meters."
                )
            self.lanes += 1
            self.lane_length += length
        elif self.depth > 64:
            raise ValueError("Network XML nesting exceeds 64 levels.")

    def end(self, tag):
        self.depth -= 1

    def close(self):
        if not math.isfinite(self.lane_length):
            raise ValueError("Total lane length exceeds the numeric range.")
        return {
            "network_version": self.version,
            "normal_edges": self.edges,
            "normal_edge_lanes": self.lanes,
            "normal_edge_lane_length_m": round(self.lane_length, 6),
            "non_internal_junctions": self.junctions,
            "traffic_light_programs": self.programs,
        }


def inspect_network(workspace: Path, path: str) -> dict:
    """Summarize a plain or gzip-compressed .net.xml file inside the workspace."""
    try:
        root = workspace.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Expected a workspace directory.")
        candidate = root / path
        if (
            not candidate.is_relative_to(root)
            or ".." in candidate.relative_to(root).parts
        ):
            raise ValueError("Select a regular network file inside the workspace.")
        source = candidate.resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            raise ValueError("Select a regular network file inside the workspace.")
        if not source.name.endswith((".net.xml", ".net.xml.gz")):
            raise ValueError("Expected a .net.xml or .net.xml.gz file.")
        size_error = f"Network exceeds the {MAX_XML_BYTES}-byte size limit."
        if source.stat().st_size > MAX_XML_BYTES:
            raise ValueError(size_error)
        opener = gzip.open if source.suffix == ".gz" else open
        parser = DefusedXMLParser(target=_NetworkCounts(), forbid_dtd=True)
        with opener(source, "rb") as stream:
            remaining = MAX_XML_BYTES
            while chunk := stream.read(min(64 * 1024, remaining + 1)):
                remaining -= len(chunk)
                if remaining < 0:
                    raise ValueError(size_error)
                parser.feed(chunk)
        return {"path": source.relative_to(root).as_posix(), **parser.close()}
    except (
        ParseError,
        DefusedXmlException,
        EOFError,
        gzip.BadGzipFile,
        zlib.error,
        LookupError,
    ) as error:
        raise ValueError("Invalid network XML or gzip data.") from error
    except (OSError, RuntimeError) as error:
        raise ValueError("Cannot read the specified workspace network file.") from error
