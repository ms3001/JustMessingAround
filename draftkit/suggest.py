"""Role-aware pick suggestions.

Scoring for a candidate C in role R:

1. Lane counters. For solo lanes (top/jungle/mid) C is scored against the
   enemy in the same role: + how hard C counters them, - how hard they
   counter C.

2. Bot lane is a 2v2, so ADC and support use a DOUBLE counter: C is scored
   against BOTH enemy bot laners. The enemy ADC is weighted highest (it is
   the scaling threat), the enemy support slightly lower. This is what makes
   "supports that counter the enemy ADC" (e.g. Braum into Draven) surface.

3. Synergy with already-locked allies. Your bot-lane partner counts at full
   weight for bot roles; everyone else at half weight (cross-role wombos like
   Malphite + Yasuo still surface, just less loudly than your duo).

Every component is reported in the Suggestion so the UI/CLI can explain WHY
a champion is suggested.
"""

from dataclasses import dataclass, field

from draftkit.data import Champion
from draftkit.draft import BOT_PARTNER, DraftState, resolve_role
from draftkit.graph import RelationGraph

BOT_ROLES = ("adc", "support")

WEIGHT_COUNTER = 1.0          # countering the direct opponent
WEIGHT_VULNERABILITY = 0.8    # being countered hurts almost as much
WEIGHT_ENEMY_BOT_PARTNER = 0.6  # enemy bot off-member (double counter)
WEIGHT_SYNERGY_PARTNER = 0.8  # synergy with your bot-lane duo partner
WEIGHT_SYNERGY_TEAM = 0.4     # synergy with other allies


@dataclass
class Suggestion:
    champion: str
    score: float
    reasons: list[str] = field(default_factory=list)
    breakdown: dict[str, float] = field(default_factory=dict)


def _lane_for(role: str) -> str:
    """Lane label used on counter edges for a given role."""
    return "bot" if role in BOT_ROLES else role


def _counter_component(graph: RelationGraph, candidate: str, enemy: str,
                       lane: str, weight: float,
                       reasons: list[str]) -> float:
    """Net counter score of candidate vs one enemy, with reasons."""
    score = 0.0
    beats = graph.counter_strength(candidate, enemy, lane)
    if beats > 0:
        score += WEIGHT_COUNTER * weight * beats
        reasons.append(f"counters {enemy} ({beats:+.2f})")
    loses = graph.counter_strength(enemy, candidate, lane)
    if loses > 0:
        score -= WEIGHT_VULNERABILITY * weight * loses
        reasons.append(f"countered by {enemy} ({-loses:+.2f})")
    return score


def score_candidate(candidate: str, role: str, draft: DraftState,
                    graph: RelationGraph) -> Suggestion:
    role = resolve_role(role)
    lane = _lane_for(role)
    reasons: list[str] = []
    breakdown: dict[str, float] = {}

    # --- counters ---
    counter_score = 0.0
    if role in BOT_ROLES:
        # Double counter: score against both members of the enemy bot lane.
        enemy_adc = draft.enemy.get("adc")
        enemy_sup = draft.enemy.get("support")
        if enemy_adc:
            counter_score += _counter_component(
                graph, candidate, enemy_adc, lane, 1.0, reasons)
        if enemy_sup:
            counter_score += _counter_component(
                graph, candidate, enemy_sup, lane,
                WEIGHT_ENEMY_BOT_PARTNER, reasons)
    else:
        opponent = draft.enemy.get(role)
        if opponent:
            counter_score += _counter_component(
                graph, candidate, opponent, lane, 1.0, reasons)
    breakdown["counters"] = round(counter_score, 3)

    # --- synergy with locked allies ---
    synergy_score = 0.0
    partner_role = BOT_PARTNER.get(role)
    for ally_role, ally in draft.ally.items():
        if ally_role == role:
            continue
        strength = graph.synergy_strength(candidate, ally)
        if strength <= 0:
            continue
        weight = (WEIGHT_SYNERGY_PARTNER if ally_role == partner_role
                  else WEIGHT_SYNERGY_TEAM)
        synergy_score += weight * strength
        label = "duo partner" if ally_role == partner_role else ally_role
        reasons.append(f"pairs with {ally} [{label}] ({strength:+.2f})")
    breakdown["synergy"] = round(synergy_score, 3)

    total = counter_score + synergy_score
    return Suggestion(champion=candidate, score=round(total, 3),
                      reasons=reasons, breakdown=breakdown)


def suggest(champions: dict[str, Champion], graph: RelationGraph,
            draft: DraftState, role: str, limit: int = 10) -> list[Suggestion]:
    """Ranked suggestions for `role` given the current draft state."""
    role = resolve_role(role)
    unavailable = draft.unavailable()
    results = []
    for name, champ in champions.items():
        if role not in champ.roles or name in unavailable:
            continue
        results.append(score_candidate(name, role, draft, graph))
    results.sort(key=lambda s: (-s.score, s.champion))
    return results[:limit]
