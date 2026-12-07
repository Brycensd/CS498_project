from dataclasses import replace
from datetime import UTC, datetime

import pytest

from core.models import Climb, Section, Subsection, TagColor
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


def test_edit_keeps_a_multi_subsection_path_when_the_start_is_unchanged():
    climb = Climb(id="c", subsection_ids=("roof", "wave"), grade=6, tag=TagColor.PURPLE,
                  hold_color="Blue", image="c.jpg")  # fmt: skip

    edited = logic.edited_climb(climb, "roof", "teal", TagColor.PURPLE, 7)

    assert edited == Climb(id="c", subsection_ids=("roof", "wave"), grade=7,
                           tag=TagColor.PURPLE, hold_color="Teal", image="c.jpg")  # fmt: skip


def test_edit_moving_the_start_replaces_the_path():
    climb = Climb(id="c", subsection_ids=("roof", "wave"), grade=6, tag=TagColor.PURPLE,
                  hold_color="Blue")  # fmt: skip

    assert logic.edited_climb(climb, "wave", "Blue", TagColor.PURPLE, 6).subsection_ids == ("wave",)


def test_edit_keeps_the_archive_time_and_checks_the_form():
    when = datetime(2026, 12, 4, tzinfo=UTC)
    climb = Climb(id="c", subsection_ids=("roof",), grade=0, tag=TagColor.RED,
                  hold_color="Red", archived_at=when)  # fmt: skip

    assert logic.edited_climb(climb, "roof", "Red", TagColor.YELLOW, 1).archived_at == when
    with pytest.raises(logic.ClimbFormError) as err:
        logic.edited_climb(climb, "roof", "Red", TagColor.RED, 3)
    assert err.value.field == "grade"


SUBS = [
    Subsection(id="scurve", section_id="back1", name="S-Curve", position=1, image="a.jpg"),
    Subsection(id="point", section_id="back1", name="The Point", position=2),
]


def test_subsection_edits_return_only_what_changed():
    changed = logic.edited_subsections(
        SUBS, {"scurve": "S-Curve", "point": "  The   Tip "}, {"scurve": "a.jpg", "point": " "}
    )

    assert changed == [replace(SUBS[1], name="The Tip")]


def test_blank_photo_clears_it_and_section_photo_is_trimmed():
    changed = logic.edited_subsections(SUBS, {}, {"scurve": ""})
    section = Section(id="back1", wall_id="back", number=1, wall_image="old.jpg")

    assert changed == [replace(SUBS[0], image=None)]
    assert logic.edited_section(section, "  new.jpg ").wall_image == "new.jpg"
    assert logic.edited_section(section, "").wall_image is None


@pytest.mark.parametrize(
    ("names", "message"),
    [
        ({"point": "  "}, "Enter a name"),
        ({"point": "x" * (logic.MAX_SUBSECTION_NAME_LENGTH + 1)}, "At most"),
        ({"point": "s-curve"}, "Same name"),
    ],
)
def test_subsection_names_are_checked(names, message):
    with pytest.raises(logic.ClimbFormError, match=message) as err:
        logic.edited_subsections(SUBS, names, {})
    assert err.value.field == "name:point"
