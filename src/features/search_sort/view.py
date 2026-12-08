"""Search box, sort dropdown, matching climbs from every section and a climb detail screen."""

from __future__ import annotations

import flet as ft

from core.context import AppContext
from core.events import SectionRequested
from core.layout import GymLayout
from core.models import Climb
from core.ratings import ratings_by_climb

from . import logic


def build_view(ctx: AppContext) -> ft.Control:
    return SearchScreen(ctx).control


class SearchScreen:
    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self._climbs = ctx.repos.climbs.list_climbs()
        self.layout = GymLayout.load(ctx.repos.climbs)
        # Read once per visit to the tab, like the climbs: new logs show next time.
        self.ratings = ratings_by_climb(ctx.repos.ascents.list_all())

        self.search_box = ft.TextField(
            hint_text="Search climbs",
            prefix_icon=ft.Icons.SEARCH,
            expand=True,
            on_change=lambda _e: self.refresh(),
        )
        self.sort_dropdown = ft.Dropdown(
            label="Sort",
            width=140,
            value=logic.SortOrder.GRADE_ASC,
            options=[
                ft.DropdownOption(key=o, text=label) for o, label in logic.SORT_LABELS.items()
            ],
            on_select=lambda _e: self.refresh(),
        )
        self.results = ft.ListView(expand=True)
        self.control = ft.Column(
            expand=True,
            controls=[
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=16, vertical=8),
                    content=ft.Row([self.search_box, self.sort_dropdown]),
                ),
                self.results,
            ],
        )
        self.refresh()

    def visible_climbs(self) -> list[Climb]:
        return logic.search_climbs(
            self._climbs,
            self.search_box.value or "",
            logic.SortOrder(self.sort_dropdown.value),
            self.layout,
            self.ratings,
        )

    def refresh(self) -> None:
        # Called from input handlers; Flet re-renders automatically after a handler.
        self.results.controls = [self._climb_tile(c) for c in self.visible_climbs()] or [
            ft.ListTile(title=ft.Text("No climbs match your search"))
        ]

    def _climb_tile(self, climb: Climb) -> ft.Control:
        return ft.ListTile(
            title=ft.Text(climb.title),
            subtitle=ft.Text(
                logic.result_subtitle(
                    climb, self.layout.climb_location(climb), self.ratings.get(climb.id)
                )
            ),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
            on_click=lambda _e, c=climb: self._open_climb(c),
        )

    def _open_climb(self, climb: Climb) -> None:
        # Features can't import each other, so this can't reuse the sections detail screen.
        rows = [
            detail_row(label, value)
            for label, value in logic.climb_details(
                climb, self.layout.climb_location(climb), self.ratings.get(climb.id)
            )
        ]
        # A climb that crosses sections opens the one it starts in.
        home = self.layout.home_section(climb)
        view_section = ft.Container(
            padding=ft.Padding.symmetric(horizontal=16, vertical=8),
            visible=home is not None,
            content=ft.Button(
                "View Section",
                on_click=lambda _e: self._ctx.events.publish(SectionRequested(home.id)),
            ),
        )
        self._ctx.nav.push(
            climb.title,
            ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=[*rows, view_section]),
        )


def detail_row(label: str, value: str) -> ft.ListTile:
    """A "Label      value" row. The value takes the space the label leaves and wraps,
    right-aligned; in ListTile.trailing a long value (e.g. a climb crossing three
    subsections) would squeeze the label to one letter per line."""
    return ft.ListTile(
        title=ft.Row(
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Text(label),
                ft.Text(value, size=16, text_align=ft.TextAlign.RIGHT, expand=True),
            ],
        )
    )
