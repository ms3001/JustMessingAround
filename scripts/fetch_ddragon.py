#!/usr/bin/env python3
"""Fetch champion data for the last N patches from Riot's Data Dragon.

Data Dragon is Riot's free, keyless static-data CDN. This script:
  1. pulls the version list,
  2. keeps the newest 3 distinct patches (by major.minor),
  3. downloads each patch's champion catalogue,
  4. merges them (champions present in ANY of the 3 patches are kept),
  5. assigns roles from the curated map in seed_spec.py, falling back to a
     tag-based heuristic for champions we haven't curated yet,
  6. writes data/champions.json in the same format as the seed data.

Run from the repo root, with normal internet access:

    python scripts/fetch_ddragon.py [--patches 3]

NOTE: Data Dragon has no matchup winrates -- it only covers static champion
data. Counter/synergy statistics need a match-data source (Riot Match-V5 API
with a key, or a stats-site export); see the README roadmap. Until then,
data/matchups.json stays curated.
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import seed_spec  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSIONS_URL = "https://ddragon.leagueoflegends.com/api/versions.json"
CHAMPIONS_URL = "https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/champion.json"

# Fallback lane guess when a champion isn't in the curated role map.
TAG_TO_ROLE = {
    "Marksman": ["adc"],
    "Support": ["support"],
    "Tank": ["top"],
    "Fighter": ["top"],
    "Mage": ["mid"],
    "Assassin": ["mid"],
}


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def latest_patches(versions: list[str], count: int) -> list[str]:
    """Newest `count` full versions with distinct major.minor."""
    picked, seen = [], set()
    for version in versions:  # versions.json is newest-first
        parts = version.split(".")
        if len(parts) < 2 or not parts[0].isdigit():
            continue  # skip lolpatch_* style legacy entries
        key = f"{parts[0]}.{parts[1]}"
        if key in seen:
            continue
        seen.add(key)
        picked.append(version)
        if len(picked) == count:
            break
    return picked


def roles_for(name: str, tags: list[str]) -> list[str]:
    if name in seed_spec.ROLES:
        return seed_spec.ROLES[name]
    for tag in tags:
        if tag in TAG_TO_ROLE:
            return TAG_TO_ROLE[tag]
    return ["mid"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patches", type=int, default=3)
    parser.add_argument("--out", type=Path,
                        default=REPO_ROOT / "data" / "champions.json")
    args = parser.parse_args()

    print("Fetching version list ...")
    versions = get_json(VERSIONS_URL)
    patches = latest_patches(versions, args.patches)
    print(f"Using patches: {', '.join(patches)}")

    champions: dict[str, dict] = {}
    for version in patches:
        print(f"Fetching champion catalogue for {version} ...")
        catalogue = get_json(CHAMPIONS_URL.format(version=version))["data"]
        for entry in catalogue.values():
            name = entry["name"]
            if name not in champions:
                champions[name] = {
                    "name": name,
                    "roles": roles_for(name, entry.get("tags", [])),
                    "tags": entry.get("tags", []),
                }

    payload = {
        "source": "ddragon",
        # store just major.minor -- that's what matchup stats key on
        "patches": [".".join(v.split(".")[:2]) for v in patches],
        "champions": dict(sorted(champions.items())),
    }
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Wrote {len(champions)} champions to {args.out}")


if __name__ == "__main__":
    main()
