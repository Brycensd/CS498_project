from core.layout import GymLayout
from core.models import Climb, Section, Subsection, TagColor, Wall
from core.ratings import Rating
from features.search_sort.logic import (
    SORT_LABELS,
    SortOrder,
    climb_details,
    matches,
    result_subtitle,
    search_climbs,
)

# Section 10 sorts after section 2, by number rather than id.
LAYOUT = GymLayout(
    [Wall("w", "g1", "Back Wall", "Back", 1)],
    [Section("s1", "w", 1), Section("s2", "w", 2), Section("s10", "w", 10)],
    [
        Subsection("arete", "s1", "Arete", 1),
        Subsection("cave", "s2", "Cave", 1),
        Subsection("roof", "s10", "Roof", 1),
    ],
)


def climb(cid: str, subsection_id: str, grade: int, hold_color: str = "Red") -> Climb:
    return Climb(cid, (subsection_id,), grade, TagColor.BLUE, hold_color)


CLIMBS = [
    climb("a", "cave", 4, "Red"),
    climb("b", "arete", 6, "Pink"),
    climb("c", "cave", 1, "Orange"),
    climb("d", "arete", 4, "Green"),
]


def ids(climbs: list[Climb]) -> list[str]:
    return [c.id for c in climbs]


def test_matches_title_tag_and_hold_color_ignoring_case():
    target = CLIMBS[1]
    for query in ("pink holds", "BLUE", "pink", "  PINK HOLDS  ", ""):
        assert matches(target, query)
    assert not matches(target, "green")


def test_matches_place_names_but_not_grade():
    target = climb("x", "arete", 3)
    assert matches(target, "arete", "Arete Back Wall")
    assert matches(target, "back wall", "Arete Back Wall")
    assert not matches(target, "3", "Arete Back Wall")


def test_search_filters_by_query_including_places():
    assert ids(search_climbs(CLIMBS, "pink", SortOrder.GRADE_ASC, LAYOUT)) == ["b"]
    assert ids(search_climbs(CLIMBS, "cave", SortOrder.GRADE_ASC, LAYOUT)) == ["c", "a"]
    assert search_climbs(CLIMBS, "zzz", SortOrder.GRADE_ASC, LAYOUT) == []


def test_sort_by_grade_breaks_ties_by_title():
    assert ids(search_climbs(CLIMBS, "", SortOrder.GRADE_ASC, LAYOUT)) == ["c", "d", "a", "b"]
    assert ids(search_climbs(CLIMBS, "", SortOrder.GRADE_DESC, LAYOUT)) == ["b", "d", "a", "c"]


def test_sort_by_location_then_grade():
    assert ids(search_climbs(CLIMBS, "", SortOrder.LOCATION, LAYOUT)) == ["d", "b", "c", "a"]


def test_sort_by_location_uses_section_number_not_id():
    climbs = [climb("x", "roof", 1), climb("y", "cave", 1)]
    assert ids(search_climbs(climbs, "", SortOrder.LOCATION, LAYOUT)) == ["y", "x"]


def test_every_sort_order_has_a_label():
    assert set(SORT_LABELS) == set(SortOrder)


def test_result_subtitle():
    assert result_subtitle(CLIMBS[0], "Cave · Back 2") == "Blue tag · V4 · Cave · Back 2"


def test_climb_details_rows():
    assert climb_details(CLIMBS[0], "Cave · Back 2") == [
        ("Grade", "V4"),
        ("Rating", "Not rated yet"),
        ("Tag", "Blue (V3–V5)"),
        ("Hold color", "Red"),
        ("Location", "Cave · Back 2"),
    ]


def test_top_rated_puts_the_best_average_first_and_unrated_climbs_last():
    ratings = {"a": Rating(4.0, 1), "b": Rating(4.0, 3), "d": Rating(4.5, 2)}
    result = search_climbs(CLIMBS, "", SortOrder.TOP_RATED, LAYOUT, ratings)
    # d has the best average; b beats a on number of ratings; c is unrated.
    assert ids(result) == ["d", "b", "a", "c"]


def test_result_subtitle_shows_the_rating_when_there_is_one():
    assert result_subtitle(CLIMBS[0], "Cave · Back 2") == "Blue tag · V4 · Cave · Back 2"
    assert (
        result_subtitle(CLIMBS[0], "Cave · Back 2", Rating(4.25, 4))
        == "Blue tag · V4 · ★ 4.2 · Cave · Back 2"
    )
