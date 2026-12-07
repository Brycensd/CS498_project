"""On-screen colors for the difficulty tags, shared by every feature that colors by tag.

A climber's color is the tag of their hardest send (climber_tag): the profile and home
avatars wear it as a ring, and the leaderboard fills their rank circle with it.
"""

from __future__ import annotations

from collections.abc import Iterable

import flet as ft

from core.models import Climb, TagColor

# (background, text) per tag. Text is dark on light tags so a grade or rank stays readable.
# Adjust a shade here to better match the physical tags; every feature picks it up.
TAG_COLORS: dict[TagColor, tuple[ft.Colors, ft.Colors]] = {
    TagColor.RED: (ft.Colors.RED, ft.Colors.WHITE),
    TagColor.YELLOW: (ft.Colors.YELLOW, ft.Colors.BLACK),
    TagColor.GREEN: (ft.Colors.GREEN, ft.Colors.WHITE),
    TagColor.WHITE: (ft.Colors.WHITE, ft.Colors.BLACK),
    TagColor.BLUE: (ft.Colors.BLUE, ft.Colors.WHITE),
    TagColor.BLACK: (ft.Colors.BLACK, ft.Colors.WHITE),
    TagColor.PURPLE: (ft.Colors.PURPLE_800, ft.Colors.WHITE),  # darker than Material's
    TagColor.ORANGE: (ft.Colors.ORANGE, ft.Colors.BLACK),
    TagColor.PINK: (ft.Colors.PINK, ft.Colors.WHITE),
}

_TAG_ORDER = list(TagColor)  # easiest to hardest


def climber_tag(sent: Iterable[Climb]) -> TagColor | None:
    """A climber's color: among the climbs they've sent at their highest grade, the hardest
    tag (tags overlap, e.g. a V4 can be White, Blue or Black). None if they have no sends."""
    climbs = list(sent)
    if not climbs:
        return None
    top = max(c.grade for c in climbs)
    return max((c.tag for c in climbs if c.grade == top), key=_TAG_ORDER.index)


def tag_ring(content: ft.Control, tag: TagColor | None, width: int = 4) -> ft.Container:
    """content (usually a CircleAvatar) inside a ring in the tag's color.

    Without a tag there is no ring, but the same Container wraps it so layouts don't shift
    type. The thin outline keeps white and black rings visible on light and dark themes.
    """
    if tag is None:
        return ft.Container(content=content)
    return ft.Container(
        content=content,
        padding=width,
        shape=ft.BoxShape.CIRCLE,
        bgcolor=TAG_COLORS[tag][0],
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        tooltip=f"Hardest send: {tag} tag ({tag.range_label})",
    )
