-- Profile picture uploads (SupabaseAvatarStore in src/core/supabase_repo.py).
--
-- A public "avatars" bucket in Supabase Storage: anyone can view a picture by its URL,
-- which app_users.avatar holds. Each signed-in user may only add, replace or delete files
-- in their own folder, named by their account id (<user id>/<file>). Pictures are limited
-- to 5 MB and common image types. Saving the URL in app_users.avatar is already allowed
-- by "edit your own profile" in the accounts migration.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'avatars', 'avatars', true, 5242880,
    array['image/jpeg', 'image/png', 'image/webp', 'image/gif']
);

-- Deleting needs select as well as delete, so users can see their own folder's files.
create policy "see your own avatar files" on storage.objects for select to authenticated
    using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "upload your own avatar" on storage.objects for insert to authenticated
    with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "replace your own avatar" on storage.objects for update to authenticated
    using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "delete your own avatar" on storage.objects for delete to authenticated
    using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
