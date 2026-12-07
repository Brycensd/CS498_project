import flet as ft

from core.models import Climb, TagColor
from core.tag_colors import TAG_COLORS, climber_tag, tag_ring


def climb(grade: int, tag: TagColor) -> Climb:
    return Climb(f"{tag}{grade}", ("a",), grade, tag, "Red")


def test_every_tag_has_a_color():
    assert set(TAG_COLORS) == set(TagColor)
    assert TAG_COLORS[TagColor.PURPLE] == (ft.Colors.PURPLE_800, ft.Colors.WHITE)


def test_climber_tag_is_the_hardest_tag_at_the_top_grade():
    assert climber_tag([]) is None
    # V4 can be White, Blue or Black; the hardest of those wins over the easier V3 tag.
    sent = [climb(3, TagColor.PURPLE), climb(4, TagColor.WHITE), climb(4, TagColor.BLACK)]
    assert climber_tag(sent) is TagColor.BLACK
    assert climber_tag(iter([climb(0, TagColor.RED)])) is TagColor.RED


def test_tag_ring_wraps_in_the_tag_color_or_adds_nothing():
    inner = ft.Text("DW")
    ring = tag_ring(inner, TagColor.PINK)
    assert (ring.content, ring.bgcolor, ring.padding) == (inner, ft.Colors.PINK, 4)
    assert ring.tooltip == "Hardest send: Pink tag (V8+)"

    plain = tag_ring(inner, None)
    assert plain.content is inner and plain.bgcolor is None and plain.padding is None
