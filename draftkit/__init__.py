"""draftkit -- League of Legends draft assistant.

Core pieces:
- data:    load champion + matchup data (JSON produced by scripts/)
- graph:   directed champion-relation graph (counters, synergies)
- draft:   picks/bans state for both teams
- suggest: role-aware pick suggestions, incl. bot-lane double counters
"""

from draftkit.data import load_champions, load_graph, default_data_dir
from draftkit.draft import DraftState, ROLES
from draftkit.graph import RelationGraph, Edge
from draftkit.suggest import suggest, Suggestion

__all__ = [
    "load_champions", "load_graph", "default_data_dir",
    "DraftState", "ROLES",
    "RelationGraph", "Edge",
    "suggest", "Suggestion",
]
