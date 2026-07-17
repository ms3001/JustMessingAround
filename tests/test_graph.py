from draftkit.graph import Edge, RelationGraph


def make_graph(edges):
    graph = RelationGraph(patches=["26.14", "26.13", "26.12"])
    for edge in edges:
        graph.add_edge(edge)
    return graph


def test_counter_strength_direct_and_lane_filter():
    graph = make_graph([
        Edge("Malphite", "Yasuo", "counters", lane="top", score=0.7),
    ])
    assert graph.counter_strength("Malphite", "Yasuo", "top") == 0.7
    assert graph.counter_strength("Malphite", "Yasuo") == 0.7  # no filter
    assert graph.counter_strength("Malphite", "Yasuo", "mid") == 0.0
    assert graph.counter_strength("Yasuo", "Malphite", "top") == 0.0


def test_synergy_is_symmetric():
    graph = make_graph([Edge("Xayah", "Rakan", "synergy", score=0.9)])
    assert graph.synergy_strength("Xayah", "Rakan") == 0.9
    assert graph.synergy_strength("Rakan", "Xayah") == 0.9


def test_strength_from_patch_stats_weights_recent_patches():
    edge = Edge("A", "B", "counters", stats={
        "26.14": {"winrate": 0.55, "games": 1000},  # max delta, newest
        "26.13": {"winrate": 0.50, "games": 1000},
        "26.12": {"winrate": 0.50, "games": 1000},
    })
    strength = edge.strength(["26.14", "26.13", "26.12"])
    # only the newest patch shows an edge: 0.5 weight * full delta / all weights
    assert 0.45 < strength < 0.55


def test_strength_discounts_low_sample_patches():
    edge = Edge("A", "B", "counters", stats={
        "26.14": {"winrate": 0.60, "games": 20},  # tiny sample
    })
    assert edge.strength(["26.14"]) < 0.1


def test_condensation_collapses_cycles_into_dag():
    # A > B > C > A forms a cycle; D beats everyone in it.
    graph = make_graph([
        Edge("A", "B", "counters", score=0.5),
        Edge("B", "C", "counters", score=0.5),
        Edge("C", "A", "counters", score=0.5),
        Edge("D", "A", "counters", score=0.5),
    ])
    components, dag = graph.condensation()
    cycle = frozenset({"A", "B", "C"})
    assert cycle in components
    d_index = components.index(frozenset({"D"}))
    cycle_index = components.index(cycle)
    assert cycle_index in dag[d_index]
    # DAG property: no component points at itself
    assert all(i not in targets for i, targets in dag.items())


def test_topological_tiers_orders_uncountered_first():
    graph = make_graph([
        Edge("D", "A", "counters", score=0.5),
        Edge("A", "B", "counters", score=0.5),
    ])
    tiers = graph.topological_tiers()
    assert tiers[0] == [frozenset({"D"})]
    assert frozenset({"A"}) in tiers[1]
    assert frozenset({"B"}) in tiers[2]
