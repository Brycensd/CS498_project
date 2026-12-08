"""Profile screen behavior, checked without a UI."""

import asyncio
import io
from dataclasses import replace

import flet as ft
from PIL import Image

from core.events import ProfileRequested, ProfileUpdated
from core.memory_repo import DEMO_USER_ID
from core.models import User
from core.tag_colors import LEADER_RING_IMAGE, TAG_COLORS
from features.profile import logic, view


def texts(control: ft.Control) -> list[str]:
    """All Text values under a control (depth-first), including ListTile parts."""
    found = []
    if isinstance(control, ft.Text):
        found.append(control.value)
    for attr in ("content", "controls", "leading", "title", "subtitle"):
        child = getattr(control, attr, None)
        for c in child if isinstance(child, list) else [child]:
            if isinstance(c, ft.Control):
                found.extend(texts(c))
    return found


def my_screen(ctx) -> view.ProfileScreen:
    return view.ProfileScreen(ctx, ctx.current_user)


def test_shows_name_bio_and_hardest_send(ctx):
    screen = my_screen(ctx)
    header = texts(screen.header)
    assert "Daniel Woods" in header
    assert ctx.current_user.bio in header
    assert screen.edit_button in screen.header.controls
    # The demo user's V8s: b1c5 on Oct 17 comes before b2c6 on Oct 24.
    assert texts(screen.top_send) == ["V8", "S-Curve to The Point · Yellow holds", "Send · Oct 17"]
    assert len(screen.history.controls) == 4


def test_grade_badges_use_the_climbs_tag_color(ctx):
    screen = my_screen(ctx)
    history = logic.sends(ctx.repos.ascents.list_for_user(DEMO_USER_ID), ctx.repos.climbs.get_climb)
    for tile, send in zip(screen.history.controls, history, strict=True):
        assert tile.leading.bgcolor == TAG_COLORS[send.climb.tag][0]
        assert tile.leading.content.value == send.climb.grade_label
    # Top send b1c5 is a Pink-tag V8.
    top = screen.top_send.controls[0].leading
    assert (top.bgcolor, top.content.color) == (ft.Colors.PINK, ft.Colors.WHITE)


def test_avatar_wears_the_color_of_the_hardest_send(ctx):
    leader_ring = my_screen(ctx).header.controls[0]
    # The demo user is #1 on the seeded leaderboard: the image ring goes around the rest.
    assert leader_ring.image.src == LEADER_RING_IMAGE
    ring = leader_ring.content
    # The demo user's hardest sends are Pink-tag V8s.
    assert ring.bgcolor == ft.Colors.PINK
    circle = ring.content
    assert isinstance(circle, ft.CircleAvatar)
    assert (circle.bgcolor, circle.color) == (ft.Colors.PINK, ft.Colors.WHITE)
    assert circle.foreground_image_src == "avatars/daniel_woods.png"


def test_avatar_has_no_ring_before_the_first_send(ctx):
    ctx.current_user = User("new", "New Climber")
    ring = my_screen(ctx).header.controls[0]
    assert ring.bgcolor is None and ring.content.bgcolor is None


def test_edit_and_save_updates_repo_current_user_and_notifies(ctx):
    updates = []
    ctx.events.subscribe(ProfileUpdated, updates.append)
    screen = my_screen(ctx)

    screen.edit_button.on_click(None)
    assert screen.edit_form.visible
    assert screen.edit_button not in screen.header.controls
    assert screen.name_field.value == "Daniel Woods"

    screen.name_field.value = "Dan Woods"
    screen.bio_field.value = "Crimps all day"
    screen.save()

    saved = ctx.repos.users.get(DEMO_USER_ID)
    assert (saved.display_name, saved.bio) == ("Dan Woods", "Crimps all day")
    assert saved.avatar == "avatars/daniel_woods.png"
    assert ctx.current_user == saved
    assert not screen.edit_form.visible
    assert "Dan Woods" in texts(screen.header)
    assert updates == [ProfileUpdated(DEMO_USER_ID)]


def test_invalid_name_shows_error_and_saves_nothing(ctx):
    screen = my_screen(ctx)
    screen.start_editing()
    screen.name_field.value = "   "
    screen.save()

    assert screen.name_field.error == "Name can't be empty"
    assert screen.edit_form.visible
    assert ctx.repos.users.get(DEMO_USER_ID).display_name == "Daniel Woods"


def test_cancel_discards_changes(ctx):
    screen = my_screen(ctx)
    screen.start_editing()
    screen.name_field.value = "Someone Else"
    screen.stop_editing()
    assert ctx.current_user.display_name == "Daniel Woods"
    assert not screen.edit_form.visible


def test_log_climb_adds_ascent_and_refreshes(ctx):
    updates = []
    ctx.events.subscribe(ProfileUpdated, updates.append)
    screen = my_screen(ctx)

    screen.climb_dropdown.value = "b1c1"
    screen.style_dropdown.value = "flash"
    screen.log_button.on_click(None)

    mine = ctx.repos.ascents.list_for_user(DEMO_USER_ID)
    assert len(mine) == 5
    assert mine[-1].climb_id == "b1c1" and mine[-1].style == "flash"
    assert mine[-1].user_grade is None  # no grade picked
    assert len(screen.history.controls) == 5
    assert texts(screen.history.controls[0])[:2] == ["V0", "S-Curve · Red holds"]
    assert screen.climb_dropdown.value is None
    assert updates == [ProfileUpdated(DEMO_USER_ID)]


def test_log_climb_saves_your_grade_and_resets_the_picker(ctx):
    screen = my_screen(ctx)
    screen.climb_dropdown.value = "b1c1"
    screen.grade_dropdown.value = "2"
    screen.log_button.on_click(None)

    assert ctx.repos.ascents.list_for_user(DEMO_USER_ID)[-1].user_grade == 2
    assert screen.grade_dropdown.value == view.NO_GRADE


def test_log_without_a_climb_shows_error(ctx):
    screen = my_screen(ctx)
    screen.log_climb()
    assert screen.climb_dropdown.error_text == "Choose a climb"
    assert len(ctx.repos.ascents.list_for_user(DEMO_USER_ID)) == 4


def test_new_climber_sees_empty_states(ctx):
    ctx.current_user = User("new", "New Climber")
    screen = my_screen(ctx)
    assert "Add a short bio with Edit profile" in texts(screen.header)
    assert texts(screen.top_send) == ["No sends yet"]
    assert texts(screen.history) == ["No climbs logged yet"]


def test_someone_elses_profile_is_read_only(ctx):
    screen = view.ProfileScreen(ctx, ctx.repos.users.get("maya"))
    assert not screen.is_me
    assert screen.edit_button not in screen.header.controls
    assert not screen.control.controls[4].visible  # log form


def test_profile_requested_event_pushes_the_screen(ctx):
    view.setup(ctx)
    ctx.events.publish(ProfileRequested(DEMO_USER_ID))
    title, control = ctx.nav.stack[-1]
    assert title == "Profile"
    assert "Daniel Woods" in texts(control)


def test_unknown_profile_pushes_nothing(ctx):
    assert view.open_profile(ctx, "nobody") is None
    assert ctx.nav.stack == []


def test_tab_without_signed_in_user(ctx):
    ctx.current_user = None
    assert texts(view.build_view(ctx)) == ["Sign in to see your profile"]


class RecordingAvatarStore:
    """Hands out predictable URLs and records deletions; fails uploads when told to."""

    def __init__(self) -> None:
        self.uploads: list[tuple[str, bytes, str]] = []
        self.deleted: list[str] = []
        self.fail = False

    def upload(self, user_id: str, data: bytes, extension: str) -> str:
        if self.fail:
            raise ConnectionError("offline")
        self.uploads.append((user_id, data, extension))
        return f"https://pics.test/{user_id}/{len(self.uploads)}.{extension}"

    def delete(self, url: str) -> None:
        self.deleted.append(url)


def jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (8, 8), "green").save(out, "JPEG")
    return out.getvalue()


def with_store(ctx) -> RecordingAvatarStore:
    store = RecordingAvatarStore()
    ctx.repos = replace(ctx.repos, avatars=store)
    return store


def test_uploading_a_picture_saves_it_and_deletes_the_old_one(ctx):
    store = with_store(ctx)
    old = ctx.current_user.avatar  # the demo user starts with a bundled picture
    screen = my_screen(ctx)
    updates = []
    ctx.events.subscribe(ProfileUpdated, updates.append)

    screen.set_picture("Me.JPG", jpeg())

    url = f"https://pics.test/{DEMO_USER_ID}/1.jpg"
    ((user_id, uploaded, extension),) = store.uploads
    assert (user_id, extension) == (DEMO_USER_ID, "jpg")
    assert Image.open(io.BytesIO(uploaded)).size == (8, 8)  # re-encoded by prepare_picture
    assert ctx.repos.users.get(DEMO_USER_ID).avatar == url
    assert ctx.current_user.avatar == url
    assert store.deleted == [old]
    assert updates == [ProfileUpdated(DEMO_USER_ID)]
    assert screen.remove_picture_button.visible


def test_a_rejected_or_failed_upload_changes_nothing(ctx):
    store = with_store(ctx)
    before = ctx.current_user.avatar
    screen = my_screen(ctx)

    screen.set_picture("notes.pdf", b"%PDF")
    store.fail = True
    screen.set_picture("me.jpg", jpeg())

    assert ctx.repos.users.get(DEMO_USER_ID).avatar == before
    assert store.uploads == [] and store.deleted == []


def test_removing_the_picture_asks_first_then_shows_initials(ctx):
    store = with_store(ctx)
    old = ctx.current_user.avatar
    screen = my_screen(ctx)

    dialog = screen.remove_picture()
    dialog.actions[0].on_click(None)  # cancel
    assert ctx.current_user.avatar == old
    dialog.actions[1].on_click(None)  # remove

    assert ctx.repos.users.get(DEMO_USER_ID).avatar is None
    assert store.deleted == [old]
    assert not screen.remove_picture_button.visible


def test_change_picture_uploads_what_the_picker_returns(ctx, monkeypatch):
    store = with_store(ctx)
    picked = [ft.FilePickerFile(id=1, name="me.png", size=5, bytes=jpeg())]

    async def fake_picker():
        return picked

    monkeypatch.setattr(view, "pick_picture", fake_picker)
    screen = my_screen(ctx)
    asyncio.run(screen.change_picture())
    picked.clear()  # the picker was closed without choosing
    asyncio.run(screen.change_picture())

    assert [u[2] for u in store.uploads] == ["jpg"]  # no see-through parts, so JPEG


def test_someone_elses_profile_has_the_image_ring_only_if_they_lead(ctx):
    maya = view.ProfileScreen(ctx, ctx.repos.users.get("maya"))
    assert maya.header.controls[0].image is None
