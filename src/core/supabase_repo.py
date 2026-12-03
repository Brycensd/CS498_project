"""Supabase-backed repositories.

Each repository reads and writes one table of the schema in supabase/migrations/. Rows come
back as dicts; the _to_*/_from_* functions convert them to and from the models, so features
see exactly the same objects as with the in-memory repositories.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from supabase import Client, create_client

from core.models import (
    Ascent,
    AscentStyle,
    Climb,
    Comment,
    Gym,
    NewsPost,
    Role,
    Section,
    TagColor,
    User,
)
from core.repositories import Repositories

Row = dict[str, Any]


def _to_section(row: Row) -> Section:
    return Section(
        id=row["id"],
        gym_id=row["gym_id"],
        number=row["number"],
        name=row["name"],
        wall_image=row["wall_image"],
    )


def _to_climb(row: Row) -> Climb:
    return Climb(
        id=row["id"],
        section_id=row["section_id"],
        grade=row["grade"],
        tag=TagColor(row["tag"]),
        hold_color=row["hold_color"],
        image=row["image"],
        archived_at=datetime.fromisoformat(row["archived_at"]) if row["archived_at"] else None,
    )


def _from_climb(climb: Climb) -> Row:
    return {
        "id": climb.id,
        "section_id": climb.section_id,
        "grade": climb.grade,
        "tag": climb.tag.value,
        "hold_color": climb.hold_color,
        "image": climb.image,
        "archived_at": climb.archived_at.isoformat() if climb.archived_at else None,
    }


def _to_ascent(row: Row) -> Ascent:
    return Ascent(
        id=row["id"],
        user_id=row["user_id"],
        climb_id=row["climb_id"],
        style=AscentStyle(row["style"]),
        climbed_at=datetime.fromisoformat(row["climbed_at"]),
    )


def _from_ascent(ascent: Ascent) -> Row:
    return {
        "id": ascent.id,
        "user_id": ascent.user_id,
        "climb_id": ascent.climb_id,
        "style": ascent.style.value,
        "climbed_at": ascent.climbed_at.isoformat(),
    }


def _to_comment(row: Row) -> Comment:
    return Comment(
        id=row["id"],
        climb_id=row["climb_id"],
        user_id=row["user_id"],
        text=row["text"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _from_comment(comment: Comment) -> Row:
    return {
        "id": comment.id,
        "climb_id": comment.climb_id,
        "user_id": comment.user_id,
        "text": comment.text,
        "created_at": comment.created_at.isoformat(),
    }


def _to_user(row: Row) -> User:
    return User(
        id=row["id"],
        display_name=row["display_name"],
        avatar=row["avatar"],
        bio=row["bio"],
        role=Role(row["role"]),
    )


def _to_news_post(row: Row) -> NewsPost:
    return NewsPost(
        id=row["id"],
        title=row["title"],
        body=row["body"],
        posted_at=datetime.fromisoformat(row["posted_at"]),
        event_on=date.fromisoformat(row["event_on"]) if row["event_on"] else None,
    )


class SupabaseClimbRepository:
    """The gym, sections and climbs, loaded once on first use and then served from memory.

    Features look climbs up one at a time (e.g. once per ascent), so a request per lookup
    would be slow. Climbs added or updated through this repository are written to the
    database and to the in-memory copy; changes made elsewhere (the Supabase dashboard,
    another phone) show up after the app restarts.
    """

    def __init__(self, client: Client) -> None:
        self._client = client
        self._gym: Gym | None = None
        self._sections: dict[str, Section] = {}
        self._climbs: dict[str, Climb] = {}

    def _load(self) -> None:
        if self._gym is not None:
            return
        # The app serves one gym; take the first row.
        gym = self._client.table("gyms").select("*").limit(1).execute().data[0]
        sections = self._client.table("sections").select("*").order("number").execute().data
        climbs = self._client.table("climbs").select("*").order("id").execute().data
        self._sections = {r["id"]: _to_section(r) for r in sections}
        self._climbs = {r["id"]: _to_climb(r) for r in climbs}
        self._gym = Gym(id=gym["id"], name=gym["name"])

    def get_gym(self) -> Gym:
        self._load()
        return self._gym

    def list_sections(self) -> list[Section]:
        self._load()
        return list(self._sections.values())

    def get_section(self, section_id: str) -> Section | None:
        self._load()
        return self._sections.get(section_id)

    def list_climbs(
        self, section_id: str | None = None, include_archived: bool = False
    ) -> list[Climb]:
        self._load()
        return [
            c
            for c in self._climbs.values()
            if (section_id is None or c.section_id == section_id)
            and (include_archived or not c.is_archived)
        ]

    def get_climb(self, climb_id: str) -> Climb | None:
        self._load()
        return self._climbs.get(climb_id)

    def add_climb(self, climb: Climb) -> None:
        self._load()
        self._client.table("climbs").insert(_from_climb(climb)).execute()
        self._climbs[climb.id] = climb

    def update_climb(self, climb: Climb) -> None:
        self._load()
        rows = (
            self._client.table("climbs")
            .update(_from_climb(climb))
            .eq("id", climb.id)
            .execute()
            .data
        )
        if not rows:
            raise KeyError(climb.id)
        self._climbs[climb.id] = climb


class SupabaseAscentRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def add(self, ascent: Ascent) -> None:
        self._client.table("ascents").insert(_from_ascent(ascent)).execute()

    def list_all(self) -> list[Ascent]:
        rows = self._client.table("ascents").select("*").order("climbed_at").execute().data
        return [_to_ascent(r) for r in rows]

    def list_for_user(self, user_id: str) -> list[Ascent]:
        return self._list("user_id", user_id)

    def list_for_climb(self, climb_id: str) -> list[Ascent]:
        return self._list("climb_id", climb_id)

    def _list(self, column: str, value: str) -> list[Ascent]:
        rows = (
            self._client.table("ascents")
            .select("*")
            .eq(column, value)
            .order("climbed_at")
            .execute()
            .data
        )
        return [_to_ascent(r) for r in rows]


class SupabaseCommentRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def add(self, comment: Comment) -> None:
        self._client.table("comments").insert(_from_comment(comment)).execute()

    def list_for_climb(self, climb_id: str) -> list[Comment]:
        rows = (
            self._client.table("comments")
            .select("*")
            .eq("climb_id", climb_id)
            .order("created_at")
            .execute()
            .data
        )
        return [_to_comment(r) for r in rows]


class SupabaseUserRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def get(self, user_id: str) -> User | None:
        rows = self._client.table("app_users").select("*").eq("id", user_id).execute().data
        return _to_user(rows[0]) if rows else None

    def list_users(self) -> list[User]:
        return [_to_user(r) for r in self._client.table("app_users").select("*").execute().data]

    def update(self, user: User) -> None:
        # Never sends role: the database lets the app edit only the profile fields, so
        # nobody can promote themselves. Roles are changed in the Supabase dashboard.
        rows = (
            self._client.table("app_users")
            .update({"display_name": user.display_name, "avatar": user.avatar, "bio": user.bio})
            .eq("id", user.id)
            .execute()
            .data
        )
        if not rows:
            raise KeyError(user.id)


class SupabaseNewsRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list_posts(self) -> list[NewsPost]:
        rows = (
            self._client.table("news_posts")
            .select("*")
            .order("posted_at", desc=True)
            .execute()
            .data
        )
        return [_to_news_post(r) for r in rows]


def supabase_repositories(url: str, key: str) -> Repositories:
    """Repositories backed by the Supabase project at url, using its anon (public) key."""
    client = create_client(url, key)
    return Repositories(
        climbs=SupabaseClimbRepository(client),
        ascents=SupabaseAscentRepository(client),
        comments=SupabaseCommentRepository(client),
        users=SupabaseUserRepository(client),
        news=SupabaseNewsRepository(client),
    )
