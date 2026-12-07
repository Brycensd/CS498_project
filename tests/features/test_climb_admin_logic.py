from datetime import UTC, datetime

import pytest

from core.models import Climb, TagColor
from features.climb_admin import logic


def test_grade_choices_follow_the_tag():
    assert logic.grade_choices(TagColor.RED) == [0]
    assert logic.grade_choices(TagColor.GREEN) == [1, 2, 3]
    assert logic.grade_choices(TagColor.PINK) == list(range(8, logic.MAX_GRADE + 1))


def test_new_climb_tidies_the_hold_color():
    climb = logic.new_climb("roof", "  light   blue ", TagColor.WHITE, 3, climb_id="c")

    assert climb == Climb(id="c", subsection_ids=("roof",), grade=3, tag=TagColor.WHITE,
                          hold_color="Light Blue")  # fmt: skip


def test_new_climbs_get_unique_ids():
    first = logic.new_climb("roof", "Red", TagColor.RED, 0)
    second = logic.new_climb("roof", "Red", TagColor.RED, 0)

    assert first.id != second.id


@pytest.mark.parametrize(
    ("subsection", "color", "tag", "grade", "field"),
    [
        (None, "Red", TagColor.RED, 0, "subsection"),
        ("roof", "   ", TagColor.RED, 0, "hold_color"),
        ("roof", "x" * (logic.MAX_HOLD_COLOR_LENGTH + 1), TagColor.RED, 0, "hold_color"),
        ("roof", "Red", None, 0, "tag"),
        ("roof", "Red", TagColor.RED, None, "grade"),
        ("roof", "Red", TagColor.GREEN, 5, "grade"),
    ],
)
def test_new_climb_rejects_bad_input(subsection, color, tag, grade, field):
    with pytest.raises(logic.ClimbFormError) as err:
        logic.new_climb(subsection, color, tag, grade)

    assert err.value.field == field


def test_grade_outside_the_tag_names_the_range():
    with pytest.raises(logic.ClimbFormError, match="V1–V3"):
        logic.new_climb("roof", "Red", TagColor.GREEN, 5)


def test_archive_and_restore():
    climb = Climb(id="c", subsection_ids=("roof",), grade=0, tag=TagColor.RED, hold_color="Red")
    when = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    archived = logic.archive(climb, when)

    assert archived.archived_at == when
    assert logic.restore(archived) == climb


def test_split_climbs_sorts_each_group():
    def climb(id, grade, archived_day=None):
        when = datetime(2026, 12, archived_day, tzinfo=UTC) if archived_day else None
        return Climb(id=id, subsection_ids=("roof",), grade=grade, tag=TagColor.PINK, hold_color=id,
                     archived_at=when)  # fmt: skip

    active, archived = logic.split_climbs(
        iter([climb("B", 9), climb("A", 8), climb("old", 8, 1), climb("new", 8, 3)])
    )

    assert [c.id for c in active] == ["A", "B"]
    assert [c.id for c in archived] == ["new", "old"]


def test_archived_label_shows_the_day():
    climb = Climb(id="c", subsection_ids=("roof",), grade=3, tag=TagColor.WHITE, hold_color="Red",
                  archived_at=datetime(2026, 12, 4, tzinfo=UTC))  # fmt: skip

    assert logic.archived_label(climb) == "V3 · White tag · archived Dec 4"
