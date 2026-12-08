"""Home page content, checked without a UI."""

from dataclasses import replace
from datetime import UTC, datetime

import flet as ft

from core.events import FriendsRequested, ProfileRequested, ProfileUpdated, SignInRequested
from core.memory_repo import DEMO_USER_ID, InMemoryNewsRepository
from core.models import User
from core.tag_colors import LEADER_RING_IMAGE
from features.home import view


def texts(control: ft.Control) -> list[str]:
    """All Text values under a control (depth-first)."""
    found = []
    if isinstance(control, ft.Text):
        found.append(control.value)
    for attr in ("content", "controls"):
        child = getattr(control, attr, None)
        for c in child if isinstance(child, list) else [child]:
            if isinstance(c, ft.Control):
                found.extend(texts(c))
    return found


def test_header_stacks_name_then_picture_then_hardest_send(ctx):
    header = view.build_view(ctx).controls[0]

    name, leader_ring, send, _profile_button = header.controls
    assert name.value == "Daniel Woods"
    # The demo user is #1 on the seeded leaderboard, so the image ring is outermost.
    assert leader_ring.image.src == LEADER_RING_IMAGE
    # Inside it, a ring in the color of the hardest send (Pink-tag V8s) around the picture.
    picture = leader_ring.content
    assert picture.bgcolor == ft.Colors.PINK
    assert isinstance(picture.content, ft.CircleAvatar)
    assert picture.content.foreground_image_src == "avatars/daniel_woods.png"
    assert picture.content.bgcolor == ft.Colors.PINK
    assert texts(send) == ["Hardest send", "V8"]


def test_view_profile_button_requests_the_profile(ctx):
    requests = []
    ctx.events.subscribe(ProfileRequested, requests.append)

    view_profile, _friends = view.build_view(ctx).controls[0].controls[-1].controls
    view_profile.on_click(None)

    assert requests == [ProfileRequested(DEMO_USER_ID)]


def test_friends_button_requests_the_friends_page(ctx):
    requests = []
    ctx.events.subscribe(FriendsRequested, requests.append)

    _view_profile, friends = view.build_view(ctx).controls[0].controls[-1].controls
    friends.on_click(None)

    assert requests == [FriendsRequested()]


def test_header_redraws_when_profile_is_updated(ctx):
    view.setup(ctx)
    header = view.build_view(ctx).controls[0]
    ctx.current_user = replace(ctx.current_user, display_name="Dan Woods")

    ctx.events.publish(ProfileUpdated(DEMO_USER_ID))

    assert header.controls[0].value == "Dan Woods"


def test_news_shows_the_anniversary_post(ctx):
    shown = texts(view.build_view(ctx))
    assert "News" in shown
    assert "Anniversary Party" in shown
    assert "Saturday, Nov 7" in shown


def test_new_climber_without_picture_or_sends(ctx):
    ctx.current_user = User("u2", "New Climber")

    header = view.build_view(ctx).controls[0]

    picture = header.controls[1]
    assert picture.bgcolor is None  # no ring before the first send
    assert picture.content.foreground_image_src is None
    assert picture.content.content.value == "NC"
    assert "No sends yet" in texts(header)


def test_no_news_shows_message(ctx):
    ctx.repos = replace(ctx.repos, news=InMemoryNewsRepository([]))
    assert texts(view.build_view(ctx))[-1] == "No news yet"


def test_guest_sees_a_sign_in_button_above_the_news(ctx):
    requests = []
    ctx.events.subscribe(SignInRequested, requests.append)
    ctx.current_user = None

    header, news_heading = view.build_view(ctx).controls[:2]
    assert "Welcome!" in texts(header)
    assert news_heading.value == "News"
    header.controls[-1].on_click(None)  # Sign in
    assert requests == [SignInRequested()]


def test_hardest_send_still_counts_after_its_climb_is_archived(ctx):
    climbs = ctx.repos.climbs
    for climb in climbs.list_climbs():
        if climb.grade == 8:
            climbs.update_climb(replace(climb, archived_at=datetime(2026, 12, 4, tzinfo=UTC)))

    send = view.build_view(ctx).controls[0].controls[2]

    assert texts(send) == ["Hardest send", "V8"]


def test_only_the_leader_wears_the_image_ring(ctx):
    ctx.current_user = ctx.repos.users.get("maya")  # a V8, but fewer than Daniel Woods
    _name, picture, _send, _buttons = view.build_view(ctx).controls[0].controls
    assert picture.image is None and picture.bgcolor == ft.Colors.PINK
