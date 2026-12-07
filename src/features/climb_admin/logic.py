"""Rules for adding, archiving and restoring climbs. No flet imports."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime

from core.models import Climb, TagColor, new_id

# Highest grade offered for an open-ended tag (Pink is V8 and harder).
MAX_GRADE = 17
MAX_HOLD_COLOR_LENGTH = 30


class ClimbFormError(ValueError):
    """A form value that can't be saved. field names the input to show the message on."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def grade_choices(tag: TagColor) -> list[int]:
    """The V-grades a climb with this tag may have, easiest first."""
    low, high = tag.grade_range
    return list(range(low, (high if high is not None else MAX_GRADE) + 1))


def new_climb(
    subsection_id: str | None,
    hold_color: str,
    tag: TagColor | None,
    grade: int | None,
    climb_id: str | None = None,
) -> Climb:
    """Check the add-climb form and build the climb, or raise ClimbFormError.

    Simplification: the form places a climb in one subsection. The model allows a climb to
    cross several (subsection_ids); picking a multi-subsection path can be added later.
    """
    if not subsection_id:
        raise ClimbFormError("subsection", "Choose a subsection")
    color = " ".join(hold_color.split()).title()  # "  light  blue " -> "Light Blue"
    if not color:
        raise ClimbFormError("hold_color", "Enter the hold color")
    if len(color) > MAX_HOLD_COLOR_LENGTH:
        raise ClimbFormError("hold_color", f"At most {MAX_HOLD_COLOR_LENGTH} characters")
    if tag is None:
        raise ClimbFormError("tag", "Choose a tag")
    if grade is None:
        raise ClimbFormError("grade", "Choose a grade")
    if not tag.covers(grade):
        raise ClimbFormError("grade", f"A {tag} tag is {tag.range_label}")
    return Climb(
        id=climb_id or new_id(),
        subsection_ids=(subsection_id,),
        grade=grade,
        tag=tag,
        hold_color=color,
    )


def archive(climb: Climb, when: datetime) -> Climb:
    return replace(climb, archived_at=when)


def restore(climb: Climb) -> Climb:
    return replace(climb, archived_at=None)


def split_climbs(climbs: Iterable[Climb]) -> tuple[list[Climb], list[Climb]]:
    """(active climbs easiest first, archived climbs most recently archived first)."""
    climbs = list(climbs)
    active = sorted((c for c in climbs if not c.is_archived), key=lambda c: (c.grade, c.title))
    archived = sorted(
        (c for c in climbs if c.is_archived), key=lambda c: c.archived_at, reverse=True
    )
    return active, archived


def climb_label(climb: Climb) -> str:
    return f"{climb.grade_label} · {climb.tag} tag"


def archived_label(climb: Climb) -> str:
    return f"{climb_label(climb)} · archived {climb.archived_at:%b} {climb.archived_at.day}"
