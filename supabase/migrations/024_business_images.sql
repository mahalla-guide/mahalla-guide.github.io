-- 024: admin-only activity image upload.
-- The image URL itself lives in business_overrides.fields.image_url (jsonb,
-- migration 007), so no table column is needed. This migration only creates
-- the public-read Storage bucket. Unlike blog suggestions, visitors get NO
-- insert policy here: only owner/editor admins may upload, replace or delete
-- an activity image. Bucket limits (5 MB, image MIME types) are enforced by
-- Storage itself, not just the admin form.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'business-images', 'business-images', true, 5242880,
  array['image/jpeg','image/png','image/webp','image/gif','image/avif']
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

-- Anyone may view a published activity image (public bucket).
drop policy if exists business_images_public_read on storage.objects;
create policy business_images_public_read on storage.objects
  for select to public
  using (bucket_id = 'business-images');

-- Admins (owner/editor) only: upload, replace and delete. No anon policy.
drop policy if exists business_images_admin_insert on storage.objects;
create policy business_images_admin_insert on storage.objects
  for insert to authenticated
  with check (
    bucket_id = 'business-images'
    and public.has_role(array['owner','editor'])
  );
drop policy if exists business_images_admin_update on storage.objects;
create policy business_images_admin_update on storage.objects
  for update to authenticated
  using (bucket_id = 'business-images' and public.has_role(array['owner','editor']))
  with check (bucket_id = 'business-images' and public.has_role(array['owner','editor']));
drop policy if exists business_images_admin_delete on storage.objects;
create policy business_images_admin_delete on storage.objects
  for delete to authenticated
  using (bucket_id = 'business-images' and public.has_role(array['owner','editor']));

notify pgrst, 'reload schema';
