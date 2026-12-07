"""Staff tools: add climbs to a section and archive climbs that have been taken down.

Only employees and admins get this tab. Archived climbs leave every climb list but keep
their ascents, and can be restored from the same screen.
"""

import flet as ft

from core.feature import Feature
from core.models import Role

from .view import build_view

FEATURE = Feature(
    id="climb_admin",
    title="Manage",
    icon=ft.Icons.BUILD,
    build_view=build_view,
    order=50,
    min_role=Role.EMPLOYEE,
)
