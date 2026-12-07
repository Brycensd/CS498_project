from core.layout import GymLayout
from core.memory_repo import seed_repositories
from core.models import Climb, Section, Subsection, TagColor, Wall

# Passed out of order on purpose: GymLayout sorts walls by position and sections by wall
# then number. m1 is numbered on the Middle Wall and wraps around onto the Front Wall.
LAYOUT = GymLayout(
    walls=[
        Wall("back", "g", "Back Wall", "Back", 3),
        Wall("front", "g", "Front Wall", "Front", 1),
        Wall("middle", "g", "Middle Wall", "Middle", 2),
    ],
    sections=[
        Section("b2", "back", 2),
        Section("b1", "back", 1),
        Section("m1", "middle", 1, also_on_wall_id="front"),
    ],
    subsections=[
        Subsection("point", "b1", "The Point", 2),
        Subsection("scurve", "b1", "S-Curve", 1),
        Subsection("tbpoint", "b2", "TB Point", 1),
        Subsection("barrel", "b2", "Triple Barrel", 2),
        Subsection("outside", "m1", "Outside", 3),
        Subsection("inside", "m1", "Inside", 1),
        Subsection("side", "m1", "Side", 2),
    ],
)


def climb(*subsection_ids: str, cid: str = "c") -> Climb:
    return Climb(cid, subsection_ids, 3, TagColor.WHITE, "Red")


def ids(items) -> list[str]:
    return [i.id for i in items]


def test_walls_and_sections_are_ordered_along_the_gym():
    assert ids(LAYOUT.walls) == ["front", "middle", "back"]
    assert ids(LAYOUT.sections) == ["m1", "b1", "b2"]
    assert ids(LAYOUT.subsections_of("m1")) == ["inside", "side", "outside"]


def test_a_section_that_wraps_around_is_listed_on_both_walls():
    assert ids(LAYOUT.sections_on("middle")) == ["m1"]
    assert ids(LAYOUT.sections_on("front")) == ["m1"]
    assert ids(LAYOUT.sections_on("back")) == ["b1", "b2"]


def test_section_labels():
    assert LAYOUT.section_label(LAYOUT.section("b1")) == "Back 1"
    assert LAYOUT.subsection_names(LAYOUT.section("m1")) == "Inside · Side · Outside"
    assert LAYOUT.section_label(Section("x", "gone", 4)) == "Section 4"


def test_climb_location_within_one_subsection():
    assert LAYOUT.climb_location(climb("scurve")) == "S-Curve · Back 1"


def test_climb_location_across_subsections():
    assert LAYOUT.climb_location(climb("scurve", "point")) == "S-Curve to The Point · Back 1"


def test_climb_location_across_sections_and_walls():
    across = climb("point", "tbpoint")
    assert LAYOUT.climb_location(across) == "The Point to TB Point · Back 1–2"
    assert ids(LAYOUT.climb_sections(across)) == ["b1", "b2"]
    assert LAYOUT.home_section(across).id == "b1"
    assert LAYOUT.climb_sections_label(climb("barrel", "inside")) == "Back 2 to Middle 1"


def test_unknown_subsections_are_skipped():
    assert LAYOUT.climb_path(climb("gone", "scurve")) == "S-Curve"
    lost = climb("gone")
    assert LAYOUT.climb_location(lost) == "Unknown"
    assert LAYOUT.home_section(lost) is None


def test_place_names_cover_subsections_and_every_wall_but_no_numbers():
    assert LAYOUT.place_names(climb("side")) == "Side Middle Wall Front Wall"
    assert LAYOUT.place_names(climb("scurve", "point")) == "S-Curve The Point Back Wall"


def test_climbs_sort_by_wall_then_section_then_starting_subsection():
    climbs = [
        climb("barrel", cid="b2-barrel"),
        climb("point", cid="b1-point"),
        climb("tbpoint", cid="b2-tb"),
        climb("inside", cid="m1"),
        climb("scurve", "point", cid="b1-scurve"),
    ]
    ordered = sorted(climbs, key=LAYOUT.climb_sort_key)
    assert ids(ordered) == ["m1", "b1-scurve", "b1-point", "b2-tb", "b2-barrel"]


def test_loads_from_the_seeded_repository():
    layout = GymLayout.load(seed_repositories().climbs)
    repo = seed_repositories().climbs
    assert layout.climb_location(repo.get_climb("b3c6")) == "Triple Barrel to Sixty · Back 2–3"
    # Its own sections by number, then Middle 3, which wraps around onto it.
    assert [s.id for s in layout.sections_on("front")] == ["front1", "front2", "middle3"]
    middle3 = layout.section("middle3")
    assert layout.section_photo(middle3) == "walls/middle/s3_small30.jpg"
    assert layout.climb_location(repo.get_climb("m3c2")) == (
        "Small 30 to Desk Wall to Inverted Kicker · Middle 3"
    )
