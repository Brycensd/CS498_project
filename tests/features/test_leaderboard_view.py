"""The leaderboard view over the seeded data, checked without a UI."""

from dataclasses import replace
from datetime import UTC, datetime

import flet as ft

from core.memory_repo import InMemoryAscentRepository
from core.models import Ascent, AscentStyle
from core.tag_colors import LEADER_RING_IMAGE, TAG_COLORS
from features.leaderboard import view


def badge(tile: ft.ListTile) -> ft.Container:
    """The rank circle, inside the image ring if the tile is the #1's."""
    leading = tile.leading
    return leading.content if leading.image is not None else leading


def leaders(root: ft.ListView) -> list[str]:
    tiles = [c for c in root.controls if isinstance(c, ft.ListTile)]
    return [t.title.value for t in tiles if t.leading.image is not None]


def rows(root: ft.ListView) -> list[str]:
    """Tier headers as "# V8" and climber tiles as their name, in display order."""
    out = []
    for control in root.controls:
        if isinstance(control, ft.ListTile):
            out.append(control.title.value)
        else:
            out.append("# " + control.content.controls[0].value)
    return out


def test_seeded_leaderboard_is_tiered_and_ranked(ctx):
    assert rows(view.build_view(ctx)) == [
        "# V8",
        "Daniel Woods (you)",
        "Leo Park",
        "Maya Chen",
        "# V7",
        "Ana Ruiz",
        "Ben Okafor",
        "# V6",
        "Chris Dunn",
        "# V5",
        "Dana Fox",
        "Fay Lin",
        "# V3",
        "Eli Grant",
        "# V0",
        "Gus Moreno",
    ]


def test_tiles_show_rank_count_and_climbs(ctx):
    tiles = [c for c in view.build_view(ctx).controls if isinstance(c, ft.ListTile)]
    me = next(t for t in tiles if t.title.value.endswith("(you)"))

    assert [badge(t).content.value for t in tiles] == [str(n) for n in range(1, len(tiles) + 1)]
    assert me.trailing.value == "2 climbs"
    assert me.subtitle.value == "Green holds (Triple Barrel), Yellow holds (S-Curve to The Point)"


def test_rank_circles_use_each_climbers_hardest_tag(ctx):
    tiles = [c for c in view.build_view(ctx).controls if isinstance(c, ft.ListTile)]
    by_name = {t.title.value: badge(t) for t in tiles}

    me = by_name["Daniel Woods (you)"]  # Pink-tag V8s
    assert (me.bgcolor, me.content.color) == (ft.Colors.PINK, ft.Colors.WHITE)
    gus = by_name["Gus Moreno"]  # one Red-tag V0
    assert gus.bgcolor == ft.Colors.RED
    for tile in tiles:
        assert badge(tile).bgcolor in {bg for bg, _ in TAG_COLORS.values()}


def test_empty_leaderboard_shows_message(ctx):
    ctx.repos = replace(ctx.repos, ascents=InMemoryAscentRepository())
    assert view.build_view(ctx).content.value == "No ascents logged yet"


def test_only_the_leader_gets_the_image_ring(ctx):
    root = view.build_view(ctx)
    assert leaders(root) == ["Daniel Woods (you)"]
    tile = next(c for c in root.controls if isinstance(c, ft.ListTile))
    assert tile.leading.image.src == LEADER_RING_IMAGE


def test_everyone_tied_for_first_gets_the_image_ring(ctx):
    # Maya already sent one of Daniel's two V8s; the other ties her with him.
    when = datetime(2026, 12, 8, tzinfo=UTC)
    ctx.repos.ascents.add(Ascent("tie", "maya", "b2c6", AscentStyle.SEND, when))
    assert leaders(view.build_view(ctx)) == ["Daniel Woods (you)", "Maya Chen"]
