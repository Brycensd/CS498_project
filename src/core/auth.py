"""Accounts: sign up, sign in and sign out.

Features reach this through ctx.auth and change who is signed in with ctx.set_user, never by
setting ctx.current_user directly, so the shell can update the tabs. The in-memory version
here backs the seed data; core/supabase_repo.py has the Supabase Auth one.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from core.models import User, new_id

MIN_PASSWORD_LENGTH = 6  # Supabase Auth's default minimum
MAX_DISPLAY_NAME_LENGTH = 40


class AuthError(Exception):
    """Sign-up or sign-in failed. str(err) is a message to show the user."""


class AuthService(Protocol):
    def current_user_id(self) -> str | None:
        """The signed-in user's id (their app_users id), or None for a guest."""
        ...

    def sign_in(self, email: str, password: str) -> str:
        """Sign in and return the user's id. Raises AuthError."""
        ...

    def sign_up(self, email: str, password: str, display_name: str) -> str | None:
        """Create an account with a member profile and sign in. Raises AuthError.

        Returns the new user's id, or None when the account must confirm its email address
        before it can sign in.
        """
        ...

    def sign_out(self) -> None: ...


def check_sign_up(email: str, password: str, display_name: str) -> tuple[str, str]:
    """The trimmed (email, display name), or AuthError for input that can't be used."""
    email = email.strip()
    name = " ".join(display_name.split())
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise AuthError("Enter a valid email address")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if not name:
        raise AuthError("Enter your name")
    if len(name) > MAX_DISPLAY_NAME_LENGTH:
        raise AuthError(f"Name must be at most {MAX_DISPLAY_NAME_LENGTH} characters")
    return email, name


class InMemoryAuth:
    """Accounts that live as long as the process, for the seed data and tests.

    add_user stores the profile made at sign-up, like the database trigger does on Supabase.
    """

    def __init__(self, add_user: Callable[[User], None], signed_in: str | None = None) -> None:
        self._add_user = add_user
        self._accounts: dict[str, tuple[str, str]] = {}  # email -> (password, user id)
        self._user_id = signed_in

    def current_user_id(self) -> str | None:
        return self._user_id

    def sign_in(self, email: str, password: str) -> str:
        account = self._accounts.get(email.strip().lower())
        if account is None or account[0] != password:
            raise AuthError("Wrong email or password")
        self._user_id = account[1]
        return self._user_id

    def sign_up(self, email: str, password: str, display_name: str) -> str | None:
        email, name = check_sign_up(email, password, display_name)
        key = email.lower()
        if key in self._accounts:
            raise AuthError("An account with this email already exists")
        user = User(id=new_id(), display_name=name)
        self._add_user(user)
        self._accounts[key] = (password, user.id)
        self._user_id = user.id
        return user.id

    def sign_out(self) -> None:
        self._user_id = None
