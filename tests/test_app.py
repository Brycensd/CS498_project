import pytest

from core.app import demo_user
from core.memory_repo import DEMO_USER_ID, seed_repositories
from core.models import Role


@pytest.fixture
def repos():
    return seed_repositories()


def test_no_demo_role_keeps_the_stored_role(repos):
    assert demo_user(repos, None) == repos.users.get(DEMO_USER_ID)
    assert demo_user(repos, "") == repos.users.get(DEMO_USER_ID)


@pytest.mark.parametrize("role", [Role.MEMBER, Role.EMPLOYEE, Role.ADMIN])
def test_demo_role_sets_the_role(repos, role):
    user = demo_user(repos, role.value)

    assert user.id == DEMO_USER_ID
    assert user.role is role


def test_demo_role_is_not_saved(repos):
    demo_user(repos, "admin")

    assert repos.users.get(DEMO_USER_ID).role is Role.MEMBER


def test_guest_means_nobody_is_signed_in(repos):
    assert demo_user(repos, "guest") is None


def test_demo_role_ignores_case_and_spaces(repos):
    assert demo_user(repos, " Employee ").role is Role.EMPLOYEE


def test_unknown_demo_role_is_ignored(repos, caplog):
    assert demo_user(repos, "manager") == repos.users.get(DEMO_USER_ID)
    assert "DEMO_ROLE" in caplog.text
