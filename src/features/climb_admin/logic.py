"""Rules for adding, editing, archiving and restoring climbs, and for editing a section's
photo and subsections. No flet imports."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime

from core.models import Climb, Section, Subsection, TagColor, new_id

# Highest grade offered for an open-ended tag (Pink is V8 and harder).
MAX_GRADE = 17
MAX_HOLD_COLOR_LENGTH = 30
MAX_SUBSECTION_NAME_LENGTH = 30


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


def edited_climb(
    climb: Climb,
    subsection_id: str | None,
    hold_color: str,
    tag: TagColor | None,
    grade: int | None,
) -> Climb:
    """Check the edit form and return the changed climb, or raise ClimbFormError.

    Keeps what the form doesn't show (photo, archive time). The form shows only where a
    climb starts: if that is unchanged, a climb crossing several subsections keeps its whole
    path; picking another subsection replaces the path with that one subsection.
    """
    checked = new_climb(subsection_id, hold_color, tag, grade, climb_id=climb.id)
    starts_same = bool(climb.subsection_ids) and climb.subsection_ids[0] == subsection_id
    return replace(
        climb,
        subsection_ids=climb.subsection_ids if starts_same else checked.subsection_ids,
        hold_color=checked.hold_color,
        tag=checked.tag,
        grade=checked.grade,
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


def photo_path(text: str | None) -> str | None:
    """A photo field's value: an asset path under src/assets or a URL, or None when blank.

    Simplification: the path isn't checked against real files. A wrong path shows the
    image's error placeholder in the Sections tab rather than failing to save.
    """
    text = (text or "").strip()
    return text or None


def edited_section(section: Section, photo: str | None) -> Section:
    return replace(section, wall_image=photo_path(photo))


def edited_subsections(
    subsections: list[Subsection], names: dict[str, str], photos: dict[str, str | None]
) -> list[Subsection]:
    """Check one section's subsection names and photos (keyed by subsection id) and return
    the subsections that changed, or raise ClimbFormError with field "name:<id>".

    Names are tidied like hold colors' spacing but keep their case ("xCubed"), and must be
    unique within the section so the Sections tab's subsection picker stays unambiguous.
    """
    result: list[Subsection] = []
    seen: dict[str, str] = {}
    for sub in subsections:
        name = " ".join(names.get(sub.id, sub.name).split())
        field = f"name:{sub.id}"
        if not name:
            raise ClimbFormError(field, "Enter a name")
        if len(name) > MAX_SUBSECTION_NAME_LENGTH:
            raise ClimbFormError(field, f"At most {MAX_SUBSECTION_NAME_LENGTH} characters")
        if name.casefold() in seen:
            raise ClimbFormError(field, f"Same name as another subsection: {name}")
        seen[name.casefold()] = sub.id
        image = photo_path(photos[sub.id]) if sub.id in photos else sub.image
        new = replace(sub, name=name, image=image)
        if new != sub:
            result.append(new)
    return result


def climb_label(climb: Climb) -> str:
    return f"{climb.grade_label} · {climb.tag} tag"


def archived_label(climb: Climb) -> str:
    return f"{climb_label(climb)} · archived {climb.archived_at:%b} {climb.archived_at.day}"
