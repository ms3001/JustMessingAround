#!/usr/bin/env python3
"""Generate data/champions.json and data/matchups.json from seed_spec.py.

Run from the repo root:

    python scripts/build_seed_data.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import seed_spec  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"


def build_champions() -> dict:
    champions = {}
    for name, roles in sorted(seed_spec.ROLES.items()):
        champions[name] = {
            "name": name,
            "roles": roles,
            "tags": seed_spec.TAGS.get(name, []),
        }
    return {
        "source": "seed",
        "patches": seed_spec.PATCHES,
        "champions": champions,
    }


def build_matchups() -> dict:
    edges = []
    for source, target, lane, score in seed_spec.COUNTERS:
        edges.append({
            "source": source,
            "target": target,
            "type": "counters",
            "lane": lane,
            "score": score,
        })
    for a, b, score in seed_spec.SYNERGIES:
        edges.append({
            "source": a,
            "target": b,
            "type": "synergy",
            "score": score,
        })
    return {"source": "seed", "patches": seed_spec.PATCHES, "edges": edges}


def validate(champions: dict, matchups: dict) -> None:
    known = set(champions["champions"])
    problems = []
    for edge in matchups["edges"]:
        for endpoint in (edge["source"], edge["target"]):
            if endpoint not in known:
                problems.append(f"unknown champion in edge: {endpoint!r} ({edge})")
    if problems:
        raise SystemExit("\n".join(problems))


def main() -> None:
    champions = build_champions()
    matchups = build_matchups()
    validate(champions, matchups)

    DATA_DIR.mkdir(exist_ok=True)
    (DATA_DIR / "champions.json").write_text(
        json.dumps(champions, indent=2) + "\n")
    (DATA_DIR / "matchups.json").write_text(
        json.dumps(matchups, indent=2) + "\n")
    counters = sum(1 for e in matchups["edges"] if e["type"] == "counters")
    synergies = len(matchups["edges"]) - counters
    print(f"Wrote {len(champions['champions'])} champions, "
          f"{counters} counter edges, {synergies} synergy edges.")


if __name__ == "__main__":
    main()
