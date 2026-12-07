"""Walls tab (Front | Middle | Back with section cards), section screen (photo, subsection
picker, filterable climbs), climb detail screen and a full-screen zoomable photo."""

from __future__ import annotations

import flet as ft

from core.context import AppContext
from core.events import SectionRequested
from core.layout import GymLayout
from core.models import Climb, Section, TagColor, Wall

from . import logic

ALL_COLORS = "all"
ALL_SUBSECTIONS = "all"

# Width / height of the photo frames. Section photos are wide shots of the whole section;
# subsection photos are mostly 4:3, and portrait ones are shown whole with bars beside them.
SECTION_PHOTO_RATIO = 16 / 7
SUBSECTION_PHOTO_RATIO = 4 / 3


def setup(ctx: AppContext) -> None:
    """Open a section whenever another feature asks for one, even if this tab never opened."""
    ctx.events.subscribe(SectionRequested, lambda event: _on_section_requested(ctx, event))


def build_view(ctx: AppContext) -> ft.Control:
    return WallsScreen(ctx).control


def _on_section_requested(ctx: AppContext, event: SectionRequested) -> None:
    section = ctx.repos.climbs.get_section(event.section_id)
    if section is not None:
        open_section(ctx, section)


def open_section(ctx: AppContext, section: Section) -> SectionScreen:
    screen = SectionScreen(ctx, section)
    ctx.nav.push(screen.title, screen.control)
    return screen


def open_climb(ctx: AppContext, climb: Climb, layout: GymLayout) -> None:
    # Label first, value after it on the same line: "Grade      V5".
    rows = [
        ft.ListTile(title=ft.Text(label), trailing=ft.Text(value, size=16))
        for label, value in logic.climb_details(climb, layout.climb_location(climb))
    ]
    header = ft.Container(
        padding=ft.Padding.symmetric(horizontal=16, vertical=8),
        content=ft.Row(
            [
                tag_chip(climb.tag, height=24),
                ft.Text(climb.title, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ]
        ),
    )
    ctx.nav.push(
        climb.title, ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, controls=[header, *rows])
    )


def open_photo(ctx: AppContext, title: str, src: str) -> None:
    """The photo filling the screen, with pinch (or scroll-wheel) zoom and drag to pan."""
    viewer = ft.InteractiveViewer(
        expand=True,
        min_scale=1,
        max_scale=6,
        content=ft.Image(src=src, fit=ft.BoxFit.CONTAIN, semantics_label=title),
    )
    ctx.nav.push(title, ft.Container(expand=True, bgcolor=ft.Colors.BLACK, content=viewer))


class WallsScreen:
    """A wall picker over the chosen wall's section cards."""

    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self.layout = GymLayout.load(ctx.repos.climbs)
        walls = self.layout.walls
        # Start on the first wall with sections of its own, so the tab never opens empty (or
        # on just a section continuing from another wall) if any wall has some.
        start = next((w for w in walls if self._has_own_sections(w)), None)
        start = start or (walls[0] if walls else None)
        self.wall_picker = ft.SegmentedButton(
            selected=[start.id] if start else [],
            show_selected_icon=False,
            segments=[ft.Segment(value=w.id, label=ft.Text(w.short_name)) for w in walls],
            on_change=lambda _e: self.refresh(),
        )
        self.section_list = ft.Column(spacing=12)
        self.control = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Container(
                    padding=ft.Padding.only(left=16, right=16, top=12),
                    content=ft.Row([self.wall_picker], alignment=ft.MainAxisAlignment.CENTER),
                ),
                ft.Container(
                    padding=ft.Padding.only(left=16, right=16, bottom=16),
                    content=self.section_list,
                ),
            ],
        )
        self.refresh()

    def _has_own_sections(self, wall: Wall) -> bool:
        return any(s.wall_id == wall.id for s in self.layout.sections_on(wall.id))

    def selected_wall(self) -> Wall | None:
        selected = self.wall_picker.selected
        return self.layout.wall(selected[0]) if selected else None

    def refresh(self) -> None:
        # Called from the picker's handler; Flet re-renders automatically after a handler.
        wall = self.selected_wall()
        if wall is None:
            self.section_list.controls = [ft.Text("No walls yet")]
            return
        sections = self.layout.sections_on(wall.id)
        self.section_list.controls = [self._section_card(s, wall) for s in sections] or [
            ft.Container(
                padding=24,
                content=ft.Text(
                    f"The {wall.name}'s sections are coming soon.",
                    text_align=ft.TextAlign.CENTER,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        ]

    def _section_card(self, section: Section, shown_on: Wall) -> ft.Control:
        layout = self.layout
        lines = [layout.subsection_names(section)]
        lines.append(logic.section_summary(self._ctx.repos.climbs.list_climbs(section.id)))
        home = layout.wall(section.wall_id)
        if home is not None and home.id != shown_on.id:
            lines.append(logic.continues_from(home.name))
        return ft.Card(
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Container(
                ink=True,
                on_click=lambda _e, s=section: open_section(self._ctx, s),
                content=ft.Column(
                    spacing=0,
                    controls=[
                        photo_frame(
                            layout.section_photo(section), SECTION_PHOTO_RATIO, ft.BoxFit.COVER
                        ),
                        ft.ListTile(
                            title=ft.Text(layout.section_label(section)),
                            subtitle=ft.Text("\n".join(lines)),
                            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
                        ),
                    ],
                ),
            ),
        )


class SectionScreen:
    """Photo, subsection picker, sort/color controls and the matching climbs for one section."""

    def __init__(self, ctx: AppContext, section: Section) -> None:
        self._ctx = ctx
        self.section = section
        self.layout = GymLayout.load(ctx.repos.climbs)
        self.title = self.layout.section_label(section)
        self._subsections = self.layout.subsections_of(section.id)
        self._climbs = ctx.repos.climbs.list_climbs(section.id)

        self.subsection_picker = ft.SegmentedButton(
            selected=[ALL_SUBSECTIONS],
            show_selected_icon=False,
            segments=[ft.Segment(value=ALL_SUBSECTIONS, label=ft.Text("All"))]
            + [ft.Segment(value=s.id, label=ft.Text(s.name)) for s in self._subsections],
            on_change=lambda _e: self.refresh(),
        )
        self.sort_dropdown = ft.Dropdown(
            label="Sort",
            expand=True,
            value=logic.SortOrder.GRADE_ASC,
            options=[
                ft.DropdownOption(key=o, text=label) for o, label in logic.SORT_LABELS.items()
            ],
            on_select=lambda _e: self.refresh(),
        )
        self.hold_color_dropdown = ft.Dropdown(
            label="Hold color",
            expand=True,
            value=ALL_COLORS,
            options=[ft.DropdownOption(key=ALL_COLORS, text="All colors")]
            + [ft.DropdownOption(key=c, text=c) for c in logic.available_hold_colors(self._climbs)],
            on_select=lambda _e: self.refresh(),
        )
        self.photo = ft.Container(padding=ft.Padding.symmetric(horizontal=16))
        self.climb_list = ft.Column(spacing=0)
        self.control = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            # Children get exactly the screen width, so a picker wider than the screen
            # scrolls sideways instead of widening the page.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                self.photo,
                ft.Container(
                    padding=ft.Padding.only(left=16, right=16, top=8),
                    # Scrolls sideways if three long subsection names don't fit the screen.
                    content=ft.Row([self.subsection_picker], scroll=ft.ScrollMode.AUTO),
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=16, vertical=8),
                    content=ft.Row([self.sort_dropdown, self.hold_color_dropdown]),
                ),
                self.climb_list,
            ],
        )
        self.refresh()

    def selected_subsection_id(self) -> str | None:
        selected = self.subsection_picker.selected
        return None if not selected or selected[0] == ALL_SUBSECTIONS else selected[0]

    def visible_climbs(self) -> list[Climb]:
        color = self.hold_color_dropdown.value
        colors = frozenset() if color in (None, ALL_COLORS) else frozenset({color})
        climb_filter = logic.ClimbFilter(
            hold_colors=colors, subsection_id=self.selected_subsection_id()
        )
        matching = logic.filter_climbs(self._climbs, climb_filter)
        return logic.sort_climbs(matching, logic.SortOrder(self.sort_dropdown.value))

    def refresh(self) -> None:
        # Called from picker/dropdown handlers; Flet re-renders automatically after a handler.
        sub_id = self.selected_subsection_id()
        sub = next((s for s in self._subsections if s.id == sub_id), None)
        if sub is None:
            src, name = self.layout.section_photo(self.section), self.title
            # A section without a wide shot shows a subsection photo, in that photo's shape.
            ratio = SECTION_PHOTO_RATIO if self.section.wall_image else SUBSECTION_PHOTO_RATIO
        else:
            src, ratio, name = sub.image, SUBSECTION_PHOTO_RATIO, sub.name
        self.photo.content = photo_frame(
            src,
            ratio,
            ft.BoxFit.CONTAIN,
            on_click=(lambda _e: open_photo(self._ctx, name, src)) if src else None,
        )
        climbs = self.visible_climbs()
        self.climb_list.controls = [self._climb_tile(c) for c in climbs] or [
            ft.ListTile(title=ft.Text("No climbs match these filters"))
        ]

    def _climb_tile(self, climb: Climb) -> ft.Control:
        return ft.ListTile(
            leading=tag_chip(climb.tag),
            title=ft.Text(climb.title),
            subtitle=ft.Text(logic.climb_subtitle(climb, self.layout.climb_path(climb))),
            trailing=ft.Icon(ft.Icons.CHEVRON_RIGHT),
            on_click=lambda _e, c=climb: open_climb(self._ctx, c, self.layout),
        )


def photo_frame(
    src: str | None,
    aspect_ratio: float,
    fit: ft.BoxFit,
    on_click=None,
) -> ft.Control:
    """A rounded, full-width frame of the given shape holding a wall photo.

    COVER fills the frame and crops (for cards); CONTAIN shows the whole photo with bars
    (for the section screen, where tapping opens it full screen via on_click).
    """
    placeholder = ft.Container(
        alignment=ft.Alignment.CENTER,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        content=ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED, size=48),
    )
    content: ft.Control = placeholder
    if src:
        content = ft.Image(src=src, fit=fit, error_content=placeholder)
    if on_click is not None:
        zoom_hint = ft.Container(
            right=8,
            bottom=8,
            padding=4,
            border_radius=16,
            bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.BLACK),
            content=ft.Icon(ft.Icons.ZOOM_IN, color=ft.Colors.WHITE, size=20),
        )
        content = ft.Stack([content, zoom_hint], expand=True, fit=ft.StackFit.EXPAND)
    return ft.Container(
        aspect_ratio=aspect_ratio,
        border_radius=12,
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        on_click=on_click,
        content=content,
    )


# On-screen color for each tag. Adjust a shade here to better match the physical tags.
TAG_SWATCHES: dict[TagColor, ft.Colors] = {
    TagColor.RED: ft.Colors.RED,
    TagColor.YELLOW: ft.Colors.YELLOW,
    TagColor.GREEN: ft.Colors.GREEN,
    TagColor.WHITE: ft.Colors.WHITE,
    TagColor.BLUE: ft.Colors.BLUE,
    TagColor.BLACK: ft.Colors.BLACK,
    TagColor.PURPLE: ft.Colors.PURPLE_800,  # darker than Material's default purple
    TagColor.ORANGE: ft.Colors.ORANGE,
    TagColor.PINK: ft.Colors.PINK,
}


def tag_chip(tag: TagColor, height: int = 18) -> ft.Control:
    """A small rectangle in the climb's difficulty-tag color, like the physical tag."""
    return ft.Container(
        width=height * 1.6,
        height=height,
        border_radius=4,
        bgcolor=TAG_SWATCHES[tag],
        # The outline keeps black and white tags visible on dark and light themes.
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        tooltip=f"{tag} tag ({tag.range_label})",
    )
