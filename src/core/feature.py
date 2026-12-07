from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import flet as ft

from core.models import Role

if TYPE_CHECKING:
    from core.context import AppContext


@dataclass(frozen=True)
class Feature:
    """What a feature package exposes as FEATURE in its __init__.py."""

    id: str
    title: str  # tab label
    icon: ft.IconData  # e.g. ft.Icons.TERRAIN
    build_view: Callable[[AppContext], ft.Control]
    order: int = 100  # tab position; lower comes first, ties sorted by title
    # Optional. Called once at startup, before any view is built, whether or not the tab is
    # ever opened. Use it for work like subscribing to events; build_view runs on every
    # tab switch, so subscribing there would add a handler each time.
    setup: Callable[[AppContext], None] | None = None
    # False keeps the feature off the NavigationBar. Its setup hook still runs, so it can
    # open its screens with ctx.nav.push when another feature asks through an event (e.g.
    # the profile screen, opened from the home page).
    show_tab: bool = True
    # The tab is shown only to people with this role or higher (see Role.at_least), e.g.
    # Role.EMPLOYEE for staff tools. Its setup hook runs for everyone.
    min_role: Role = Role.GUEST
