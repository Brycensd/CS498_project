"""Manage tab behavior, checked without a UI via RecordingNavigator."""

from dataclasses import replace

import flet as ft

from core.models import Role
from core.registry import discover_features
from core.shell import AppShell
from features.climb_admin import FEATURE, view


def titles(column: ft.Column) -> list[str]:
    return [tile.title.value for tile in column.controls]


def test_tab_is_for_employees_and_admins_only():
    assert FEATURE.min_role is Role.EMPLOYEE


def test_lists_the_first_sections_climbs_easiest_first(ctx):
    screen = view.ManageScreen(ctx)

    assert screen.section_id == "front1"  # Front 1 comes first in gym order
    expected = sorted(ctx.repos.climbs.list_climbs("front1"), key=lambda c: (c.grade, c.title))
    assert titles(screen.active_list) == [c.title for c in expected]
    assert titles(screen.archived_list) == ["No archived climbs"]


def test_archive_then_restore_a_climb(ctx):
    screen = view.ManageScreen(ctx)
    climb = min(ctx.repos.climbs.list_climbs("front1"), key=lambda c: (c.grade, c.title))

    dialog = screen.active_list.controls[0].trailing.on_click(None)
    assert dialog.title.value == f"Archive {climb.title}?"
    dialog.actions[0].on_click(None)  # Cancel

    assert not ctx.repos.climbs.get_climb(climb.id).is_archived
    assert titles(screen.archived_list) == ["No archived climbs"]

    dialog = screen.active_list.controls[0].trailing.on_click(None)
    dialog.actions[1].on_click(None)  # Archive

    assert ctx.repos.climbs.get_climb(climb.id).is_archived
    assert climb.id not in [c.id for c in ctx.repos.climbs.list_climbs("front1")]
    assert titles(screen.archived_list) == [climb.title]

    screen.archived_list.controls[0].trailing.on_click(None)

    assert not ctx.repos.climbs.get_climb(climb.id).is_archived
    assert titles(screen.archived_list) == ["No archived climbs"]


def test_add_a_climb_to_another_section(ctx):
    screen = view.ManageScreen(ctx)
    before = len(ctx.repos.climbs.list_climbs("back2"))

    form = screen.open_add_form()
    assert ctx.nav.stack[-1][0] == "Add climb"
    assert form.section_dropdown.value == "front1"  # starts on the section being managed
    form.section_dropdown.value = "back2"
    form.update_subsections()
    assert [o.text for o in form.subsection_dropdown.options] == ["TB Point", "Triple Barrel"]
    assert form.subsection_dropdown.value is None  # two choices, so none is picked for you
    form.subsection_dropdown.value = "triplebarrel"
    form.hold_color_field.value = "teal"
    form.tag_dropdown.value = "Blue"
    form.update_grades()
    assert [o.text for o in form.grade_dropdown.options] == ["V3", "V4", "V5"]
    form.grade_dropdown.value = "4"
    form.save()

    assert ctx.nav.stack == []  # the form closed
    added = [c for c in ctx.repos.climbs.list_climbs("back2") if c.hold_color == "Teal"]
    assert len(added) == 1 and added[0].grade == 4
    assert added[0].subsection_ids == ("triplebarrel",)
    assert len(ctx.repos.climbs.list_climbs("back2")) == before + 1
    assert screen.section_id == "back2"  # the list switched to show the new climb
    assert "Teal holds" in titles(screen.active_list)


def test_invalid_form_shows_errors_and_saves_nothing(ctx):
    form = view.ManageScreen(ctx).open_add_form()
    before = len(ctx.repos.climbs.list_climbs(include_archived=True))

    form.save()  # no subsection (Front 1 has three, so none is preselected)

    assert form.subsection_dropdown.error_text == "Choose a subsection"
    form.subsection_dropdown.value = "roof"
    form.save()  # no hold color

    assert form.subsection_dropdown.error_text is None
    assert form.hold_color_field.error == "Enter the hold color"
    form.hold_color_field.value = "Red"
    form.save()  # no tag

    assert form.hold_color_field.error is None
    assert form.tag_dropdown.error_text == "Choose a tag"
    assert len(ctx.nav.stack) == 1  # still open
    assert len(ctx.repos.climbs.list_climbs(include_archived=True)) == before


def test_changing_the_tag_keeps_a_grade_that_still_fits(ctx):
    form = view.ManageScreen(ctx).open_add_form()
    form.tag_dropdown.value = "Green"
    form.update_grades()
    form.grade_dropdown.value = "3"

    form.tag_dropdown.value = "White"  # V2-V4 still includes V3
    form.update_grades()
    assert form.grade_dropdown.value == "3"

    form.tag_dropdown.value = "Red"  # only V0
    form.update_grades()
    assert form.grade_dropdown.value == "0"


class FakePage:
    def __init__(self) -> None:
        self.views = [ft.View()]
        self.on_view_pop = None

    def update(self) -> None:
        pass


def tab_labels(ctx, role):
    """The app's real tabs, as the shell would show them to someone with this role."""
    ctx.current_user = replace(ctx.current_user, role=role)
    page = FakePage()
    AppShell(page, ctx, discover_features()[0]).mount()
    return [d.label for d in page.views[0].navigation_bar.destinations]


def test_manage_tab_appears_for_employees_but_not_members(ctx):
    assert "Manage" not in tab_labels(ctx, Role.MEMBER)
    assert "Manage" in tab_labels(ctx, Role.EMPLOYEE)
