"""Accounts: the shared sign-up rules, in-memory accounts and the Supabase Auth wrapper."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from supabase_auth.errors import AuthApiError

from core.auth import AuthError, InMemoryAuth, check_sign_up
from core.memory_repo import seed_repositories
from core.models import Role
from core.supabase_repo import FileSessionStorage, SupabaseAuth


def test_check_sign_up_trims_input():
    assert check_sign_up("  a@b.co ", "secret", "  Ana   Ruiz ") == ("a@b.co", "Ana Ruiz")


@pytest.mark.parametrize(
    ("email", "password", "name", "message"),
    [
        ("not-an-email", "secret", "Ana", "valid email"),
        ("a@b.co", "short", "Ana", "at least 6"),
        ("a@b.co", "secret", "   ", "your name"),
        ("a@b.co", "secret", "x" * 41, "at most 40"),
    ],
)
def test_check_sign_up_rejects_bad_input(email, password, name, message):
    with pytest.raises(AuthError, match=message):
        check_sign_up(email, password, name)


def test_in_memory_sign_up_makes_a_member_profile_and_signs_in():
    repos = seed_repositories()
    auth = InMemoryAuth(repos.users.add)
    assert auth.current_user_id() is None

    user_id = auth.sign_up("Ana@Example.com", "secret", "Ana Ruiz")

    assert auth.current_user_id() == user_id
    user = repos.users.get(user_id)
    assert (user.display_name, user.role) == ("Ana Ruiz", Role.MEMBER)


def test_in_memory_sign_in_and_out():
    repos = seed_repositories()
    auth = InMemoryAuth(repos.users.add)
    user_id = auth.sign_up("ana@example.com", "secret", "Ana")
    auth.sign_out()
    assert auth.current_user_id() is None

    with pytest.raises(AuthError, match="Wrong email or password"):
        auth.sign_in("ana@example.com", "wrong!")
    assert auth.sign_in(" ANA@example.com", "secret") == user_id  # email case doesn't matter
    with pytest.raises(AuthError, match="already exists"):
        auth.sign_up("ana@example.com", "secret", "Ana again")


class FakeSupabaseAuth:
    """The parts of client.auth that SupabaseAuth uses. Accounts live in a dict."""

    def __init__(self, confirm_email: bool = False) -> None:
        self.accounts: dict[str, tuple[str, str]] = {}
        self.session = None
        self.confirm_email = confirm_email
        self.sign_up_calls: list[dict] = []

    def initialize_from_storage(self) -> None:
        pass

    def get_session(self):
        return self.session

    def _signed_in(self, user_id: str):
        user = SimpleNamespace(id=user_id)
        self.session = SimpleNamespace(user=user)
        return SimpleNamespace(user=user, session=self.session)

    def sign_in_with_password(self, credentials):
        account = self.accounts.get(credentials["email"])
        if account is None or account[0] != credentials["password"]:
            raise AuthApiError("Invalid login credentials", 400, "invalid_credentials")
        return self._signed_in(account[1])

    def sign_up(self, credentials):
        self.sign_up_calls.append(credentials)
        if credentials["email"] in self.accounts:
            raise AuthApiError("User already registered", 422, "user_already_exists")
        user_id = f"uuid-{len(self.accounts) + 1}"
        self.accounts[credentials["email"]] = (credentials["password"], user_id)
        if self.confirm_email:
            return SimpleNamespace(user=SimpleNamespace(id=user_id), session=None)
        return self._signed_in(user_id)

    def sign_out(self):
        self.session = None


def supabase_auth(confirm_email: bool = False) -> tuple[SupabaseAuth, FakeSupabaseAuth]:
    fake = FakeSupabaseAuth(confirm_email)
    return SupabaseAuth(SimpleNamespace(auth=fake)), fake


def test_supabase_sign_up_sends_the_name_and_signs_in():
    auth, fake = supabase_auth()

    user_id = auth.sign_up(" ana@example.com", "secret", " Ana  Ruiz")

    assert user_id == "uuid-1"
    assert auth.current_user_id() == "uuid-1"
    sent = fake.sign_up_calls[0]
    assert sent["email"] == "ana@example.com"
    assert sent["options"] == {"data": {"display_name": "Ana Ruiz"}}


def test_supabase_sign_up_waiting_for_email_confirmation_returns_none():
    auth, _fake = supabase_auth(confirm_email=True)

    assert auth.sign_up("ana@example.com", "secret", "Ana") is None
    assert auth.current_user_id() is None


def test_supabase_errors_become_friendly_messages():
    auth, _fake = supabase_auth()
    auth.sign_up("ana@example.com", "secret", "Ana")
    auth.sign_out()

    with pytest.raises(AuthError, match="Wrong email or password"):
        auth.sign_in("ana@example.com", "nope!!")
    with pytest.raises(AuthError, match="already exists"):
        auth.sign_up("ana@example.com", "secret", "Ana")
    assert auth.sign_in("ana@example.com", "secret") == "uuid-1"


def test_supabase_sign_up_checks_input_before_calling_supabase():
    auth, fake = supabase_auth()

    with pytest.raises(AuthError, match="at least 6"):
        auth.sign_up("ana@example.com", "123", "Ana")
    assert fake.sign_up_calls == []


def test_file_session_storage_survives_a_new_instance(tmp_path):
    path = tmp_path / "data" / "session.json"
    FileSessionStorage(path).set_item("session", "token")

    storage = FileSessionStorage(path)
    assert storage.get_item("session") == "token"
    storage.remove_item("session")
    assert FileSessionStorage(path).get_item("session") is None


def test_file_session_storage_ignores_a_damaged_file(tmp_path):
    path = tmp_path / "session.json"
    path.write_text("{not json")

    assert FileSessionStorage(path).get_item("session") is None
