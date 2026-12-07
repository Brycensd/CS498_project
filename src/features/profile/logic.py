"""Profile page rules: top send, send history, climb choices and profile edits. No flet imports."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime

from core.layout import GymLayout
from core.models import Ascent, AscentStyle, Climb, User, new_id

MAX_NAME_LENGTH = 40
MAX_BIO_LENGTH = 160

STYLE_LABELS: dict[AscentStyle, str] = {
    AscentStyle.FLASH: "Flash",
    AscentStyle.SEND: "Send",
    AscentStyle.REPEAT: "Repeat",
}

# V-grades a climber can give when logging. Same range as the sections feature's climb
# screen and the database check (features can't import each other).
GRADE_CHOICES: range = range(0, 18)


@dataclass(frozen=True)
class Send:
    """One logged ascent together with the climb it was on."""

    ascent: Ascent
    climb: Climb


def sends(ascents: Iterable[Ascent], get_climb: Callable[[str], Climb | None]) -> list[Send]:
    """The ascents newest first, skipping climbs that no longer exist (e.g. after a reset)."""
    found = []
    for ascent in ascents:
        climb = get_climb(ascent.climb_id)
        if climb is not None:
            found.append(Send(ascent, climb))
    return sorted(found, key=lambda s: s.ascent.climbed_at, reverse=True)


def top_send(history: Iterable[Send]) -> Send | None:
    """The highest-graded send; on a tie, the earliest one (when that grade was first reached).

    Every ascent style (flash, send, repeat) counts, as on the home page.
    """
    return min(history, key=lambda s: (-s.climb.grade, s.ascent.climbed_at), default=None)


def climb_label(climb: Climb, place: str) -> str:
    """E.g. "S-Curve to The Point · Yellow holds · V8"; place is GymLayout.climb_path(climb)."""
    return f"{place} · {climb.title} · {climb.grade_label}"


def send_label(send: Send) -> str:
    """E.g. "Flash · Oct 3"."""
    day = send.ascent.climbed_at
    # Day of month added separately because "%-d" (no leading zero) doesn't work on Windows.
    return f"{STYLE_LABELS[send.ascent.style]} · {day:%b} {day.day}"


def climb_choices(climbs: Iterable[Climb], layout: GymLayout) -> list[tuple[str, str]]:
    """(climb id, label) pairs for the "log a climb" picker, along the gym then by grade."""
    ordered = sorted(climbs, key=lambda c: (layout.climb_sort_key(c), c.grade, c.id))
    return [(c.id, f"{climb_label(c, layout.climb_path(c))} ({c.tag} tag)") for c in ordered]


def new_ascent(
    user_id: str,
    climb_id: str,
    style: AscentStyle,
    now: datetime,
    user_grade: int | None = None,
) -> Ascent:
    if user_grade is not None and user_grade not in GRADE_CHOICES:
        raise ValueError(f"Grade must be V{GRADE_CHOICES.start}–V{GRADE_CHOICES.stop - 1}")
    return Ascent(
        id=new_id(),
        user_id=user_id,
        climb_id=climb_id,
        style=style,
        climbed_at=now,
        user_grade=user_grade,
    )


class ProfileError(ValueError):
    """A profile edit was rejected. `field` is "name" or "bio"; str(err) is shown to the user."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def edit_profile(user: User, name: str, bio: str) -> User:
    """A copy of user with the new name and bio, trimmed. Raises ProfileError if invalid."""
    name = " ".join(name.split())  # trim and collapse runs of spaces
    bio = bio.strip()
    if not name:
        raise ProfileError("name", "Name can't be empty")
    if len(name) > MAX_NAME_LENGTH:
        raise ProfileError("name", f"Name must be at most {MAX_NAME_LENGTH} characters")
    if len(bio) > MAX_BIO_LENGTH:
        raise ProfileError("bio", f"Bio must be at most {MAX_BIO_LENGTH} characters")
    return replace(user, display_name=name, bio=bio)


def initials(name: str) -> str:
    """Up to two initials for when there is no profile picture, e.g. "Daniel Woods" -> "DW"."""
    words = name.split()
    if not words:
        return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()
