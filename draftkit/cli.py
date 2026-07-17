"""Interactive draft REPL.

Usage:  python -m draftkit

Commands:
  ban <champ>              ban a champion (either team's ban)
  enemy <role> <champ>     record an enemy pick
  ally <role> <champ>      record one of your team's picks
  suggest <role> [n]       top-n suggestions for the role you still need
  why <champ> <role>       score breakdown for one champion
  graph <champ>            show counter/synergy edges around a champion
  tiers <lane>             DAG tiers of the counter graph for a lane
  board                    show the current draft
  reset                    clear the draft
  help / quit
"""

import shlex
import sys

from draftkit.data import load_champions, load_graph
from draftkit.draft import ROLES, DraftState, resolve_role
from draftkit.names import resolve
from draftkit.suggest import score_candidate, suggest


class Cli:
    def __init__(self):
        self.champions, self.patches = load_champions()
        self.graph = load_graph(patches=self.patches)
        self.draft = DraftState()

    # -- helpers ----------------------------------------------------------

    def _champ(self, query: str) -> str:
        return resolve(query, self.champions)

    # -- commands ---------------------------------------------------------

    def cmd_ban(self, args):
        champ = self._champ(" ".join(args))
        self.draft.ban(champ)
        print(f"Banned {champ}.")

    def _pick(self, team: str, args):
        if len(args) < 2:
            raise ValueError(f"usage: {team} <role> <champ>")
        role = resolve_role(args[0])
        champ = self._champ(" ".join(args[1:]))
        if team == "ally":
            self.draft.pick_ally(role, champ)
        else:
            self.draft.pick_enemy(role, champ)
        print(f"{team.capitalize()} {role}: {champ}.")

    def cmd_ally(self, args):
        self._pick("ally", args)

    def cmd_enemy(self, args):
        self._pick("enemy", args)

    def cmd_suggest(self, args):
        if not args:
            raise ValueError("usage: suggest <role> [n]")
        role = resolve_role(args[0])
        limit = int(args[1]) if len(args) > 1 else 8
        results = suggest(self.champions, self.graph, self.draft, role, limit)
        if not results:
            print("No candidates (everything picked/banned?).")
            return
        print(f"\nSuggestions for {role}:")
        for i, s in enumerate(results, 1):
            reasons = "; ".join(s.reasons) if s.reasons else "no data yet"
            print(f"  {i:>2}. {s.champion:<14} {s.score:+.2f}  {reasons}")
        print()

    def cmd_why(self, args):
        if len(args) < 2:
            raise ValueError("usage: why <champ> <role>")
        champ = self._champ(args[0])
        role = resolve_role(args[1])
        s = score_candidate(champ, role, self.draft, self.graph)
        print(f"{s.champion} as {role}: total {s.score:+.2f}")
        for key, value in s.breakdown.items():
            print(f"  {key}: {value:+.2f}")
        for reason in s.reasons:
            print(f"  - {reason}")

    def cmd_graph(self, args):
        champ = self._champ(" ".join(args))
        print(f"\n{champ}")
        rows = [
            ("beats", self.graph.countered_by(champ)),
            ("loses to", self.graph.counters_of(champ)),
            ("pairs with", self.graph.synergies_of(champ)),
        ]
        for label, entries in rows:
            if entries:
                joined = ", ".join(f"{name} ({score:+.2f})"
                                   for name, score in entries)
                print(f"  {label:<10} {joined}")
        print()

    def cmd_tiers(self, args):
        if not args:
            raise ValueError("usage: tiers <lane>  (top/jungle/mid/bot)")
        lane = args[0].lower()
        lane = "bot" if lane in ("bot", "adc", "support") else resolve_role(lane)
        tiers = self.graph.topological_tiers(lane)
        print(f"\nCounter DAG tiers for {lane} "
              f"(tier 0 = countered by nothing here; cycles collapsed):")
        for i, tier in enumerate(tiers):
            names = ", ".join(
                "{" + ", ".join(sorted(group)) + "}" if len(group) > 1
                else next(iter(group))
                for group in tier)
            print(f"  tier {i}: {names}")
        print()

    def cmd_board(self, args):
        print("\n         ally            enemy")
        for role in ROLES:
            print(f"  {role:<8} {self.draft.ally.get(role, '-'):<15} "
                  f"{self.draft.enemy.get(role, '-')}")
        bans = ", ".join(sorted(self.draft.bans)) or "-"
        print(f"  bans: {bans}\n")

    def cmd_reset(self, args):
        self.draft.reset()
        print("Draft cleared.")

    def cmd_help(self, args):
        print(__doc__)

    # -- loop --------------------------------------------------------------

    def run(self):
        print(f"draftkit -- {len(self.champions)} champions loaded "
              f"(patches: {', '.join(self.patches) or 'unknown'}).")
        print("Type 'help' for commands.\n")
        while True:
            try:
                line = input("draft> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not line:
                continue
            parts = shlex.split(line)
            command, args = parts[0].lower(), parts[1:]
            if command in ("quit", "exit", "q"):
                return
            handler = getattr(self, f"cmd_{command}", None)
            if handler is None:
                print(f"Unknown command {command!r}; try 'help'.")
                continue
            try:
                handler(args)
            except ValueError as exc:
                print(f"error: {exc}")


def main():
    Cli().run()


if __name__ == "__main__":
    sys.exit(main())
