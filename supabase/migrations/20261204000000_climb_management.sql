-- Climb management: staff add climbs and archive old ones. Archived climbs keep their
-- ascents, so they are marked with a time instead of deleted.

alter table climbs add column archived_at timestamptz;

-- The app has no sign-in yet, so these are as open as the policies in the init migration:
-- only the app's UI limits adding and archiving to employees and admins. Tighten them to
-- auth.uid() and the user's role once Supabase Auth is wired in.
create policy "anyone can add climbs"  on climbs for insert with check (true);
create policy "anyone can edit climbs" on climbs for update using (true) with check (true);

grant insert, update on climbs to anon, authenticated;
