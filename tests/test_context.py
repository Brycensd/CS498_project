from core.context import AppContext
from core.events import EventBus
from core.memory_repo import seed_repositories
from core.models import Role, User
from core.navigation import RecordingNavigator


def test_role_is_guest_without_a_user():
    ctx = AppContext(repos=seed_repositories(), events=EventBus(), nav=RecordingNavigator())

    assert ctx.role is Role.GUEST


def test_role_comes_from_the_current_user(ctx):
    assert ctx.role is Role.MEMBER

    ctx.current_user = User(id="e", display_name="Staff", role=Role.EMPLOYEE)

    assert ctx.role is Role.EMPLOYEE
