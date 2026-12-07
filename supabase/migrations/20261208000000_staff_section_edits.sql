-- Staff edit a section's photo and its subsections' names and photos from the Manage tab.
-- Same rule as staff_climb_writes: only employees and admins, through app_role() from the
-- accounts migration. The column grants keep the layout itself (wall, number, position,
-- which section a subsection belongs to) editable only in the Supabase dashboard.

create policy "staff edit sections" on sections for update to authenticated
    using ((select public.app_role()) in ('employee', 'admin'))
    with check ((select public.app_role()) in ('employee', 'admin'));
create policy "staff edit subsections" on subsections for update to authenticated
    using ((select public.app_role()) in ('employee', 'admin'))
    with check ((select public.app_role()) in ('employee', 'admin'));

grant update (wall_image) on sections to authenticated;
grant update (name, image) on subsections to authenticated;
