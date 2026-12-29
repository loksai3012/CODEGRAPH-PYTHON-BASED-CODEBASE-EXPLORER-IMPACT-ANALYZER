"""Simple graph data models."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    id: str
    type: str
    name: str
    qualified_name: str
    file_path: str
    start_line: int
    end_line: int
    parameters: tuple[str, ...] = ()


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    relationship_type: str
    source_file: str
    source_line: int | None = None
    resolution_status: str = "resolved"
