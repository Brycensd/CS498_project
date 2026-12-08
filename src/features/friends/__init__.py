"""Friends page: add climbers as friends by name and see how each friend is doing.

Has no tab of its own: the home page's Friends button opens it through the
FriendsRequested event.
"""

import flet as ft

from core.feature import Feature

from .view import build_view, setup

FEATURE = Feature(
    id="friends",
    title="Friends",
    icon=ft.Icons.PEOPLE,
    build_view=build_view,
    order=45,
    setup=setup,
    show_tab=False,
)
