"""In-memory repositories with placeholder seed data.

Data lives only for the lifetime of the process; every launch starts from the seed.
"""

from __future__ import annotations

import base64
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime

from core.models import (
    Ascent,
    AscentStyle,
    Climb,
    Comment,
    Gym,
    NewsPost,
    Section,
    Subsection,
    TagColor,
    User,
    Wall,
)
from core.repositories import Repositories

DEMO_USER_ID = "u1"


class InMemoryClimbRepository:
    def __init__(
        self,
        gym: Gym,
        walls: list[Wall],
        sections: list[Section],
        subsections: list[Subsection],
        climbs: list[Climb],
    ) -> None:
        self._gym = gym
        self._walls = sorted(walls, key=lambda w: w.position)
        positions = {w.id: w.position for w in walls}
        ordered = sorted(sections, key=lambda s: (positions.get(s.wall_id, 0), s.number))
        self._sections = {s.id: s for s in ordered}
        self._subsections = list(subsections)
        self._section_of = {s.id: s.section_id for s in subsections}
        self._climbs = {c.id: c for c in climbs}

    def get_gym(self) -> Gym:
        return self._gym

    def list_walls(self) -> list[Wall]:
        return list(self._walls)

    def list_sections(self) -> list[Section]:
        return list(self._sections.values())

    def get_section(self, section_id: str) -> Section | None:
        return self._sections.get(section_id)

    def list_subsections(self) -> list[Subsection]:
        return list(self._subsections)

    def update_section(self, section: Section) -> None:
        if section.id not in self._sections:
            raise KeyError(section.id)
        self._sections[section.id] = section  # same key, so the wall order is kept

    def update_subsection(self, subsection: Subsection) -> None:
        for i, old in enumerate(self._subsections):
            if old.id == subsection.id:
                self._subsections[i] = subsection
                return
        raise KeyError(subsection.id)

    def list_climbs(
        self, section_id: str | None = None, include_archived: bool = False
    ) -> list[Climb]:
        return [
            c
            for c in self._climbs.values()
            if (section_id is None or self._touches(c, section_id))
            and (include_archived or not c.is_archived)
        ]

    def get_climb(self, climb_id: str) -> Climb | None:
        return self._climbs.get(climb_id)

    def add_climb(self, climb: Climb) -> None:
        self._climbs[climb.id] = climb

    def update_climb(self, climb: Climb) -> None:
        if climb.id not in self._climbs:
            raise KeyError(climb.id)
        self._climbs[climb.id] = climb

    def _touches(self, climb: Climb, section_id: str) -> bool:
        return any(self._section_of.get(s) == section_id for s in climb.subsection_ids)


class InMemoryAscentRepository:
    def __init__(self) -> None:
        self._ascents: list[Ascent] = []

    def add(self, ascent: Ascent) -> None:
        self._ascents.append(ascent)

    def list_all(self) -> list[Ascent]:
        return list(self._ascents)

    def list_for_user(self, user_id: str) -> list[Ascent]:
        return [a for a in self._ascents if a.user_id == user_id]

    def list_for_climb(self, climb_id: str) -> list[Ascent]:
        return [a for a in self._ascents if a.climb_id == climb_id]

    def delete(self, ascent_id: str) -> None:
        kept = [a for a in self._ascents if a.id != ascent_id]
        if len(kept) == len(self._ascents):
            raise KeyError(ascent_id)
        self._ascents = kept


class InMemoryCommentRepository:
    def __init__(self) -> None:
        self._by_climb: dict[str, list[Comment]] = defaultdict(list)

    def add(self, comment: Comment) -> None:
        self._by_climb[comment.climb_id].append(comment)

    def list_for_climb(self, climb_id: str) -> list[Comment]:
        return sorted(self._by_climb.get(climb_id, []), key=lambda c: c.created_at)

    def delete(self, comment_id: str) -> None:
        for comments in self._by_climb.values():
            for i, comment in enumerate(comments):
                if comment.id == comment_id:
                    del comments[i]
                    return
        raise KeyError(comment_id)


class InMemoryUserRepository:
    def __init__(self, users: list[User]) -> None:
        self._users = {u.id: u for u in users}

    def get(self, user_id: str) -> User | None:
        return self._users.get(user_id)

    def list_users(self) -> list[User]:
        return list(self._users.values())

    def update(self, user: User) -> None:
        if user.id not in self._users:
            raise KeyError(user.id)
        self._users[user.id] = user

    def add(self, user: User) -> None:
        """Store a new profile. In-memory only: on Supabase, sign-up creates it."""
        self._users[user.id] = user


class InMemoryFriendRepository:
    def __init__(self) -> None:
        self._friends: dict[str, list[str]] = defaultdict(list)

    def list_friend_ids(self, user_id: str) -> list[str]:
        return list(self._friends.get(user_id, []))

    def add(self, user_id: str, friend_id: str) -> None:
        if friend_id not in self._friends[user_id]:
            self._friends[user_id].append(friend_id)

    def remove(self, user_id: str, friend_id: str) -> None:
        if friend_id not in self._friends.get(user_id, []):
            raise KeyError(friend_id)
        self._friends[user_id].remove(friend_id)


class InMemoryAvatarStore:
    """Keeps no files: the "URL" it returns is the picture itself as base64, which Flet
    images accept as a source. It lasts until the app restarts, like all seed data."""

    def upload(self, user_id: str, data: bytes, extension: str) -> str:
        return base64.b64encode(data).decode()

    def delete(self, url: str) -> None:
        pass  # nothing is stored apart from the URL


class InMemoryNewsRepository:
    def __init__(self, posts: list[NewsPost]) -> None:
        self._posts = list(posts)

    def list_posts(self) -> list[NewsPost]:
        return sorted(self._posts, key=lambda p: p.posted_at, reverse=True)


_WALLS = [
    Wall("front", "g1", "Front Wall", "Front", 1),
    Wall("middle", "g1", "Middle Wall", "Middle", 2),
    Wall("back", "g1", "Back Wall", "Back", 3),
]


@dataclass(frozen=True)
class _SectionSeed:
    wall_id: str
    number: int
    subsections: list[tuple[str, str]]  # (id, display name) in order
    also_on_wall_id: str | None = None
    has_wide_photo: bool = True  # False: the card shows the first subsection's photo


# Photos are walls/<wall>/s<number>_<subsection id>.jpg, and the whole-section photo joins
# the subsection ids with "_" (walls/back/s1_scurve_point.jpg).
_SECTIONS = [
    # The Cubby Wall is the side face at the end of the wall, like the Desk Wall.
    _SectionSeed("front", 1, [("roof", "Roof"), ("wave", "Wave"), ("cubbywall", "Cubby Wall")]),
    _SectionSeed("front", 2, [("big30", "Big 30"), ("xcubed", "xCubed")]),
    _SectionSeed("middle", 1, [("slab", "Slab"), ("eightdegree", "Eight Degree")]),
    _SectionSeed("middle", 2, [("vert", "Vert"), ("shield", "Shield"), ("split30", "Split 30")]),
    # Wraps around the end of the Middle Wall: Small 30 faces the Middle Wall, the Desk Wall
    # is the end between them and the Inverted Kicker faces the Front Wall. No single photo
    # shows all of it.
    _SectionSeed(
        "middle",
        3,
        [("small30", "Small 30"), ("deskwall", "Desk Wall"), ("invertedkicker", "Inverted Kicker")],
        also_on_wall_id="front",
        has_wide_photo=False,
    ),
    _SectionSeed("back", 1, [("scurve", "S-Curve"), ("point", "The Point")]),
    _SectionSeed("back", 2, [("tbpoint", "TB Point"), ("triplebarrel", "Triple Barrel")]),
    _SectionSeed("back", 3, [("sixty", "Sixty"), ("corner", "Corner")]),
]

# Placeholder climbs as (id, hold color, tag, grade, subsection ids from start to finish).
# Every tag is used at least once. A hold color can repeat within a section, so hold color
# and tag together tell its climbs apart. f1c2, f2c2, m1c3, m2c3, m3c2, b1c5, b2c2 and b3c4
# cross between subsections (m3c2 from the Middle Wall around onto the Front Wall); b3c6
# crosses from Back 2 into Back 3, so both sections list it.
_CLIMBS: list[tuple[str, str, TagColor, int, tuple[str, ...]]] = [
    ("f1c1", "Yellow", TagColor.WHITE, 2, ("roof",)),
    ("f1c2", "Blue", TagColor.PURPLE, 6, ("roof", "wave")),
    ("f1c3", "Pink", TagColor.GREEN, 1, ("wave",)),
    ("f1c4", "Green", TagColor.RED, 0, ("cubbywall",)),
    ("f2c1", "Green", TagColor.YELLOW, 1, ("big30",)),
    ("f2c2", "Red", TagColor.BLACK, 5, ("big30", "xcubed")),
    ("f2c3", "Pink", TagColor.BLUE, 3, ("xcubed",)),
    ("m1c1", "Blue", TagColor.GREEN, 2, ("slab",)),
    ("m1c2", "Red", TagColor.BLUE, 4, ("eightdegree",)),
    ("m1c3", "Yellow", TagColor.WHITE, 3, ("slab", "eightdegree")),
    ("m2c1", "Pink", TagColor.BLACK, 6, ("vert",)),
    ("m2c2", "Green", TagColor.YELLOW, 0, ("shield",)),
    ("m2c3", "Orange", TagColor.PURPLE, 7, ("shield", "split30")),
    ("m2c4", "White", TagColor.RED, 0, ("split30",)),
    ("m3c1", "Purple", TagColor.BLUE, 5, ("small30",)),
    ("m3c2", "Pink", TagColor.ORANGE, 8, ("small30", "deskwall", "invertedkicker")),
    ("m3c3", "Red", TagColor.GREEN, 2, ("invertedkicker",)),
    ("b1c1", "Red", TagColor.RED, 0, ("scurve",)),
    ("b1c2", "White", TagColor.WHITE, 3, ("scurve",)),
    ("b1c3", "Blue", TagColor.YELLOW, 1, ("point",)),
    ("b1c4", "Red", TagColor.YELLOW, 1, ("point",)),
    ("b1c5", "Yellow", TagColor.PINK, 8, ("scurve", "point")),
    ("b1c6", "Purple", TagColor.BLACK, 5, ("point",)),
    ("b2c1", "Pink", TagColor.BLUE, 4, ("tbpoint",)),
    ("b2c2", "Green", TagColor.BLACK, 5, ("tbpoint", "triplebarrel")),
    ("b2c3", "Yellow", TagColor.PURPLE, 6, ("triplebarrel",)),
    ("b2c4", "Green", TagColor.WHITE, 3, ("triplebarrel",)),
    ("b2c5", "Blue", TagColor.RED, 0, ("tbpoint",)),
    ("b2c6", "Green", TagColor.PINK, 8, ("triplebarrel",)),
    ("b3c1", "Blue", TagColor.ORANGE, 7, ("sixty",)),
    ("b3c2", "Green", TagColor.BLUE, 4, ("sixty",)),
    ("b3c3", "Red", TagColor.WHITE, 3, ("corner",)),
    ("b3c4", "White", TagColor.PURPLE, 6, ("sixty", "corner")),
    ("b3c5", "Red", TagColor.GREEN, 2, ("corner",)),
    ("b3c6", "Purple", TagColor.ORANGE, 7, ("triplebarrel", "sixty")),
    ("b3c7", "Yellow", TagColor.YELLOW, 1, ("corner",)),
]

# Placeholder sends for the demo user as (climb id, style, day in October 2026), so the home
# page has a hardest send to show. b1c5 and b2c6 are the gym's V8s.
_DEMO_ASCENTS: list[tuple[str, AscentStyle, int]] = [
    ("b2c3", AscentStyle.FLASH, 3),
    ("b3c1", AscentStyle.SEND, 10),
    ("b1c5", AscentStyle.SEND, 17),
    ("b2c6", AscentStyle.FLASH, 24),
]

# Other placeholder climbers as (user id, display name, climb ids sent in order), so the
# leaderboard has rivals for the demo user. A climb listed twice is logged as a repeat.
# Ids are names rather than u2, u3... so they don't clash with users made up in tests.
_PLACEHOLDER_CLIMBERS: list[tuple[str, str, list[str]]] = [
    ("maya", "Maya Chen", ["b3c1", "b1c5"]),
    ("leo", "Leo Park", ["b2c6", "b2c6"]),
    ("ana", "Ana Ruiz", ["b2c3", "b3c1", "b3c6"]),
    ("ben", "Ben Okafor", ["b3c6"]),
    ("chris", "Chris Dunn", ["b2c2", "b3c4"]),
    ("dana", "Dana Fox", ["b2c2", "b1c6"]),
    ("fay", "Fay Lin", ["b2c1", "b1c6"]),
    ("eli", "Eli Grant", ["b1c2", "b2c4", "b3c3"]),
    ("gus", "Gus Moreno", ["b1c1"]),
]

_NEWS = [
    NewsPost(
        id="n1",
        title="Anniversary Party",
        body=(
            "Celebrate the gym's anniversary with us: a community comp, fresh sets on every "
            "wall, food and prizes. All levels welcome."
        ),
        posted_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
        event_on=date(2026, 11, 7),
    ),
]


def seed_repositories() -> Repositories:
    """Build repositories with the placeholder climbs, climbers, sends and news above."""
    gym = Gym(id="g1", name="Demo Gym")
    sections: list[Section] = []
    subsections: list[Subsection] = []
    for seed in _SECTIONS:
        photos = f"walls/{seed.wall_id}/s{seed.number}"
        wide = "_".join(sub_id for sub_id, _ in seed.subsections)
        section = Section(
            id=f"{seed.wall_id}{seed.number}",
            wall_id=seed.wall_id,
            number=seed.number,
            wall_image=f"{photos}_{wide}.jpg" if seed.has_wide_photo else None,
            also_on_wall_id=seed.also_on_wall_id,
        )
        sections.append(section)
        for position, (sub_id, name) in enumerate(seed.subsections, start=1):
            subsections.append(
                Subsection(
                    id=sub_id,
                    section_id=section.id,
                    name=name,
                    position=position,
                    image=f"{photos}_{sub_id}.jpg",
                )
            )
    climbs = [
        Climb(id=cid, subsection_ids=subs, grade=grade, tag=tag, hold_color=hold_color)
        for cid, hold_color, tag, grade, subs in _CLIMBS
    ]
    users = [
        User(
            id=DEMO_USER_ID,
            display_name="Daniel Woods",
            avatar="avatars/daniel_woods.png",
            bio="Boulderer. Usually on the Triple Barrel after work.",
        )
    ]
    ascents = InMemoryAscentRepository()
    for i, (climb_id, style, day) in enumerate(_DEMO_ASCENTS, start=1):
        ascents.add(
            Ascent(
                id=f"a{i}",
                user_id=DEMO_USER_ID,
                climb_id=climb_id,
                style=style,
                climbed_at=datetime(2026, 10, day, 18, 0, tzinfo=UTC),
            )
        )
    for user_id, display_name, climb_ids in _PLACEHOLDER_CLIMBERS:
        users.append(User(id=user_id, display_name=display_name))
        for i, climb_id in enumerate(climb_ids):
            ascents.add(
                Ascent(
                    id=f"{user_id}a{i + 1}",
                    user_id=user_id,
                    climb_id=climb_id,
                    style=AscentStyle.REPEAT if climb_id in climb_ids[:i] else AscentStyle.SEND,
                    climbed_at=datetime(2026, 10, i + 1, 18, 0, tzinfo=UTC),
                )
            )
    return Repositories(
        climbs=InMemoryClimbRepository(gym, _WALLS, sections, subsections, climbs),
        ascents=ascents,
        comments=InMemoryCommentRepository(),
        users=InMemoryUserRepository(users),
        news=InMemoryNewsRepository(_NEWS),
        friends=InMemoryFriendRepository(),
        avatars=InMemoryAvatarStore(),
    )
