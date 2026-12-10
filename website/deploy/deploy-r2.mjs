#!/usr/bin/env node
// Upload a folder to a Cloudflare R2 bucket (or download a bucket to a folder).
// No dependencies; needs Node 18+.
//
//   node deploy-r2.mjs upload   <bucket> <dir> [--delete] [--changed]
//        --delete   removes objects that are not in <dir>
//        --changed  skips files whose content (MD5) already matches the bucket
//   node deploy-r2.mjs download <bucket> <dir> [--from https://site]  # --from fetches files via the public site (no API rate limit)
//   node deploy-r2.mjs list     <bucket>
//
// Auth: CLOUDFLARE_API_TOKEN (needs "R2 Storage: Edit"), or the OAuth token
// that `npx wrangler login` stores locally. Account: CLOUDFLARE_ACCOUNT_ID, or the
// only account the token can see.

import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';

const API = 'https://api.cloudflare.com/client/v4';
const CONCURRENCY = Number(process.env.R2_CONCURRENCY || 16);
// Cloudflare's API allows ~1200 requests per 5 minutes per user; stay under it.
const MAX_PER_SEC = Number(process.env.R2_RPS || 3.5);
let nextSlot = 0;
async function throttle() {
  const now = Date.now();
  const at = Math.max(now, nextSlot);
  nextSlot = at + 1000 / MAX_PER_SEC;
  if (at > now) await new Promise((s) => setTimeout(s, at - now));
}

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.htm': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.map': 'application/json',
  '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml', '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon',
  '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf', '.eot': 'application/vnd.ms-fontobject',
  '.mp4': 'video/mp4', '.webm': 'video/webm', '.mp3': 'audio/mpeg', '.pdf': 'application/pdf',
};
const contentType = (key) => TYPES[path.extname(key).toLowerCase()] || 'application/octet-stream';

function wranglerToken() {
  const dirs = [
    process.env.WRANGLER_HOME,
    path.join(os.homedir(), 'Library/Preferences/.wrangler'),
    path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), '.config'), '.wrangler'),
    path.join(os.homedir(), '.wrangler'),
  ].filter(Boolean);
  for (const d of dirs) {
    const f = path.join(d, 'config', 'default.toml');
    if (!fs.existsSync(f)) continue;
    const t = fs.readFileSync(f, 'utf8');
    const tok = /^oauth_token\s*=\s*"([^"]+)"/m.exec(t);
    const exp = /^expiration_time\s*=\s*"([^"]+)"/m.exec(t);
    if (tok) {
      if (exp && Date.parse(exp[1]) < Date.now() + 60_000) {
        throw new Error('Wrangler login has expired: run `npx wrangler whoami` (refreshes it) or `npx wrangler login`.');
      }
      return tok[1];
    }
  }
  throw new Error('No credentials: set CLOUDFLARE_API_TOKEN or run `npx wrangler login`.');
}

const TOKEN = process.env.CLOUDFLARE_API_TOKEN || wranglerToken();
const auth = { authorization: `Bearer ${TOKEN}` };

async function api(method, p, { body, headers, raw } = {}) {
  for (let attempt = 1; ; attempt++) {
    await throttle();
    const r = await fetch(API + p, { method, headers: { ...auth, ...headers }, body });
    if (r.ok) return raw ? r : r.json();
    if (r.status === 429 && attempt < 10) { console.log('  rate limited, waiting 60s'); await new Promise((s) => setTimeout(s, 60_000)); continue; }
    if (r.status >= 500 && attempt < 6) { await new Promise((s) => setTimeout(s, attempt * 1000)); continue; }
    throw new Error(`${method} ${p} -> ${r.status} ${(await r.text()).slice(0, 300)}`);
  }
}

async function accountId() {
  if (process.env.CLOUDFLARE_ACCOUNT_ID) return process.env.CLOUDFLARE_ACCOUNT_ID;
  const j = await api('GET', '/accounts');
  if (j.result.length !== 1) throw new Error('Set CLOUDFLARE_ACCOUNT_ID: the token sees ' + j.result.length + ' accounts.');
  return j.result[0].id;
}

const enc = (key) => key.split('/').map(encodeURIComponent).join('/');

async function listAll(acct, bucket) {
  const out = []; let cursor = '';
  do {
    const q = new URLSearchParams({ per_page: '1000' }); if (cursor) q.set('cursor', cursor);
    const j = await api('GET', `/accounts/${acct}/r2/buckets/${bucket}/objects?${q}`);
    out.push(...j.result.map((o) => ({ key: o.key, size: o.size, etag: (o.etag || '').replace(/"/g, '') })));
    cursor = j.result_info && j.result_info.is_truncated ? j.result_info.cursor : '';
  } while (cursor);
  return out;
}

function walk(dir, base = dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    if (e.name === '.DS_Store') return [];
    return e.isDirectory() ? walk(p, base) : [path.relative(base, p).split(path.sep).join('/')];
  });
}

async function pool(items, fn) {
  let i = 0, done = 0;
  await Promise.all(Array.from({ length: Math.min(CONCURRENCY, items.length) }, async () => {
    while (i < items.length) {
      const item = items[i++];
      await fn(item);
      if (++done % 250 === 0 || done === items.length) process.stdout.write(`  ${done}/${items.length}\n`);
    }
  }));
}

const [cmd, bucket, dir] = process.argv.slice(2);
if (!cmd || !bucket || (cmd !== 'list' && !dir)) {
  console.error('usage: node deploy-r2.mjs upload|download|list <bucket> [dir] [--delete]');
  process.exit(1);
}
const acct = await accountId();

if (cmd === 'list') {
  for (const o of await listAll(acct, bucket)) console.log(o.size + '\t' + o.key);
} else if (cmd === 'download') {
  const objs = await listAll(acct, bucket);
  console.log(`Downloading ${objs.length} objects from ${bucket} to ${dir}`);
  const fromIdx = process.argv.indexOf('--from');
  const from = fromIdx > 0 ? process.argv[fromIdx + 1].replace(/\/$/, '') : '';
  await pool(objs, async ({ key }) => {
    const f0 = path.join(dir, ...key.split('/'));
    if (fs.existsSync(f0) && fs.statSync(f0).size === objs.find((o) => o.key === key).size) return;
    let r;
    if (from) {
      for (let a = 1; ; a++) {
        r = await fetch(`${from}/${enc(key)}`);
        if (r.ok || a >= 5) break;
        await new Promise((s) => setTimeout(s, a * 1000));
      }
      if (!r.ok) throw new Error(`GET ${from}/${key} -> ${r.status}`);
    } else {
      r = await api('GET', `/accounts/${acct}/r2/buckets/${bucket}/objects/${enc(key)}`, { raw: true });
    }
    const f = path.join(dir, ...key.split('/'));
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, Buffer.from(await r.arrayBuffer()));
  });
} else if (cmd === 'upload') {
  const keys = walk(dir);
  let todo = keys;
  if (process.argv.includes('--changed')) {
    const remote = new Map((await listAll(acct, bucket)).map((o) => [o.key, o]));
    const md5 = (k) => crypto.createHash('md5').update(fs.readFileSync(path.join(dir, ...k.split('/')))).digest('hex');
    todo = keys.filter((k) => {
      const r = remote.get(k);
      if (!r) return true;
      // R2's ETag is the MD5 of the content for single-part uploads; fall back to size.
      return /^[0-9a-f]{32}$/.test(r.etag) ? r.etag !== md5(k) : r.size !== fs.statSync(path.join(dir, ...k.split('/'))).size;
    });
  }
  console.log(`Uploading ${todo.length} of ${keys.length} files from ${dir} to ${bucket}`);
  await pool(todo, async (key) => {
    await api('PUT', `/accounts/${acct}/r2/buckets/${bucket}/objects/${enc(key)}`, {
      body: fs.readFileSync(path.join(dir, ...key.split('/'))),
      headers: { 'content-type': contentType(key) },
    });
  });
  if (process.argv.includes('--delete')) {
    const keep = new Set(keys);
    const stale = (await listAll(acct, bucket)).filter((o) => !keep.has(o.key));
    console.log(`Deleting ${stale.length} objects not in ${dir}`);
    await pool(stale, ({ key }) => api('DELETE', `/accounts/${acct}/r2/buckets/${bucket}/objects/${enc(key)}`));
  }
} else {
  console.error('unknown command ' + cmd); process.exit(1);
}
console.log('done');
