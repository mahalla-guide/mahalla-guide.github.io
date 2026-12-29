import pathlib
root=pathlib.Path(__file__).resolve().parent.parent
form=(root/'scripts/blog_suggest.html').read_text(encoding='utf-8')
admin=(root/'admin/admin.js').read_text(encoding='utf-8')
css=(root/'assets/css/style.css').read_text(encoding='utf-8')
mig=(root/'supabase/migrations/020_blog_author_choice.sql').read_text(encoding='utf-8')
for needle in ['data-fmt="h2"','data-fmt="bold"','data-fmt="list"','suggest-preview',
               'name="show_author" value="yes"','name="show_author" value="no"',
               'show_author:show','إظهار اسم الناشر']:
    assert needle in form, needle
assert 'input,select,textarea' in css
for needle in ['suggestionAuthorChoice','suggestionCleanBody','suggestionExcerpt',
               'إظهار اسم الناشر: <strong>','**بقلم:**','author_name']:
    assert needle in admin, needle
assert 'show_author boolean not null default false' in mig
assert 'author_name' in mig
print('blog suggest format/author ok')
