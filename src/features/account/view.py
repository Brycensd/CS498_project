"""Sign-in screen, which also creates accounts."""

from __future__ import annotations

import flet as ft

from core.auth import MAX_DISPLAY_NAME_LENGTH, AuthError
from core.context import AppContext
from core.events import SignInRequested

from . import logic


def setup(ctx: AppContext) -> None:
    """Open the sign-in screen whenever another feature (e.g. home) asks for it."""
    ctx.events.subscribe(SignInRequested, lambda _event: open_sign_in(ctx))


def build_view(ctx: AppContext) -> ft.Control:
    # Only used if this feature is ever given a tab; it normally opens via SignInRequested.
    return SignInScreen(ctx).control


def open_sign_in(ctx: AppContext) -> SignInScreen:
    screen = SignInScreen(ctx)
    ctx.nav.push("Sign in", screen.control)
    return screen


class SignInScreen:
    """Email and password, plus a name when creating an account. One screen does both."""

    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self.mode = logic.Mode.SIGN_IN
        self.title = ft.Text(theme_style=ft.TextThemeStyle.HEADLINE_SMALL)
        self.name_field = ft.TextField(
            label="Name", hint_text="Shown on your profile", max_length=MAX_DISPLAY_NAME_LENGTH
        )
        self.email_field = ft.TextField(
            label="Email", keyboard_type=ft.KeyboardType.EMAIL, autofocus=True
        )
        self.password_field = ft.TextField(
            label="Password",
            password=True,
            can_reveal_password=True,
            on_submit=lambda _e: self.submit(),
        )
        self.error = ft.Text(color=ft.Colors.ERROR, visible=False)
        self.submit_button = ft.Button(on_click=lambda _e: self.submit())
        self.switch_button = ft.TextButton(
            on_click=lambda _e: self.set_mode(logic.other(self.mode))
        )
        self.control = ft.ListView(
            expand=True,
            padding=24,
            spacing=12,
            controls=[
                self.title,
                self.name_field,
                self.email_field,
                self.password_field,
                self.error,
                ft.Row(alignment=ft.MainAxisAlignment.END, controls=[self.submit_button]),
                ft.Row(alignment=ft.MainAxisAlignment.CENTER, controls=[self.switch_button]),
            ],
        )
        self.set_mode(logic.Mode.SIGN_IN)

    def set_mode(self, mode: logic.Mode) -> None:
        self.mode = mode
        title, submit, switch = logic.LABELS[mode]
        self.title.value = title
        self.submit_button.content = submit
        self.switch_button.content = switch
        self.name_field.visible = mode is logic.Mode.SIGN_UP
        self.show_error(None)

    def show_error(self, message: str | None) -> None:
        self.error.value = message or ""
        self.error.visible = message is not None

    def submit(self) -> None:
        email = self.email_field.value or ""
        password = self.password_field.value or ""
        auth = self._ctx.auth
        try:
            if self.mode is logic.Mode.SIGN_UP:
                user_id = auth.sign_up(email, password, self.name_field.value or "")
            else:
                user_id = auth.sign_in(logic.check_sign_in(email, password), password)
        except AuthError as err:
            self.show_error(str(err))
            return
        if user_id is None:
            # The project wants the email address confirmed before the first sign-in.
            self.set_mode(logic.Mode.SIGN_IN)
            self.show_error("Check your email to confirm your account, then sign in here")
            return
        user = self._ctx.repos.users.get(user_id)
        if user is None:
            auth.sign_out()
            self.show_error("Signed in, but your profile is missing. Ask an admin for help")
            return
        self.password_field.value = ""
        self._ctx.nav.pop()
        self._ctx.set_user(user)  # the shell rebuilds the tabs for this user
        self._ctx.show_message(f"Signed in as {user.display_name}")
