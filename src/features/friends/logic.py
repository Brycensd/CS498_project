"""Finding climbers by name and summing up how a friend is doing. No flet imports."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime

from core.models import Ascent, Climb, User


def search_climbers(users: Iterable[User], query: str, me_id: str) -> list[User]:
    """Climbers whose name contains query (ignoring case), A to Z, leaving out yourself.

    An empty query finds nobody, so the results stay empty until the user types.
    """
    query = query.strip().casefold()
    if not query:
        return []
    found = [u for u in users if u.id != me_id and query in u.display_name.casefold()]
    return sorted(found, key=lambda u: (u.display_name.casefold(), u.id))


@dataclass(frozen=True)
class FriendSummary:
    """One friend's row: their hardest send and when they last logged a climb."""

    user: User
    hardest: Climb | None
    last_climbed: datetime | None

    @property
    def label(self) -> str:
        """E.g. "Hardest send V5 · last climbed Dec 7", or "No sends yet"."""
        if self.hardest is None or self.last_climbed is None:
            return "No sends yet"
        day = self.last_climbed
        # Day of month added separately because "%-d" (no leading zero) doesn't work on Windows.
        return f"Hardest send {self.hardest.grade_label} · last climbed {day:%b} {day.day}"


def summarize(user: User, ascents: Iterable[Ascent], climbs: Mapping[str, Climb]) -> FriendSummary:
    """user's summary from their ascents. climbs should include archived ones, so sends of
    climbs since taken down still count (as on the home page); unknown climbs are skipped."""
    mine = [a for a in ascents if a.user_id == user.id and a.climb_id in climbs]
    hardest = max((climbs[a.climb_id] for a in mine), key=lambda c: c.grade, default=None)
    last = max((a.climbed_at for a in mine), default=None)
    return FriendSummary(user, hardest, last)


def friend_summaries(
    friends: Iterable[User], ascents: Iterable[Ascent], climbs: Mapping[str, Climb]
) -> list[FriendSummary]:
    """A summary per friend, A to Z by name."""
    ascents = list(ascents)
    ordered = sorted(friends, key=lambda u: (u.display_name.casefold(), u.id))
    return [summarize(u, ascents, climbs) for u in ordered]
