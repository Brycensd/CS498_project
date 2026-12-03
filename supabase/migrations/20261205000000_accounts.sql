-- Accounts with Supabase Auth. Every sign-up gets a member profile in app_users whose id is
-- the account's id, and writes are only allowed as yourself. Guests (not signed in) can
-- still read everything. Replaces the "anyone can ..." policies from the init migration.

-- 1. A member profile for every new account. The app passes the name as user metadata
--    (display_name); without one, the part of the email before the @ is used.
create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
    insert into public.app_users (id, display_name)
    values (
        new.id::text,
        left(coalesce(
            nullif(trim(new.raw_user_meta_data ->> 'display_name'), ''),
            split_part(new.email, '@', 1)
        ), 40)
    );
    return new;
end;
$$;

create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- 2. The signed-in user's role, for policies. security definer so it can read app_users
--    regardless of the caller's own rights; null for guests.
create function public.app_role() returns text
language sql stable security definer set search_path = '' as $$
    select role from public.app_users where id = (select auth.uid())::text
$$;

-- 3. Writes only as yourself.
drop policy "anyone can log ascents"   on ascents;
drop policy "anyone can comment"       on comments;
drop policy "anyone can edit profiles" on app_users;

create policy "log your own ascents" on ascents for insert to authenticated
    with check (user_id = (select auth.uid())::text);
create policy "comment as yourself"  on comments for insert to authenticated
    with check (user_id = (select auth.uid())::text);
create policy "edit your own profile" on app_users for update to authenticated
    using (id = (select auth.uid())::text)
    with check (id = (select auth.uid())::text);

-- 4. Guests can't write at all. Profile edits stay limited to the name, picture and bio,
--    so nobody can change their own role (the user_roles migration).
revoke insert on ascents, comments from anon;
revoke update (display_name, avatar, bio) on app_users from anon;
revoke update on app_users from anon;
