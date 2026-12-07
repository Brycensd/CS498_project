-- Staff set where a climb is. Since the walls migration a climb's location lives in
-- climb_subsections, so adding or moving a climb writes rows there as well as in climbs.
-- Same rule as staff_climb_writes: only employees and admins, through app_role() from the
-- accounts migration. Moving a climb deletes its old rows and inserts the new ones.

create policy "staff add climb locations" on climb_subsections for insert to authenticated
    with check ((select public.app_role()) in ('employee', 'admin'));
create policy "staff remove climb locations" on climb_subsections for delete to authenticated
    using ((select public.app_role()) in ('employee', 'admin'));

grant insert, delete on climb_subsections to authenticated;
