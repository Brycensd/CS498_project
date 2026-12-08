"""Repository interfaces. Features read and write data only through these.

The in-memory implementation lives in memory_repo.py and the Supabase one in
supabase_repo.py; features can't tell them apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from core.models import (
    Ascent,
    Climb,
    Comment,
    Gym,
    NewsPost,
    Section,
    Subsection,
    User,
    Wall,
)


class ClimbRepository(Protocol):
    """The gym's layout (walls -> sections -> subsections) and its climbs.

    core.layout.GymLayout wraps the layout lists with lookups and display labels.
    """

    def get_gym(self) -> Gym: ...

    def list_walls(self) -> list[Wall]:
        """Walls ordered by position."""
        ...

    def list_sections(self) -> list[Section]:
        """Sections ordered by their wall's position, then by number."""
        ...

    def get_section(self, section_id: str) -> Section | None: ...

    def list_subsections(self) -> list[Subsection]:
        """Every subsection, in no particular order."""
        ...

    def update_section(self, section: Section) -> None:
        """Replace the stored section that has section.id. Raises KeyError for an unknown id.

        Staff change only the photo (wall_image) through the app; the layout itself (walls,
        numbering) is edited in the Supabase dashboard.
        """
        ...

    def update_subsection(self, subsection: Subsection) -> None:
        """Replace the stored subsection that has subsection.id (name and photo). Raises
        KeyError for an unknown id."""
        ...

    def list_climbs(
        self, section_id: str | None = None, include_archived: bool = False
    ) -> list[Climb]:
        """Climbs touching any subsection of one section, or all climbs when section_id is
        None. A climb that crosses into another section is listed for both.

        Archived climbs are left out unless include_archived is True.
        """
        ...

    def get_climb(self, climb_id: str) -> Climb | None:
        """Any climb by id, archived or not, so old ascents can still be looked up."""
        ...

    def add_climb(self, climb: Climb) -> None: ...

    def update_climb(self, climb: Climb) -> None:
        """Replace the stored climb that has climb.id. Raises KeyError for an unknown id.

        Archive a climb by saving it with archived_at set; restore it with None.
        """
        ...


class AscentRepository(Protocol):
    def add(self, ascent: Ascent) -> None: ...

    def list_all(self) -> list[Ascent]:
        """Every user's ascents, for gym-wide views such as the leaderboard."""
        ...

    def list_for_user(self, user_id: str) -> list[Ascent]: ...

    def list_for_climb(self, climb_id: str) -> list[Ascent]: ...

    def delete(self, ascent_id: str) -> None:
        """Remove one ascent. Raises KeyError for an unknown id, or on Supabase when the
        signed-in user may not delete it (only its climber and staff may)."""
        ...


class CommentRepository(Protocol):
    def add(self, comment: Comment) -> None: ...

    def list_for_climb(self, climb_id: str) -> list[Comment]:
        """Comments oldest first."""
        ...

    def delete(self, comment_id: str) -> None:
        """Remove one comment. Raises KeyError for an unknown id, or on Supabase when the
        signed-in user may not delete it (only its author and staff may)."""
        ...


class UserRepository(Protocol):
    def get(self, user_id: str) -> User | None: ...

    def list_users(self) -> list[User]: ...

    def update(self, user: User) -> None:
        """Replace the stored user that has user.id. Raises KeyError for an unknown id."""
        ...


class FriendRepository(Protocol):
    """Who each climber has added as a friend. One-way: adding someone needs no answer from
    them, and they don't see you in their own list unless they add you too."""

    def list_friend_ids(self, user_id: str) -> list[str]:
        """Ids of the climbers user_id has added, oldest first."""
        ...

    def add(self, user_id: str, friend_id: str) -> None:
        """Add friend_id to user_id's friends. Adding someone twice changes nothing."""
        ...

    def remove(self, user_id: str, friend_id: str) -> None:
        """Remove friend_id from user_id's friends. Raises KeyError if they weren't one, or
        on Supabase when the signed-in user isn't user_id."""
        ...


class AvatarStore(Protocol):
    """Where uploaded profile pictures are kept. User.avatar holds the URL upload returns."""

    def upload(self, user_id: str, data: bytes, extension: str) -> str:
        """Store a picture for user_id and return the URL to show it with. extension is
        lowercase without a dot, e.g. "jpg". Raises an exception if the upload fails."""
        ...

    def delete(self, url: str) -> None:
        """Delete a picture upload returned, e.g. after it was replaced. URLs this store
        didn't make (bundled asset paths, links to other sites) are left alone."""
        ...


class NewsRepository(Protocol):
    """Gym news. Read-only for now; add/edit/delete arrive with the admin system."""

    def list_posts(self) -> list[NewsPost]:
        """Posts newest first."""
        ...


@dataclass(frozen=True)
class Repositories:
    climbs: ClimbRepository
    ascents: AscentRepository
    comments: CommentRepository
    users: UserRepository
    news: NewsRepository
    friends: FriendRepository
    avatars: AvatarStore
