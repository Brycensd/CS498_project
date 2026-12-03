"""Supabase-backed repositories.

Each repository reads and writes one table of the schema in supabase/migrations/. Rows come
back as dicts; the _to_*/_from_* functions convert them to and from the models, so features
see exactly the same objects as with the in-memory repositories.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from supabase import Client, create_client

from core.models import Ascent, AscentStyle, Climb, Comment, Gym, NewsPost, Section, TagColor, User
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
    )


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
    def __init__(self, client: Client) -> None:
        self._client = client

    def get_gym(self) -> Gym:
        # The app serves one gym; take the first row.
        row = self._client.table("gyms").select("*").limit(1).execute().data[0]
        return Gym(id=row["id"], name=row["name"])

    def list_sections(self) -> list[Section]:
        rows = self._client.table("sections").select("*").order("number").execute().data
        return [_to_section(r) for r in rows]

    def get_section(self, section_id: str) -> Section | None:
        rows = self._client.table("sections").select("*").eq("id", section_id).execute().data
        return _to_section(rows[0]) if rows else None

    def list_climbs(self, section_id: str | None = None) -> list[Climb]:
        query = self._client.table("climbs").select("*")
        if section_id is not None:
            query = query.eq("section_id", section_id)
        return [_to_climb(r) for r in query.order("id").execute().data]

    def get_climb(self, climb_id: str) -> Climb | None:
        rows = self._client.table("climbs").select("*").eq("id", climb_id).execute().data
        return _to_climb(rows[0]) if rows else None


class SupabaseAscentRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def add(self, ascent: Ascent) -> None:
        self._client.table("ascents").insert(_from_ascent(ascent)).execute()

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
