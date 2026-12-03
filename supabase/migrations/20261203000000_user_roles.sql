-- User roles, mirroring core.models.Role. 'guest' is not stored: it means "no profile".

alter table app_users
    add column role text not null default 'member'
    check (role in ('member', 'employee', 'admin'));

-- The app may edit profile fields but not roles, so a user can't promote themselves with
-- the public anon key. Change roles in the Supabase dashboard (or with the service key).
revoke update on app_users from anon, authenticated;
grant update (display_name, avatar, bio) on app_users to anon, authenticated;
