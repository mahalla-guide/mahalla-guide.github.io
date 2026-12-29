import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","scripts"))
import build_blog
p={"slug":"x-y","title":"عنوان & اختبار"}
h=build_blog.share_html(p)
for needle in ["شارك المقال","wa.me","facebook.com/sharer","twitter.com/intent","t.me/share","linkedin.com/sharing","نسخ الرابط","https://www.daleelelmahalla.com/blog/x-y/"]:
 assert needle in h,needle
assert "%26" in h  # title encoded
print("ok")
