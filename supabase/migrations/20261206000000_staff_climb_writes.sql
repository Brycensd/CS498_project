-- Only employees and admins may add or edit (archive) climbs. Replaces the open policies
-- from the climb_management migration, which predate sign-in. Uses app_role() from the
-- accounts migration; a guest has no role, so it is null and every check fails.

drop policy "anyone can add climbs"  on climbs;
drop policy "anyone can edit climbs" on climbs;

create policy "staff add climbs" on climbs for insert to authenticated
    with check ((select public.app_role()) in ('employee', 'admin'));
create policy "staff edit climbs" on climbs for update to authenticated
    using ((select public.app_role()) in ('employee', 'admin'))
    with check ((select public.app_role()) in ('employee', 'admin'));

revoke insert, update on climbs from anon;
