#!/usr/bin/env python3
"""Download a Google Fonts (or other) stylesheet plus the font files it references,
so a site can serve them itself.

usage: selfhost_fonts.py <css url> <site root> <css path in site> <font dir in site>
e.g.   selfhost_fonts.py 'https://fonts.googleapis.com/css2?family=Inter:wght@400;700' dist fonts/fonts.css fonts
Font URLs in the stylesheet are rewritten to root-relative paths (/fonts/...).
"""
import os
import re
import sys
import urllib.parse
import urllib.request

# A current Chrome UA makes Google Fonts serve woff2 with unicode-range subsets.
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

css_url, root, css_rel, font_rel = sys.argv[1:5]


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


css = get(css_url).decode('utf-8')
seen = {}


def localize(m):
    raw = m.group(1).strip('\'"')
    if raw.startswith('data:'):
        return m.group(0)
    absolute = urllib.parse.urljoin(css_url, raw)
    clean = absolute.split('?')[0].split('#')[0]
    suffix = raw[len(raw.split('?')[0].split('#')[0]):]  # keep ?#iefix etc.
    if clean not in seen:
        parts = urllib.parse.urlparse(clean).path.strip('/').split('/')
        # Google: /s/<family>/<version>/<file>; others: just the file name.
        name = f'{parts[1]}-{parts[-1]}' if parts[0] == 's' and len(parts) >= 4 else parts[-1]
        dest = os.path.join(root, font_rel, name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not os.path.exists(dest):
            with open(dest, 'wb') as f:
                f.write(get(clean))
        seen[clean] = '/' + '/'.join([font_rel.strip('/'), name])
    return f'url({seen[clean]}{suffix})'


css = re.sub(r'url\(([^)]+)\)', localize, css)
out = os.path.join(root, css_rel)
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, 'w', encoding='utf-8') as f:
    f.write(css)
print(f'{css_rel}: {len(seen)} font files')
