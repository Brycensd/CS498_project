"""Supabase repositories, run against a fake client that keeps tables as lists of dicts.

The fake supports only the query-builder calls the repositories use, so these tests check
the row <-> model conversion and the filters/orderings without a network.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest

from core import app
from core.memory_repo import DEMO_USER_ID
from core.models import Ascent, AscentStyle, Climb, Comment, Role, TagColor
from core.supabase_repo import (
    SupabaseAscentRepository,
    SupabaseAvatarStore,
    SupabaseClimbRepository,
    SupabaseCommentRepository,
    SupabaseFriendRepository,
    SupabaseNewsRepository,
    SupabaseUserRepository,
)


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._table = rows
        self._rows = list(rows)
        self._insert: list[dict] | None = None
        self._update: dict | None = None
        self._delete = False

    def select(self, _columns: str) -> FakeQuery:
        return self

    def eq(self, column: str, value) -> FakeQuery:
        self._rows = [r for r in self._rows if r[column] == value]
        return self

    def order(self, column: str, desc: bool = False) -> FakeQuery:
        self._rows.sort(key=lambda r: r[column], reverse=desc)
        return self

    def limit(self, n: int) -> FakeQuery:
        self._rows = self._rows[:n]
        return self

    def insert(self, rows: dict | list[dict]) -> FakeQuery:
        self._insert = rows if isinstance(rows, list) else [rows]
        return self

    def upsert(self, row: dict, ignore_duplicates: bool = False) -> FakeQuery:
        # Only the ignore_duplicates form the repositories use: skip a row whose values
        # all match an existing one (the friendships key is the whole row).
        assert ignore_duplicates
        self._insert = [] if row in self._table else [row]
        return self

    def update(self, values: dict) -> FakeQuery:
        self._update = values
        return self

    def delete(self) -> FakeQuery:
        self._delete = True
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert is not None:
            self._table.extend(self._insert)
            return SimpleNamespace(data=self._insert)
        if self._delete:
            # Remove the rows eq() selected from the real table, in place.
            self._table[:] = [r for r in self._table if r not in self._rows]
            return SimpleNamespace(data=self._rows)
        if self._update is not None:
            for row in self._rows:
                row.update(self._update)
        return SimpleNamespace(data=self._rows)


class FakeClient:
    def __init__(self, **tables: list[dict]) -> None:
        self.tables = tables
        self.queries: list[str] = []  # table name of every query, in order

    def table(self, name: str) -> FakeQuery:
        self.queries.append(name)
        return FakeQuery(self.tables.setdefault(name, []))


def _climb(id: str, grade: int, tag: str) -> dict:
    return {
        "id": id,
        "grade": grade,
        "tag": tag,
        "hold_color": "Red",
        "image": None,
        "archived_at": None,
    }


@pytest.fixture
def client() -> FakeClient:
    return FakeClient(
        gyms=[{"id": "g1", "name": "Demo Gym"}],
        walls=[
            {"id": "back", "gym_id": "g1", "name": "Back Wall", "short_name": "Back",
             "position": 2},
            {"id": "front", "gym_id": "g1", "name": "Front Wall", "short_name": "Front",
             "position": 1},
        ],
        sections=[
            {"id": "s2", "wall_id": "back", "number": 1, "wall_image": None,
             "also_on_wall_id": None},
            {"id": "s1", "wall_id": "front", "number": 1, "wall_image": "w.jpg",
             "also_on_wall_id": "back"},
        ],
        subsections=[
            {"id": "a", "section_id": "s1", "name": "Arete", "position": 1, "image": "a.jpg"},
            {"id": "b", "section_id": "s1", "name": "Bulge", "position": 2, "image": None},
            {"id": "c", "section_id": "s2", "name": "Cave", "position": 1, "image": None},
        ],
        climbs=[_climb("s1c2", 3, "White"), _climb("s1c1", 0, "Red"), _climb("s2c1", 8, "Pink")],
        # s2c1 starts on Bulge (section s1) and finishes in the Cave (section s2).
        climb_subsections=[
            {"climb_id": "s2c1", "subsection_id": "c", "position": 2},
            {"climb_id": "s1c1", "subsection_id": "a", "position": 1},
            {"climb_id": "s2c1", "subsection_id": "b", "position": 1},
            {"climb_id": "s1c2", "subsection_id": "b", "position": 1},
        ],
        app_users=[{"id": "u1", "display_name": "Daniel", "avatar": None, "bio": "",
                    "role": "employee"}],
        news_posts=[
            {"id": "n1", "title": "Old", "body": "", "posted_at": "2026-10-01T09:00:00+00:00",
             "event_on": None},
            {"id": "n2", "title": "New", "body": "", "posted_at": "2026-11-01T09:00:00+00:00",
             "event_on": "2026-11-07"},
        ],
    )  # fmt: skip


def test_climb_repository_reads_and_converts(client):
    repo = SupabaseClimbRepository(client)

    assert repo.get_gym().name == "Demo Gym"
    assert [w.id for w in repo.list_walls()] == ["front", "back"]
    # Ordered by wall position, then number.
    assert [s.id for s in repo.list_sections()] == ["s1", "s2"]
    assert repo.get_section("s1").wall_image == "w.jpg"
    assert repo.get_section("s1").also_on_wall_id == "back"
    assert repo.get_section("missing") is None
    assert {s.id: s.name for s in repo.list_subsections()} == {"a": "Arete", "b": "Bulge",
                                                                "c": "Cave"}  # fmt: skip
    assert [c.id for c in repo.list_climbs("s1")] == ["s1c1", "s1c2", "s2c1"]
    assert [c.id for c in repo.list_climbs("s2")] == ["s2c1"]
    assert len(repo.list_climbs()) == 3
    assert repo.get_climb("s2c1").subsection_ids == ("b", "c")
    assert repo.get_climb("s2c1").tag is TagColor.PINK
    assert repo.get_climb("missing") is None


def test_climb_repository_queries_each_table_once(client):
    repo = SupabaseClimbRepository(client)
    for _ in range(3):
        repo.get_gym()
        repo.list_sections()
        repo.list_climbs("s1")
        repo.get_climb("s1c1")
        repo.get_section("s2")

    assert sorted(client.queries) == [
        "climb_subsections",
        "climbs",
        "gyms",
        "sections",
        "subsections",
        "walls",
    ]


def test_ascents_round_trip(client):
    repo = SupabaseAscentRepository(client)
    when = datetime(2026, 10, 3, 18, 0, tzinfo=UTC)
    ascent = Ascent("a1", DEMO_USER_ID, "s1c1", AscentStyle.FLASH, when)
    repo.add(ascent)
    repo.add(Ascent("a2", "other", "s1c1", AscentStyle.SEND, when))

    assert repo.list_for_user(DEMO_USER_ID) == [ascent]
    assert [a.id for a in repo.list_for_climb("s1c1")] == ["a1", "a2"]
    assert [a.id for a in repo.list_all()] == ["a1", "a2"]


def test_ascent_user_grade_round_trips(client):
    repo = SupabaseAscentRepository(client)
    when = datetime(2026, 12, 7, 18, 0, tzinfo=UTC)
    repo.add(Ascent("a1", DEMO_USER_ID, "s1c1", AscentStyle.SEND, when, user_grade=4))

    assert client.tables["ascents"][0]["user_grade"] == 4
    assert repo.list_for_climb("s1c1")[0].user_grade == 4
    # Rows written before the column existed have no user_grade key at all.
    del client.tables["ascents"][0]["user_grade"]
    assert repo.list_for_climb("s1c1")[0].user_grade is None


def test_ascent_stars_round_trip(client):
    repo = SupabaseAscentRepository(client)
    when = datetime(2026, 12, 8, 18, 0, tzinfo=UTC)
    repo.add(Ascent("a1", DEMO_USER_ID, "s1c1", AscentStyle.SEND, when, stars=4.5))

    assert client.tables["ascents"][0]["stars"] == 4.5
    assert repo.list_for_climb("s1c1")[0].stars == 4.5
    client.tables["ascents"][0]["stars"] = 4  # PostgREST sends whole numerics as ints
    assert isinstance(repo.list_for_climb("s1c1")[0].stars, float)
    del client.tables["ascents"][0]["stars"]  # a row from before the column existed
    assert repo.list_for_climb("s1c1")[0].stars is None


def test_deleting_ascents_and_comments(client):
    ascents = SupabaseAscentRepository(client)
    comments = SupabaseCommentRepository(client)
    when = datetime(2026, 12, 8, tzinfo=UTC)
    ascents.add(Ascent("a1", DEMO_USER_ID, "s1c1", AscentStyle.SEND, when))
    ascents.add(Ascent("a2", DEMO_USER_ID, "s1c1", AscentStyle.SEND, when))
    comments.add(Comment("c1", "s1c1", "u1", "hi", when))

    ascents.delete("a1")
    comments.delete("c1")

    assert [a.id for a in ascents.list_all()] == ["a2"]
    assert comments.list_for_climb("s1c1") == []
    # Unknown ids, and rows row-level security hides from the user, delete nothing.
    with pytest.raises(KeyError):
        ascents.delete("a1")
    with pytest.raises(KeyError):
        comments.delete("nope")


def test_comments_oldest_first(client):
    repo = SupabaseCommentRepository(client)
    late = Comment("c2", "s1c1", "u1", "second", datetime(2026, 10, 2, tzinfo=UTC))
    early = Comment("c1", "s1c1", "u1", "first", datetime(2026, 10, 1, tzinfo=UTC))
    repo.add(late)
    repo.add(early)

    assert repo.list_for_climb("s1c1") == [early, late]


def test_user_update(client):
    repo = SupabaseUserRepository(client)
    user = repo.get("u1")
    repo.update(replace(user, bio="Crimper"))

    assert repo.get("u1").bio == "Crimper"
    assert repo.get("u1").role is Role.EMPLOYEE
    assert [u.id for u in repo.list_users()] == ["u1"]
    with pytest.raises(KeyError):
        repo.update(replace(user, id="missing"))


def test_user_update_never_changes_role(client):
    repo = SupabaseUserRepository(client)
    repo.update(replace(repo.get("u1"), role=Role.ADMIN))

    assert client.tables["app_users"][0]["role"] == "employee"


def test_news_newest_first_with_event_day(client):
    posts = SupabaseNewsRepository(client).list_posts()

    assert [p.id for p in posts] == ["n2", "n1"]
    assert posts[0].event_on == date(2026, 11, 7)
    assert posts[1].event_on is None


def test_load_backend_falls_back_to_seed_signed_in_as_the_demo_user(monkeypatch):
    monkeypatch.setattr(app, "load_dotenv", lambda _path: None)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)

    monkeypatch.delenv("DEMO_ROLE", raising=False)

    repos, auth, user = app.load_backend()

    assert user == repos.users.get(DEMO_USER_ID)
    assert auth.current_user_id() == DEMO_USER_ID


def test_added_climb_is_saved_and_listed_without_reloading(client):
    repo = SupabaseClimbRepository(client)
    repo.list_climbs()
    climb = Climb(id="new", subsection_ids=("b", "c"), grade=2, tag=TagColor.GREEN,
                  hold_color="Teal")  # fmt: skip

    repo.add_climb(climb)

    assert client.tables["climbs"][-1]["hold_color"] == "Teal"
    assert "section_id" not in client.tables["climbs"][-1]
    # Its location is written to climb_subsections, in climbing order.
    links = [r for r in client.tables["climb_subsections"] if r["climb_id"] == "new"]
    assert links == [
        {"climb_id": "new", "subsection_id": "b", "position": 1},
        {"climb_id": "new", "subsection_id": "c", "position": 2},
    ]
    assert repo.get_climb("new") == climb
    assert [c.id for c in repo.list_climbs("s2")] == ["s2c1", "new"]
    assert client.queries.count("climbs") == 2  # the first load, then the insert
    # A fresh repository reads the same climb back, location included.
    assert SupabaseClimbRepository(client).get_climb("new") == climb


def test_moving_a_climb_rewrites_its_location(client):
    repo = SupabaseClimbRepository(client)
    climb = repo.get_climb("s2c1")  # Bulge to Cave

    repo.update_climb(replace(climb, subsection_ids=("a",)))

    links = [r for r in client.tables["climb_subsections"] if r["climb_id"] == "s2c1"]
    assert links == [{"climb_id": "s2c1", "subsection_id": "a", "position": 1}]
    assert SupabaseClimbRepository(client).get_climb("s2c1").subsection_ids == ("a",)


def test_archiving_leaves_the_location_alone(client):
    repo = SupabaseClimbRepository(client)
    climb = repo.get_climb("s1c1")
    before = client.queries.count("climb_subsections")

    repo.update_climb(replace(climb, archived_at=datetime(2026, 12, 4, tzinfo=UTC)))

    assert client.queries.count("climb_subsections") == before


def test_archived_climb_round_trips_and_leaves_lists(client):
    repo = SupabaseClimbRepository(client)
    archived = replace(repo.get_climb("s1c1"), archived_at=datetime(2026, 12, 4, 9, 0, tzinfo=UTC))

    repo.update_climb(archived)

    assert client.tables["climbs"][1]["archived_at"] == "2026-12-04T09:00:00+00:00"
    # s2c1 starts on Bulge, so it is listed in s1 too.
    assert [c.id for c in repo.list_climbs("s1")] == ["s1c2", "s2c1"]
    assert [c.id for c in repo.list_climbs("s1", include_archived=True)] == [
        "s1c1",
        "s1c2",
        "s2c1",
    ]
    assert repo.get_climb("s1c1").is_archived
    # A fresh repository reads the archive time back from the row.
    assert SupabaseClimbRepository(client).get_climb("s1c1") == archived


def test_update_unknown_climb_raises(client):
    repo = SupabaseClimbRepository(client)
    with pytest.raises(KeyError):
        repo.update_climb(Climb(id="missing", subsection_ids=("a",), grade=0, tag=TagColor.RED,
                                hold_color="Red"))  # fmt: skip


def test_section_photo_and_subsection_edits_send_only_their_columns(client):
    repo = SupabaseClimbRepository(client)
    section = repo.get_section("s1")
    sub = next(s for s in repo.list_subsections() if s.id == "b")

    repo.update_section(replace(section, wall_image="new.jpg"))
    repo.update_subsection(replace(sub, name="Big Bulge", image="b.jpg"))

    row = next(r for r in client.tables["sections"] if r["id"] == "s1")
    assert row["wall_image"] == "new.jpg" and row["wall_id"] == "front"
    row = next(r for r in client.tables["subsections"] if r["id"] == "b")
    assert (row["name"], row["image"], row["section_id"]) == ("Big Bulge", "b.jpg", "s1")
    # Served from memory without a reload, and read back the same by a fresh repository.
    assert repo.get_section("s1").wall_image == "new.jpg"
    fresh = SupabaseClimbRepository(client)
    assert next(s for s in fresh.list_subsections() if s.id == "b").name == "Big Bulge"


def test_unknown_section_or_subsection_raises(client):
    repo = SupabaseClimbRepository(client)
    with pytest.raises(KeyError):
        repo.update_section(replace(repo.get_section("s1"), id="missing"))
    sub = repo.list_subsections()[0]
    with pytest.raises(KeyError):
        repo.update_subsection(replace(sub, id="missing"))


def test_friends_add_list_and_remove(client):
    repo = SupabaseFriendRepository(client)
    repo.add("ann", "cy")
    repo.add("ann", "bo")
    repo.add("ann", "bo")  # already a friend: no second row
    # The database fills in created_at; list oldest first.
    for row, when in zip(client.tables["friendships"], ["2026-12-02", "2026-12-01"], strict=True):
        row["created_at"] = when

    assert repo.list_friend_ids("ann") == ["bo", "cy"]
    assert repo.list_friend_ids("bo") == []
    repo.remove("ann", "bo")
    assert repo.list_friend_ids("ann") == ["cy"]
    with pytest.raises(KeyError):
        repo.remove("ann", "bo")


class FakeBucket:
    """Supabase Storage bucket: keeps uploaded files by path."""

    URL = "https://proj.supabase.co/storage/v1/object/public/avatars/"

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, dict]] = {}
        self.fail_remove = False

    def upload(self, path: str, data: bytes, options: dict) -> None:
        self.files[path] = (data, options)

    def get_public_url(self, path: str) -> str:
        return f"{self.URL}{path}?"  # supabase-py leaves a trailing "?"

    def remove(self, paths: list[str]) -> None:
        if self.fail_remove:
            raise RuntimeError("storage is down")
        for path in paths:
            self.files.pop(path, None)


def avatar_store() -> tuple[SupabaseAvatarStore, FakeBucket]:
    bucket = FakeBucket()
    client = SimpleNamespace(storage=SimpleNamespace(from_=lambda name: bucket))
    return SupabaseAvatarStore(client), bucket


def test_avatar_upload_goes_in_the_users_folder_with_its_type():
    store, bucket = avatar_store()
    url = store.upload("u1", b"photo", "jpg")

    (path,) = bucket.files
    assert path.startswith("u1/") and path.endswith(".jpg")
    assert bucket.files[path] == (b"photo", {"content-type": "image/jpeg"})
    assert url == FakeBucket.URL + path
    assert store.upload("u1", b"photo", "jpg") != url  # a fresh name every time


def test_avatar_delete_removes_only_its_own_files():
    store, bucket = avatar_store()
    url = store.upload("u1", b"photo", "png")

    store.delete("avatars/daniel_woods.png")  # a bundled asset: left alone
    store.delete("https://example.com/me.png")
    assert len(bucket.files) == 1
    bucket.fail_remove = True
    store.delete(url)  # a failed delete is logged, not raised
    bucket.fail_remove = False
    store.delete(url)
    assert bucket.files == {}
