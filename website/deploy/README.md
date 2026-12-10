# Deploying the landing page

The OryxBot landing page is archived at **https://oryxbot.kpolicar.com**. It
used to be oryxbot.com.

- `site/` holds exactly what is deployed. It's the production build of
  `apps/platform` from March 2026, including the `map/` data. The look is
  unchanged; the differences are:
  - a "discontinued" banner at the bottom, linking to this repo
  - the railrip link points to https://railrip.kpolicar.com
  - no third-party services:
    - Google Analytics is removed.
    - Google Fonts is self-hosted under `fonts/`.
    - Clerk's key points to `0.0.0.0:0`, an address browsers refuse to
      contact. Sign-in fails as it would off oryxbot.com anyway, but no
      request leaves the browser.
- `archive_patch.py` applies those changes to a build; it's idempotent.
- `selfhost_fonts.py` downloads a font stylesheet and its files once.
- `deploy.sh` uploads `site/`. With `--build` it rebuilds it from source and
  re-applies the patch first.
- `deploy-r2.mjs` is a dependency-free uploader that uses the Cloudflare API.
  It authenticates with `npx wrangler login` or `CLOUDFLARE_API_TOKEN`.

`apps/platform/index.html` and `apps/platform/public/fonts/` carry the banner,
the self-hosted fonts and the analytics removal, so a fresh build matches.

## Hosting

The site is a Cloudflare R2 bucket named `oryxbot`, on R2's free tier. The
bucket is attached as a custom domain, `oryxbot.kpolicar.com`, in the
kpolicar.com zone.

The site is a single-page app, so one URL rewrite rule in the zone sends every
page path to `index.html`. It is under Rules → Transform Rules → URL Rewrite,
and railrip.kpolicar.com shares it:

| Rule | When | Rewrite path to |
|---|---|---|
| SPA routing (oryxbot, railrip) | `http.host in {"oryxbot.kpolicar.com" "railrip.kpolicar.com"} and not starts_with(http.request.uri.path, "/assets/") and not http.request.uri.path contains "."` | `/index.html` |

Files (anything with a `.` in the path) are served as stored. Cloudflare caches
`.js` and `.css` at the edge, so after replacing a file under the same name,
purge the zone's cache: Caching → Configuration → Purge Everything.

## Redeploy

```sh
npx wrangler login
./website/deploy/deploy.sh
```

## Discoverability

`robots.txt` welcomes all crawlers (`Content-Signal: search=yes, ai-input=yes`) and points to `sitemap.xml`. `llms.txt` is a Markdown summary for AI agents. `index.html` also carries a canonical URL, Open Graph tags and JSON-LD structured data. All of this is added by `seo_patch.py`. The app renders client-side, so `index.html` also includes a `<noscript>` copy of the rendered page (`noscript.html`, made with `prerender_text.py` from a headless-Chrome DOM dump) for crawlers that don't run JavaScript.
