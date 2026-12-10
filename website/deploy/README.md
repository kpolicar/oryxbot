# Deploying the landing page

The OryxBot landing page is served at **https://oryxbot.kpolicar.com**. It
used to be oryxbot.com.

- `site/` holds exactly what is deployed: the production build of
  `apps/platform` from March 2026, including the `map/` data, with the
  railrip link pointing to https://railrip.kpolicar.com.
- `deploy.sh` uploads `site/`. With `--build` it rebuilds it from source first.
- `deploy-r2.mjs` is a dependency-free uploader that uses the Cloudflare API.
  It authenticates with `npx wrangler login` or `CLOUDFLARE_API_TOKEN`.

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

Files (anything with a `.` in the path) are served as stored.

## Redeploy

```sh
npx wrangler login
./website/deploy/deploy.sh
```
