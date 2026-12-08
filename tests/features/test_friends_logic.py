from datetime import UTC, datetime

from core.models import Ascent, AscentStyle, Climb, TagColor, User
from features.friends.logic import FriendSummary, friend_summaries, search_climbers, summarize

ANN = User("ann", "Ann Lee")
ANNA = User("anna", "anna Park")
BO = User("bo", "Bo Diaz")
ME = User("me", "Annie Me")
CLIMBS = {
    "v2": Climb("v2", ("s",), 2, TagColor.YELLOW, "Red"),
    "v5": Climb("v5", ("s",), 5, TagColor.BLUE, "Pink"),
}


def ascent(user: str, climb: str, day: int) -> Ascent:
    return Ascent(
        f"{user}{climb}{day}", user, climb, AscentStyle.SEND, datetime(2026, 12, day, tzinfo=UTC)
    )


def test_search_matches_part_of_a_name_ignoring_case_and_leaves_you_out():
    users = [BO, ANNA, ME, ANN]
    assert search_climbers(users, "ANN", "me") == [ANN, ANNA]
    assert search_climbers(users, " diaz ", "me") == [BO]


def test_empty_search_finds_nobody():
    assert search_climbers([ANN, BO], "  ", "me") == []


def test_summary_has_hardest_send_and_last_climb():
    ascents = [ascent("ann", "v5", 1), ascent("ann", "v2", 7), ascent("bo", "v5", 9)]
    summary = summarize(ANN, ascents, CLIMBS)

    assert summary == FriendSummary(ANN, CLIMBS["v5"], datetime(2026, 12, 7, tzinfo=UTC))
    assert summary.label == "Hardest send V5 · last climbed Dec 7"


def test_summary_without_sends_skips_unknown_climbs():
    summary = summarize(ANN, [ascent("ann", "gone", 1)], CLIMBS)
    assert summary.label == "No sends yet"


def test_friend_summaries_are_sorted_by_name():
    assert [s.user for s in friend_summaries([BO, ANNA, ANN], [], CLIMBS)] == [ANN, ANNA, BO]
