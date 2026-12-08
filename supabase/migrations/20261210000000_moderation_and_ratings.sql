-- Moderation and star ratings.
--
-- 1. Deleting comments and ascents: a climber may delete their own, and employees and admins
--    may delete anyone's (to clean up misuse or mistakes). Uses app_role() from the accounts
--    migration; guests can't delete anything.
-- 2. The climber's star rating for a climb, given when they log it (Ascent.stars in
--    src/core/models.py). Optional: null when they didn't pick one. Like user_grade, the
--    climb's rating is the average of each climber's most recent rated log.
--    No insert policy change: "log your own ascents" already covers the new column.

create policy "delete own or as staff" on ascents for delete to authenticated
    using (
        user_id = (select auth.uid())::text
        or (select public.app_role()) in ('employee', 'admin')
    );
create policy "delete own or as staff" on comments for delete to authenticated
    using (
        user_id = (select auth.uid())::text
        or (select public.app_role()) in ('employee', 'admin')
    );

grant delete on ascents, comments to authenticated;

alter table ascents
    add column stars int check (stars between 1 and 5);
