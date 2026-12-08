import io
from datetime import UTC, datetime

import pytest
from PIL import Image

from core.layout import GymLayout
from core.models import Ascent, AscentStyle, Climb, Section, Subsection, TagColor, User, Wall
from features.profile import logic

V3 = Climb("c3", ("a",), 3, TagColor.WHITE, "Blue")
V5 = Climb("c5", ("b",), 5, TagColor.BLACK, "Green")
V5B = Climb("c5b", ("a",), 5, TagColor.BLUE, "Red")
CLIMBS = {c.id: c for c in (V3, V5, V5B)}
# Section 1 holds subsection "a" (Arete), section 2 holds "b" (Bulge); listed out of order.
LAYOUT = GymLayout(
    [Wall("w", "g", "Back Wall", "Back", 1)],
    [Section("s2", "w", 2), Section("s1", "w", 1)],
    [Subsection("b", "s2", "Bulge", 1), Subsection("a", "s1", "Arete", 1)],
)


def ascent(aid: str, climb_id: str, day: int, style=AscentStyle.SEND) -> Ascent:
    return Ascent(aid, "u", climb_id, style, datetime(2026, 10, day, tzinfo=UTC))


def test_sends_are_newest_first_and_skip_removed_climbs():
    history = logic.sends(
        [ascent("a1", "c3", 1), ascent("a2", "gone", 5), ascent("a3", "c5", 3)], CLIMBS.get
    )
    assert [s.ascent.id for s in history] == ["a3", "a1"]
    assert history[0].climb == V5


def test_top_send_is_hardest_and_earliest_on_a_tie():
    history = logic.sends(
        [ascent("a1", "c3", 1), ascent("a2", "c5b", 9), ascent("a3", "c5", 4)], CLIMBS.get
    )
    assert logic.top_send(history).ascent.id == "a3"
    assert logic.top_send([]) is None


def test_labels():
    send = logic.Send(ascent("a", "c5", 3, AscentStyle.FLASH), V5)
    assert logic.send_label(send) == "Flash · Oct 3"
    assert logic.climb_label(V5, "Bulge") == "Bulge · Green holds · V5"


def test_climb_choices_ordered_along_the_gym_then_by_grade():
    choices = logic.climb_choices(CLIMBS.values(), LAYOUT)
    assert [cid for cid, _ in choices] == ["c3", "c5b", "c5"]
    assert choices[0][1] == "Arete · Blue holds · V3 (White tag)"


def test_new_ascent_gets_a_fresh_id():
    now = datetime(2026, 11, 10, tzinfo=UTC)
    a = logic.new_ascent("u", "c3", AscentStyle.FLASH, now)
    b = logic.new_ascent("u", "c3", AscentStyle.FLASH, now)
    assert a.id != b.id
    assert (a.user_id, a.climb_id, a.style, a.climbed_at) == ("u", "c3", AscentStyle.FLASH, now)


def test_edit_profile_trims_and_keeps_other_fields():
    user = User("u", "Old", avatar="avatars/x.png", bio="old bio")
    updated = logic.edit_profile(user, "  New   Name ", "  Hello  \n")
    assert updated == User("u", "New Name", avatar="avatars/x.png", bio="Hello")
    assert user.display_name == "Old"  # original untouched


@pytest.mark.parametrize(
    ("name", "bio", "field"),
    [
        ("   ", "", "name"),
        ("x" * (logic.MAX_NAME_LENGTH + 1), "", "name"),
        ("Ok", "x" * (logic.MAX_BIO_LENGTH + 1), "bio"),
    ],
)
def test_edit_profile_rejects_invalid_input(name, bio, field):
    with pytest.raises(logic.ProfileError) as err:
        logic.edit_profile(User("u", "Old"), name, bio)
    assert err.value.field == field


def test_edit_profile_allows_empty_bio_and_limits_exactly():
    user = User("u", "Old", bio="something")
    name = "x" * logic.MAX_NAME_LENGTH
    bio = "y" * logic.MAX_BIO_LENGTH
    assert logic.edit_profile(user, name, "").bio == ""
    assert logic.edit_profile(user, name, bio).bio == bio


def test_initials():
    assert logic.initials("Daniel Woods") == "DW"
    assert logic.initials("cher") == "C"
    assert logic.initials("") == "?"


def photo(size=(40, 20), orientation=None, fmt="JPEG", mode="RGB") -> bytes:
    """A small picture: red on the left half, blue on the right, optionally with an EXIF
    orientation tag like a phone camera writes."""
    image = Image.new(mode, size, "red" if mode == "RGB" else (255, 0, 0, 128))
    image.paste("blue" if mode == "RGB" else (0, 0, 255, 128), (size[0] // 2, 0, *size))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    out = io.BytesIO()
    image.save(out, fmt, exif=exif) if fmt == "JPEG" else image.save(out, fmt)
    return out.getvalue()


def opened(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def test_prepare_picture_turns_a_photo_upright_using_its_exif_tag():
    # Orientation 3: stored upside down. Upright, blue is on the left.
    data, extension = logic.prepare_picture("IMG_1.JPG", photo(orientation=3))
    image = opened(data)
    assert extension == "jpg" and image.format == "JPEG"
    assert image.getpixel((2, 10))[2] > 200  # blue
    assert image.getexif().get(0x0112) is None  # the tag is gone, so nothing turns it again


def test_prepare_picture_swaps_sides_for_a_sideways_photo():
    # Orientation 6: taken holding the phone upright; stored lying on its side.
    data, _ = logic.prepare_picture("IMG_2.jpg", photo(size=(40, 20), orientation=6))
    assert opened(data).size == (20, 40)


def test_prepare_picture_shrinks_big_pictures_keeping_their_shape():
    data, _ = logic.prepare_picture("big.jpg", photo(size=(2000, 1000)))
    assert opened(data).size == (logic.PICTURE_SIZE, logic.PICTURE_SIZE // 2)


def test_prepare_picture_keeps_see_through_pictures_as_png():
    data, extension = logic.prepare_picture("logo.png", photo(fmt="PNG", mode="RGBA"))
    assert extension == "png" and opened(data).mode == "RGBA"
    _, extension = logic.prepare_picture("flat.png", photo(fmt="PNG"))
    assert extension == "jpg"


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("notes.pdf", b"x", "JPG, PNG"),
        ("noextension", b"x", "JPG, PNG"),
        ("me.jpg", None, "Couldn't read"),
        ("me.jpg", b"", "Couldn't read"),
        ("me.jpg", b"not a picture", "Couldn't read"),
        ("me.jpg", b"x" * (logic.MAX_PICTURE_BYTES + 1), "at most 30 MB"),
    ],
)
def test_prepare_picture_rejects_bad_files(name, data, message):
    with pytest.raises(logic.PictureError, match=message):
        logic.prepare_picture(name, data)
