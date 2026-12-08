"""Filtering, sorting and display text for sections and climbs. No flet imports.

Labels for places ("Back 1", "S-Curve to The Point") come from core.layout.GymLayout.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from core.models import Ascent, AscentStyle, Climb, Comment, Role, User, new_id
from core.ratings import MAX_STARS, MIN_STARS, is_valid_stars, ratings_by_climb, stars_label

# Same labels as the profile feature's log form (features can't import each other).
STYLE_LABELS: dict[AscentStyle, str] = {
    AscentStyle.FLASH: "Flash",
    AscentStyle.SEND: "Send",
    AscentStyle.REPEAT: "Repeat",
}

# V-grades a climber can give when logging; the database allows the same range.
GRADE_CHOICES: range = range(0, 18)

MAX_COMMENT_LENGTH = 500


class SortOrder(StrEnum):
    GRADE_ASC = "grade_asc"
    GRADE_DESC = "grade_desc"


SORT_LABELS: dict[SortOrder, str] = {
    SortOrder.GRADE_ASC: "Easiest",
    SortOrder.GRADE_DESC: "Hardest",
}


@dataclass(frozen=True)
class ClimbFilter:
    """Empty fields mean "no restriction"."""

    min_grade: int | None = None
    max_grade: int | None = None
    hold_colors: frozenset[str] = frozenset()
    # Climbs that touch this subsection, including ones that only cross through it.
    subsection_id: str | None = None

    def matches(self, climb: Climb) -> bool:
        if self.min_grade is not None and climb.grade < self.min_grade:
            return False
        if self.max_grade is not None and climb.grade > self.max_grade:
            return False
        if self.subsection_id is not None and self.subsection_id not in climb.subsection_ids:
            return False
        return not self.hold_colors or climb.hold_color in self.hold_colors


def filter_climbs(climbs: Iterable[Climb], climb_filter: ClimbFilter) -> list[Climb]:
    return [c for c in climbs if climb_filter.matches(c)]


def sort_climbs(climbs: Iterable[Climb], order: SortOrder) -> list[Climb]:
    # Ties are broken by title (then id) so the list order never jumps around.
    if order is SortOrder.GRADE_ASC:
        return sorted(climbs, key=lambda c: (c.grade, c.title, c.id))
    return sorted(climbs, key=lambda c: (-c.grade, c.title, c.id))  # GRADE_DESC


def available_hold_colors(climbs: Iterable[Climb]) -> list[str]:
    return sorted({c.hold_color for c in climbs})


def grade_span(climbs: Iterable[Climb]) -> str:
    grades = [c.grade for c in climbs]
    if not grades:
        return "No climbs"
    low, high = min(grades), max(grades)
    return f"V{low}" if low == high else f"V{low}–V{high}"


def section_summary(climbs: list[Climb]) -> str:
    """Subtitle for a section, e.g. "3 climbs · V0–V4"."""
    if not climbs:
        return "No climbs"
    noun = "climb" if len(climbs) == 1 else "climbs"
    return f"{len(climbs)} {noun} · {grade_span(climbs)}"


def climb_subtitle(climb: Climb, path: str) -> str:
    """Subtitle in the climb list, e.g. "Green tag · V2 · S-Curve to The Point".

    path is GymLayout.climb_path(climb), so climbs that cross subsections stand out.
    """
    return f"{climb.tag} tag · {climb.grade_label} · {path}"


def climb_details(
    climb: Climb, location: str, user_grade: str | None = None, rating: str | None = None
) -> list[tuple[str, str]]:
    """(label, value) rows for the climb detail screen; the label is shown first.

    location is GymLayout.climb_location(climb), e.g. "S-Curve · Back 1". user_grade is
    user_grade_summary(...), shown right under the setter's grade when given; rating is
    rating_summary(...), shown after it when given.
    """
    grades = [("Grade", climb.grade_label)]
    if user_grade is not None:
        grades.append(("User grade", user_grade))
    if rating is not None:
        grades.append(("Rating", rating))
    return [
        *grades,
        ("Tag", f"{climb.tag} ({climb.tag.range_label})"),
        ("Hold color", climb.hold_color),
        ("Location", location),
    ]


def continues_from(home_wall_name: str) -> str:
    """Note on a section card shown on a second wall, e.g. "Continues from the Middle Wall"."""
    return f"Continues from the {home_wall_name}"


# Logging, user grades and comments on the climb screen


def new_ascent(
    user_id: str,
    climb_id: str,
    style: AscentStyle,
    user_grade: int | None,
    now: datetime,
    stars: float | None = None,
) -> Ascent:
    if user_grade is not None and user_grade not in GRADE_CHOICES:
        raise ValueError(f"Grade must be V{GRADE_CHOICES.start}–V{GRADE_CHOICES.stop - 1}")
    if stars is not None and not is_valid_stars(stars):
        raise ValueError(STARS_HINT)
    return Ascent(
        id=new_id(),
        user_id=user_id,
        climb_id=climb_id,
        style=style,
        climbed_at=now,
        user_grade=user_grade,
        stars=stars,
    )


def user_grades(ascents: Iterable[Ascent]) -> list[int]:
    """One grade per climber: the one from their most recent log that gave a grade."""
    latest: dict[str, Ascent] = {}
    for a in ascents:
        if a.user_grade is None:
            continue
        seen = latest.get(a.user_id)
        if seen is None or a.climbed_at > seen.climbed_at:
            latest[a.user_id] = a
    return [a.user_grade for a in latest.values()]


def user_grade_summary(ascents: Iterable[Ascent]) -> str:
    """The "User grade" row, e.g. "V4.7 avg · 3 climbers", or "Not graded yet"."""
    grades = user_grades(ascents)
    if not grades:
        return "Not graded yet"
    average = round(sum(grades) / len(grades), 1)
    shown = f"{average:g}"  # 5.0 -> "5", 4.7 -> "4.7"
    noun = "climber" if len(grades) == 1 else "climbers"
    return f"V{shown} avg · {len(grades)} {noun}"


STARS_HINT = f"A number from {MIN_STARS:g} to {MAX_STARS:g}, e.g. 4.5"


def parse_stars(text: str) -> float | None:
    """The rating typed into the log form: None when left empty, else 1.0–5.0 with at most
    one decimal. Raises ValueError with STARS_HINT for anything else."""
    text = text.strip().replace(",", ".")  # some phone keyboards type a decimal comma
    if not text:
        return None
    try:
        stars = float(text)
    except ValueError:
        raise ValueError(STARS_HINT) from None
    if not is_valid_stars(stars):
        raise ValueError(STARS_HINT)
    return stars


def rating_summary(climb_id: str, ascents: Iterable[Ascent]) -> str:
    """The "Rating" row, e.g. "★ 4.3 avg · 3 climbers", or "Not rated yet"."""
    rating = ratings_by_climb(ascents).get(climb_id)
    return rating.summary if rating is not None else "Not rated yet"


def logged_label(my_ascents: list[Ascent]) -> str:
    """Under the log form, e.g. "You've logged this 2 times"."""
    if not my_ascents:
        return "You haven't logged this climb yet"
    times = "once" if len(my_ascents) == 1 else f"{len(my_ascents)} times"
    return f"You've logged this {times}"


class CommentError(ValueError):
    """A comment was rejected; str(err) is shown under the comment box."""


def new_comment(user_id: str, climb_id: str, text: str, now: datetime) -> Comment:
    """A comment with the text trimmed. Raises CommentError if it's empty or too long."""
    text = text.strip()
    if not text:
        raise CommentError("Write something first")
    if len(text) > MAX_COMMENT_LENGTH:
        raise CommentError(f"Comments must be at most {MAX_COMMENT_LENGTH} characters")
    return Comment(id=new_id(), climb_id=climb_id, user_id=user_id, text=text, created_at=now)


def comment_meta(author: str, created_at: datetime) -> str:
    """Line under a comment, e.g. "Daniel Woods · Dec 7"."""
    return f"{author} · {_day(created_at)}"


def ascent_meta(ascent: Ascent) -> str:
    """Line under a climber's name in the climb's logs, e.g. "Flash · V5 · ★ 4.5 · Dec 7".

    The grade and stars are left out when the climber didn't give them.
    """
    parts = [STYLE_LABELS[ascent.style]]
    if ascent.user_grade is not None:
        parts.append(f"V{ascent.user_grade}")
    if ascent.stars is not None:
        parts.append(stars_label(ascent.stars))
    parts.append(_day(ascent.climbed_at))
    return " · ".join(parts)


def _day(when: datetime) -> str:
    # Day of month added separately because "%-d" (no leading zero) doesn't work on Windows.
    return f"{when:%b} {when.day}"


def can_delete(user: User | None, author_id: str) -> bool:
    """Whether user may delete a comment or log written by author_id: their own, or
    anyone's if they are staff. Guests never may. Matches the database's delete policies."""
    if user is None:
        return False
    return user.id == author_id or user.role.at_least(Role.EMPLOYEE)
