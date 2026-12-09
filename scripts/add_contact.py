# -*- coding: utf-8 -*-
"""Post-build step: adds the official contact email block to every page footer,
the home "about" section, the add-business aside, and JSON-LD on the home page.
Idempotent (marker: data-contact). Run after the build_*.py scripts:
    python3 scripts/add_contact.py
"""
import glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMAIL = "info@daleelelmahalla.com"
SITE = "https://www.daleelelmahalla.com"
ICON = ('<svg class="contact-ico" aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>')

def block(variant=""):
    cls = "contact" + (" " + variant if variant else "")
    return (f'<div class="{cls}" data-contact><span class="contact-cap">للتواصل والاستفسارات</span>'
            f'<a class="contact-mail" href="mailto:{EMAIL}">{ICON}<span dir="ltr">{EMAIL}</span></a>'
            f'<button type="button" class="contact-copy" data-copy="{EMAIL}" aria-label="نسخ البريد الإلكتروني">نسخ</button>'
            f'<span class="contact-msg" role="status" aria-live="polite"></span></div>')

def patch(path, fn):
    s = open(path, encoding="utf-8").read()
    if "data-contact" in s:
        return False
    t = fn(s)
    if t != s:
        open(path, "w", encoding="utf-8").write(t)
        return True
    return False

def footer(s):
    # place before the bottom bar if present, else before the footer's closing tags
    if '<div class="base">' in s:
        return s.replace('<div class="base">', block() + '\n<div class="base">', 1)
    return s.replace("</div></footer>", block() + "</div></footer>", 1)

def home(s):
    s = footer(s)
    # about section
    s = re.sub(r'(<section class="sec" id="about">.*?)(</div></section>)',
               lambda m: m.group(1) + block("contact--inline") + "\n" + m.group(2), s, count=1, flags=re.S)
    # JSON-LD
    org = ('"publisher": {"@type": "Organization", "name": "دليل المحلة الكبرى", "url": "%s/", "email": "%s", '
           '"contactPoint": {"@type": "ContactPoint", "email": "%s", "contactType": "customer support", '
           '"availableLanguage": "ar"}}, ' % (SITE, EMAIL, EMAIL))
    s = s.replace('"inLanguage": "ar", ', '"inLanguage": "ar", ' + org, 1)
    return s

def addpage(s):
    s = footer(s)
    return s.replace("</ul></aside>", "</ul>" + block("contact--inline") + "</aside>", 1)

n = 0
for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
    rel = os.path.relpath(p, ROOT)
    if rel == "404.html" or "<footer" not in open(p, encoding="utf-8").read():
        continue
    fn = home if rel == "index.html" else addpage if rel == os.path.join("add", "index.html") else footer
    n += patch(p, fn)
print("pages patched:", n)
