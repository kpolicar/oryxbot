#!/usr/bin/env bash
# Publish the archived OryxBot landing page to the R2 bucket "oryxbot", served at
# https://oryxbot.kpolicar.com.
#
#   npx wrangler login                 # once (or export CLOUDFLARE_API_TOKEN with R2 edit rights)
#   ./website/deploy/deploy.sh         # uploads site/ as-is
#   ./website/deploy/deploy.sh --build # rebuilds apps/platform first and replaces site/ with the build
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

if [ "${1:-}" = "--build" ]; then
  (cd "$here/.." && pnpm install && pnpm build:platform)
  rm -rf "$here/site"
  cp -R "$here/../apps/platform/dist" "$here/site"   # Vite copies public/ (map/, fonts/) into dist/
  # No third-party services on the archive: cut Clerk off (banner, fonts and
  # analytics removal are already in apps/platform/index.html).
  python3 "$here/archive_patch.py" "$here/site" OryxBot https://github.com/kpolicar/oryxbot
  # robots.txt, sitemap.xml, llms.txt, structured data and the <noscript> copy of
  # the page (noscript.html; regenerate with prerender_text.py if content changes).
  python3 "$here/seo_patch.py" "$here/site" oryxbot "$here/noscript.html"
fi

# Changed files only; --delete removes objects that are no longer in site/.
node "$here/deploy-r2.mjs" upload oryxbot "$here/site" --changed --delete
