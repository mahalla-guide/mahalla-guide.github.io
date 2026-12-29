import pathlib
root=pathlib.Path(__file__).resolve().parents[1]
sql=(root/'supabase/migrations/022_blog_suggestion_notifications.sql').read_text()
ts=(root/'supabase/functions/process-queue/index.ts').read_text()
# same queue/worker/inbox as activity requests
assert 'admin_blog_suggestion' in sql and 'admin_blog_suggestion' in ts
assert 'enqueue_notification_row' in sql
assert "app_private_value('notify_to')" in sql
assert 'info@daleelelmahalla.com' in sql
assert 'after insert on public.blog_suggestions' in sql
assert "'blog:'||new.id" in sql
# notification failure must not block the suggestion
assert 'exception when others' in sql
# worker builds the admin email with review link, no submitter email needed
assert 'buildBlogSuggestion' in ts and 'getSuggestion' in ts
assert 'اقتراح مقال جديد' in ts and '#/blog' in ts
print('blog suggestion notifications OK')
