import os,sys,urllib.parse
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","scripts"))
import build_blog
p={"slug":"x-y","title":"عنوان & اختبار",
   "excerpt":"سطر أول قصير عن المقال. سطر ثانٍ يشرح الفائدة. سطر ثالث لا يظهر في الكابشن."}
h=build_blog.share_html(p)
for needle in ["شارك المقال","wa.me","facebook.com/sharer","twitter.com/intent","t.me/share","linkedin.com/sharing","نسخ الكابشن والرابط","https://www.daleelelmahalla.com/blog/x-y/"]:
 assert needle in h,needle
assert "%26" in h  # title encoded
caption=build_blog.share_caption(p)
lines=caption.splitlines()
assert lines[0]=="«عنوان & اختبار»",lines
assert "📝 مقال جديد | دليل المحلة الكبرى" not in caption,lines
assert "سطر أول قصير عن المقال." in lines and "سطر ثانٍ يشرح الفائدة." in lines,lines
assert "سطر ثالث" not in caption  # a few short lines only
assert lines[-2]=="👇 اقرأ المقال كاملاً من هنا:" and lines[-1]=="https://www.daleelelmahalla.com/blog/x-y/",lines
# Prefilled text reaches WhatsApp decoded, link included.
assert urllib.parse.quote(caption,safe="") in h
assert "📝 مقال جديد | دليل المحلة الكبرى" not in urllib.parse.unquote(h)
# Long excerpt is trimmed, caption stays short.
long=build_blog.share_caption({"slug":"x","title":"t","excerpt":"كلمة "*80})
assert len(long)<420 and "…" in long,long
# Caption is passed to Facebook (quote) and LinkedIn (summary), and the
# native share button carries text+url for the OS share sheet.
assert "quote="+urllib.parse.quote(caption.rsplit("\n",1)[0],safe="") in h
assert "summary="+urllib.parse.quote(caption.rsplit("\n",1)[0],safe="") in h
assert "مشاركة الآن" in h and "navigator.share" in h
assert 'data-url="https://www.daleelelmahalla.com/blog/x-y/"' in h
print("ok")
