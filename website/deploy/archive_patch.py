#!/usr/bin/env python3
"""Make a built single-page site self-contained and mark it as archived.

usage: archive_patch.py <site dir> <product name> <github url>

Idempotent. Visible change: the "discontinued" banner (with a GitHub link) at the
bottom of the viewport, plus an invisible spacer so it never covers the footer.
Everything else keeps the page looking the same while removing third-party calls:
  - Google Analytics snippet removed
  - Google Fonts / Font Awesome CDN links -> self-hosted copies (/fonts/fonts.css,
    /vendor/font-awesome/...), downloaded once with selfhost_fonts.py
  - Clerk publishable keys and the RailRip demo API -> https://0.0.0.0:0, an address
    browsers refuse to contact, so those features fail exactly as they already did
    (no network request leaves the browser)
"""
import base64
import glob
import os
import re
import sys

site, name, github = sys.argv[1:4]
DEAD = '0.0.0.0:0'

STYLE = ('left:0;right:0;bottom:0;z-index:2147483000;background:#111827;color:#f9fafb;'
         'text-align:center;font:600 14px/1.4 system-ui,sans-serif;padding:10px 16px')
TEXT = (f'{name} has been discontinued. This is an archived copy of the homepage: '
        'downloads, accounts and subscriptions are no longer available. '
        f'<a href="{github}" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">'
        'Source code on GitHub</a>')
BANNER = f'<div id="archive-banner" style="position:fixed;{STYLE}">{TEXT}</div>'
SPACER = f'<div id="archive-banner-spacer" aria-hidden="true" style="position:static;visibility:hidden;{STYLE}">{TEXT}</div>'


def patch_html(path):
    s = open(path, encoding='utf-8').read()
    o = s
    # Google Analytics (gtag.js) snippet.
    s = re.sub(r'[ \t]*<!--[^>]*Google tag[^>]*-->\s*', '', s)
    s = re.sub(r'[ \t]*<script[^>]*googletagmanager\.com[^>]*>\s*</script>\s*', '', s)
    s = re.sub(r'[ \t]*<script>\s*window\.dataLayer.*?</script>\s*', '', s, flags=re.S)
    # Preconnects to font CDNs are pointless now.
    s = re.sub(r'[ \t]*<link rel="preconnect" href="https://fonts\.(googleapis|gstatic)\.com"[^>]*>\s*', '', s)
    # Self-hosted fonts and icons.
    s = re.sub(r'href="https://fonts\.googleapis\.com/[^"]+"', 'href="/fonts/fonts.css"', s)
    s = re.sub(r'href="https://cdnjs\.cloudflare\.com/ajax/libs/font-awesome/([0-9.]+)/css/all\.min\.css"',
               r'href="/vendor/font-awesome/\1/css/all.min.css"', s)
    # Banner (replace an older one if present) + spacer at the end of <body>.
    s = re.sub(r'\s*<div id="archive-banner(-spacer)?"[^>]*>.*?</div>', '', s, flags=re.S)
    s = re.sub(r'(<body\b[^>]*>)', r'\1\n    ' + BANNER.replace('\\', '\\\\'), s, count=1)
    s = s.replace('</body>', f'  {SPACER}\n  </body>', 1)
    if s != o:
        open(path, 'w', encoding='utf-8').write(s)
        print('patched', os.path.relpath(path, site))


def patch_js(path):
    s = open(path, encoding='utf-8').read()
    o = s
    dead_key = 'pk_live_' + base64.b64encode(f'{DEAD}$'.encode()).decode()
    s = re.sub(r'pk_live_[A-Za-z0-9+/=]+', dead_key, s)
    s = s.replace('"https://demo.railrip.com"', f'"https://{DEAD}"')
    if s != o:
        open(path, 'w', encoding='utf-8').write(s)
        print('patched', os.path.relpath(path, site))


for f in glob.glob(os.path.join(site, '*.html')):
    patch_html(f)
for f in glob.glob(os.path.join(site, 'assets', '*.js')):
    patch_js(f)
