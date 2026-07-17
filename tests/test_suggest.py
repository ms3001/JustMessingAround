import pytest

from draftkit.data import load_champions, load_graph
from draftkit.draft import DraftState
from draftkit.suggest import score_candidate, suggest


@pytest.fixture(scope="module")
def pool():
    champions, patches = load_champions()
    graph = load_graph(patches=patches)
    return champions, graph


def names(suggestions):
    return [s.champion for s in suggestions]


def test_top_lane_counter_surfaces(pool):
    champions, graph = pool
    draft = DraftState()
    draft.pick_enemy("top", "Yasuo")
    results = suggest(champions, graph, draft, "top", limit=5)
    assert "Malphite" in names(results)[:3]
    malphite = next(s for s in results if s.champion == "Malphite")
    assert any("Yasuo" in reason for reason in malphite.reasons)


def test_bot_double_counter_support_vs_enemy_adc(pool):
    """Supports that counter the enemy ADC must surface (double counter)."""
    champions, graph = pool
    draft = DraftState()
    draft.pick_enemy("adc", "Draven")
    results = suggest(champions, graph, draft, "support", limit=5)
    assert "Braum" in names(results)  # Braum wall blocks Draven axes
    braum = next(s for s in results if s.champion == "Braum")
    assert any("Draven" in r for r in braum.reasons)


def test_bot_double_counter_uses_both_enemy_bot_members(pool):
    champions, graph = pool
    draft = DraftState()
    draft.pick_enemy("adc", "Draven")
    draft.pick_enemy("support", "Leona")
    s = score_candidate("Morgana", "support", draft, graph)
    # Morgana counters Leona (enemy support), weighted below an ADC counter
    assert any("Leona" in r for r in s.reasons)
    assert s.score > 0


def test_duo_synergy_outweighs_generic_team_synergy(pool):
    champions, graph = pool
    draft = DraftState()
    draft.pick_ally("adc", "Kog'Maw")
    results = suggest(champions, graph, draft, "support", limit=5)
    assert names(results)[0] == "Lulu"  # 0.9 synergy with Kog'Maw
    lulu = results[0]
    assert any("duo partner" in r for r in lulu.reasons)


def test_vulnerability_pushes_candidates_down(pool):
    champions, graph = pool
    draft = DraftState()
    draft.pick_enemy("adc", "Draven")
    results = suggest(champions, graph, draft, "adc", limit=30)
    ranked = names(results)
    # Draven hard-counters Vayne and Kog'Maw in lane; they should sit low
    assert ranked.index("Vayne") > len(ranked) // 2
    vayne = next(s for s in results if s.champion == "Vayne")
    assert vayne.score < 0


def test_picked_and_banned_champions_excluded(pool):
    champions, graph = pool
    draft = DraftState()
    draft.ban("Lulu")
    draft.pick_enemy("support", "Nami")
    draft.pick_ally("adc", "Kog'Maw")
    results = suggest(champions, graph, draft, "support", limit=50)
    ranked = names(results)
    assert "Lulu" not in ranked
    assert "Nami" not in ranked
    assert "Kog'Maw" not in ranked


def test_cross_role_synergy_counts_at_reduced_weight(pool):
    champions, graph = pool
    draft = DraftState()
    draft.pick_ally("top", "Malphite")
    s = score_candidate("Yasuo", "mid", draft, graph)
    assert any("Malphite" in r for r in s.reasons)
    assert s.breakdown["synergy"] == pytest.approx(0.4 * 0.8)


def test_double_pick_raises():
    draft = DraftState()
    draft.pick_ally("mid", "Ahri")
    with pytest.raises(ValueError):
        draft.pick_enemy("mid", "Ahri")
    with pytest.raises(ValueError):
        draft.ban("Ahri")
