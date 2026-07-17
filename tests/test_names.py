import pytest

from draftkit.names import (AmbiguousChampionError, UnknownChampionError,
                            normalize, resolve)

POOL = ["Kai'Sa", "Kog'Maw", "Morgana", "Mordekaiser", "Miss Fortune",
        "Jarvan IV", "Renata Glasc", "Lee Sin", "Leona"]


def test_normalize_strips_punctuation_and_case():
    assert normalize("Kai'Sa") == "kaisa"
    assert normalize("Jarvan IV") == "jarvaniv"


def test_exact_normalized_match():
    assert resolve("kaisa", POOL) == "Kai'Sa"
    assert resolve("MISS FORTUNE", POOL) == "Miss Fortune"
    assert resolve("renata glasc", POOL) == "Renata Glasc"


def test_unique_prefix_match():
    assert resolve("morg", POOL) == "Morgana"
    assert resolve("kog", POOL) == "Kog'Maw"


def test_ambiguous_prefix_raises():
    with pytest.raises(AmbiguousChampionError) as exc:
        resolve("mor", POOL)
    assert set(exc.value.matches) == {"Morgana", "Mordekaiser"}


def test_unknown_raises_with_suggestions():
    with pytest.raises(UnknownChampionError):
        resolve("notachamp", POOL)


def test_substring_match():
    assert resolve("fortune", POOL) == "Miss Fortune"
