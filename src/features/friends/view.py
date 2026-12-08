"""Friends screen: a search box to add climbers by name, then your friends with their
hardest send and last climb. Tapping a friend opens their profile."""

from __future__ import annotations

import flet as ft

from core.context import AppContext
from core.events import FriendsRequested, ProfileRequested
from core.models import User

from . import logic


def setup(ctx: AppContext) -> None:
    ctx.events.subscribe(FriendsRequested, lambda _event: open_friends(ctx))


def build_view(ctx: AppContext) -> ft.Control:
    # No tab; kept so the feature contract is complete. The screen opens via open_friends.
    return FriendsScreen(ctx).control


def open_friends(ctx: AppContext) -> FriendsScreen:
    screen = FriendsScreen(ctx)
    ctx.nav.push("Friends", screen.control)
    return screen


class FriendsScreen:
    def __init__(self, ctx: AppContext) -> None:
        self._ctx = ctx
        self.search_field = ft.TextField(
            label="Add a friend by name",
            prefix_icon=ft.Icons.PERSON_SEARCH,
            on_change=lambda _e: self.refresh(),
        )
        self.results = ft.Column(spacing=0)
        self.friend_list = ft.Column(spacing=0)
        self.sign_in_text = ft.Text("Sign in to add friends and follow how they climb.")
        self.control = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Container(
                    padding=16,
                    content=ft.Column(
                        spacing=12,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=[
                            self.sign_in_text,
                            self.search_field,
                            self.results,
                            ft.Text("Your friends", theme_style=ft.TextThemeStyle.TITLE_MEDIUM),
                            self.friend_list,
                        ],
                    ),
                )
            ],
        )
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the repositories. Flet re-renders after the handler that called this."""
        ctx = self._ctx
        me = ctx.current_user
        signed_in = me is not None
        self.sign_in_text.visible = not signed_in
        self.search_field.visible = signed_in
        if me is None:
            self.results.controls = []
            self.friend_list.controls = []
            return

        users = {u.id: u for u in ctx.repos.users.list_users()}
        friend_ids = set(ctx.repos.friends.list_friend_ids(me.id))
        matches = logic.search_climbers(users.values(), self.search_field.value or "", me.id)
        self.results.controls = [self._result_tile(u, u.id in friend_ids) for u in matches]
        if self.search_field.value and self.search_field.value.strip() and not matches:
            self.results.controls = [ft.Text("No climbers with that name")]

        friends = [users[i] for i in friend_ids if i in users]
        climbs = {c.id: c for c in ctx.repos.climbs.list_climbs(include_archived=True)}
        summaries = logic.friend_summaries(friends, ctx.repos.ascents.list_all(), climbs)
        self.friend_list.controls = [self._friend_tile(s) for s in summaries] or [
            ft.Text(
                "No friends yet. Search for someone's name above to add them.",
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        ]

    def _result_tile(self, user: User, is_friend: bool) -> ft.Control:
        if is_friend:
            trailing: ft.Control = ft.Text("Friend", color=ft.Colors.ON_SURFACE_VARIANT)
        else:
            trailing = ft.TextButton(
                "Add", icon=ft.Icons.PERSON_ADD, on_click=lambda _e, u=user: self.add(u)
            )
        return ft.ListTile(
            title=ft.Text(user.display_name),
            trailing=trailing,
            content_padding=ft.Padding.symmetric(horizontal=0),
        )

    def _friend_tile(self, summary: logic.FriendSummary) -> ft.Control:
        user = summary.user
        return ft.ListTile(
            title=ft.Text(user.display_name),
            subtitle=ft.Text(summary.label),
            # Opened by the profile feature, which subscribes to ProfileRequested.
            on_click=lambda _e, u=user: self._ctx.events.publish(ProfileRequested(u.id)),
            trailing=ft.IconButton(
                icon=ft.Icons.PERSON_REMOVE,
                tooltip="Remove friend",
                on_click=lambda _e, u=user: self.remove(u),
            ),
            content_padding=ft.Padding.symmetric(horizontal=0),
        )

    def add(self, user: User) -> None:
        me = self._ctx.current_user
        if me is None:
            return
        self._ctx.repos.friends.add(me.id, user.id)
        self.search_field.value = ""
        self.refresh()
        self._ctx.show_message(f"Added {user.display_name} as a friend")

    def remove(self, user: User) -> ft.AlertDialog:
        def remove() -> None:
            me = self._ctx.current_user
            if me is None:
                return
            try:
                self._ctx.repos.friends.remove(me.id, user.id)
            except KeyError:
                pass  # already removed, e.g. on another device; the redraw shows that
            self.refresh()
            self._ctx.show_message(f"Removed {user.display_name}")

        return self._ctx.confirm(
            f"Remove {user.display_name}?",
            "They won't be told; you can add them again any time.",
            "Remove",
            remove,
        )
