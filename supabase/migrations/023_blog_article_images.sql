-- 023: optional cover image for blog articles and public suggestions.
-- Images live in a public Supabase Storage bucket; the row stores only its
-- public URL. Bucket limits (5 MB, image MIME types only) are enforced by
-- Storage itself, not just by the browser forms.
alter table public.blog_posts
  add column if not exists image_url text
  check (image_url is null or (length(image_url) <= 1000 and image_url ~ '^https://[^[:space:]''"<>]+$'));
alter table public.blog_suggestions
  add column if not exists image_url text
  check (image_url is null or (length(image_url) <= 1000 and image_url ~ '^https://[^[:space:]''"<>]+$'));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'blog-images', 'blog-images', true, 5242880,
  array['image/jpeg','image/png','image/webp','image/gif','image/avif']
)
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

-- Anyone may view a published article image (public bucket).
drop policy if exists blog_images_public_read on storage.objects;
create policy blog_images_public_read on storage.objects
  for select to public
  using (bucket_id = 'blog-images');

-- Visitors may upload only into suggestions/ (their image is reviewed with
-- the suggestion before anything is published); they cannot update/delete.
drop policy if exists blog_images_suggestion_insert on storage.objects;
create policy blog_images_suggestion_insert on storage.objects
  for insert to anon, authenticated
  with check (bucket_id = 'blog-images' and name like 'suggestions/%');

-- Admins (owner/editor) upload article covers and manage the bucket.
drop policy if exists blog_images_admin_insert on storage.objects;
create policy blog_images_admin_insert on storage.objects
  for insert to authenticated
  with check (
    bucket_id = 'blog-images' and name like 'articles/%'
    and public.has_role(array['owner','editor'])
  );
drop policy if exists blog_images_admin_update on storage.objects;
create policy blog_images_admin_update on storage.objects
  for update to authenticated
  using (bucket_id = 'blog-images' and public.has_role(array['owner','editor']))
  with check (bucket_id = 'blog-images' and public.has_role(array['owner','editor']));
drop policy if exists blog_images_admin_delete on storage.objects;
create policy blog_images_admin_delete on storage.objects
  for delete to authenticated
  using (bucket_id = 'blog-images' and public.has_role(array['owner','editor']));

notify pgrst, 'reload schema';
