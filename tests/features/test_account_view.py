"""Sign-in screen and sign-out, checked without a UI."""

import pytest

from core.events import CurrentUserChanged, SignInRequested
from core.memory_repo import DEMO_USER_ID
from core.models import Role
from features.account import logic, view
from features.profile import view as profile_view


@pytest.fixture
def guest(ctx):
    """Signed out, with one account (ana@example.com / secret) ready to sign in to."""
    ana = ctx.auth.sign_up("ana@example.com", "secret", "Ana Ruiz")
    ctx.auth.sign_out()
    ctx.current_user = None
    ctx.ana_id = ana
    return ctx


def changes(ctx) -> list[CurrentUserChanged]:
    seen = []
    ctx.events.subscribe(CurrentUserChanged, seen.append)
    return seen


def test_sign_in_requested_opens_the_screen(guest):
    view.setup(guest)

    guest.events.publish(SignInRequested())

    assert [title for title, _ in guest.nav.stack] == ["Sign in"]


def test_sign_in(guest):
    seen = changes(guest)
    screen = view.open_sign_in(guest)
    assert not screen.name_field.visible
    screen.email_field.value = "ana@example.com"
    screen.password_field.value = "secret"

    screen.submit()

    assert guest.current_user.display_name == "Ana Ruiz"
    assert guest.nav.stack == []  # the screen closed
    assert seen == [CurrentUserChanged(guest.ana_id)]


def test_wrong_password_stays_on_the_screen_with_an_error(guest):
    screen = view.open_sign_in(guest)
    screen.email_field.value = "ana@example.com"
    screen.password_field.value = "wrong!"

    screen.submit()

    assert screen.error.visible and screen.error.value == "Wrong email or password"
    assert guest.current_user is None
    assert len(guest.nav.stack) == 1


def test_empty_fields_are_caught_before_signing_in(guest):
    screen = view.open_sign_in(guest)

    screen.submit()

    assert screen.error.value == "Enter your email and password"


def test_create_an_account(guest):
    screen = view.open_sign_in(guest)
    screen.switch_button.on_click(None)
    assert screen.mode is logic.Mode.SIGN_UP
    assert screen.name_field.visible
    assert screen.submit_button.content == "Create account"
    screen.name_field.value = "Ben Okafor"
    screen.email_field.value = "ben@example.com"
    screen.password_field.value = "secret"

    screen.submit()

    user = guest.current_user
    assert (user.display_name, user.role) == ("Ben Okafor", Role.MEMBER)
    assert guest.repos.users.get(user.id) == user
    assert guest.nav.stack == []


def test_sign_up_errors_show_on_the_screen(guest):
    screen = view.open_sign_in(guest)
    screen.set_mode(logic.Mode.SIGN_UP)
    screen.name_field.value = "Ana"
    screen.email_field.value = "ana@example.com"
    screen.password_field.value = "secret"

    screen.submit()

    assert screen.error.value == "An account with this email already exists"
    assert guest.current_user is None


def test_sign_out_from_your_profile(ctx):
    seen = changes(ctx)
    screen = profile_view.open_profile(ctx, DEMO_USER_ID)
    assert screen.sign_out_button.visible

    screen.sign_out_button.on_click(None)

    assert ctx.current_user is None
    assert ctx.auth.current_user_id() is None
    assert ctx.nav.stack == []
    assert seen == [CurrentUserChanged(None)]


def test_no_sign_out_on_someone_elses_profile(ctx):
    screen = profile_view.open_profile(ctx, "maya")

    assert not screen.sign_out_button.visible
