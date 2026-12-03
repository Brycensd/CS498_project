"""Wires repositories, context, features and the shell together."""

from __future__ import annotations

import logging
import os
from dataclasses import replace
from pathlib import Path

import flet as ft
from dotenv import load_dotenv

from core.context import AppContext
from core.events import EventBus
from core.memory_repo import DEMO_USER_ID, seed_repositories
from core.models import Role, User
from core.navigation import PageNavigator
from core.registry import discover_features
from core.repositories import Repositories
from core.shell import AppShell

APP_TITLE = "Climbing Gym"

# src/.env: next to main.py, so `flet build` can package it into the APK (see the include
# under [tool.flet.app] in pyproject.toml) and the app finds it on any device.
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"

log = logging.getLogger(__name__)


def load_repositories() -> Repositories:
    """Supabase when SUPABASE_URL and SUPABASE_KEY are set (env or src/.env), else the seed."""
    load_dotenv(ENV_FILE)
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if url and key:
        # Imported here so the in-memory path never needs the supabase package.
        from core.supabase_repo import supabase_repositories

        log.info("Using Supabase at %s", url)
        return supabase_repositories(url, key)
    log.info("SUPABASE_URL/SUPABASE_KEY not set; using in-memory seed data")
    return seed_repositories()


def demo_user(repos: Repositories, role: str | None) -> User | None:
    """The demo user, playing `role` (from DEMO_ROLE) when one is given.

    "guest" means nobody is signed in. Without a role the user keeps its stored role. The
    role is only changed for this run; it is never saved.
    """
    user = repos.users.get(DEMO_USER_ID)
    if not role or user is None:
        return user
    try:
        chosen = Role(role.strip().lower())
    except ValueError:
        log.warning("Ignoring DEMO_ROLE=%r; use one of: %s", role, ", ".join(Role))
        return user
    log.info("Running as the demo user with role %s (DEMO_ROLE)", chosen)
    return None if chosen is Role.GUEST else replace(user, role=chosen)


def main(page: ft.Page) -> None:
    logging.basicConfig(level=logging.INFO)
    page.title = APP_TITLE
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.TEAL)

    repos = load_repositories()
    ctx = AppContext(
        repos=repos,
        events=EventBus(),
        nav=PageNavigator(page),
        current_user=demo_user(repos, os.environ.get("DEMO_ROLE")),
        page=page,
    )
    features, errors = discover_features()
    AppShell(page, ctx, features, errors).mount()
