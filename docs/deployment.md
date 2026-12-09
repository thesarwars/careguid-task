# Deployment (single shared server)

| Part | Runs as | Listens on | Public URL |
|---|---|---|---|
| API and Celery worker, with their own Postgres and Redis | `docker compose -f docker-compose.prod.yml` (project `careguide-test`) | `127.0.0.1:8010` | `https://cg-test.api.thesarwar.me`: nginx with a Let's Encrypt certificate from certbot |
| Frontend | pm2 runs the Next.js standalone `server.js` | `127.0.0.1:3010` | `https://cg-test.thesarwar.me`: Cloudflare proxies to nginx on port 80 |

The setup is self-contained so it can sit next to other projects on the same machine. Postgres and
Redis publish no host ports, and the containers, volumes and network are prefixed with
`careguide-test`. Node is installed in `/home/cg-test/.node` rather than system-wide, and the only
nginx files used are `sites-available/cg-api` and `sites-available/cg-web`.

## Server-only configuration: `api/.env.production`

This file is never committed.

```
DJANGO_SECRET_KEY=<random 50 chars>
DJANGO_ALLOWED_HOSTS=cg-test.api.thesarwar.me,127.0.0.1,localhost
CSRF_TRUSTED_ORIGINS=https://cg-test.api.thesarwar.me
CORS_ALLOWED_ORIGINS=https://cg-test.thesarwar.me
ANTHROPIC_API_KEY=...
ANTHROPIC_MODEL=claude-sonnet-5-5
GEMINI_API_KEY=...
```

## First deploy and updates

```bash
cd /home/cg-test/task && git pull

# backend
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec api python manage.py create_demo_user

# frontend
export PATH=/home/cg-test/.node/bin:$PATH
cd web && npm ci && npm run build && npm run standalone:assets
pm2 startOrReload ecosystem.config.cjs && pm2 save
```

## nginx

`/etc/nginx/sites-available/cg-api` proxies to `127.0.0.1:8010` and accepts uploads of up to 210 MB.
certbot adds the 443 block and the HTTP→HTTPS redirect:
`certbot --nginx -d cg-test.api.thesarwar.me`.

`/etc/nginx/sites-available/cg-web` listens on port 80 for `cg-test.thesarwar.me` and proxies to
`127.0.0.1:3010`. Cloudflare terminates TLS for visitors.
