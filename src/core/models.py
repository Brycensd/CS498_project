"""Shared domain models.

All models are frozen dataclasses so they can be passed between features safely.
Ids are strings so server-generated UUIDs can replace the seeded ids later.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


def new_id() -> str:
    return uuid.uuid4().hex


@dataclass(frozen=True, slots=True)
class Gym:
    id: str
    name: str


@dataclass(frozen=True, slots=True)
class Wall:
    """One of the gym's big walls (Front, Middle, Back), each split into numbered sections."""

    id: str
    gym_id: str
    name: str  # "Back Wall"
    short_name: str  # "Back", for section labels like "Back 1"
    position: int  # display order, from 1


@dataclass(frozen=True, slots=True)
class Section:
    """A numbered stretch of a wall, made of named subsections.

    Numbers start at 1 on every wall and carry no meaning beyond order; a section is known
    by its wall and number ("Back 1") or by its subsections' names.
    """

    id: str
    wall_id: str
    number: int
    # Photo of the whole section: an asset path relative to src/assets
    # (e.g. "walls/back/s1_scurve_point.jpg") or a URL. ft.Image accepts both, so photos
    # can move to a server without a model change.
    wall_image: str | None = None
    # A section that wraps around onto a second wall is numbered on wall_id and also
    # listed on this wall. None for every ordinary section.
    also_on_wall_id: str | None = None


@dataclass(frozen=True, slots=True)
class Subsection:
    """A named face within a section, e.g. "S-Curve". Usually two per section, sometimes three."""

    id: str
    section_id: str
    name: str
    position: int  # order within the section, from 1
    image: str | None = None  # asset path or URL, like Section.wall_image


class TagColor(StrEnum):
    """The gym's colored difficulty tags, easiest to hardest.

    A tag marks a climb's difficulty band and is independent of the hold color.
    """

    RED = "Red"
    YELLOW = "Yellow"
    GREEN = "Green"
    WHITE = "White"
    BLUE = "Blue"
    BLACK = "Black"
    PURPLE = "Purple"
    ORANGE = "Orange"
    PINK = "Pink"

    @property
    def grade_range(self) -> tuple[int, int | None]:
        """Inclusive (lowest, highest) V-grade this tag covers; highest is None if open-ended."""
        return TAG_GRADE_RANGES[self]

    @property
    def range_label(self) -> str:
        low, high = self.grade_range
        if high is None:
            return f"V{low}+"
        return f"V{low}" if low == high else f"V{low}–V{high}"

    def covers(self, grade: int) -> bool:
        low, high = self.grade_range
        return low <= grade and (high is None or grade <= high)


# Red, Yellow, Green and Pink are from the gym. Assumption: White through Orange continue
# the pattern of three grades, each starting one grade higher than the previous tag.
# Correct this table if the gym's chart differs; nothing else hard-codes the ranges.
TAG_GRADE_RANGES: dict[TagColor, tuple[int, int | None]] = {
    TagColor.RED: (0, 0),
    TagColor.YELLOW: (0, 2),
    TagColor.GREEN: (1, 3),
    TagColor.WHITE: (2, 4),
    TagColor.BLUE: (3, 5),
    TagColor.BLACK: (4, 6),
    TagColor.PURPLE: (5, 7),
    TagColor.ORANGE: (6, 8),
    TagColor.PINK: (8, None),  # V8 and harder
}


@dataclass(frozen=True, slots=True)
class Climb:
    id: str
    # Where the climb is: the subsections it touches, from start to finish. Usually one;
    # a climb can cross into neighboring subsections, even ones in another section. Its
    # sections and walls follow from these (see core.layout.GymLayout).
    subsection_ids: tuple[str, ...]
    # Assumption: bouldering only, so grades are V-scale numbers (V0 = 0). Stored as int
    # so sorting and range filters never re-parse strings. Revisit if rope grades are added.
    grade: int
    tag: TagColor  # difficulty tag; its range should contain `grade`
    hold_color: str  # any color, unrelated to the tag, e.g. "Pink"
    image: str | None = None
    # When staff took the climb down. Archived climbs leave climb lists but keep their
    # ascents, so history and the leaderboard still count them.
    archived_at: datetime | None = None

    @property
    def is_archived(self) -> bool:
        return self.archived_at is not None

    @property
    def title(self) -> str:
        return f"{self.hold_color} holds"

    @property
    def grade_label(self) -> str:
        return f"V{self.grade}"


class AscentStyle(StrEnum):
    FLASH = "flash"
    SEND = "send"
    REPEAT = "repeat"


@dataclass(frozen=True, slots=True)
class Ascent:
    id: str
    user_id: str
    climb_id: str
    style: AscentStyle
    climbed_at: datetime
    # The V-grade the climber thinks it is, given when logging. None if they didn't say.
    user_grade: int | None = None
    # How much the climber liked it, 1.0 to 5.0 stars with one decimal (e.g. 4.5), given when
    # logging. None if they didn't say.
    stars: float | None = None


@dataclass(frozen=True, slots=True)
class Comment:
    id: str
    climb_id: str
    user_id: str
    text: str
    created_at: datetime


class Role(StrEnum):
    """What a person may do in the app, from fewest to most permissions.

    Each role can do everything the roles before it can, so check permissions with
    at_least() rather than comparing for one exact role.
    """

    GUEST = "guest"  # no profile; never stored on a User
    MEMBER = "member"  # a regular climber
    EMPLOYEE = "employee"  # gym staff: manage climbs
    ADMIN = "admin"  # the app's developers

    def at_least(self, other: Role) -> bool:
        members = list(Role)
        return members.index(self) >= members.index(other)


@dataclass(frozen=True, slots=True)
class User:
    id: str
    display_name: str
    # Profile picture: an asset path (e.g. "avatars/daniel_woods.png") or a URL, like
    # Section.wall_image. None means no picture; the UI shows initials instead.
    avatar: str | None = None
    # Short "about me" text shown on the profile page. Empty means no bio.
    bio: str = ""
    # Only MEMBER, EMPLOYEE or ADMIN; someone without a User is a guest.
    role: Role = Role.MEMBER


@dataclass(frozen=True, slots=True)
class NewsPost:
    """A gym announcement shown on the home page. Admins will create these later."""

    id: str
    title: str
    body: str
    posted_at: datetime
    # The day of the event the post announces, if it announces one.
    event_on: date | None = None
