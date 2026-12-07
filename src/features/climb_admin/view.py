"""Manage tab: pick a section, archive or restore its climbs, and add new ones."""

from __future__ import annotations

from datetime import UTC, datetime

import flet as ft

from core.context import AppContext
from core.layout import GymLayout
from core.models import Climb, TagColor

from . import logic


def build_view(ctx: AppContext) -> ft.Control:
    return ManageScreen(ctx).control


class ManageScreen:
    """Section picker, an Add climb button, then the section's active and archived climbs."""

    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self._layout = GymLayout.load(ctx.repos.climbs)
        sections = self._layout.sections
        self.section_dropdown = ft.Dropdown(
            label="Section",
            expand=True,
            value=sections[0].id if sections else None,
            options=section_options(self._layout),
            on_select=lambda _e: self.refresh(),
        )
        self.add_button = ft.Button(
            "Add climb", icon=ft.Icons.ADD, on_click=lambda _e: self.open_add_form()
        )
        self.active_list = ft.Column(spacing=0)
        self.archived_list = ft.Column(spacing=0)
        self.control = ft.ListView(
            expand=True,
            padding=16,
            spacing=12,
            controls=[
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[self.section_dropdown, self.add_button],
                ),
                heading("On the wall"),
                self.active_list,
                heading("Archived"),
                self.archived_list,
            ],
        )
        self.refresh()

    @property
    def section_id(self) -> str | None:
        return self.section_dropdown.value

    def refresh(self) -> None:
        climbs = []
        if self.section_id:
            climbs = self._ctx.repos.climbs.list_climbs(self.section_id, include_archived=True)
        active, archived = logic.split_climbs(climbs)
        self.active_list.controls = [
            self._tile(c, logic.climb_label(c), ft.Icons.ARCHIVE, "Archive", self.ask_archive)
            for c in active
        ] or [ft.ListTile(title=ft.Text("No climbs on this wall"))]
        self.archived_list.controls = [
            self._tile(c, logic.archived_label(c), ft.Icons.UNARCHIVE, "Restore", self.restore)
            for c in archived
        ] or [ft.ListTile(title=ft.Text("No archived climbs"))]

    def _tile(self, climb: Climb, subtitle: str, icon, tooltip: str, action) -> ft.Control:
        # A section has several subsections, so say which part of it the climb is on.
        return ft.ListTile(
            title=ft.Text(climb.title),
            subtitle=ft.Text(f"{subtitle} · {self._layout.climb_path(climb)}"),
            trailing=ft.IconButton(
                icon=icon, tooltip=tooltip, on_click=lambda _e, c=climb: action(c)
            ),
        )

    def ask_archive(self, climb: Climb) -> ft.AlertDialog:
        return self._ctx.confirm(
            f"Archive {climb.title}?",
            f"{logic.climb_label(climb)}. It leaves the climb lists but keeps its ascents. "
            "You can restore it from Archived.",
            "Archive",
            lambda: self.archive(climb),
        )

    def archive(self, climb: Climb) -> None:
        self._ctx.repos.climbs.update_climb(logic.archive(climb, datetime.now(UTC)))
        self.refresh()
        self._ctx.show_message(f"Archived {climb.title} ({climb.grade_label})")

    def restore(self, climb: Climb) -> None:
        self._ctx.repos.climbs.update_climb(logic.restore(climb))
        self.refresh()
        self._ctx.show_message(f"Restored {climb.title} ({climb.grade_label})")

    def open_add_form(self) -> AddClimbForm:
        form = AddClimbForm(self._ctx, self._layout, self.section_id, on_added=self._on_added)
        self._ctx.nav.push("Add climb", form.control)
        return form

    def _on_added(self, climb: Climb) -> None:
        # Show the section the climb went into, which may differ from the one picked here.
        home = self._layout.home_section(climb)
        if home is not None:
            self.section_dropdown.value = home.id
        self.refresh()


class AddClimbForm:
    """Section, subsection, hold color, tag and grade. The subsection choices follow the
    chosen section, and the grade choices follow the chosen tag."""

    def __init__(
        self, ctx: AppContext, layout: GymLayout, section_id: str | None, on_added
    ) -> None:
        self._ctx = ctx
        self._layout = layout
        self._on_added = on_added
        self.section_dropdown = ft.Dropdown(
            label="Section",
            value=section_id,
            options=section_options(layout),
            on_select=lambda _e: self.update_subsections(),
        )
        self.subsection_dropdown = ft.Dropdown(label="Subsection", disabled=True)
        self.update_subsections()
        self.hold_color_field = ft.TextField(
            label="Hold color",
            hint_text="e.g. Blue",
            max_length=logic.MAX_HOLD_COLOR_LENGTH,
        )
        self.tag_dropdown = ft.Dropdown(
            label="Tag",
            options=[ft.DropdownOption(key=t, text=f"{t} ({t.range_label})") for t in TagColor],
            on_select=lambda _e: self.update_grades(),
        )
        self.grade_dropdown = ft.Dropdown(label="Grade", disabled=True)
        self.save_button = ft.Button(
            "Add climb", icon=ft.Icons.CHECK, on_click=lambda _e: self.save()
        )
        self.control = ft.ListView(
            expand=True,
            padding=16,
            spacing=12,
            controls=[
                self.section_dropdown,
                self.subsection_dropdown,
                self.hold_color_field,
                self.tag_dropdown,
                self.grade_dropdown,
                ft.Row(alignment=ft.MainAxisAlignment.END, controls=[self.save_button]),
            ],
        )

    def update_subsections(self) -> None:
        """Offer the chosen section's subsections; pick it when there is only one."""
        section_id = self.section_dropdown.value
        subs = self._layout.subsections_of(section_id) if section_id else []
        self.subsection_dropdown.options = [ft.DropdownOption(key=s.id, text=s.name) for s in subs]
        self.subsection_dropdown.disabled = not subs
        if self.subsection_dropdown.value not in {s.id for s in subs}:
            self.subsection_dropdown.value = subs[0].id if len(subs) == 1 else None

    @property
    def tag(self) -> TagColor | None:
        return TagColor(self.tag_dropdown.value) if self.tag_dropdown.value else None

    def update_grades(self) -> None:
        """Offer only the grades the chosen tag covers, keeping the grade if it still fits."""
        tag = self.tag
        grades = logic.grade_choices(tag) if tag else []
        self.grade_dropdown.options = [ft.DropdownOption(key=str(g), text=f"V{g}") for g in grades]
        self.grade_dropdown.disabled = not grades
        if self.grade_dropdown.value not in {str(g) for g in grades}:
            self.grade_dropdown.value = str(grades[0]) if len(grades) == 1 else None

    def save(self) -> None:
        for field in (self.subsection_dropdown, self.tag_dropdown, self.grade_dropdown):
            field.error_text = None
        self.hold_color_field.error = None
        grade = self.grade_dropdown.value
        try:
            climb = logic.new_climb(
                self.subsection_dropdown.value,
                self.hold_color_field.value or "",
                self.tag,
                int(grade) if grade else None,
            )
        except logic.ClimbFormError as err:
            if err.field == "hold_color":
                self.hold_color_field.error = str(err)
            else:
                fields = {
                    "subsection": self.subsection_dropdown,
                    "tag": self.tag_dropdown,
                    "grade": self.grade_dropdown,
                }
                fields[err.field].error_text = str(err)
            return
        self._ctx.repos.climbs.add_climb(climb)
        self._ctx.nav.pop()
        self._on_added(climb)
        self._ctx.show_message(f"Added {climb.title} ({climb.grade_label})")


def section_options(layout: GymLayout) -> list[ft.DropdownOption]:
    """Sections in gym order, labeled like "Back 1 (S-Curve · The Point)"."""
    return [
        ft.DropdownOption(
            key=s.id, text=f"{layout.section_label(s)} ({layout.subsection_names(s)})"
        )
        for s in layout.sections
    ]


def heading(text: str) -> ft.Control:
    return ft.Text(text, theme_style=ft.TextThemeStyle.TITLE_LARGE)
