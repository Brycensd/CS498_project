"""Sign-in form rules. No flet imports. Sign-up checks live in core.auth.check_sign_up so
both the in-memory and Supabase accounts apply them."""

from __future__ import annotations

from enum import StrEnum

from core.auth import AuthError


class Mode(StrEnum):
    SIGN_IN = "sign_in"
    SIGN_UP = "sign_up"


# (screen title, main button, link to the other mode) for each mode.
LABELS: dict[Mode, tuple[str, str, str]] = {
    Mode.SIGN_IN: ("Sign in", "Sign in", "New here? Create an account"),
    Mode.SIGN_UP: ("Create account", "Create account", "Already have an account? Sign in"),
}


def other(mode: Mode) -> Mode:
    return Mode.SIGN_UP if mode is Mode.SIGN_IN else Mode.SIGN_IN


def check_sign_in(email: str, password: str) -> str:
    """The trimmed email, or AuthError when a field is empty."""
    email = email.strip()
    if not email or not password:
        raise AuthError("Enter your email and password")
    return email
