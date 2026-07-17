"""Directed champion-relation graph.

Two edge types:
- "counters": directed. Edge A -> B means A beats B when they meet in lane
  (or, for bot-lane cross-position edges, in the 2v2).
- "synergy": undirected in meaning; stored once, queried symmetrically.

Edge strength comes either from an explicit curated ``score`` (seed data) or
from per-patch winrate statistics gathered over the last few patches
(``stats``: {patch: {"winrate": float, "games": int}}). Newer patches weigh
more; low-sample patches weigh less.

Counter relations in a real meta contain cycles (rock-paper-scissors), so the
raw graph is NOT a DAG. ``condensation()`` collapses strongly-connected
components into meta-nodes, which is guaranteed acyclic -- that DAG is what
you'd use to tier or visualize "who sits above whom".
"""

from collections import defaultdict
from dataclasses import dataclass, field

# Newest patch first. Weights for aggregating per-patch stats.
PATCH_WEIGHTS = (0.5, 0.3, 0.2)
# A matchup needs this many games in a patch to get full confidence.
FULL_CONFIDENCE_GAMES = 500
# Winrate delta treated as a "maximal" counter (55% vs 50%).
MAX_WINRATE_DELTA = 0.05

COUNTERS = "counters"
SYNERGY = "synergy"


@dataclass
class Edge:
    source: str
    target: str
    type: str  # "counters" | "synergy"
    lane: str | None = None
    score: float | None = None  # explicit curated strength, 0..1
    stats: dict = field(default_factory=dict)  # {patch: {winrate, games}}

    def strength(self, patches: list[str] | None = None) -> float:
        """Edge strength in [-1, 1]. Positive = relation holds."""
        if self.score is not None:
            return max(-1.0, min(1.0, self.score))
        if not self.stats:
            return 0.0
        ordered = patches or sorted(self.stats, reverse=True)
        total, weight_sum = 0.0, 0.0
        for patch, weight in zip(ordered, PATCH_WEIGHTS):
            stat = self.stats.get(patch)
            if not stat:
                continue
            games = stat.get("games", 0)
            confidence = min(1.0, games / FULL_CONFIDENCE_GAMES)
            delta = stat["winrate"] - 0.5
            total += weight * confidence * (delta / MAX_WINRATE_DELTA)
            weight_sum += weight
        if weight_sum == 0:
            return 0.0
        return max(-1.0, min(1.0, total / weight_sum))


class RelationGraph:
    def __init__(self, patches: list[str] | None = None):
        self.patches = patches or []
        self._out: dict[str, list[Edge]] = defaultdict(list)
        self._in: dict[str, list[Edge]] = defaultdict(list)
        self._synergy: dict[str, list[Edge]] = defaultdict(list)

    def add_edge(self, edge: Edge) -> None:
        if edge.type == SYNERGY:
            self._synergy[edge.source].append(edge)
            self._synergy[edge.target].append(edge)
        else:
            self._out[edge.source].append(edge)
            self._in[edge.target].append(edge)

    # -- queries ---------------------------------------------------------

    def counter_strength(self, a: str, b: str, lane: str | None = None) -> float:
        """How strongly champion `a` counters champion `b` (0 if no edge)."""
        best = 0.0
        for edge in self._out.get(a, ()):
            if edge.target != b:
                continue
            if lane and edge.lane and edge.lane != lane:
                continue
            best = max(best, edge.strength(self.patches))
        return best

    def synergy_strength(self, a: str, b: str) -> float:
        best = 0.0
        for edge in self._synergy.get(a, ()):
            other = edge.target if edge.source == a else edge.source
            if other == b:
                best = max(best, edge.strength(self.patches))
        return best

    def counters_of(self, champ: str, lane: str | None = None) -> list[tuple[str, float]]:
        """Champions that counter `champ`, strongest first."""
        results = []
        for edge in self._in.get(champ, ()):
            if lane and edge.lane and edge.lane != lane:
                continue
            results.append((edge.source, edge.strength(self.patches)))
        return sorted(results, key=lambda item: -item[1])

    def countered_by(self, champ: str, lane: str | None = None) -> list[tuple[str, float]]:
        """Champions that `champ` counters, strongest first."""
        results = []
        for edge in self._out.get(champ, ()):
            if lane and edge.lane and edge.lane != lane:
                continue
            results.append((edge.target, edge.strength(self.patches)))
        return sorted(results, key=lambda item: -item[1])

    def synergies_of(self, champ: str) -> list[tuple[str, float]]:
        results = []
        for edge in self._synergy.get(champ, ()):
            other = edge.target if edge.source == champ else edge.source
            results.append((other, edge.strength(self.patches)))
        return sorted(results, key=lambda item: -item[1])

    # -- DAG view --------------------------------------------------------

    def counter_subgraph(self, lane: str | None = None) -> dict[str, set[str]]:
        """Adjacency of the counter relation, optionally lane-filtered."""
        adjacency: dict[str, set[str]] = defaultdict(set)
        for edges in self._out.values():
            for edge in edges:
                if lane and edge.lane and edge.lane != lane:
                    continue
                adjacency[edge.source].add(edge.target)
                adjacency.setdefault(edge.target, set())
        return dict(adjacency)

    def condensation(self, lane: str | None = None):
        """Collapse counter-cycles into meta-nodes, yielding a true DAG.

        Returns (components, dag) where components is a list of frozensets of
        champion names and dag maps component index -> set of component
        indices it counters.
        """
        adjacency = self.counter_subgraph(lane)
        components = _tarjan_scc(adjacency)
        index_of = {}
        for i, comp in enumerate(components):
            for node in comp:
                index_of[node] = i
        dag: dict[int, set[int]] = {i: set() for i in range(len(components))}
        for source, targets in adjacency.items():
            for target in targets:
                si, ti = index_of[source], index_of[target]
                if si != ti:
                    dag[si].add(ti)
        return components, dag

    def topological_tiers(self, lane: str | None = None) -> list[list[frozenset]]:
        """Layers of the condensation DAG.

        Tier 0 components are countered by nothing in the (lane-filtered)
        graph; each later tier is countered only by earlier tiers.
        """
        components, dag = self.condensation(lane)
        indegree = {i: 0 for i in dag}
        for targets in dag.values():
            for t in targets:
                indegree[t] += 1
        tiers = []
        current = [i for i, deg in indegree.items() if deg == 0]
        while current:
            tiers.append([components[i] for i in current])
            next_layer = []
            for i in current:
                for t in dag[i]:
                    indegree[t] -= 1
                    if indegree[t] == 0:
                        next_layer.append(t)
            current = next_layer
        return tiers


def _tarjan_scc(adjacency: dict[str, set[str]]) -> list[frozenset]:
    """Iterative Tarjan strongly-connected components."""
    index_counter = 0
    index: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    components: list[frozenset] = []

    for root in adjacency:
        if root in index:
            continue
        work = [(root, iter(sorted(adjacency.get(root, ()))))]
        index[root] = lowlink[root] = index_counter
        index_counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, neighbors = work[-1]
            advanced = False
            for neighbor in neighbors:
                if neighbor not in index:
                    index[neighbor] = lowlink[neighbor] = index_counter
                    index_counter += 1
                    stack.append(neighbor)
                    on_stack.add(neighbor)
                    work.append((neighbor, iter(sorted(adjacency.get(neighbor, ())))))
                    advanced = True
                    break
                elif neighbor in on_stack:
                    lowlink[node] = min(lowlink[node], index[neighbor])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                lowlink[parent] = min(lowlink[parent], lowlink[node])
            if lowlink[node] == index[node]:
                component = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                components.append(frozenset(component))
    return components
