"""Friends screen, checked without a UI via RecordingNavigator."""

from core.events import FriendsRequested, ProfileRequested
from core.memory_repo import DEMO_USER_ID
from features.friends import view


def names(column) -> list[str]:
    return [tile.title.value for tile in column.controls]


def search(screen: view.FriendsScreen, text: str) -> None:
    screen.search_field.value = text
    screen.search_field.on_change(None)


def test_friends_request_opens_the_screen(ctx):
    view.setup(ctx)
    ctx.events.publish(FriendsRequested())
    assert [title for title, _ in ctx.nav.stack[-1:]] == ["Friends"]


def test_starts_with_no_friends_and_no_results(ctx):
    screen = view.open_friends(ctx)
    assert screen.results.controls == []
    assert screen.friend_list.controls[0].value.startswith("No friends yet")


def test_search_by_name_then_add_a_friend(ctx):
    screen = view.open_friends(ctx)
    search(screen, "maya")
    assert names(screen.results) == ["Maya Chen"]

    screen.results.controls[0].trailing.on_click(None)  # Add

    assert ctx.repos.friends.list_friend_ids(DEMO_USER_ID) == ["maya"]
    assert screen.search_field.value == "" and screen.results.controls == []
    (tile,) = screen.friend_list.controls
    assert tile.title.value == "Maya Chen"
    assert tile.subtitle.value.startswith("Hardest send V")


def test_a_friend_shows_as_one_in_search_and_you_never_do(ctx):
    ctx.repos.friends.add(DEMO_USER_ID, "maya")
    screen = view.open_friends(ctx)

    search(screen, "a")  # matches Maya Chen, Ana Ruiz, ... but not Daniel Woods himself
    assert "Daniel Woods" not in names(screen.results)
    maya = next(t for t in screen.results.controls if t.title.value == "Maya Chen")
    assert maya.trailing.value == "Friend"


def test_no_match_says_so(ctx):
    screen = view.open_friends(ctx)
    search(screen, "zzz")
    assert screen.results.controls[0].value == "No climbers with that name"


def test_tapping_a_friend_opens_their_profile(ctx):
    ctx.repos.friends.add(DEMO_USER_ID, "leo")
    requests = []
    ctx.events.subscribe(ProfileRequested, requests.append)
    screen = view.open_friends(ctx)

    screen.friend_list.controls[0].on_click(None)

    assert requests == [ProfileRequested("leo")]


def test_removing_a_friend_asks_first(ctx):
    ctx.repos.friends.add(DEMO_USER_ID, "leo")
    screen = view.open_friends(ctx)

    dialog = screen.remove(ctx.repos.users.get("leo"))
    dialog.actions[0].on_click(None)  # cancel
    assert ctx.repos.friends.list_friend_ids(DEMO_USER_ID) == ["leo"]
    dialog.actions[1].on_click(None)  # remove

    assert ctx.repos.friends.list_friend_ids(DEMO_USER_ID) == []
    assert screen.friend_list.controls[0].value.startswith("No friends yet")


def test_removing_a_friend_already_gone_just_redraws(ctx):
    ctx.repos.friends.add(DEMO_USER_ID, "leo")
    screen = view.open_friends(ctx)
    ctx.repos.friends.remove(DEMO_USER_ID, "leo")  # removed on another device

    screen.remove(ctx.repos.users.get("leo")).actions[1].on_click(None)

    assert screen.friend_list.controls[0].value.startswith("No friends yet")


def test_guests_are_asked_to_sign_in(ctx):
    ctx.set_user(None)
    screen = view.open_friends(ctx)
    assert screen.sign_in_text.visible and not screen.search_field.visible
    assert screen.friend_list.controls == []
