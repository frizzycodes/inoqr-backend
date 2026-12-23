<p align="center">
  <img alt="header" src="https://shieldcn.dev/header/grid.svg?title=InoQr-Backend&amp;subtitle=A+platform+for+creating+and+managing+static+and+dynamic+QR+codes.&amp;logo=https%3A%2F%2Fqr.inovuslabs.org%2Fassets%2Finoqr-logo-K0SOu2VW.png&amp;logoColor=ffffff&amp;mode=light" />
</p>
<p align="center">
<img alt="Python" src="https://shieldcn.dev/badge/Python.svg?variant=branded&amp;brand=python">
    <img alt="PostgreSQL" src="https://shieldcn.dev/badge/PostgreSQL.svg?variant=branded&amp;brand=postgresql">
</p>

## Overview

This repository contains the backend infrastructure for the platform, including:

- OAuth authentication and cookie sessions (Google & GitHub)
- Folder organization and dynamic QR code management
- QR design customization persistence (`JSONB`) and logo uploads (S3-compatible object storage / RustFS)
- Public QR resolution and scan tracking
- Scan analytics
- Database management and migrations

## API Documentation

Full endpoint references, request/response schemas, cookie auth rules, and error formats are in [docs/README.md](docs/README.md).

- When `DEBUG=True`, interactive Swagger UI is available at `/docs/` and the OpenAPI schema at `/openapi.json`.
- Cross-origin frontend requests must send credentials (`credentials: "include"` / `withCredentials: true`).

## Local Development

1. Copy `.env.sample` to `.env` and fill in your database, OAuth, and S3 object storage (`S3_ACCESS_KEY`, `S3_SECRET_KEY`) credentials:
   - Set `FRONTEND_URL` to your exact frontend origin (e.g., `http://127.0.0.1:5173`, no trailing `/`) so CORS and redirects match.
   - Set `DB_HOST=db` when using Docker Compose, or `127.0.0.1` for a local PostgreSQL instance.

2. Run with **Docker Compose** (starts PostgreSQL, RustFS object storage, runs migrations, and boots the API on port `8000`):

```bash
docker compose up --build
```

Or run **locally with Python and [uv](https://docs.astral.sh/uv/)** (requires **PostgreSQL 15+** for `UNIQUE NULLS NOT DISTINCT`):

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn main:app --reload
```

Run tests (requires an `inoqr_test` database with migrations applied):

```bash
uv run pytest
```

Verify the server is up at `GET http://127.0.0.1:8000/health/`.

In production, schedule periodic cleanup of expired sessions:

```bash
uv run python -m app.tasks.cleanup_sessions
```

## Contributors

<p align="center">
   <a href="https://github.com/inovus-labs/inoqr-backend/graphs/contributors"><img alt="contributors" src="https://shieldcn.dev/contributors/inovus-labs/inoqr-backend.svg?title=false&amp;preset=transparent&amp;names=true&amp;mode=dark&amp;border=false" /></a>
</p>
