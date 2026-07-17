# draftkit — League of Legends draft assistant

A drafting tool for solo queue: plug in champions as they are picked and
banned, and get ranked suggestions that counter the enemy laner(s) and fit
your composition. Built as an MVP focused on **lane counters**, with a
longer-term goal of modeling pro-play drafting.

## Quickstart

No dependencies for the core tool (Python ≥ 3.10):

```bash
# Interactive CLI
python -m draftkit

# Web UI — serve the repo root, then open http://localhost:8000/web/
python -m http.server

# Tests
pip install pytest && python -m pytest
```

A typical CLI session:

```
draft> ban zed
draft> enemy top yasuo
draft> enemy adc draven
draft> enemy sup leona
draft> ally adc kogmaw
draft> suggest support
   1. Braum   +1.08  counters Draven (+0.60); pairs with Kog'Maw [duo partner] (+0.60)
   2. Milio   +0.84  counters Leona (+0.60); pairs with Kog'Maw [duo partner] (+0.60)
   3. Lulu    +0.72  pairs with Kog'Maw [duo partner] (+0.90)
   ...
```

Champion names are fuzzy: `kogmaw`, `morg`, `jarvan` all resolve.

## How suggestions are scored

Champion relations live in a **directed graph** with two edge types:

- `counters` — directed: *A → B* means A beats B when they meet in lane.
- `synergy` — undirected: the two work well on the same team.

For a candidate champion in a given role:

| component | weight | notes |
|---|---|---|
| counters direct opponent | 1.0 | |
| countered **by** opponent | −0.8 | being countered hurts almost as much |
| counters enemy bot *partner* | 0.6 | bot lane only, see below |
| synergy with your duo partner | 0.8 | bot lane only |
| synergy with other locked allies | 0.4 | cross-role wombos (Malphite + Yasuo) |

**Bot lane is a double counter.** ADC and support candidates are scored
against *both* members of the enemy bot lane — the enemy ADC at full weight
(it's the scaling threat), the enemy support at reduced weight — plus synergy
with your own duo partner. That's how "supports that counter the enemy ADC"
(Braum into Draven, Morgana into Blitzcrank) surface next to "ADCs that
counter the enemy ADC" and "supports that fit your ADC" (Lulu under Kog'Maw).

Every suggestion carries its reasons, so the tool tells you *why*:
`counters Draven (+0.60); pairs with Kog'Maw [duo partner] (+0.60)`.

## The DAG view

Raw counter relations contain cycles (rock–paper–scissors is the nature of a
healthy meta), so the full graph is **not** acyclic. `RelationGraph.condensation()`
collapses strongly-connected components (mutual/cyclic counter groups) into
meta-nodes, which is guaranteed to be a DAG. `topological_tiers()` layers it:
tier 0 champions are countered by nothing in the lane, each later tier is
countered only by earlier tiers. Try it in the CLI:

```
draft> tiers bot
  tier 0: Lucian, Sivir, Morgana, Braum, Janna, ...
  tier 1: Draven, Caitlyn, Thresh, Leona, ...
  tier 2: Vayne, Kog'Maw, Twitch, ...
```

## Data

`data/champions.json` and `data/matchups.json` ship with **hand-curated seed
data** (89 champions, ~220 relation edges) so everything works offline.

- **Champions from the last 3 patches:** `python scripts/fetch_ddragon.py`
  pulls the newest three patches from Riot's free Data Dragon CDN (no API key)
  and regenerates `champions.json`. Champions present in *any* of the three
  patches are included.
- **Matchup statistics:** edges support per-patch stats
  (`{"26.14": {"winrate": 0.55, "games": 8200}}`) and the graph converts them
  to strengths — newer patches weigh more (0.5/0.3/0.2) and low-sample
  matchups are discounted. Data Dragon doesn't expose winrates, so filling
  these needs a match-data source (Riot Match-V5 API with a key, or a stats
  export). Until then the curated scores in `scripts/seed_spec.py` are used —
  edit that file and rerun `python scripts/build_seed_data.py` to tune them.

## Layout

```
draftkit/          core package (no dependencies)
  graph.py         relation graph, edge strengths, SCC condensation → DAG
  suggest.py       scoring engine (lane counters, bot double counter, synergy)
  draft.py         picks/bans state
  names.py         fuzzy champion-name resolution
  cli.py           interactive REPL
scripts/
  seed_spec.py     curated roles + counter/synergy tables
  build_seed_data.py  regenerate data/*.json from the spec
  fetch_ddragon.py    fetch real champion data for the last 3 patches
web/index.html     single-file web UI (mirrors the Python scoring)
data/              generated JSON consumed by both UIs
tests/             pytest suite
```

## Roadmap

1. **Real matchup stats** — a Match-V5 crawler (needs a `RIOT_API_KEY`) or
   stats-site importer writing per-patch winrate/games onto edges; the graph
   already consumes that format.
2. **Full draft context** — score against the whole enemy team (team-wide
   damage mix, engage vs. disengage), not just the lane opponent.
3. **Pro play** — flex picks, lane swaps, ban-phase valuation, and priority
   modeling on top of the same relation graph.
