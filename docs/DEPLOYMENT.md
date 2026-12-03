# Deployment

GitHub hosts the **source code and CI**. It cannot run the Next.js server, the FastAPI API or Faster-Whisper, so a live site needs a host you control. Publishing to GitHub is not the same as having a live deployment.

## Recommended: one VM with Docker Compose
Components: Caddy (TLS, routing, upload limit) · Next.js frontend · FastAPI API · transcription worker · PostgreSQL · volumes for recordings and model cache.

Sizing: 2 vCPU / 4 GB handles the API and `tiny`/`base`; 4+ vCPU / 8 GB for `small`; use a GPU host for `medium` or `large-v3`. Disk: uploads x retention + ~3 GB.

```bash
git clone <repo> && cd meeting-scribe-ai
cp deploy/production.env.example .env       # edit every value
docker compose up -d --build
docker compose logs -f api worker
```

Point your domain's DNS at the VM and set `SITE_ADDRESS=notes.example.com`; Caddy obtains the certificate. Sign in with `ADMIN_PASSWORD`.

The API refuses to start in production with a weak `SESSION_SECRET`, no `ADMIN_PASSWORD`, or fake engines/providers. `TRUSTED_PROXY_HOPS=1` (set in compose) makes rate limits use the real client IP from Caddy.

## Splitting components across hosts
* **Frontend** can run on any Node host (Vercel, etc.): set `NEXT_PUBLIC_API_ORIGIN` at build time and `CORS_ORIGINS` on the API, and serve both under the same registrable domain so the SameSite cookie works. The default same-origin layout is simpler.
* **Worker** can run elsewhere (e.g. a GPU box) only if it shares the recordings storage with the API (NFS/volume) and the same `DATABASE_URL`. Across hosts, use object storage (see ARCHITECTURE.md).
* **Database:** managed Postgres works: set `DATABASE_URL=postgresql+psycopg://...`.

## Environment reference
See `.env.example` (all variables) and `deploy/production.env.example` (production subset).

## GitHub Actions
`ci.yml` runs on every push and pull request: frontend lint, typecheck, unit tests and build; backend ruff, pyright and pytest; Playwright e2e; pip-audit, npm audit and gitleaks; Docker image builds. `deploy.yml` is a **manual template** that pushes images to GHCR and can redeploy a VM over SSH once you add the `DEPLOY_HOST`, `DEPLOY_USER` and `DEPLOY_SSH_KEY` secrets.

## Verification status
The Docker images and the Compose stack, including PostgreSQL, were written but **not built or run on the author's machine** (no Docker available). CI builds the images; run a first deployment in a staging environment before relying on it.
