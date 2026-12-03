"""Sign in and create an account.

Has no tab of its own: the home page's Sign in button opens it through the
SignInRequested event. Signing out is on your profile page.
"""

import flet as ft

from core.feature import Feature

from .view import build_view, setup

FEATURE = Feature(
    id="account",
    title="Account",
    icon=ft.Icons.LOGIN,
    build_view=build_view,
    order=90,
    setup=setup,
    show_tab=False,
)
