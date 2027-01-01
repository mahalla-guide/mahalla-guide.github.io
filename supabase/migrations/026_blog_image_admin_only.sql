-- 026: article image is admin-only (Yusuf, 2027-01-01).
-- Visitors can no longer upload an image with a blog suggestion;
-- admins keep uploading covers into articles/ (blog_images_admin_insert).
drop policy if exists blog_images_suggestion_insert on storage.objects;
notify pgrst, 'reload schema';
