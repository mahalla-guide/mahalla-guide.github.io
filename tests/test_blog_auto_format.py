import pathlib,sys
root=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'scripts'))
from build_blog import render_body
form=(root/'scripts/blog_suggest.html').read_text(encoding='utf-8')
admin=(root/'admin/admin.js').read_text(encoding='utf-8')
assert 'data-fmt' not in form and '## عنوان' not in form
assert 'اكتب نص المقال هنا' in form and 'autoFormatHtml' in form
assert 'blogAutoFormatHtml' in admin and 'blog-body-preview' in (root/'admin/index.html').read_text(encoding='utf-8')
body='''بقلم: المهندس طه عوض\n\nمقدمة طويلة توضح الفكرة وتشرح الموضوع للقارئ بشكل كافٍ وواضح تماماً هنا.\n\nالمناصب التى تولاها\n\nرئيسا لجمعية الإصلاح الريفى وجمعية تنمية المجتمع وأمين عام الإتحاد الإشتراكى.\n\n> "الضعيف عندى عزيز حتي أحصل على حقه"\n\nالأبناء\n\n1. المرحوم الدكتور محمد\n2. الأستاذ إيهاب\n- الاولى حرم لطفى\n\nالمواليد: 1900\nالمؤهل: الأبتدائية القديمه'''
h=render_body(body)
for needle in ['<strong>بقلم:</strong> المهندس طه عوض','<h2>المناصب التى تولاها</h2>','<blockquote>','<h2>الأبناء</h2>','<li>المرحوم الدكتور محمد</li>','<strong>المواليد:</strong> 1900']:
    assert needle in h,(needle,h)
assert '##' not in h and '&gt;' not in h
# wording preserved
for w in ['رئيسا لجمعية الإصلاح الريفى','الضعيف عندى عزيز','الأبتدائية القديمه']:
    assert w in h
print('blog auto format ok')
