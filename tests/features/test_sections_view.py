"""Walls tab, section screen and climb detail, checked without a UI via RecordingNavigator."""

from dataclasses import replace

import flet as ft

from core.events import SectionRequested
from core.layout import GymLayout
from core.memory_repo import InMemoryClimbRepository
from core.models import Section, Subsection, TagColor, Wall
from features.sections import logic, view


def cards(screen: view.WallsScreen) -> list[ft.Card]:
    return [c for c in screen.section_list.controls if isinstance(c, ft.Card)]


def card_tile(card: ft.Card) -> ft.ListTile:
    return card.content.content.controls[1]


def card_photo(card: ft.Card) -> ft.Image:
    return card.content.content.controls[0].content


def frame_image(frame: ft.Container) -> ft.Image:
    """The Image inside a photo_frame; tappable frames wrap it in a Stack with a zoom hint."""
    content = frame.content
    return content.controls[0] if isinstance(content, ft.Stack) else content


def pick_wall(screen: view.WallsScreen, wall_id: str) -> None:
    screen.wall_picker.selected = [wall_id]
    screen.wall_picker.on_change(None)


def use_layout(ctx, walls, sections, subsections) -> None:
    climbs = InMemoryClimbRepository(ctx.repos.climbs.get_gym(), walls, sections, subsections, [])
    ctx.repos = replace(ctx.repos, climbs=climbs)


def test_walls_tab_starts_on_the_first_wall_with_its_own_sections(ctx):
    screen = view.WallsScreen(ctx)

    assert [s.value for s in screen.wall_picker.segments] == ["front", "middle", "back"]
    assert screen.wall_picker.selected == ["front"]
    tiles = [card_tile(c) for c in cards(screen)]
    assert [t.title.value for t in tiles] == ["Front 1", "Front 2", "Middle 3"]
    assert tiles[0].subtitle.value.splitlines()[0] == "Roof · Wave · Cubby Wall"
    assert card_photo(cards(screen)[0]).src == "walls/front/s1_roof_wave_cubbywall.jpg"

    pick_wall(screen, "middle")
    tiles = [card_tile(c) for c in cards(screen)]
    assert [t.title.value for t in tiles] == ["Middle 1", "Middle 2", "Middle 3"]
    assert tiles[1].subtitle.value.splitlines()[0] == "Vert · Shield · Split 30"
    assert card_photo(cards(screen)[0]).src == "walls/middle/s1_slab_eightdegree.jpg"

    pick_wall(screen, "back")
    tiles = [card_tile(c) for c in cards(screen)]
    assert [t.title.value for t in tiles] == ["Back 1", "Back 2", "Back 3"]
    assert tiles[0].subtitle.value.splitlines()[0] == "S-Curve · The Point"


def test_a_section_without_a_wide_photo_shows_its_first_subsection(ctx):
    screen = view.WallsScreen(ctx)
    pick_wall(screen, "middle")
    assert card_photo(cards(screen)[2]).src == "walls/middle/s3_small30.jpg"

    section = view.open_section(ctx, ctx.repos.climbs.get_section("middle3"))
    assert frame_image(section.photo.content).src == "walls/middle/s3_small30.jpg"
    assert section.photo.content.aspect_ratio == view.SUBSECTION_PHOTO_RATIO


def test_the_front_wall_lists_the_section_continuing_onto_it(ctx):
    screen = view.WallsScreen(ctx)
    pick_wall(screen, "front")

    tiles = [card_tile(c) for c in cards(screen)]
    assert [t.title.value for t in tiles][-1] == "Middle 3"
    assert tiles[-1].subtitle.value.splitlines() == [
        "Small 30 · Desk Wall · Inverted Kicker",
        "3 climbs · V2–V8",
        "Continues from the Middle Wall",
    ]


def test_a_wall_without_sections_says_they_are_coming(ctx):
    use_layout(
        ctx,
        [
            Wall("front", "g1", "Front Wall", "Front", 1),
            Wall("mid", "g1", "Middle Wall", "Middle", 2),
        ],
        [Section("m1", "mid", 1)],
        [Subsection("a", "m1", "Arete", 1)],
    )
    screen = view.WallsScreen(ctx)
    pick_wall(screen, "front")

    assert cards(screen) == []
    assert "coming soon" in screen.section_list.controls[0].content.value


def test_with_only_a_continuing_section_the_tab_opens_on_that_wall(ctx):
    use_layout(
        ctx,
        [Wall("front", "g1", "Front Wall", "Front", 1)],
        [Section("m4", "mid", 4, also_on_wall_id="front")],
        [Subsection("in", "m4", "Inside", 1)],
    )
    screen = view.WallsScreen(ctx)
    assert screen.wall_picker.selected == ["front"]
    assert card_tile(cards(screen)[0]).subtitle.value.splitlines()[-1] == "No climbs"


def test_tapping_a_section_then_a_climb_pushes_two_screens(ctx):
    screen = view.WallsScreen(ctx)
    pick_wall(screen, "back")

    cards(screen)[2].content.on_click(None)  # Back 3
    title, section_view = ctx.nav.stack[-1]
    assert title == "Back 3"
    assert frame_image(section_view.controls[0].content).src == "walls/back/s3_sixty_corner.jpg"

    climb_list = section_view.controls[3]
    climb_list.controls[0].on_click(None)
    assert len(ctx.nav.stack) == 2
    climb_title, detail = ctx.nav.stack[-1]
    expected = min(ctx.repos.climbs.list_climbs("back3"), key=lambda c: (c.grade, c.title, c.id))
    assert climb_title == expected.title
    # Titles can repeat, so check the details are this climb's. The first control is the header.
    rows = {tile.title.value: tile.trailing.value for tile in detail.controls[1:]}
    location = GymLayout.load(ctx.repos.climbs).climb_location(expected)
    assert rows == dict(logic.climb_details(expected, location))


def test_picking_a_subsection_swaps_the_photo_and_keeps_climbs_that_cross_it(ctx):
    screen = view.open_section(ctx, ctx.repos.climbs.get_section("back1"))
    assert [s.value for s in screen.subsection_picker.segments] == ["all", "scurve", "point"]
    everything = {c.id for c in screen.visible_climbs()}

    screen.subsection_picker.selected = ["point"]
    screen.subsection_picker.on_change(None)

    assert frame_image(screen.photo.content).src == "walls/back/s1_point.jpg"
    on_point = {c.id for c in screen.visible_climbs()}
    assert "b1c5" in on_point  # crosses from S-Curve onto The Point
    assert on_point < everything
    assert all("point" in c.subsection_ids for c in screen.visible_climbs())


def test_climbs_crossing_into_the_section_are_listed_with_their_path(ctx):
    screen = view.open_section(ctx, ctx.repos.climbs.get_section("back3"))
    climbs, tiles = screen.visible_climbs(), screen.climb_list.controls
    tiles = {c.id: t for c, t in zip(climbs, tiles, strict=True)}
    assert tiles["b3c6"].subtitle.value == "Orange tag · V7 · Triple Barrel to Sixty"


def test_tapping_the_photo_opens_it_full_screen(ctx):
    screen = view.open_section(ctx, ctx.repos.climbs.get_section("back2"))
    screen.photo.content.on_click(None)

    title, viewer = ctx.nav.stack[-1]
    assert title == "Back 2"
    assert isinstance(viewer.content, ft.InteractiveViewer)
    assert viewer.content.content.src == "walls/back/s2_tbpoint_triplebarrel.jpg"


def test_section_request_works_before_the_sections_tab_is_opened(ctx):
    # Home is the first tab, so build_view may never have run when Search asks for a section.
    view.setup(ctx)

    ctx.events.publish(SectionRequested("back3"))

    assert [title for title, _ in ctx.nav.stack] == ["Back 3"]


def test_section_request_opens_that_section_once_after_rebuilds(ctx):
    view.setup(ctx)
    view.build_view(ctx)
    view.build_view(ctx)  # Tab switches rebuild the view.

    ctx.events.publish(SectionRequested("back3"))

    assert [title for title, _ in ctx.nav.stack] == ["Back 3"]


def test_request_for_unknown_section_opens_nothing(ctx):
    view.setup(ctx)

    ctx.events.publish(SectionRequested("missing"))

    assert ctx.nav.stack == []


def test_section_screen_sorts_and_filters(ctx):
    section = ctx.repos.climbs.get_section("back1")
    screen = view.open_section(ctx, section)
    climbs = ctx.repos.climbs.list_climbs("back1")

    screen.sort_dropdown.value = "grade_desc"
    screen.refresh()
    grades = [c.grade for c in screen.visible_climbs()]
    assert grades == sorted(grades, reverse=True)
    assert len(screen.climb_list.controls) == len(climbs)

    color = climbs[0].hold_color
    screen.hold_color_dropdown.value = color
    screen.refresh()
    assert {c.hold_color for c in screen.visible_climbs()} == {color}


def test_filter_with_no_matches_shows_message(ctx):
    screen = view.open_section(ctx, ctx.repos.climbs.get_section("back1"))
    screen.hold_color_dropdown.value = "Chartreuse"
    screen.refresh()
    assert screen.climb_list.controls[0].title.value == "No climbs match these filters"


def test_every_tag_has_a_swatch():
    assert set(view.TAG_SWATCHES) == set(TagColor)
    assert view.TAG_SWATCHES[TagColor.PURPLE] == ft.Colors.PURPLE_800


def test_missing_photo_shows_placeholder_and_cannot_be_opened():
    frame = view.photo_frame(None, view.SECTION_PHOTO_RATIO, ft.BoxFit.COVER)
    assert isinstance(frame.content, ft.Container)
    assert frame.on_click is None
