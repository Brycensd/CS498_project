"""Ranking climbers by their hardest send, shared by the leaderboard and the gold ring the
#1 wears on their avatar. No flet imports.

Modeled on climbing-history.org's "Strongest boulderers" list: climbers are ranked by the
hardest grade they have sent, then by how many distinct climbs they have sent at that
grade. Remaining ties are settled alphabetically by name, for a stable order only: the
leaders are everyone tied for first on grade and count.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from core.models import Ascent, Climb, User


@dataclass(frozen=True)
class Standing:
    """One climber's place: their hardest grade and the distinct climbs sent at it."""

    user: User
    max_grade: int
    top_climbs: tuple[Climb, ...]

    @property
    def score(self) -> tuple[int, int]:
        """What ranks a climber: (hardest grade, climbs at it). Higher is better."""
        return (self.max_grade, len(self.top_climbs))


def standings(
    users: Iterable[User],
    ascents: Iterable[Ascent],
    get_climb: Callable[[str], Climb | None],
) -> list[Standing]:
    """Every climber with a send, best first. Climbers without ascents are left out.

    Every ascent style counts as a send. Repeats of the same climb count once, and
    ascents of climbs that no longer exist are ignored.
    """
    sent: dict[str, dict[str, Climb]] = defaultdict(dict)  # user id -> climb id -> climb
    for ascent in ascents:
        climb = get_climb(ascent.climb_id)
        if climb is not None:
            sent[ascent.user_id][climb.id] = climb

    rows: list[Standing] = []
    for user in users:
        climbs = sent.get(user.id)
        if not climbs:
            continue
        max_grade = max(c.grade for c in climbs.values())
        top = sorted((c for c in climbs.values() if c.grade == max_grade), key=lambda c: c.id)
        rows.append(Standing(user, max_grade, tuple(top)))

    # Best score first, then name (id keeps the order stable).
    rows.sort(
        key=lambda r: (-r.max_grade, -len(r.top_climbs), r.user.display_name.casefold(), r.user.id)
    )
    return rows


def leader_ids(ranked: list[Standing]) -> frozenset[str]:
    """Ids of the climbers tied for first (same score as the best); empty with no sends.

    ranked is standings(...), best first.
    """
    if not ranked:
        return frozenset()
    best = ranked[0].score
    return frozenset(s.user.id for s in ranked if s.score == best)


def leaders(
    users: Iterable[User],
    ascents: Iterable[Ascent],
    get_climb: Callable[[str], Climb | None],
) -> frozenset[str]:
    """Ids of the climbers who wear the #1 ring: leader_ids(standings(...))."""
    return leader_ids(standings(users, ascents, get_climb))
