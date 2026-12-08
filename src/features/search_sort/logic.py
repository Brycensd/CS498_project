"""Searching, sorting and display text for climbs across the gym. No flet imports."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import StrEnum

from core.layout import GymLayout
from core.models import Climb
from core.ratings import Rating


class SortOrder(StrEnum):
    GRADE_ASC = "grade_asc"
    GRADE_DESC = "grade_desc"
    LOCATION = "location"
    TOP_RATED = "top_rated"


SORT_LABELS: dict[SortOrder, str] = {
    SortOrder.GRADE_ASC: "Easiest",
    SortOrder.GRADE_DESC: "Hardest",
    SortOrder.LOCATION: "Location",
    SortOrder.TOP_RATED: "Top rated",
}


def matches(climb: Climb, query: str, places: str = "") -> bool:
    """Case-insensitive match on title, tag, hold color and places.

    places is GymLayout.place_names(climb): subsection and wall names, so "point" finds
    climbs on The Point. Grades and section numbers are left out on purpose: "3" would
    match both V3 and Back 3.
    """
    text = f"{climb.title} {climb.tag} {climb.hold_color} {places}".lower()
    return query.strip().lower() in text


def search_climbs(
    climbs: Iterable[Climb],
    query: str,
    order: SortOrder,
    layout: GymLayout,
    ratings: Mapping[str, Rating] | None = None,
) -> list[Climb]:
    """Climbs matching query in the given order.

    ratings is core.ratings.ratings_by_climb(...), used by TOP_RATED: highest average first,
    more ratings first among equal averages, and unrated climbs last.
    """
    hits = [c for c in climbs if matches(c, query, layout.place_names(c))]
    # Ties are broken by title (then id) so the list order never jumps around.
    if order is SortOrder.TOP_RATED:
        ratings = ratings or {}

        def rating_key(c: Climb) -> tuple[float, int]:
            r = ratings.get(c.id)
            return (-r.average, -r.count) if r is not None else (1.0, 0)

        return sorted(hits, key=lambda c: (*rating_key(c), c.grade, c.title, c.id))
    if order is SortOrder.GRADE_ASC:
        return sorted(hits, key=lambda c: (c.grade, c.title, c.id))
    if order is SortOrder.GRADE_DESC:
        return sorted(hits, key=lambda c: (-c.grade, c.title, c.id))
    return sorted(hits, key=lambda c: (layout.climb_sort_key(c), c.grade, c.title, c.id))


def result_subtitle(climb: Climb, location: str, rating: Rating | None = None) -> str:
    """Subtitle in the results list, e.g. "Blue tag · V5 · ★ 4.3 · S-Curve · Back 1".

    The rating is left out for climbs nobody has rated.
    """
    stars = f" · {rating.label}" if rating is not None else ""
    return f"{climb.tag} tag · {climb.grade_label}{stars} · {location}"


def climb_details(
    climb: Climb, location: str, rating: Rating | None = None
) -> list[tuple[str, str]]:
    """(label, value) rows for the climb detail screen; the label is shown first."""
    return [
        ("Grade", climb.grade_label),
        ("Rating", rating.summary if rating is not None else "Not rated yet"),
        ("Tag", f"{climb.tag} ({climb.tag.range_label})"),
        ("Hold color", climb.hold_color),
        ("Location", location),
    ]
