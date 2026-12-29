-- 020: publisher-name choice on suggestions + author byline on posts.
alter table public.blog_suggestions
  add column if not exists show_author boolean not null default false;
alter table public.blog_posts
  add column if not exists author_name text;
notify pgrst,'reload schema';
