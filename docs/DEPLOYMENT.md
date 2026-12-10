# GatherCart Deployment Guide (Vercel + Render + Supabase + PWA)

This guide covers deploying GatherCart with:
- **Frontend**: Vercel (`frontend/`)
- **Backend**: Render (`backend/`)
- **Database & Storage**: Supabase PostgreSQL + Supabase Storage
- **Mobile**: Progressive Web App (PWA)

---

## 1. Supabase Setup (PostgreSQL + Storage)

1. Create a new Supabase project.
2. **Database URL**:
   - Go to **Project Settings -> Database -> Connection string**.
   - Copy the **Session pooler** (recommended for Render IPv4 compatibility) or Direct connection string.
   - Ensure SSL is enabled (`?sslmode=require` is also appended automatically by `app.core.config.Settings.normalized_database_url` for `supabase` hosts).
3. **Storage Buckets**:
   - Go to **Storage -> New bucket**:
     - `product-media`: **Public** bucket (for shared product images).
     - `receipt-evidence`: **Private** bucket (for sensitive receipt/evidence uploads, served via time-limited signed URLs from `/api/v1/media/signed-url`).
   - Copy your **Project URL** (`SUPABASE_URL`) and **service_role** key (`SUPABASE_SERVICE_ROLE_KEY`) from **Project Settings -> API**. Keep `service_role` strictly on Render, never in Vercel.

---

## 2. Render Setup (FastAPI Backend)

You can deploy via `render.yaml` (Blueprint) or manually create a **Web Service**:

- **Root Directory**: `backend`
- **Runtime**: Python 3
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/health` (and `/ready` verifies live PostgreSQL connectivity)
- **Actual Backend Import Path**: `app.main:app` (executed from `backend/`)

### Render Environment Variables

| Variable | Value / Notes |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `JWT_SECRET_KEY` | Strong random secret (at least 32 chars) |
| `DATABASE_URL` | Supabase PostgreSQL connection string |
| `FRONTEND_URL` | Your Vercel production URL, e.g. `https://gathercart.vercel.app` |
| `CORS_ORIGINS` | Comma-separated allowed origins (plus preview URL if needed; never `*`) |
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Your Supabase `service_role` key |
| `SUPABASE_STORAGE_BUCKET` | `product-media` |
| `SUPABASE_PRIVATE_BUCKET` | `receipt-evidence` |

### Running Database Migrations Manually

If you run migrations from your local machine or Render Shell against Supabase:

```bash
cd backend
alembic upgrade head
```

---

## 3. Vercel Setup (React + Vite + PWA Frontend)

1. Import the repository in Vercel.
2. Set **Root Directory** to `frontend`.
3. **Framework Preset**: `Vite`
4. **Build Command**: `npm run build`
5. **Output Directory**: `dist`
6. SPA routing fallback is handled by `frontend/vercel.json` (`/(.*) -> /index.html`).

### Vercel Environment Variables

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com/api/v1` |

Do not put any private secrets in Vercel environment variables.

---

## 4. Known Free-Tier Limitations

- **Render Free Web Service**: Spins down after ~15 minutes of inactivity; the first request after idle takes ~30–50 seconds to cold-start.
- **Render Ephemeral Filesystem**: Local files are wiped on redeploy/restart; all media uploads must use Supabase Storage.
- **In-Memory Rate Limiter / Token Blocklist Fallback**: Without an external Redis instance (`REDIS_URL`), revoked tokens and rate-limit counters are stored in-memory per Render worker process.
- **Supabase Free Tier**: Limited database storage (500 MB) and Storage egress; projects pause after 7 days of inactivity on the free tier.
