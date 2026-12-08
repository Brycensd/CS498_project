"""Leaderboard list: a header per grade tier followed by that tier's climbers."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from core.context import AppContext
from core.layout import GymLayout
from core.models import Climb
from core.rankings import leader_ids, standings
from core.tag_colors import TAG_COLORS, climber_tag, leader_ring

from . import logic


def build_view(ctx: AppContext) -> ft.Control:
    # Rebuilt on every tab switch by the shell, so newly logged ascents show up.
    users = ctx.repos.users.list_users()
    tiers = logic.build_leaderboard(users, ctx.repos.ascents.list_all(), ctx.repos.climbs.get_climb)
    if not tiers:
        return ft.Container(padding=24, content=ft.Text("No ascents logged yet"))

    me = ctx.current_user.id if ctx.current_user else None
    top = leader_ids(standings(users, ctx.repos.ascents.list_all(), ctx.repos.climbs.get_climb))
    layout = GymLayout.load(ctx.repos.climbs)
    controls: list[ft.Control] = []
    for tier in tiers:
        controls.append(tier_header(tier))
        controls.extend(
            entry_tile(e, layout.climb_path, is_me=e.user.id == me, leader=e.user.id in top)
            for e in tier.entries
        )
    return ft.ListView(expand=True, controls=controls)


def tier_header(tier: logic.Tier) -> ft.Control:
    noun = "climber" if len(tier.entries) == 1 else "climbers"
    return ft.Container(
        padding=ft.Padding.only(left=16, right=16, top=16, bottom=4),
        content=ft.Row(
            [
                ft.Text(tier.label, theme_style=ft.TextThemeStyle.TITLE_LARGE),
                ft.Text(f"{len(tier.entries)} {noun}", color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
    )


def entry_tile(
    entry: logic.Entry, place: Callable[[Climb], str], is_me: bool = False, leader: bool = False
) -> ft.ListTile:
    name = f"{entry.user.display_name} (you)" if is_me else entry.user.display_name
    return ft.ListTile(
        leading=rank_badge(entry, leader),
        title=ft.Text(name, weight=ft.FontWeight.BOLD if is_me else None),
        subtitle=ft.Text(entry.climbs_label(place)),
        trailing=ft.Text(entry.count_label),
        bgcolor=ft.Colors.SECONDARY_CONTAINER if is_me else None,
    )


BADGE_SIZE = 40
LEADER_RING_WIDTH = 3


def rank_badge(entry: logic.Entry, leader: bool = False) -> ft.Container:
    """The climber's rank in a circle of their color: the tag of their hardest send, as on
    their profile (e.g. "1" on pink for a Pink-tag V8). The #1 (leader) also gets the image
    ring that their avatar wears."""
    # Every entry has at least one top climb, so there is always a tag.
    tag = climber_tag(entry.top_climbs)
    background, text = TAG_COLORS[tag]
    badge = ft.Container(
        width=BADGE_SIZE,
        height=BADGE_SIZE,
        shape=ft.BoxShape.CIRCLE,
        bgcolor=background,
        # The outline keeps white and black badges visible on light and dark themes.
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        alignment=ft.Alignment.CENTER,
        tooltip=f"Hardest send: {tag} tag ({tag.range_label})",
        content=ft.Text(str(entry.rank), color=text, weight=ft.FontWeight.BOLD),
    )
    return leader_ring(badge, LEADER_RING_WIDTH) if leader else badge
