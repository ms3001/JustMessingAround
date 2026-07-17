"""Loading champion and matchup data from the JSON files in data/."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from draftkit.graph import Edge, RelationGraph


@dataclass
class Champion:
    name: str
    roles: list[str]
    tags: list[str] = field(default_factory=list)


def default_data_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data"


def load_champions(path: Path | str | None = None) -> tuple[dict[str, Champion], list[str]]:
    """Returns ({name: Champion}, patches newest-first)."""
    path = Path(path) if path else default_data_dir() / "champions.json"
    raw = json.loads(Path(path).read_text())
    champions = {
        name: Champion(name=entry["name"], roles=entry["roles"],
                       tags=entry.get("tags", []))
        for name, entry in raw["champions"].items()
    }
    return champions, raw.get("patches", [])


def load_graph(path: Path | str | None = None,
               patches: list[str] | None = None) -> RelationGraph:
    path = Path(path) if path else default_data_dir() / "matchups.json"
    raw = json.loads(Path(path).read_text())
    graph = RelationGraph(patches=patches or raw.get("patches", []))
    for entry in raw["edges"]:
        graph.add_edge(Edge(
            source=entry["source"],
            target=entry["target"],
            type=entry["type"],
            lane=entry.get("lane"),
            score=entry.get("score"),
            stats=entry.get("stats", {}),
        ))
    return graph
