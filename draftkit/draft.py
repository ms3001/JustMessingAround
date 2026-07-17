"""Draft state: picks and bans for both teams, by role."""

from dataclasses import dataclass, field

ROLES = ("top", "jungle", "mid", "adc", "support")

ROLE_ALIASES = {
    "top": "top", "t": "top",
    "jungle": "jungle", "jg": "jungle", "jgl": "jungle", "jung": "jungle", "j": "jungle",
    "mid": "mid", "middle": "mid", "m": "mid",
    "adc": "adc", "bot": "adc", "bottom": "adc", "ad": "adc", "carry": "adc",
    "support": "support", "sup": "support", "supp": "support", "s": "support",
}

BOT_PARTNER = {"adc": "support", "support": "adc"}


def resolve_role(text: str) -> str:
    role = ROLE_ALIASES.get(text.strip().lower())
    if role is None:
        raise ValueError(
            f"Unknown role {text!r}. Use one of: {', '.join(ROLES)}")
    return role


@dataclass
class DraftState:
    ally: dict[str, str] = field(default_factory=dict)   # role -> champion
    enemy: dict[str, str] = field(default_factory=dict)  # role -> champion
    bans: set[str] = field(default_factory=set)

    def pick_ally(self, role: str, champion: str) -> None:
        self._check_available(champion)
        self.ally[resolve_role(role)] = champion

    def pick_enemy(self, role: str, champion: str) -> None:
        self._check_available(champion)
        self.enemy[resolve_role(role)] = champion

    def ban(self, champion: str) -> None:
        self._check_available(champion)
        self.bans.add(champion)

    def unavailable(self) -> set[str]:
        return self.bans | set(self.ally.values()) | set(self.enemy.values())

    def _check_available(self, champion: str) -> None:
        if champion in self.unavailable():
            raise ValueError(f"{champion} is already picked or banned.")

    def reset(self) -> None:
        self.ally.clear()
        self.enemy.clear()
        self.bans.clear()
