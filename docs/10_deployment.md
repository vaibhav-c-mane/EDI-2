# 10. Cloud Deployment (optional)

The app already reads every address from environment variables, so deploying needs no code
changes. You need three free accounts, which you create yourself: **Neon** (PostgreSQL),
**Render** (backend) and **Vercel** (frontend). Free-tier limits change often; check each site.

> The app has a login. On Render, `SECRET_KEY` is generated automatically; set `ADMIN_PASSWORD`
> yourself, and run the init step below with the same `ADMIN_PASSWORD` so the first admin gets it.

## 1. Database: Neon
1. Create a project at neon.tech and copy the connection string.
2. Change the prefix to `postgresql+psycopg2://` and keep `?sslmode=require` at the end, e.g.
   `postgresql+psycopg2://USER:PASSWORD@ep-xxx.neon.tech/neondb?sslmode=require`
3. Create tables and demo data from your laptop:
   ```bash
   cd backend
   set DATABASE_URL=<the string above>        # PowerShell: $env:DATABASE_URL="<...>"
   set ADMIN_PASSWORD=<a strong password>       # PowerShell: $env:ADMIN_PASSWORD="<...>"
   python -m app.init_db --reset --seed
   ```

## 2. Backend: Render
1. Render dashboard -> New -> Blueprint -> pick this repository. It reads `render.yaml`
   (Docker build of `backend/Dockerfile` from the repository root).
2. Set `DATABASE_URL` (from Neon) and `CORS_ORIGINS` (your Vercel URL, added after step 3).
3. Check `https://<service>.onrender.com/api/health` and `/api/prediction`.
   The free service sleeps after ~15 idle minutes; open it a minute before a demo.

## 3. Frontend: Vercel
1. Vercel -> Add New Project -> import this repository, **Root Directory = `frontend`**.
2. Environment variable: `VITE_API_BASE_URL = https://<service>.onrender.com/api`.
3. Deploy, then put the Vercel URL into Render's `CORS_ORIGINS` and redeploy the backend.
   `frontend/vercel.json` makes page refreshes on routes such as `/research` work.

## Local Docker (optional)
```bash
docker compose up --build
docker compose exec backend python -m app.init_db --reset --seed
cd frontend && npm run dev
```
