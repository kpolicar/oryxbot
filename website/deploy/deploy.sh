#!/usr/bin/env bash
# Publish the OryxBot landing page to the R2 bucket "oryxbot", served at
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
  cp -R "$here/../apps/platform/dist" "$here/site"   # Vite copies public/ (incl. map/) into dist/
fi

# Changed files only; --delete removes objects that are no longer in site/.
node "$here/deploy-r2.mjs" upload oryxbot "$here/site" --changed --delete
