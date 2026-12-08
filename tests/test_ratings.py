from datetime import UTC, datetime

from core.models import Ascent, AscentStyle
from core.ratings import Rating, is_valid_stars, ratings_by_climb, stars_label


def ascent(user: str, climb: str, day: int, stars: float | None) -> Ascent:
    when = datetime(2026, 12, day, tzinfo=UTC)
    return Ascent(f"{user}{climb}{day}", user, climb, AscentStyle.SEND, when, stars=stars)


def test_each_climber_counts_once_with_their_latest_rated_log():
    ratings = ratings_by_climb(
        [
            ascent("ann", "c1", 1, 2.0),
            ascent("ann", "c1", 3, 4.8),  # Ann changed her mind
            ascent("ann", "c1", 4, None),  # a later log without stars keeps her 4.8
            ascent("bo", "c1", 2, 4.2),
            ascent("bo", "c2", 2, 3.5),
        ]
    )
    assert ratings == {"c1": Rating(4.5, 2), "c2": Rating(3.5, 1)}


def test_climbs_without_stars_are_left_out():
    assert ratings_by_climb([ascent("ann", "c1", 1, None)]) == {}


def test_labels():
    assert Rating(13 / 3, 3).summary == "★ 4.3 avg · 3 climbers"
    assert Rating(4.0, 1).summary == "★ 4 avg · 1 climber"
    assert stars_label(4.5) == "★ 4.5"
    assert stars_label(4.0) == "★ 4"


def test_valid_stars_are_1_to_5_with_one_decimal():
    assert all(is_valid_stars(s) for s in (1.0, 3.7, 5.0))
    assert not any(is_valid_stars(s) for s in (0.9, 5.1, 4.25))
