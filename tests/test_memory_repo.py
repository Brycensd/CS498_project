from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from core.memory_repo import (
    DEMO_USER_ID,
    InMemoryAscentRepository,
    InMemoryNewsRepository,
    seed_repositories,
)
from core.models import Ascent, AscentStyle, Climb, Comment, NewsPost, TagColor, User

ASSETS = Path(__file__).resolve().parents[1] / "src" / "assets"


def test_seed_has_three_walls_split_into_sections():
    repo = seed_repositories().climbs

    assert [w.name for w in repo.list_walls()] == ["Front Wall", "Middle Wall", "Back Wall"]
    sections = repo.list_sections()
    assert [s.id for s in sections] == [
        "front1",
        "front2",
        "middle1",
        "middle2",
        "middle3",
        "back1",
        "back2",
        "back3",
    ]
    # Middle 3 wraps around onto the Front Wall, and no single photo shows it.
    middle3 = repo.get_section("middle3")
    assert (middle3.also_on_wall_id, middle3.wall_image) == ("front", None)
    names = {s.id: s.name for s in repo.list_subsections()}
    assert names == {
        "big30": "Big 30",
        "xcubed": "xCubed",
        "roof": "Roof",
        "wave": "Wave",
        "cubbywall": "Cubby Wall",
        "slab": "Slab",
        "eightdegree": "Eight Degree",
        "vert": "Vert",
        "shield": "Shield",
        "split30": "Split 30",
        "small30": "Small 30",
        "deskwall": "Desk Wall",
        "invertedkicker": "Inverted Kicker",
        "scurve": "S-Curve",
        "point": "The Point",
        "tbpoint": "TB Point",
        "triplebarrel": "Triple Barrel",
        "sixty": "Sixty",
        "corner": "Corner",
    }


def test_every_section_and_subsection_photo_is_on_disk():
    repo = seed_repositories().climbs
    for section in repo.list_sections():
        assert section.wall_image is None or (ASSETS / section.wall_image).is_file(), section
    for sub in repo.list_subsections():
        assert (ASSETS / sub.image).is_file(), sub


def test_every_section_has_climbs_and_every_climb_is_on_known_subsections():
    repo = seed_repositories().climbs
    section_of = {s.id: s.section_id for s in repo.list_subsections()}
    for climb in repo.list_climbs():
        assert climb.subsection_ids and all(s in section_of for s in climb.subsection_ids), climb
    for section in repo.list_sections():
        climbs = repo.list_climbs(section.id)
        assert climbs
        assert all(any(section_of[s] == section.id for s in c.subsection_ids) for c in climbs)


def test_a_climb_crossing_sections_is_listed_in_both():
    repo = seed_repositories().climbs
    assert repo.get_climb("b3c6").subsection_ids == ("triplebarrel", "sixty")
    assert "b3c6" in {c.id for c in repo.list_climbs("back2")}
    assert "b3c6" in {c.id for c in repo.list_climbs("back3")}


def test_seeded_grades_fall_inside_their_tag_range():
    for climb in seed_repositories().climbs.list_climbs():
        assert climb.tag.covers(climb.grade), climb


def test_every_tag_has_at_least_one_climb():
    tags = {c.tag for c in seed_repositories().climbs.list_climbs()}
    assert tags == set(TagColor)


def test_lookups_by_id():
    repo = seed_repositories().climbs
    climb = repo.list_climbs("back3")[0]

    assert repo.get_section("back3").number == 3
    assert repo.get_climb(climb.id) == climb
    assert repo.get_section("missing") is None
    assert repo.get_climb("missing") is None
    assert repo.list_climbs("missing") == []
    in_sections = {c.id for s in repo.list_sections() for c in repo.list_climbs(s.id)}
    assert in_sections == {c.id for c in repo.list_climbs()}


def test_ascents_filter_by_user_and_climb():
    ascents = InMemoryAscentRepository()
    now = datetime(2026, 10, 1, tzinfo=UTC)
    ascents.add(Ascent("a1", DEMO_USER_ID, "s1c1", AscentStyle.FLASH, now))
    ascents.add(Ascent("a2", "other", "s1c1", AscentStyle.SEND, now))

    assert [a.id for a in ascents.list_for_user(DEMO_USER_ID)] == ["a1"]
    assert [a.id for a in ascents.list_for_climb("s1c1")] == ["a1", "a2"]
    assert [a.id for a in ascents.list_all()] == ["a1", "a2"]


def test_demo_user_starts_with_sends_of_real_climbs():
    repos = seed_repositories()
    sends = repos.ascents.list_for_user(DEMO_USER_ID)
    assert sends
    assert all(repos.climbs.get_climb(a.climb_id) is not None for a in sends)


def test_seeded_ascents_reference_existing_users_and_climbs():
    repos = seed_repositories()
    users = repos.users.list_users()
    assert len(users) > 1
    for user in users:
        for ascent in repos.ascents.list_for_user(user.id):
            assert repos.climbs.get_climb(ascent.climb_id) is not None, ascent
    total = sum(len(repos.ascents.list_for_user(u.id)) for u in users)
    assert total == sum(len(repos.ascents.list_for_climb(c.id)) for c in repos.climbs.list_climbs())


def test_news_is_seeded_with_the_anniversary_post():
    posts = seed_repositories().news.list_posts()
    assert posts[0].title == "Anniversary Party"
    assert posts[0].event_on == date(2026, 11, 7)


def test_news_is_listed_newest_first():
    def post(pid: str, day: int) -> NewsPost:
        return NewsPost(pid, pid, "", datetime(2026, 11, day, tzinfo=UTC))

    news = InMemoryNewsRepository([post("old", 1), post("new", 3), post("mid", 2)])
    assert [p.id for p in news.list_posts()] == ["new", "mid", "old"]


def test_comments_are_returned_oldest_first():
    repos = seed_repositories()
    later = Comment("c2", "s1c1", DEMO_USER_ID, "second", datetime(2026, 10, 2, tzinfo=UTC))
    earlier = Comment("c1", "s1c1", DEMO_USER_ID, "first", datetime(2026, 10, 1, tzinfo=UTC))
    repos.comments.add(later)
    repos.comments.add(earlier)

    assert [c.text for c in repos.comments.list_for_climb("s1c1")] == ["first", "second"]
    assert repos.comments.list_for_climb("s2c1") == []


def test_demo_user_exists_with_a_picture_on_disk():
    users = seed_repositories().users
    user = users.get(DEMO_USER_ID)
    assert user.display_name == "Daniel Woods"
    assert (ASSETS / user.avatar).is_file()
    assert users.get("nobody") is None


def test_user_update_replaces_by_id_and_rejects_unknown_ids():
    users = seed_repositories().users
    user = users.get(DEMO_USER_ID)
    users.update(replace(user, bio="New bio"))

    assert users.get(DEMO_USER_ID).bio == "New bio"
    assert len(users.list_users()) == len(seed_repositories().users.list_users())
    with pytest.raises(KeyError):
        users.update(User("nobody", "Nobody"))


def test_climb_title_comes_from_hold_color():
    climb = Climb("x", ("s1",), 2, TagColor.GREEN, "Blue")
    assert climb.title == "Blue holds"


def test_seeded_climbs_differ_by_hold_color_or_tag_within_a_section():
    repo = seed_repositories().climbs
    for section in repo.list_sections():
        pairs = [(c.hold_color, c.tag) for c in repo.list_climbs(section.id)]
        assert len(pairs) == len(set(pairs))


def test_archived_climbs_leave_lists_but_can_still_be_looked_up():
    repo = seed_repositories().climbs
    climb = repo.list_climbs("back1")[0]

    repo.update_climb(replace(climb, archived_at=datetime(2026, 12, 4, tzinfo=UTC)))

    assert climb.id not in [c.id for c in repo.list_climbs("back1")]
    assert climb.id not in [c.id for c in repo.list_climbs()]
    assert climb.id in [c.id for c in repo.list_climbs("back1", include_archived=True)]
    assert repo.get_climb(climb.id).is_archived

    repo.update_climb(replace(climb, archived_at=None))  # restore

    assert climb.id in [c.id for c in repo.list_climbs("back1")]


def test_add_climb_and_update_unknown_climb():
    repo = seed_repositories().climbs
    climb = Climb(
        id="new", subsection_ids=("sixty",), grade=3, tag=TagColor.WHITE, hold_color="Teal"
    )

    repo.add_climb(climb)

    assert repo.get_climb("new") == climb
    assert climb in repo.list_climbs("back3")
    with pytest.raises(KeyError):
        repo.update_climb(replace(climb, id="missing"))


def test_update_section_photo_and_subsection_name():
    repo = seed_repositories().climbs
    order = [s.id for s in repo.list_sections()]
    section = repo.get_section("back1")
    sub = next(s for s in repo.list_subsections() if s.id == "point")

    repo.update_section(replace(section, wall_image="walls/new.jpg"))
    repo.update_subsection(replace(sub, name="The Tip", image=None))

    assert repo.get_section("back1").wall_image == "walls/new.jpg"
    assert [s.id for s in repo.list_sections()] == order  # still in wall order
    renamed = next(s for s in repo.list_subsections() if s.id == "point")
    assert renamed.name == "The Tip" and renamed.image is None
    with pytest.raises(KeyError):
        repo.update_section(replace(section, id="missing"))
    with pytest.raises(KeyError):
        repo.update_subsection(replace(sub, id="missing"))


def test_delete_ascents_and_comments_by_id():
    repos = seed_repositories()
    when = datetime(2026, 12, 8, tzinfo=UTC)
    repos.comments.add(Comment("k1", "b1c1", DEMO_USER_ID, "nice", when))
    first = repos.ascents.list_all()[0]

    repos.ascents.delete(first.id)
    repos.comments.delete("k1")

    assert first not in repos.ascents.list_all()
    assert repos.comments.list_for_climb("b1c1") == []
    with pytest.raises(KeyError):
        repos.ascents.delete(first.id)
    with pytest.raises(KeyError):
        repos.comments.delete("k1")


def test_friends_are_one_way_ordered_and_not_duplicated():
    friends = seed_repositories().friends
    friends.add("ann", "bo")
    friends.add("ann", "cy")
    friends.add("ann", "bo")

    assert friends.list_friend_ids("ann") == ["bo", "cy"]
    assert friends.list_friend_ids("bo") == []
    friends.remove("ann", "bo")
    assert friends.list_friend_ids("ann") == ["cy"]
    with pytest.raises(KeyError):
        friends.remove("ann", "bo")
