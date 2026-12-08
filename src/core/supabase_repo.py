"""Supabase-backed repositories and accounts.

Each repository reads and writes one table of the schema in supabase/migrations/. Rows come
back as dicts; the _to_*/_from_* functions convert them to and from the models, so features
see exactly the same objects as with the in-memory repositories. SupabaseAuth (at the end)
signs people in with Supabase Auth.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

from supabase import Client, create_client
from supabase.lib.client_options import SyncClientOptions
from supabase_auth import SyncSupportedStorage
from supabase_auth.errors import AuthError as SupabaseAuthError

from core.auth import MIN_PASSWORD_LENGTH, AuthError, check_sign_up
from core.models import (
    Ascent,
    AscentStyle,
    Climb,
    Comment,
    Gym,
    NewsPost,
    Role,
    Section,
    Subsection,
    TagColor,
    User,
    Wall,
    new_id,
)
from core.repositories import Repositories

Row = dict[str, Any]

log = logging.getLogger(__name__)


def _to_wall(row: Row) -> Wall:
    return Wall(
        id=row["id"],
        gym_id=row["gym_id"],
        name=row["name"],
        short_name=row["short_name"],
        position=row["position"],
    )


def _to_section(row: Row) -> Section:
    return Section(
        id=row["id"],
        wall_id=row["wall_id"],
        number=row["number"],
        wall_image=row["wall_image"],
        also_on_wall_id=row["also_on_wall_id"],
    )


def _to_subsection(row: Row) -> Subsection:
    return Subsection(
        id=row["id"],
        section_id=row["section_id"],
        name=row["name"],
        position=row["position"],
        image=row["image"],
    )


def _to_climb(row: Row, subsection_ids: tuple[str, ...]) -> Climb:
    return Climb(
        id=row["id"],
        subsection_ids=subsection_ids,
        grade=row["grade"],
        tag=TagColor(row["tag"]),
        hold_color=row["hold_color"],
        image=row["image"],
        archived_at=datetime.fromisoformat(row["archived_at"]) if row["archived_at"] else None,
    )


def _from_climb(climb: Climb) -> Row:
    return {
        "id": climb.id,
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
        user_grade=row.get("user_grade"),
        # numeric comes back as a JSON number, an int for whole values (4 rather than 4.0).
        stars=None if row.get("stars") is None else float(row["stars"]),
    )


def _from_ascent(ascent: Ascent) -> Row:
    return {
        "id": ascent.id,
        "user_id": ascent.user_id,
        "climb_id": ascent.climb_id,
        "style": ascent.style.value,
        "climbed_at": ascent.climbed_at.isoformat(),
        "user_grade": ascent.user_grade,
        "stars": ascent.stars,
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
    """The gym's layout and climbs, loaded once on first use and then served from memory.

    Features look climbs up one at a time (e.g. once per ascent), so a request per lookup
    would be slow. Climbs added or updated through this repository are written to the
    database and to the in-memory copy; changes made elsewhere (the Supabase dashboard,
    another phone) show up after the app restarts.
    """

    def __init__(self, client: Client) -> None:
        self._client = client
        self._gym: Gym | None = None
        self._walls: list[Wall] = []
        self._sections: dict[str, Section] = {}
        self._subsections: dict[str, Subsection] = {}
        self._climbs: dict[str, Climb] = {}

    def _rows(self, table: str, order: str) -> list[Row]:
        return self._client.table(table).select("*").order(order).execute().data

    def _load(self) -> None:
        if self._gym is not None:
            return
        # The app serves one gym; take the first row.
        gym = self._client.table("gyms").select("*").limit(1).execute().data[0]
        self._walls = [_to_wall(r) for r in self._rows("walls", "position")]
        positions = {w.id: w.position for w in self._walls}
        sections = sorted(
            (_to_section(r) for r in self._rows("sections", "number")),
            key=lambda s: (positions.get(s.wall_id, 0), s.number),
        )
        self._sections = {s.id: s for s in sections}
        self._subsections = {r["id"]: _to_subsection(r) for r in self._rows("subsections", "id")}
        # Each climb's subsections, in climbing order.
        paths: dict[str, list[str]] = {}
        for link in self._rows("climb_subsections", "position"):
            paths.setdefault(link["climb_id"], []).append(link["subsection_id"])
        self._climbs = {
            r["id"]: _to_climb(r, tuple(paths.get(r["id"], ()))) for r in self._rows("climbs", "id")
        }
        self._gym = Gym(id=gym["id"], name=gym["name"])

    def get_gym(self) -> Gym:
        self._load()
        return self._gym

    def list_walls(self) -> list[Wall]:
        self._load()
        return list(self._walls)

    def list_sections(self) -> list[Section]:
        self._load()
        return list(self._sections.values())

    def get_section(self, section_id: str) -> Section | None:
        self._load()
        return self._sections.get(section_id)

    def list_subsections(self) -> list[Subsection]:
        self._load()
        return list(self._subsections.values())

    def update_section(self, section: Section) -> None:
        # Only the photo is sent: the database lets staff update that column alone.
        self._load()
        self._update_row("sections", section.id, {"wall_image": section.wall_image})
        self._sections[section.id] = section

    def update_subsection(self, subsection: Subsection) -> None:
        self._load()
        values = {"name": subsection.name, "image": subsection.image}
        self._update_row("subsections", subsection.id, values)
        self._subsections[subsection.id] = subsection

    def _update_row(self, table: str, row_id: str, values: Row) -> None:
        rows = self._client.table(table).update(values).eq("id", row_id).execute().data
        if not rows:
            # Unknown id, or the row-level rules refused the update (not staff).
            raise KeyError(row_id)

    def list_climbs(
        self, section_id: str | None = None, include_archived: bool = False
    ) -> list[Climb]:
        self._load()
        return [
            c
            for c in self._climbs.values()
            if (section_id is None or self._touches(c, section_id))
            and (include_archived or not c.is_archived)
        ]

    def _touches(self, climb: Climb, section_id: str) -> bool:
        subs = (self._subsections.get(s) for s in climb.subsection_ids)
        return any(s is not None and s.section_id == section_id for s in subs)

    def get_climb(self, climb_id: str) -> Climb | None:
        self._load()
        return self._climbs.get(climb_id)

    def add_climb(self, climb: Climb) -> None:
        self._load()
        self._client.table("climbs").insert(_from_climb(climb)).execute()
        self._write_path(climb)
        self._climbs[climb.id] = climb

    def _write_path(self, climb: Climb) -> None:
        """Replace the climb's climb_subsections rows with climb.subsection_ids, in order.

        Simplification: delete-then-insert is two requests, not one transaction, so a
        dropped connection in between leaves the climb with no location until it is saved
        again. Acceptable for staff edits; move it into a database function if it bites.
        """
        links = self._client.table("climb_subsections")
        links.delete().eq("climb_id", climb.id).execute()
        rows = [
            {"climb_id": climb.id, "subsection_id": sub_id, "position": i}
            for i, sub_id in enumerate(climb.subsection_ids, start=1)
        ]
        if rows:
            links.insert(rows).execute()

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
        # Archiving or restoring leaves the location alone; skip the extra requests then.
        old = self._climbs.get(climb.id)
        if old is None or old.subsection_ids != climb.subsection_ids:
            self._write_path(climb)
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

    def delete(self, ascent_id: str) -> None:
        _delete_row(self._client, "ascents", ascent_id)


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

    def delete(self, comment_id: str) -> None:
        _delete_row(self._client, "comments", comment_id)


class SupabaseFriendRepository:
    def __init__(self, client: Client) -> None:
        self._client = client

    def list_friend_ids(self, user_id: str) -> list[str]:
        rows = (
            self._client.table("friendships")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at")
            .execute()
            .data
        )
        return [r["friend_id"] for r in rows]

    def add(self, user_id: str, friend_id: str) -> None:
        # ignore_duplicates: adding an existing friend again is a no-op, not an error.
        self._client.table("friendships").upsert(
            {"user_id": user_id, "friend_id": friend_id}, ignore_duplicates=True
        ).execute()

    def remove(self, user_id: str, friend_id: str) -> None:
        rows = (
            self._client.table("friendships")
            .delete()
            .eq("user_id", user_id)
            .eq("friend_id", friend_id)
            .execute()
            .data
        )
        if not rows:
            raise KeyError(friend_id)


AVATAR_BUCKET = "avatars"

# Content types the avatars bucket accepts (see the avatar_uploads migration), by extension.
_IMAGE_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}


class SupabaseAvatarStore:
    """Profile pictures in the public avatars bucket of Supabase Storage, one folder per
    user (<user id>/<random>.jpg). Storage policies only let you write your own folder."""

    def __init__(self, client: Client) -> None:
        self._bucket = client.storage.from_(AVATAR_BUCKET)
        # Every public URL in the bucket starts with this, e.g. ".../object/public/avatars/".
        self._prefix = self._bucket.get_public_url("x").split("?")[0].removesuffix("x")

    def upload(self, user_id: str, data: bytes, extension: str) -> str:
        # A new name for every upload, so phones don't keep showing a cached old picture.
        path = f"{user_id}/{new_id()}.{extension}"
        self._bucket.upload(path, data, {"content-type": _IMAGE_TYPES[extension]})
        return self._bucket.get_public_url(path).split("?")[0]

    def delete(self, url: str) -> None:
        if not url.startswith(self._prefix):
            return
        try:
            self._bucket.remove([url.removeprefix(self._prefix)])
        except Exception:
            # The new picture is already saved; a leftover old file only costs storage.
            log.warning("Could not delete the old profile picture %s", url, exc_info=True)


def _delete_row(client: Client, table: str, row_id: str) -> None:
    """Delete one row by id. Row-level security hides rows the user may not delete, so
    nothing deleted means either an unknown id or no permission."""
    if not client.table(table).delete().eq("id", row_id).execute().data:
        raise KeyError(row_id)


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


class FileSessionStorage(SyncSupportedStorage):
    """Keeps the signed-in session in a JSON file so a sign-in survives restarts."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def _read(self) -> dict[str, str]:
        try:
            return json.loads(self._path.read_text())
        except (OSError, ValueError):
            return {}

    def _write(self, items: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(items))

    def get_item(self, key: str) -> str | None:
        return self._read().get(key)

    def set_item(self, key: str, value: str) -> None:
        self._write(self._read() | {key: value})

    def remove_item(self, key: str) -> None:
        items = self._read()
        if items.pop(key, None) is not None:
            self._write(items)


# Supabase Auth error codes -> messages for the sign-in screen. Others show Supabase's text.
_AUTH_MESSAGES = {
    "invalid_credentials": "Wrong email or password",
    "email_not_confirmed": "Confirm your email address first (check your inbox)",
    "user_already_exists": "An account with this email already exists",
    "email_address_invalid": "Enter a valid email address",
    "weak_password": f"Password must be at least {MIN_PASSWORD_LENGTH} characters",
    "over_email_send_rate_limit": "Too many sign-ups right now; try again later",
    "signup_disabled": "New accounts are turned off for this app",
}


def _auth_error(err: SupabaseAuthError) -> AuthError:
    return AuthError(_AUTH_MESSAGES.get(err.code or "", str(err)))


class SupabaseAuth:
    """Supabase Auth accounts. Signing in makes every table request run as that user, so
    the database's row level security can check who is asking.

    Each account's id is also its app_users id: a trigger in the database creates the
    member profile when the account is made (see supabase/migrations/).
    """

    def __init__(self, client: Client) -> None:
        self._client = client
        try:
            # Picks up a session saved by an earlier run, refreshing it if it expired.
            client.auth.initialize_from_storage()
        except Exception:
            log.warning("Could not restore the saved sign-in; starting signed out", exc_info=True)

    def current_user_id(self) -> str | None:
        try:
            session = self._client.auth.get_session()
        except Exception:
            log.warning("Could not check the saved sign-in", exc_info=True)
            return None
        return session.user.id if session else None

    def sign_in(self, email: str, password: str) -> str:
        try:
            response = self._client.auth.sign_in_with_password(
                {"email": email.strip(), "password": password}
            )
        except SupabaseAuthError as err:
            raise _auth_error(err) from err
        return response.user.id

    def sign_up(self, email: str, password: str, display_name: str) -> str | None:
        email, name = check_sign_up(email, password, display_name)
        try:
            response = self._client.auth.sign_up(
                {"email": email, "password": password, "options": {"data": {"display_name": name}}}
            )
        except SupabaseAuthError as err:
            raise _auth_error(err) from err
        # No session means the project requires email confirmation before signing in.
        return response.user.id if response.session and response.user else None

    def sign_out(self) -> None:
        try:
            self._client.auth.sign_out()
        except SupabaseAuthError:
            # The session is cleared locally even if telling the server fails.
            log.warning("Sign-out request failed", exc_info=True)


def supabase_backend(url: str, key: str, session_file: Path) -> tuple[Repositories, SupabaseAuth]:
    """Repositories and accounts for the Supabase project at url, using its anon (public) key.

    Both share one client, so table requests run as whoever is signed in.
    """
    client = create_client(url, key, SyncClientOptions(storage=FileSessionStorage(session_file)))
    repos = Repositories(
        climbs=SupabaseClimbRepository(client),
        ascents=SupabaseAscentRepository(client),
        comments=SupabaseCommentRepository(client),
        users=SupabaseUserRepository(client),
        news=SupabaseNewsRepository(client),
        friends=SupabaseFriendRepository(client),
        avatars=SupabaseAvatarStore(client),
    )
    return repos, SupabaseAuth(client)
