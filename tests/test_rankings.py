from datetime import UTC, datetime

from core.models import Ascent, AscentStyle, Climb, TagColor, User
from core.rankings import leader_ids, leaders, standings

CLIMBS = {
    cid: Climb(cid, ("a",), grade, TagColor.BLUE, "Red")
    for cid, grade in [("v3", 3), ("v5a", 5), ("v5b", 5), ("v6", 6)]
}
ANN, BO, CY, DEE = (
    User(i, n) for i, n in [("ann", "Ann"), ("bo", "Bo"), ("cy", "Cy"), ("dee", "Dee")]
)


def sends(user: User, *climb_ids: str) -> list[Ascent]:
    when = datetime(2026, 12, 1, tzinfo=UTC)
    return [Ascent(f"{user.id}{c}", user.id, c, AscentStyle.SEND, when) for c in climb_ids]


def test_ranked_by_hardest_grade_then_climbs_at_it_then_name():
    ascents = sends(BO, "v5a", "v5b") + sends(ANN, "v5a") + sends(CY, "v6") + sends(DEE, "v3")
    ranked = standings([ANN, BO, CY, DEE], ascents, CLIMBS.get)
    assert [s.user.id for s in ranked] == ["cy", "bo", "ann", "dee"]
    assert ranked[1].score == (5, 2)


def test_a_single_leader():
    ascents = sends(ANN, "v6") + sends(BO, "v5a")
    assert leaders([ANN, BO], ascents, CLIMBS.get) == {"ann"}


def test_everyone_tied_on_grade_and_count_leads_whatever_their_name():
    ascents = sends(BO, "v5a", "v5b") + sends(ANN, "v5a", "v5b") + sends(CY, "v5a")
    assert leaders([ANN, BO, CY], ascents, CLIMBS.get) == {"ann", "bo"}


def test_nobody_leads_without_sends():
    assert leader_ids([]) == frozenset()
    assert leaders([ANN], sends(ANN, "gone"), CLIMBS.get) == frozenset()
