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
from core.models import Ascent, AscentStyle, Comment, Role, TagColor
from core.supabase_repo import (
    SupabaseAscentRepository,
    SupabaseClimbRepository,
    SupabaseCommentRepository,
    SupabaseNewsRepository,
    SupabaseUserRepository,
)


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._table = rows
        self._rows = list(rows)
        self._insert: dict | None = None
        self._update: dict | None = None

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

    def insert(self, row: dict) -> FakeQuery:
        self._insert = row
        return self

    def update(self, values: dict) -> FakeQuery:
        self._update = values
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert is not None:
            self._table.append(self._insert)
            return SimpleNamespace(data=[self._insert])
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
