"""Profile screen: header with edit form, hardest send, "log a climb" form and send history."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime

import flet as ft

from core.context import AppContext
from core.events import ProfileRequested, ProfileUpdated
from core.layout import GymLayout
from core.models import AscentStyle, Climb, TagColor, User
from core.rankings import leaders
from core.tag_colors import TAG_COLORS, climber_tag, tag_ring

from . import logic

log = logging.getLogger(__name__)

AVATAR_RADIUS = 56
NO_GRADE = "none"


async def pick_picture() -> list[ft.FilePickerFile]:
    """Open the phone's photo picker (a file dialog on a computer) for one image, with its
    bytes. No compression_quality: the picker's recompression drops the EXIF tag that says
    which way up a photo is, so logic.prepare_picture shrinks it instead. Tests replace
    this function, since there is no page to show a picker on."""
    return await ft.FilePicker().pick_files(file_type=ft.FilePickerFileType.IMAGE, with_data=True)


def setup(ctx: AppContext) -> None:
    """Open a profile whenever another feature (e.g. home) asks for one."""
    ctx.events.subscribe(ProfileRequested, lambda event: open_profile(ctx, event.user_id))


def build_view(ctx: AppContext) -> ft.Control:
    if ctx.current_user is None:
        return ft.Container(padding=24, content=ft.Text("Sign in to see your profile"))
    return ProfileScreen(ctx, ctx.current_user).control


def open_profile(ctx: AppContext, user_id: str) -> ProfileScreen | None:
    user = ctx.repos.users.get(user_id)
    if user is None:
        ctx.show_message("That climber's profile no longer exists")
        return None
    screen = ProfileScreen(ctx, user)
    ctx.nav.push("Profile", screen.control)
    return screen


class ProfileScreen:
    """One climber's profile. Editing and logging climbs are only offered on your own."""

    def __init__(self, ctx: AppContext, user: User) -> None:
        self._ctx = ctx
        self.user = user
        self.is_me = ctx.current_user is not None and ctx.current_user.id == user.id
        self._layout = GymLayout.load(ctx.repos.climbs)

        # Header: picture, name, bio and the Edit button. Rebuilt by refresh().
        self.header = ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8)
        self.edit_button = ft.OutlinedButton(
            "Edit profile", icon=ft.Icons.EDIT, on_click=lambda _e: self.start_editing()
        )

        # Edit form, hidden until Edit profile is tapped.
        self.name_field = ft.TextField(label="Name", max_length=logic.MAX_NAME_LENGTH)
        self.bio_field = ft.TextField(
            label="Bio",
            hint_text="A few words about your climbing",
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=logic.MAX_BIO_LENGTH,
        )
        self.change_picture_button = ft.OutlinedButton(
            "Change picture", icon=ft.Icons.PHOTO_CAMERA, on_click=self.change_picture
        )
        self.remove_picture_button = ft.TextButton(
            "Remove picture",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=lambda _e: self.remove_picture(),
        )
        self.edit_form = ft.Column(
            visible=False,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    wrap=True,
                    controls=[self.change_picture_button, self.remove_picture_button],
                ),
                self.name_field,
                self.bio_field,
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[
                        ft.TextButton("Cancel", on_click=lambda _e: self.stop_editing()),
                        ft.Button("Save", icon=ft.Icons.CHECK, on_click=lambda _e: self.save()),
                    ],
                ),
            ],
        )

        # "Log a climb" form.
        self.climb_dropdown = ft.Dropdown(
            label="Climb",
            expand=True,
            options=[
                ft.DropdownOption(key=climb_id, text=label)
                for climb_id, label in logic.climb_choices(
                    ctx.repos.climbs.list_climbs(), self._layout
                )
            ],
        )
        self.style_dropdown = ft.Dropdown(
            label="Style",
            expand=True,
            value=AscentStyle.SEND,
            options=[ft.DropdownOption(key=s, text=t) for s, t in logic.STYLE_LABELS.items()],
        )
        self.grade_dropdown = ft.Dropdown(
            label="Your grade",
            expand=True,
            value=NO_GRADE,
            options=[ft.DropdownOption(key=NO_GRADE, text="No grade")]
            + [ft.DropdownOption(key=str(g), text=f"V{g}") for g in logic.GRADE_CHOICES],
        )
        self.log_button = ft.Button(
            "Log climb", icon=ft.Icons.ADD, on_click=lambda _e: self.log_climb()
        )
        log_form = ft.Column(
            visible=self.is_me,
            controls=[
                heading("Log a climb"),
                ft.Row([self.climb_dropdown]),
                ft.Row([self.style_dropdown, self.grade_dropdown]),
                ft.Row(alignment=ft.MainAxisAlignment.END, controls=[self.log_button]),
            ],
        )

        self.top_send = ft.Column(spacing=0)
        self.history = ft.Column(spacing=0)
        self.sign_out_button = ft.OutlinedButton(
            "Sign out",
            icon=ft.Icons.LOGOUT,
            visible=self.is_me,
            on_click=lambda _e: self.sign_out(),
        )
        self.control = ft.ListView(
            expand=True,
            padding=16,
            spacing=12,
            controls=[
                self.header,
                self.edit_form,
                heading("Hardest send"),
                self.top_send,
                log_form,
                heading("Sends"),
                self.history,
                self.sign_out_button,
            ],
        )
        self.refresh()

    # Display

    def refresh(self) -> None:
        """Redraw everything from the repositories. Flet re-renders after the click handler."""
        user = self.user
        history = logic.sends(
            self._ctx.repos.ascents.list_for_user(user.id), self._ctx.repos.climbs.get_climb
        )
        bio = user.bio or ("Add a short bio with Edit profile" if self.is_me else "")
        self.header.controls = [
            avatar(user, climber_tag(s.climb for s in history), leader=self._is_leader()),
            ft.Text(user.display_name, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text(
                bio,
                visible=bool(bio),
                text_align=ft.TextAlign.CENTER,
                italic=not user.bio,
                color=None if user.bio else ft.Colors.ON_SURFACE_VARIANT,
            ),
        ]
        if self.is_me and not self.edit_form.visible:
            self.header.controls.append(self.edit_button)
        self.remove_picture_button.visible = bool(user.avatar)

        best = logic.top_send(history)
        self.top_send.controls = [self._send_tile(best) if best else ft.Text("No sends yet")]
        self.history.controls = [self._send_tile(s) for s in history] or [
            ft.Text("No climbs logged yet")
        ]

    def _is_leader(self) -> bool:
        repos = self._ctx.repos
        ranked = leaders(repos.users.list_users(), repos.ascents.list_all(), repos.climbs.get_climb)
        return self.user.id in ranked

    def _send_tile(self, send: logic.Send) -> ft.Control:
        climb = send.climb
        return ft.ListTile(
            leading=grade_badge(climb),
            title=ft.Text(f"{self._layout.climb_path(climb)} · {climb.title}"),
            subtitle=ft.Text(logic.send_label(send)),
            content_padding=ft.Padding.symmetric(horizontal=0),
        )

    # Editing

    def start_editing(self) -> None:
        self.name_field.value = self.user.display_name
        self.bio_field.value = self.user.bio
        self.name_field.error = None
        self.bio_field.error = None
        self.edit_form.visible = True
        self.refresh()  # hides the Edit button

    def stop_editing(self) -> None:
        self.edit_form.visible = False
        self.refresh()

    def sign_out(self) -> None:
        self._ctx.auth.sign_out()
        self._ctx.nav.pop()
        self._ctx.set_user(None)  # the shell goes back to Home as a guest
        self._ctx.show_message("Signed out")

    def save(self) -> None:
        try:
            updated = logic.edit_profile(
                self.user, self.name_field.value or "", self.bio_field.value or ""
            )
        except logic.ProfileError as err:
            field = self.name_field if err.field == "name" else self.bio_field
            field.error = str(err)
            return
        self._ctx.repos.users.update(updated)
        self.user = updated
        if self.is_me:
            self._ctx.current_user = updated
        self.stop_editing()
        self._ctx.events.publish(ProfileUpdated(updated.id))
        self._ctx.show_message("Profile saved")

    # Profile picture

    async def change_picture(self, _e: ft.Event | None = None) -> None:
        files = await pick_picture()
        if files:  # empty when the picker was closed without choosing
            self.set_picture(files[0].name, files[0].bytes)

    def set_picture(self, file_name: str, data: bytes | None) -> None:
        """Upload a picked picture and make it the profile picture, deleting the old one."""
        try:
            picture, extension = logic.prepare_picture(file_name, data)
        except logic.PictureError as err:
            self._ctx.show_message(str(err))
            return
        try:
            url = self._ctx.repos.avatars.upload(self.user.id, picture, extension)
        except Exception:
            log.warning("Profile picture upload failed", exc_info=True)
            self._ctx.show_message(
                "Couldn't upload the picture. Check your connection and try again."
            )
            return
        self._save_avatar(url)
        self._ctx.show_message("Picture updated")

    def remove_picture(self) -> ft.AlertDialog:
        def remove() -> None:
            self._save_avatar(None)
            self._ctx.show_message("Picture removed")

        return self._ctx.confirm(
            "Remove your picture?", "Your initials will show instead.", "Remove", remove
        )

    def _save_avatar(self, url: str | None) -> None:
        old = self.user.avatar
        updated = replace(self.user, avatar=url)
        self._ctx.repos.users.update(updated)
        self.user = updated
        if self.is_me:
            self._ctx.current_user = updated
        if old and old != url:
            self._ctx.repos.avatars.delete(old)
        self.refresh()
        self._ctx.events.publish(ProfileUpdated(updated.id))

    # Logging climbs

    def log_climb(self) -> None:
        climb_id = self.climb_dropdown.value
        if not climb_id:
            self.climb_dropdown.error_text = "Choose a climb"
            return
        self.climb_dropdown.error_text = None
        grade = self.grade_dropdown.value
        ascent = logic.new_ascent(
            self.user.id,
            climb_id,
            AscentStyle(self.style_dropdown.value or AscentStyle.SEND),
            datetime.now(UTC),
            None if grade in (None, NO_GRADE) else int(grade),
        )
        self._ctx.repos.ascents.add(ascent)
        self.climb_dropdown.value = None
        self.grade_dropdown.value = NO_GRADE
        self.refresh()
        self._ctx.events.publish(ProfileUpdated(self.user.id))
        self._ctx.show_message("Climb logged")


BADGE_SIZE = 40


def grade_badge(climb: Climb) -> ft.Control:
    """A circle in the climb's tag color showing its V-grade, e.g. "V5" on black."""
    background, text = TAG_COLORS[climb.tag]
    return ft.Container(
        width=BADGE_SIZE,
        height=BADGE_SIZE,
        shape=ft.BoxShape.CIRCLE,
        bgcolor=background,
        # The outline keeps white and black badges visible on light and dark themes.
        border=ft.Border.all(1, ft.Colors.OUTLINE),
        alignment=ft.Alignment.CENTER,
        tooltip=f"{climb.tag} tag ({climb.tag.range_label})",
        content=ft.Text(climb.grade_label, color=text, weight=ft.FontWeight.BOLD),
    )


def heading(text: str) -> ft.Control:
    return ft.Text(text, theme_style=ft.TextThemeStyle.TITLE_LARGE)


def avatar(user: User, tag: TagColor | None = None, leader: bool = False) -> ft.Container:
    """The profile picture in a ring of the climber's color (climber_tag); no ring before their
    first send. The #1 on the leaderboard (leader) gets the image ring around it. The initials
    behind the picture, which show when there is no picture or it fails to load, sit on that
    color too."""
    fill, text = TAG_COLORS[tag] if tag is not None else (None, None)
    circle = ft.CircleAvatar(
        radius=AVATAR_RADIUS,
        foreground_image_src=user.avatar,
        bgcolor=fill,
        color=text,
        content=ft.Text(logic.initials(user.display_name), size=AVATAR_RADIUS * 0.6),
    )
    return tag_ring(circle, tag, leader=leader)
