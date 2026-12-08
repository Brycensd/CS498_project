"""Leaderboard tiers: climbers grouped by the hardest grade they have sent. No flet imports.

The ranking itself (hardest grade, then climbs sent at it, then name) is core.rankings,
which the #1 ring on home and profile avatars uses too.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from core.models import Ascent, Climb, User
from core.rankings import standings


@dataclass(frozen=True)
class Entry:
    """One climber's row: their rank, max grade and the climbs sent at that grade."""

    rank: int
    user: User
    max_grade: int
    top_climbs: tuple[Climb, ...]  # distinct climbs at max_grade

    @property
    def count(self) -> int:
        return len(self.top_climbs)

    @property
    def count_label(self) -> str:
        return f"{self.count} {'climb' if self.count == 1 else 'climbs'}"

    def climbs_label(self, place: Callable[[Climb], str]) -> str:
        """The top climbs, e.g. "Green holds (Triple Barrel), Yellow holds (S-Curve to The Point)".

        place names where a climb is, e.g. GymLayout.climb_path.
        """
        return ", ".join(sorted(f"{c.title} ({place(c)})" for c in self.top_climbs))


@dataclass(frozen=True)
class Tier:
    """All climbers whose hardest send is `grade`, best first."""

    grade: int
    entries: tuple[Entry, ...]

    @property
    def label(self) -> str:
        return f"V{self.grade}"


def build_leaderboard(
    users: Iterable[User],
    ascents: Iterable[Ascent],
    get_climb: Callable[[str], Climb | None],
) -> list[Tier]:
    """Tiers from hardest to easiest, ranked by core.rankings. Climbers without ascents are
    left out; every ascent style counts as a send and repeats of a climb count once."""
    tiers: list[Tier] = []
    current: list[Entry] = []
    for rank, row in enumerate(standings(users, ascents, get_climb), start=1):
        if current and current[0].max_grade != row.max_grade:
            tiers.append(Tier(current[0].max_grade, tuple(current)))
            current = []
        current.append(Entry(rank, row.user, row.max_grade, row.top_climbs))
    if current:
        tiers.append(Tier(current[0].max_grade, tuple(current)))
    return tiers
