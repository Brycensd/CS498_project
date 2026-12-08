"""Home page UI: profile header (name, picture, hardest send), or a Sign in button for
guests, above the news posts."""

from __future__ import annotations

import flet as ft

from core.context import AppContext
from core.events import (
    FriendsRequested,
    ProfileRequested,
    ProfileUpdated,
    SignInRequested,
)
from core.models import NewsPost, TagColor, User
from core.rankings import leaders
from core.tag_colors import TAG_COLORS, climber_tag, tag_ring

from . import logic

AVATAR_RADIUS = 56

# The header of the most recently built home view. The ProfileUpdated handler redraws it so
# edits made on the profile screen show as soon as the user comes back.
_header: ft.Column | None = None


def setup(ctx: AppContext) -> None:
    ctx.events.subscribe(ProfileUpdated, lambda _event: refresh_header(ctx))


def refresh_header(ctx: AppContext) -> None:
    if _header is not None and ctx.current_user is not None:
        _header.controls = profile_header(ctx, ctx.current_user).controls


def build_view(ctx: AppContext) -> ft.Control:
    global _header
    controls: list[ft.Control] = []
    _header = None
    if ctx.current_user is not None:
        _header = profile_header(ctx, ctx.current_user)
        controls.append(_header)
    else:
        controls.append(guest_header(ctx))
    controls.append(ft.Text("News", theme_style=ft.TextThemeStyle.TITLE_LARGE))
    posts = ctx.repos.news.list_posts()
    controls.extend([news_card(p) for p in posts] or [ft.Text("No news yet")])
    return ft.ListView(expand=True, padding=16, spacing=12, controls=controls)


def profile_header(ctx: AppContext, user: User) -> ft.Column:
    """Name, picture, hardest send, then View profile and Friends buttons, centered."""
    # Archived climbs too: a send still counts after the climb is taken down.
    climbs = {c.id: c for c in ctx.repos.climbs.list_climbs(include_archived=True)}
    ascents = ctx.repos.ascents.list_for_user(user.id)
    best = logic.hardest_send(ascents, climbs)
    tag = climber_tag(climbs[a.climb_id] for a in ascents if a.climb_id in climbs)
    is_leader = user.id in leaders(
        ctx.repos.users.list_users(), ctx.repos.ascents.list_all(), climbs.get
    )
    return ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        controls=[
            ft.Text(user.display_name, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            avatar(user, tag, leader=is_leader),
            ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=0,
                controls=[
                    ft.Text(
                        "Hardest send",
                        theme_style=ft.TextThemeStyle.LABEL_LARGE,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.Text(
                        logic.hardest_send_label(best),
                        theme_style=ft.TextThemeStyle.HEADLINE_MEDIUM,
                    ),
                ],
            ),
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    # Opened by the profile feature, which subscribes to ProfileRequested.
                    ft.OutlinedButton(
                        "View profile",
                        icon=ft.Icons.PERSON,
                        on_click=lambda _e: ctx.events.publish(ProfileRequested(user.id)),
                    ),
                    # Opened by the friends feature, which subscribes to FriendsRequested.
                    ft.OutlinedButton(
                        "Friends",
                        icon=ft.Icons.PEOPLE,
                        on_click=lambda _e: ctx.events.publish(FriendsRequested()),
                    ),
                ],
            ),
        ],
    )


def guest_header(ctx: AppContext) -> ft.Column:
    """For someone who isn't signed in: what an account is for and a Sign in button."""
    return ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=12,
        controls=[
            ft.Text("Welcome!", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
            ft.Text(
                "Sign in or create an account to log your climbs and track your sends.",
                text_align=ft.TextAlign.CENTER,
            ),
            # Opened by the account feature, which subscribes to SignInRequested.
            ft.Button(
                "Sign in",
                icon=ft.Icons.LOGIN,
                on_click=lambda _e: ctx.events.publish(SignInRequested()),
            ),
        ],
    )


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


def news_card(post: NewsPost) -> ft.Control:
    lines: list[ft.Control] = [ft.Text(post.title, theme_style=ft.TextThemeStyle.TITLE_MEDIUM)]
    event = logic.event_label(post)
    if event is not None:
        lines.append(ft.Row(spacing=6, controls=[ft.Icon(ft.Icons.EVENT, size=18), ft.Text(event)]))
    lines += [
        ft.Text(post.body),
        ft.Text(
            logic.posted_label(post),
            theme_style=ft.TextThemeStyle.LABEL_SMALL,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
    ]
    return ft.Card(content=ft.Container(padding=16, content=ft.Column(spacing=8, controls=lines)))
