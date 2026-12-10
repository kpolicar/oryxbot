#!/usr/bin/env python3
"""Make an archived site easy to find for search engines and AI agents without
changing how it looks.

usage: seo_patch.py <site dir> <oryxbot|railrip|inkybot> [noscript fragment.html]

Writes robots.txt (crawlers welcome, sitemap), sitemap.xml and llms.txt, and adds
to index.html (idempotent): a canonical link and Open Graph/Twitter tags where
missing, JSON-LD structured data and, for single-page apps, a <noscript> copy of
the rendered page (made with prerender_text.py) for clients that don't run
JavaScript. None of it is visible to visitors with JavaScript.
"""
import html
import json
import os
import re
import sys

LASTMOD = '2026-12-10'
SITES = {
    'oryxbot': {
        'name': 'OryxBot',
        'url': 'https://oryxbot.kpolicar.com/',
        'github': 'https://github.com/kpolicar/oryxbot',
        'category': 'GameApplication',
        'os': 'Windows',
        'paths': ['/', '/pilot', '/marketplace', '/docs'],
        'image': '/og-image.png',
        'llms': """# OryxBot

> OryxBot was a scripting platform and autonomous navigation bot for the MMORPG Albion Online. It was discontinued in 2026; this is an archived copy of its landing page (formerly oryxbot.com). Downloads, accounts and subscriptions are no longer available.

OryxBot ran off-box: it read the game's network packets on a separate machine or VM and moved the cursor over VNC, so nothing was injected into the game client. Users could run community scripts from a marketplace or write their own logic with a Python SDK. OryxBot Pilot was the standalone navigation product: pick a destination and it routes the character across the Royal Continents, avoiding dangerous zones and obstacles.

## Pages

- [Home](https://oryxbot.kpolicar.com/): platform overview, marketplace, Pilot, architecture
- [Pilot](https://oryxbot.kpolicar.com/pilot): autonomous navigation product page
- [Marketplace](https://oryxbot.kpolicar.com/marketplace): community scripts
- [Docs](https://oryxbot.kpolicar.com/docs): developer documentation

## Source

- [Source code on GitHub](https://github.com/kpolicar/oryxbot): bot, game-data extractors and this website

## Related

- [RailRip](https://railrip.kpolicar.com/): anticheat-bypass-as-a-service built on the same off-box approach
- [Inkybot](https://inkybot.kpolicar.com/): Dofus maging bot by the same author
""",
    },
    'railrip': {
        'name': 'RailRip',
        'url': 'https://railrip.kpolicar.com/',
        'github': 'https://github.com/kpolicar/railrip-web',
        'category': 'DeveloperApplication',
        'os': 'Linux, Windows',
        'paths': ['/', '/docs', '/tos', '/privacy', '/ru', '/ru/docs', '/ru/tos', '/ru/privacy'],
        'image': '/og-image.png',
        'llms': """# RailRip

> RailRip was an "anticheat bypass as a service" API for building game bots and automation that run server-side, outside the player's machine. It was discontinued in 2026; this is an archived copy of its landing page (formerly railrip.com). Downloads, accounts and subscriptions are no longer available.

The end user's machine runs only the game, a TightVNC server and a VPN tunnel; RailRip's cloud reroutes the game traffic, sniffs packets, and sends mouse and keyboard input back over VNC, so no DLLs are injected and no kernel drivers are needed. The approach is based on the diploma thesis "Exploiting third-party software to bypass anti-cheat detection systems through network-driven development" (Poličar, University of Primorska, 2022).

## Pages

- [Home](https://railrip.kpolicar.com/): how it works, use cases, pricing, case studies
- [Docs](https://railrip.kpolicar.com/docs): API documentation
- [Home (Russian)](https://railrip.kpolicar.com/ru)

## Source

- [Source code on GitHub](https://github.com/kpolicar/railrip-web)

## Related

- [OryxBot](https://oryxbot.kpolicar.com/): Albion Online bot, a RailRip case study
- [Inkybot](https://inkybot.kpolicar.com/): Dofus maging bot, a RailRip case study
""",
    },
    'inkybot': {
        'name': 'Inkybot',
        'url': 'https://inkybot.kpolicar.com/',
        'github': 'https://github.com/kpolicar/inkybot',
        'category': 'GameApplication',
        'os': 'Windows',
        'paths': ['/', '/fr/'],
        'image': '/og-image.png',
        'llms': """# Inkybot

> Inkybot was a Windows bot that automated rune "maging" (re-rolling item stats) in the MMORPG Dofus. It ran from 2020 to 2026 and was discontinued; this is an archived copy of its homepage (formerly inkybot.me), in English and French. Downloads, accounts and subscriptions are no longer available.

Inkybot read the game window with OCR and simulated mouse and keyboard input, without touching the game client's memory or network traffic. Players configured the stats they wanted on an item and Inkybot applied runes until it reached them, with statistics, notifications and custom maging scripts.

## Pages

- [Home (English)](https://inkybot.kpolicar.com/)
- [Home (French)](https://inkybot.kpolicar.com/fr/)

## Source

- [Source code on GitHub](https://github.com/kpolicar/inkybot): the Windows client
- [Website and backend on GitHub](https://github.com/kpolicar/inkybot-web)

## Related

- [OryxBot](https://oryxbot.kpolicar.com/): Albion Online bot by the same author
- [RailRip](https://railrip.kpolicar.com/): anticheat-bypass-as-a-service by the same author
""",
    },
}

site_dir, key = sys.argv[1:3]
noscript = open(sys.argv[3], encoding='utf-8').read() if len(sys.argv) > 3 else ''
c = SITES[key]
base = c['url'].rstrip('/')

with open(os.path.join(site_dir, 'robots.txt'), 'w') as f:
    f.write('User-agent: *\nContent-Signal: search=yes, ai-input=yes\nAllow: /\n\n'
            f'Sitemap: {base}/sitemap.xml\n')
with open(os.path.join(site_dir, 'sitemap.xml'), 'w') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + ''.join(f'  <url><loc>{base}{p}</loc><lastmod>{LASTMOD}</lastmod></url>\n' for p in c['paths'])
            + '</urlset>\n')
with open(os.path.join(site_dir, 'llms.txt'), 'w') as f:
    f.write(c['llms'])


def patch(path, canonical):
    s = open(path, encoding='utf-8').read()
    o = s
    desc_m = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = html.unescape(desc_m.group(1)) if desc_m else ''
    title = html.unescape(re.search(r'<title>\s*(.*?)\s*</title>', s, re.S).group(1))
    head = []
    if 'rel="canonical"' not in s:
        head.append(f'<link rel="canonical" href="{canonical}" />')
    s = re.sub(r'<meta (property|name)="og:url" content="[^"]*"', f'<meta property="og:url" content="{canonical}"', s)
    for prop, val in (('og:title', title), ('og:description', desc), ('og:type', 'website'),
                      ('og:url', canonical), ('og:site_name', c['name'])):
        if f'"{prop}"' not in s and val:
            head.append(f'<meta property="{prop}" content="{html.escape(val)}" />')
    if c.get('image'):
        # Link-preview image (the same logo banners as on LinkedIn); replaces any older one.
        img = base + c['image']
        s = re.sub(r'\s*<meta (property|name)="(og:image|twitter:image)" content="[^"]*" ?/?>', '', s)
        head.append(f'<meta property="og:image" content="{img}" />')
        head.append(f'<meta name="twitter:image" content="{img}" />')
    if 'name="twitter:card"' not in s:
        head.append('<meta name="twitter:card" content="summary" />')
    ld = {
        '@context': 'https://schema.org', '@type': 'SoftwareApplication',
        'name': c['name'], 'url': c['url'], 'description': desc,
        'applicationCategory': c['category'], 'operatingSystem': c['os'],
        'sameAs': [c['github']],
        'author': {'@type': 'Person', 'name': 'kpolicar', 'url': 'https://github.com/kpolicar'},
    }
    s = re.sub(r'\s*<script type="application/ld\+json" id="archive-ld">.*?</script>', '', s, flags=re.S)
    head.append(f'<script type="application/ld+json" id="archive-ld">{json.dumps(ld, ensure_ascii=False)}</script>')
    s = s.replace('</head>', '    ' + '\n    '.join(head) + '\n  </head>', 1)
    if noscript:
        clean = re.sub(r'<p>(?:Marker ?)+</p>\n?', '', noscript)
        s = re.sub(r'\s*<!-- static-content -->.*?<!-- /static-content -->', '', s, flags=re.S)
        s = s.replace('<div id="root"></div>',
                      '<div id="root"></div>\n    <!-- static-content -->'
                      f'<noscript>{clean}</noscript><!-- /static-content -->', 1)
    if s != o:
        open(path, 'w', encoding='utf-8').write(s)
    print('patched', path)


if key == 'inkybot':
    patch(os.path.join(site_dir, 'index.html'), c['url'])
    patch(os.path.join(site_dir, 'fr', 'index.html'), c['url'] + 'fr/')
else:
    patch(os.path.join(site_dir, 'index.html'), c['url'])
