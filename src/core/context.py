from __future__ import annotations

from dataclasses import dataclass

import flet as ft

from core.auth import AuthService
from core.events import CurrentUserChanged, EventBus
from core.models import Role, User
from core.navigation import Navigator
from core.repositories import Repositories


@dataclass
class AppContext:
    """Everything a feature may use. Passed to Feature.build_view."""

    repos: Repositories
    events: EventBus
    nav: Navigator
    auth: AuthService
    # The signed-in user, or None for a guest. Change it with set_user() when someone signs
    # in or out; assigning it directly is fine for edits to the same user (e.g. a new name).
    current_user: User | None = None
    # None in tests. Features should prefer the helpers below over using the page directly.
    page: ft.Page | None = None

    @property
    def role(self) -> Role:
        """The current user's role, or GUEST when nobody has a profile."""
        return self.current_user.role if self.current_user is not None else Role.GUEST

    def set_user(self, user: User | None) -> None:
        """Switch to another signed-in user (None: signed out) and tell the app."""
        self.current_user = user
        self.events.publish(CurrentUserChanged(user.id if user else None))

    def show_message(self, text: str) -> None:
        """Show a short snackbar message. No-op when there is no page (tests)."""
        if self.page is not None:
            self.page.show_dialog(ft.SnackBar(content=ft.Text(text)))
            # show_dialog updates only the snackbar, and any explicit update makes Flet skip
            # its automatic update after the event handler. Update the whole page so changes
            # the handler made before showing the message are still sent.
            self.page.update()
