"""Publish/subscribe bus for notifications between features.

Events are plain objects (usually frozen dataclasses) and are dispatched by their exact
type. Event types that more than one feature uses belong in this module so features
never import each other.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeVar

log = logging.getLogger(__name__)

E = TypeVar("E")


@dataclass(frozen=True, slots=True)
class SectionRequested:
    """Ask for a section's page to be opened. The sections feature handles this."""

    section_id: str


@dataclass(frozen=True, slots=True)
class ProfileRequested:
    """Ask for a climber's profile page to be opened. The profile feature handles this."""

    user_id: str


@dataclass(frozen=True, slots=True)
class ProfileUpdated:
    """A climber's profile changed (name, bio or logged sends); views showing it may redraw.

    Published by the profile feature after it saves. The home page uses it to refresh its
    header so the change shows when the user goes back.
    """

    user_id: str


@dataclass(frozen=True, slots=True)
class FriendsRequested:
    """Ask for the signed-in climber's friends page to be opened. The friends feature
    handles this; the home page's Friends button publishes it."""


@dataclass(frozen=True, slots=True)
class SignInRequested:
    """Ask for the sign-in screen to be opened. The account feature handles this."""


@dataclass(frozen=True, slots=True)
class CurrentUserChanged:
    """Someone signed in or out (user_id is None for a guest).

    Published by AppContext.set_user. The shell rebuilds the tabs, since which ones show
    depends on the user's role.
    """

    user_id: str | None


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_type: type[E], handler: Callable[[E], None]) -> Callable[[], None]:
        """Register handler for event_type. Returns a function that unsubscribes it."""
        self._handlers[event_type].append(handler)

        def unsubscribe() -> None:
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)

        return unsubscribe

    def publish(self, event: object) -> None:
        # Copy so handlers may unsubscribe while being called. A failing handler is
        # logged and skipped so one broken feature can't block the others.
        for handler in list(self._handlers.get(type(event), [])):
            try:
                handler(event)
            except Exception:
                log.exception("Event handler %r failed for %r", handler, event)
