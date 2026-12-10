#!/usr/bin/env python3
"""Turn the rendered DOM of a single-page app into plain semantic HTML (headings,
paragraphs, lists, links) for a <noscript> block, so crawlers and AI agents that
don't run JavaScript still get the page's content.

usage: prerender_text.py <rendered dom.html> <out fragment.html> [site origin]
Get the rendered DOM with headless Chrome:
  chrome --headless=new --virtual-time-budget=15000 --dump-dom https://site/ > dom.html
"""
import html
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin

src, out = sys.argv[1:3]
origin = sys.argv[3] if len(sys.argv) > 3 else ''

BLOCK = {'p', 'div', 'section', 'article', 'header', 'footer', 'main', 'nav', 'aside', 'pre',
         'blockquote', 'td', 'th', 'tr', 'table', 'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'figure',
         'figcaption', 'form', 'label', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'br', 'hr'}
SKIP = {'script', 'style', 'svg', 'noscript', 'template', 'canvas', 'video', 'audio', 'iframe'}
VOID = {'br', 'hr', 'img', 'input', 'meta', 'link', 'source', 'area', 'col', 'wbr', 'embed', 'track'}


class Walker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0          # depth inside #root (0 = outside)
        self.stack = []         # open tags inside #root
        self.skip = 0
        self.buf = []
        self.blocks = []        # (kind, text)
        self.links = []         # (href, text)
        self.a_stack = []

    def kind(self):
        for t in reversed(self.stack):
            if t in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
                return t
            if t == 'li':
                return 'li'
            if t == 'pre':
                return 'pre'
        return 'p'

    def flush(self):
        text = re.sub(r'\s+', ' ', ''.join(self.buf)).strip()
        self.buf = []
        if text:
            self.blocks.append((self.kind(), text))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if not self.depth:
            if a.get('id') == 'root':
                self.depth = 1
                self.stack = [tag]
            return
        if tag in VOID:
            if tag in BLOCK:
                self.flush()
            elif tag == 'img' and a.get('alt'):
                self.buf.append(' ' + a['alt'] + ' ')
            return
        self.stack.append(tag)
        if tag in SKIP:
            self.skip += 1
        if tag in BLOCK:
            self.flush()
        if tag == 'a':
            self.a_stack.append([a.get('href') or '', []])
        if tag in ('a', 'button'):
            self.buf.append(' ')

    def handle_endtag(self, tag):
        if not self.depth or tag in VOID:
            return
        if tag in BLOCK:
            self.flush()
        if tag in ('a', 'button'):
            self.buf.append(' ')
        if tag == 'a' and self.a_stack:
            href, parts = self.a_stack.pop()
            text = re.sub(r'\s+', ' ', ''.join(parts)).strip()
            if href and not href.startswith(('#', 'javascript:')) and text:
                self.links.append((urljoin(origin + '/', href) if origin else href, text))
        if tag in SKIP and self.skip:
            self.skip -= 1
        # pop to the matching tag
        while self.stack:
            t = self.stack.pop()
            if t == tag:
                break
        if not self.stack:          # closed #root itself
            self.flush()
            self.depth = 0

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.buf.append(data)
            for a in self.a_stack:
                a[1].append(data)


w = Walker()
w.feed(open(src, encoding='utf-8').read())
w.flush()

parts, prev, in_list = [], None, False
for kind, text in w.blocks:
    if (kind, text) == prev:
        continue
    prev = (kind, text)
    if kind == 'li' and not in_list:
        parts.append('<ul>'); in_list = True
    if kind != 'li' and in_list:
        parts.append('</ul>'); in_list = False
    tag = {'pre': 'pre', 'li': 'li'}.get(kind, kind)
    parts.append(f'<{tag}>{html.escape(text, quote=False)}</{tag}>')
if in_list:
    parts.append('</ul>')

seen, links = set(), []
for href, text in w.links:
    if href in seen:
        continue
    seen.add(href)
    links.append(f'<li><a href="{html.escape(href)}">{html.escape(text, quote=False)}</a></li>')
if links:
    parts.append('<h2>Links</h2><ul>' + ''.join(links) + '</ul>')

frag = '<main>' + '\n'.join(parts) + '</main>'
open(out, 'w', encoding='utf-8').write(frag)
print(f'{out}: {len(w.blocks)} blocks, {len(links)} links, {len(frag)} bytes')
