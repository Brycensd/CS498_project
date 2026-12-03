from core.auth import InMemoryAuth
from core.context import AppContext
from core.events import EventBus
from core.memory_repo import seed_repositories
from core.models import Role, User
from core.navigation import RecordingNavigator


def test_role_is_guest_without_a_user():
    repos = seed_repositories()
    ctx = AppContext(
        repos=repos, events=EventBus(), nav=RecordingNavigator(), auth=InMemoryAuth(repos.users.add)
    )

    assert ctx.role is Role.GUEST


def test_role_comes_from_the_current_user(ctx):
    assert ctx.role is Role.MEMBER

    ctx.current_user = User(id="e", display_name="Staff", role=Role.EMPLOYEE)

    assert ctx.role is Role.EMPLOYEE


def test_confirm_runs_the_action_only_when_confirmed(ctx):
    done = []
    dialog = ctx.confirm("Archive?", "It leaves the wall.", "Archive", lambda: done.append(1))

    assert [b.content for b in dialog.actions] == ["Cancel", "Archive"]
    dialog.actions[0].on_click(None)  # Cancel
    assert done == []
    dialog.actions[1].on_click(None)  # Archive
    assert done == [1]
