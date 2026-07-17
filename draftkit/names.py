"""Fuzzy champion-name resolution ("kaisa" -> "Kai'Sa", "morg" -> "Morgana")."""

import re


class UnknownChampionError(ValueError):
    def __init__(self, query: str, suggestions: list[str] | None = None):
        self.query = query
        self.suggestions = suggestions or []
        hint = f" Did you mean: {', '.join(self.suggestions)}?" if self.suggestions else ""
        super().__init__(f"Unknown champion {query!r}.{hint}")


class AmbiguousChampionError(ValueError):
    def __init__(self, query: str, matches: list[str]):
        self.query = query
        self.matches = matches
        super().__init__(
            f"{query!r} is ambiguous: {', '.join(sorted(matches))}")


def normalize(name: str) -> str:
    """Lowercase and strip everything but letters/digits."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def resolve(query: str, names: list[str] | dict) -> str:
    """Resolve a user-typed name against the champion pool.

    Match order: exact normalized match, then unique prefix, then unique
    substring. Raises UnknownChampionError / AmbiguousChampionError.
    """
    pool = list(names)
    norm_query = normalize(query)
    if not norm_query:
        raise UnknownChampionError(query)

    by_norm = {normalize(n): n for n in pool}
    if norm_query in by_norm:
        return by_norm[norm_query]

    prefix = [n for norm, n in by_norm.items() if norm.startswith(norm_query)]
    if len(prefix) == 1:
        return prefix[0]
    if len(prefix) > 1:
        raise AmbiguousChampionError(query, prefix)

    substring = [n for norm, n in by_norm.items() if norm_query in norm]
    if len(substring) == 1:
        return substring[0]
    if len(substring) > 1:
        raise AmbiguousChampionError(query, substring)

    close = [n for norm, n in by_norm.items()
             if norm[:3] == norm_query[:3]]
    raise UnknownChampionError(query, sorted(close)[:5])
