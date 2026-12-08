"""Profile page rules: top send, send history, climb choices and profile edits. No flet imports."""

from __future__ import annotations

import io
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime

from PIL import Image, ImageOps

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


# Profile pictures. Picked files may be full-size phone photos; prepare_picture shrinks
# them to at most PICTURE_SIZE pixels a side, well under the avatars bucket's 5 MB limit.
PICTURE_EXTENSIONS = ("jpg", "jpeg", "png", "webp", "gif")
MAX_PICTURE_BYTES = 30 * 1024 * 1024
PICTURE_SIZE = 512


class PictureError(ValueError):
    """A picked profile picture was rejected; str(err) is shown to the user."""


def prepare_picture(file_name: str, data: bytes | None) -> tuple[bytes, str]:
    """The picture to upload and its extension: turned upright, shrunk and saved as JPEG,
    or PNG if it has see-through parts. Raises PictureError if it can't be used.

    Phone cameras store photos as the sensor saw them plus an EXIF tag saying how to turn
    them; image viewers apply the tag, but the app shows the raw pixels, so apply it here.
    """
    extension = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if extension not in PICTURE_EXTENSIONS:
        raise PictureError("Pick a JPG, PNG, WebP or GIF picture")
    if not data:
        raise PictureError("Couldn't read that picture; try another one")
    if len(data) > MAX_PICTURE_BYTES:
        raise PictureError(f"Pictures must be at most {MAX_PICTURE_BYTES // (1024 * 1024)} MB")
    try:
        with Image.open(io.BytesIO(data)) as picked:
            image = ImageOps.exif_transpose(picked)  # a copy, upright, without the tag
    except (OSError, ValueError, Image.DecompressionBombError):
        raise PictureError("Couldn't read that picture; try another one") from None
    image.thumbnail((PICTURE_SIZE, PICTURE_SIZE))
    out = io.BytesIO()
    if "A" in image.getbands() or "transparency" in image.info:
        image.save(out, "PNG", optimize=True)
        return out.getvalue(), "png"
    image.convert("RGB").save(out, "JPEG", quality=85)
    return out.getvalue(), "jpg"


def initials(name: str) -> str:
    """Up to two initials for when there is no profile picture, e.g. "Daniel Woods" -> "DW"."""
    words = name.split()
    if not words:
        return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()
