# -*- coding: utf-8 -*-
"""Apply only the official branding to existing/generated HTML and manifest.
Usage: python3 scripts/brand_identity.py --root PATH
"""
import argparse
import json
import re
from pathlib import Path, PurePosixPath

THEME = '#104638'
NAME = 'دليل المحلة الكبرى'
ALT = 'شعار ' + NAME
SITE = 'https://www.daleelelmahalla.com/'
IMAGES = 'assets/images/'


def mark(prefix, size, alt=ALT):
    return (f'<img class="brand-mark" src="{prefix}{IMAGES}logo-mark.webp" '
            f'width="{size}" height="{size}" alt="{alt}">')


def brand_html(content, rel):
    prefix = '../' * (len(PurePosixPath(rel).parts) - 1)
    desktop = (f'<img class="brand-desktop" src="{prefix}{IMAGES}logo-header.webp" '
               f'width="188" height="44" alt="{ALT}">')
    anchor = re.compile(r'<a class="logo" href="([^"]+)">(.*?)</a>', re.S)

    def replace_anchor(match):
        href, old = match.groups()
        if href.startswith('#'):
            if not old.startswith('<svg'):
                return match.group()
            # Dashboard brand homes to the existing overview, not a new route.
            return (f'<a class="logo brand-logo" href="{href}">'
                    + re.sub(r'^<svg\b.*?</svg>', mark(prefix, 30), old, count=1, flags=re.S))
        if old != NAME and not old.startswith('<svg'):
            return match.group()
        return (f'<a class="logo brand-logo" href="{href}" aria-label="{ALT}، الصفحة الرئيسية">'
                + desktop + mark(prefix, 44) + f'<span class="brand-title">{NAME}'
                  '<small lang="en" dir="ltr">MAHALLA EL-KUBRA GUIDE</small></span></a>')

    content = anchor.sub(replace_anchor, content)
    # Upgrade the compact-only header when applying over a previous brand pass.
    content = re.sub(r'(<a class="logo brand-logo"[^>]*aria-label="[^"]+">)(?=<img class="brand-mark")',
                     lambda m: m[1] + desktop, content)

    content = re.sub(r'(<div class="login-brand">)<svg\b.*?</svg>',
                     lambda m: m[1] + mark(prefix, 34), content, count=1, flags=re.S)
    # Keep the existing footer heading, links, and copyright in place.
    def footer(m):
        text = m[0]
        if 'class="brand-footer"' in text:
            return text
        logo = mark(prefix, 28, '')
        for start in (f'<h3>{NAME}', f'<p>{NAME}'):
            if start in text:
                tag, label = start.split('>', 1)
                return text.replace(start, tag + ' class="brand-footer">' + logo + label, 1)
        m2 = re.search(r'<span>© \d{4} ' + re.escape(NAME), text)
        if m2:
            return text[:m2.start()] + '<span class="brand-footer">' + logo + text[m2.start()+len('<span>'):]
        return text
    content = re.sub(r'<footer\b.*?</footer>', footer, content, flags=re.S)
    if 'content="noai' not in content:
        content = content.replace('</head>', '<meta name="robots" content="noai, noimageai">\n</head>', 1)
    if not re.search(r'<meta name="theme-color"', content):
        content = content.replace('</head>', f'<meta name="theme-color" content="{THEME}">\n</head>', 1)
    else:
        content = re.sub(r'(<meta name="theme-color" content=")[^"]+', r'\g<1>' + THEME, content, count=1)
    if 'favicon-32.png' not in content:
        links = '\n'.join(f'<link rel="{rel}" {attrs}href="{prefix}{IMAGES}{file}">' for rel, attrs, file in (
            ('icon', 'sizes="16x16" type="image/png" ', 'favicon-16.png'),
            ('icon', 'sizes="32x32" type="image/png" ', 'favicon-32.png'),
            ('apple-touch-icon', 'sizes="180x180" ', 'apple-touch-icon.png'),
        ))
        content = content.replace('</head>', links + '\n</head>', 1)
    if 'property="og:image"' in content and 'property="og:image:alt"' not in content:
        content = re.sub(r'(<meta property="og:image"[^>]*>)', rf'\1\n<meta property="og:image:alt" content="{ALT}">', content, count=1)
    if rel == 'index.html':
        def schema(m):
            ld = json.loads(m[2])
            publisher = ld.setdefault('publisher', {'@type': 'Organization', 'name': NAME, 'url': SITE})
            publisher['logo'] = SITE + IMAGES + 'logo-icon.png'
            return m[1] + json.dumps(ld, ensure_ascii=False) + m[3]
        content = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', schema, content, count=1, flags=re.S)
    return content


def brand_manifest(manifest):
    manifest['theme_color'] = THEME
    manifest['icons'] = [{'src': f'{IMAGES}icon-{size}.png', 'sizes': f'{size}x{size}',
                          'type': 'image/png', 'purpose': 'any'} for size in (192, 512)]
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    touched = 0
    for file in sorted(root.rglob('*.html')):
        rel = file.relative_to(root)
        if not (rel == Path('404.html') or file.name == 'index.html') or any(
                part.startswith('.') or part in {'assets', 'scripts', 'tests', 'data', 'docs', 'supabase'}
                for part in rel.parts[:-1]):
            continue
        old = file.read_text(encoding='utf-8')
        new = brand_html(old, rel.as_posix())
        if new != old:
            file.write_text(new, encoding='utf-8')
            touched += 1
    file = root / 'manifest.json'
    if file.is_file():
        old = file.read_text(encoding='utf-8')
        new = json.dumps(brand_manifest(json.loads(old)), indent=2, ensure_ascii=False)
        if old.endswith('\n'):
            new += '\n'
        if old != new:
            file.write_text(new, encoding='utf-8')
    print(f'Branding updated {touched} HTML paths')


if __name__ == '__main__':
    main()
