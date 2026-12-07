"""Searching, sorting and display text for climbs across the gym. No flet imports."""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum

from core.layout import GymLayout
from core.models import Climb


class SortOrder(StrEnum):
    GRADE_ASC = "grade_asc"
    GRADE_DESC = "grade_desc"
    LOCATION = "location"


SORT_LABELS: dict[SortOrder, str] = {
    SortOrder.GRADE_ASC: "Easiest",
    SortOrder.GRADE_DESC: "Hardest",
    SortOrder.LOCATION: "Location",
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
    climbs: Iterable[Climb], query: str, order: SortOrder, layout: GymLayout
) -> list[Climb]:
    """Climbs matching query in the given order."""
    hits = [c for c in climbs if matches(c, query, layout.place_names(c))]
    # Ties are broken by title (then id) so the list order never jumps around.
    if order is SortOrder.GRADE_ASC:
        return sorted(hits, key=lambda c: (c.grade, c.title, c.id))
    if order is SortOrder.GRADE_DESC:
        return sorted(hits, key=lambda c: (-c.grade, c.title, c.id))
    return sorted(hits, key=lambda c: (layout.climb_sort_key(c), c.grade, c.title, c.id))


def result_subtitle(climb: Climb, location: str) -> str:
    """Subtitle in the results list, e.g. "Blue tag · V5 · S-Curve · Back 1"."""
    return f"{climb.tag} tag · {climb.grade_label} · {location}"


def climb_details(climb: Climb, location: str) -> list[tuple[str, str]]:
    """(label, value) rows for the climb detail screen; the label is shown first."""
    return [
        ("Grade", climb.grade_label),
        ("Tag", f"{climb.tag} ({climb.tag.range_label})"),
        ("Hold color", climb.hold_color),
        ("Location", location),
    ]
