import pytest

from core.models import Climb, TagColor
from features.sections.logic import (
    SORT_LABELS,
    ClimbFilter,
    SortOrder,
    available_hold_colors,
    climb_details,
    climb_subtitle,
    continues_from,
    filter_climbs,
    grade_span,
    section_summary,
    sort_climbs,
)


def climb(cid: str, grade: int, hold_color: str = "Red", subs: tuple[str, ...] = ("a",)) -> Climb:
    return Climb(cid, subs, grade, TagColor.BLUE, hold_color)


CLIMBS = [
    climb("a", 4, "Red"),
    climb("b", 1, "Blue"),
    climb("c", 6, "Red"),
    climb("d", 4, "Green"),
]


def ids(climbs: list[Climb]) -> list[str]:
    return [c.id for c in climbs]


class TestFilter:
    def test_empty_filter_keeps_everything(self):
        assert filter_climbs(CLIMBS, ClimbFilter()) == CLIMBS

    def test_grade_range_is_inclusive(self):
        result = filter_climbs(CLIMBS, ClimbFilter(min_grade=4, max_grade=4))
        assert ids(result) == ["a", "d"]

    def test_open_ended_grade_bounds(self):
        assert ids(filter_climbs(CLIMBS, ClimbFilter(min_grade=5))) == ["c"]
        assert ids(filter_climbs(CLIMBS, ClimbFilter(max_grade=1))) == ["b"]

    def test_hold_colors(self):
        result = filter_climbs(CLIMBS, ClimbFilter(hold_colors=frozenset({"Red", "Green"})))
        assert ids(result) == ["a", "c", "d"]

    def test_subsection_includes_climbs_that_cross_it(self):
        climbs = [
            climb("x", 1, subs=("a",)),
            climb("y", 2, subs=("a", "b")),
            climb("z", 3, subs=("b",)),
        ]
        assert ids(filter_climbs(climbs, ClimbFilter(subsection_id="b"))) == ["y", "z"]
        assert ids(filter_climbs(climbs, ClimbFilter(subsection_id="a"))) == ["x", "y"]

    def test_filters_combine(self):
        result = filter_climbs(CLIMBS, ClimbFilter(min_grade=5, hold_colors=frozenset({"Red"})))
        assert ids(result) == ["c"]


class TestSort:
    def test_grade_ascending_breaks_ties_by_title(self):
        assert ids(sort_climbs(CLIMBS, SortOrder.GRADE_ASC)) == ["b", "d", "a", "c"]

    def test_grade_descending(self):
        assert ids(sort_climbs(CLIMBS, SortOrder.GRADE_DESC)) == ["c", "d", "a", "b"]

    def test_does_not_mutate_input(self):
        original = list(CLIMBS)
        sort_climbs(CLIMBS, SortOrder.GRADE_DESC)
        assert CLIMBS == original

    @pytest.mark.parametrize("order", list(SortOrder))
    def test_every_order_has_a_label(self, order):
        assert SORT_LABELS[order]


def test_available_hold_colors_are_unique_and_sorted():
    assert available_hold_colors(CLIMBS) == ["Blue", "Green", "Red"]


@pytest.mark.parametrize(
    ("climbs", "expected"),
    [([], "No climbs"), ([climb("x", 3)], "V3"), (CLIMBS, "V1–V6")],
)
def test_grade_span(climbs, expected):
    assert grade_span(climbs) == expected


def test_section_summary():
    assert section_summary(CLIMBS) == "4 climbs · V1–V6"
    assert section_summary([climb("x", 2)]) == "1 climb · V2"
    assert section_summary([]) == "No climbs"


def test_climb_subtitle_shows_tag_grade_and_path():
    subtitle = climb_subtitle(climb("x", 5, "Pink"), "Arete to Bulge")
    assert subtitle == "Blue tag · V5 · Arete to Bulge"


def test_climb_details():
    rows = climb_details(CLIMBS[0], "Arete · Back 1")
    assert [label for label, _ in rows][:3] == ["Grade", "Tag", "Hold color"]
    assert dict(rows) == {
        "Grade": "V4",
        "Tag": "Blue (V3–V5)",
        "Hold color": "Red",
        "Location": "Arete · Back 1",
    }


def test_continues_from():
    assert continues_from("Middle Wall") == "Continues from the Middle Wall"
