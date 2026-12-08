"""Walls tab, section screen and climb detail, checked without a UI via RecordingNavigator."""

from dataclasses import replace
from datetime import UTC, datetime

import flet as ft

from core.events import ProfileUpdated, SectionRequested, SignInRequested
from core.layout import GymLayout
from core.memory_repo import DEMO_USER_ID, InMemoryClimbRepository
from core.models import Ascent, AscentStyle, Comment, Role, Section, Subsection, TagColor, Wall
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
    rows = {
        label.value: value.value
        for label, value in (tile.title.controls for tile in detail.controls[1].controls)
    }
    location = GymLayout.load(ctx.repos.climbs).climb_location(expected)
    assert rows == dict(logic.climb_details(expected, location, "Not graded yet", "Not rated yet"))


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


def open_any_climb(ctx) -> view.ClimbScreen:
    climb = ctx.repos.climbs.get_climb("b1c1")
    return view.open_climb(ctx, climb, GymLayout.load(ctx.repos.climbs))


def detail_rows(screen: view.ClimbScreen) -> dict[str, str]:
    return {
        label.value: value.value
        for label, value in (tile.title.controls for tile in screen.details.controls)
    }


def test_logging_from_the_climb_screen_saves_style_and_your_grade(ctx):
    screen = open_any_climb(ctx)
    updates = []
    ctx.events.subscribe(ProfileUpdated, updates.append)
    assert screen.log_form.visible and not screen.sign_in_prompt.visible
    assert screen.logged_text.value == "You haven't logged this climb yet"

    screen.style_dropdown.value = AscentStyle.FLASH
    screen.grade_dropdown.value = "5"
    screen.log_button.on_click(None)

    mine = [a for a in ctx.repos.ascents.list_for_climb("b1c1") if a.user_id == DEMO_USER_ID]
    assert [(a.style, a.user_grade) for a in mine][-1] == (AscentStyle.FLASH, 5)
    assert screen.logged_text.value.startswith("You've logged this")
    assert detail_rows(screen)["User grade"] == "V5 avg · 1 climber"
    assert screen.grade_dropdown.value == view.NO_GRADE  # reset for the next log
    assert updates == [ProfileUpdated(DEMO_USER_ID)]


def test_logging_without_a_grade_leaves_the_average_alone(ctx):
    screen = open_any_climb(ctx)
    screen.log_button.on_click(None)

    assert ctx.repos.ascents.list_for_climb("b1c1")[-1].user_grade is None
    assert detail_rows(screen)["User grade"] == "Not graded yet"


def test_a_guest_is_sent_to_sign_in_and_comes_back_to_the_forms(ctx):
    ctx.set_user(None)
    view.setup(ctx)
    asked = []
    ctx.events.subscribe(SignInRequested, asked.append)
    screen = open_any_climb(ctx)

    assert not screen.log_form.visible and not screen.comment_form.visible
    assert screen.sign_in_prompt.visible
    screen.sign_in_prompt.controls[1].on_click(None)
    assert asked == [SignInRequested()]

    # The sign-in screen pops itself and sets the user; this climb screen is on top again.
    ctx.set_user(ctx.repos.users.get(DEMO_USER_ID))
    assert screen.log_form.visible and screen.comment_form.visible
    assert not screen.sign_in_prompt.visible


def test_actions_after_signing_out_ask_to_sign_in_instead(ctx):
    screen = open_any_climb(ctx)
    asked = []
    ctx.events.subscribe(SignInRequested, asked.append)
    before = len(ctx.repos.ascents.list_all())
    ctx.current_user = None  # signed out elsewhere; this screen wasn't redrawn

    screen.log_button.on_click(None)
    screen.post_button.on_click(None)

    assert len(ctx.repos.ascents.list_all()) == before
    assert len(asked) == 2


def test_posting_a_comment_lists_it_with_the_author(ctx):
    screen = open_any_climb(ctx)
    assert screen.comment_list.controls[0].value == "No comments yet"

    screen.comment_field.value = "  Heel hook the second volume  "
    screen.post_button.on_click(None)

    tile = screen.comment_list.controls[0]
    assert tile.title.value == "Heel hook the second volume"
    assert tile.subtitle.value.startswith("Daniel Woods · ")
    assert screen.comment_field.value == ""


def test_an_empty_comment_shows_an_error(ctx):
    screen = open_any_climb(ctx)
    screen.comment_field.value = "   "
    screen.post_button.on_click(None)

    assert screen.comment_field.error == "Write something first"
    assert ctx.repos.comments.list_for_climb("b1c1") == []


def test_logging_with_stars_shows_the_rating(ctx):
    screen = open_any_climb(ctx)
    assert detail_rows(screen)["Rating"] == "Not rated yet"

    screen.stars_field.value = "4.5"
    screen.log_button.on_click(None)

    assert ctx.repos.ascents.list_for_climb("b1c1")[-1].stars == 4.5
    assert detail_rows(screen)["Rating"] == "★ 4.5 avg · 1 climber"
    assert screen.stars_field.value == ""


def test_a_bad_rating_shows_an_error_and_logs_nothing(ctx):
    screen = open_any_climb(ctx)
    before = len(ctx.repos.ascents.list_all())

    screen.stars_field.value = "4.75"
    screen.log_button.on_click(None)

    assert len(ctx.repos.ascents.list_all()) == before
    assert screen.stars_field.error == "A number from 1 to 5, e.g. 4.5"
    screen.stars_field.value = "4.7"
    screen.log_button.on_click(None)
    assert screen.stars_field.error is None


def add_others_activity(ctx) -> None:
    when = datetime(2026, 12, 1, tzinfo=UTC)
    ctx.repos.ascents.add(Ascent("x1", "maya", "b1c1", AscentStyle.SEND, when))
    ctx.repos.comments.add(Comment("k1", "b1c1", "maya", "spam", when))


def ascent_ids(ctx) -> list[str]:
    return [a.id for a in ctx.repos.ascents.list_for_climb("b1c1")]


def test_logs_list_everyone_newest_first_with_delete_only_on_your_own(ctx):
    add_others_activity(ctx)
    screen = open_any_climb(ctx)
    screen.log_button.on_click(None)

    # The seed already has Gus's send of this climb, from before Maya's.
    mine, maya, gus = screen.ascent_list.controls
    assert mine.title.value == "Daniel Woods" and mine.trailing is not None
    assert maya.title.value == "Maya Chen" and maya.trailing is None
    assert gus.title.value == "Gus Moreno" and gus.trailing is None
    assert screen.comment_list.controls[0].trailing is None


def test_a_member_deletes_their_own_log_after_confirming(ctx):
    screen = open_any_climb(ctx)
    before = ascent_ids(ctx)
    screen.log_button.on_click(None)
    mine = ctx.repos.ascents.list_for_climb("b1c1")[-1]
    updates = []
    ctx.events.subscribe(ProfileUpdated, updates.append)

    dialog = screen.delete_ascent(mine)
    dialog.actions[0].on_click(None)  # cancel
    assert mine.id in ascent_ids(ctx)
    dialog.actions[1].on_click(None)  # delete

    assert ascent_ids(ctx) == before
    assert len(screen.ascent_list.controls) == len(before)
    assert updates == [ProfileUpdated(DEMO_USER_ID)]


def test_staff_can_delete_anyones_log_and_comment(ctx):
    add_others_activity(ctx)
    ctx.set_user(replace(ctx.current_user, role=Role.EMPLOYEE))
    screen = open_any_climb(ctx)

    assert all(tile.trailing is not None for tile in screen.ascent_list.controls)
    assert screen.comment_list.controls[0].trailing is not None
    spam = ctx.repos.comments.list_for_climb("b1c1")[0]
    screen.delete_comment(spam).actions[1].on_click(None)
    maya = next(a for a in ctx.repos.ascents.list_for_climb("b1c1") if a.user_id == "maya")
    screen.delete_ascent(maya).actions[1].on_click(None)

    assert ctx.repos.comments.list_for_climb("b1c1") == []
    assert "x1" not in ascent_ids(ctx)
    assert screen.comment_list.controls[0].value == "No comments yet"


def test_deleting_something_already_gone_just_redraws(ctx):
    add_others_activity(ctx)
    ctx.set_user(replace(ctx.current_user, role=Role.ADMIN))
    screen = open_any_climb(ctx)
    comment = ctx.repos.comments.list_for_climb("b1c1")[0]
    ctx.repos.comments.delete(comment.id)  # deleted elsewhere

    screen.delete_comment(comment).actions[1].on_click(None)

    assert screen.comment_list.controls[0].value == "No comments yet"


def test_every_tag_has_a_swatch():
    assert set(view.TAG_SWATCHES) == set(TagColor)
    assert view.TAG_SWATCHES[TagColor.PURPLE] == ft.Colors.PURPLE_800


def test_missing_photo_shows_placeholder_and_cannot_be_opened():
    frame = view.photo_frame(None, view.SECTION_PHOTO_RATIO, ft.BoxFit.COVER)
    assert isinstance(frame.content, ft.Container)
    assert frame.on_click is None


def test_a_long_location_wraps_beside_its_label(ctx):
    # Pink holds on Middle 3 crosses all three subsections; its location used to sit in
    # ListTile.trailing, which squeezed "Location" to one letter per line on a phone.
    climb = ctx.repos.climbs.get_climb("m3c2")
    screen = view.open_climb(ctx, climb, GymLayout.load(ctx.repos.climbs))

    label, value = next(
        tile.title.controls
        for tile in screen.details.controls
        if tile.title.controls[0].value == "Location"
    )
    assert value.value == "Small 30 to Desk Wall to Inverted Kicker · Middle 3"
    assert value.expand and label.expand is None  # the value wraps; the label keeps its width
