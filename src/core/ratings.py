"""Star ratings: what climbers think of a climb, averaged from their logs. No flet imports.

Shared so the climb screen and the search tab's "Top rated" sort agree on one rule: each
climber counts once, with the stars from their most recent log that gave stars.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from core.models import Ascent

# Ratings run from 1.0 to 5.0 with at most one decimal; the database allows the same.
MIN_STARS = 1.0
MAX_STARS = 5.0


@dataclass(frozen=True)
class Rating:
    """A climb's average stars and how many climbers gave them."""

    average: float
    count: int

    @property
    def label(self) -> str:
        """E.g. "★ 4.3", one decimal and none for whole numbers ("★ 4")."""
        return stars_label(self.average)

    @property
    def summary(self) -> str:
        """E.g. "★ 4.3 avg · 3 climbers"."""
        noun = "climber" if self.count == 1 else "climbers"
        return f"{self.label} avg · {self.count} {noun}"


def ratings_by_climb(ascents: Iterable[Ascent]) -> dict[str, Rating]:
    """The rating of every climb with at least one rated log, by climb id."""
    latest: dict[tuple[str, str], Ascent] = {}  # (climb id, user id) -> their latest rated log
    for a in ascents:
        if a.stars is None:
            continue
        key = (a.climb_id, a.user_id)
        seen = latest.get(key)
        if seen is None or a.climbed_at > seen.climbed_at:
            latest[key] = a

    stars: dict[str, list[float]] = {}
    for (climb_id, _user_id), a in latest.items():
        stars.setdefault(climb_id, []).append(a.stars)
    return {cid: Rating(sum(s) / len(s), len(s)) for cid, s in stars.items()}


def stars_label(stars: float) -> str:
    """E.g. "★ 4.5", rounded to one decimal, and "★ 4" for whole numbers."""
    return f"★ {round(stars, 1):g}"


def is_valid_stars(stars: float) -> bool:
    """Whether stars is 1.0 to 5.0 with at most one decimal place."""
    return MIN_STARS <= stars <= MAX_STARS and round(stars, 1) == stars
