# Public demo

This branch (`demo`) packages the app as a self-contained public demo. It is
**not merged into `main`**; it is rebased on `main` when there is something
new to show.

## What it adds on top of `main`

- `Dockerfile.demo`: one container that builds the web app and serves it
  from the API (`backend/app/web.py`, enabled by `FRONTEND_DIST`)
- `backend/scripts/demo_start.py`: on every start it applies migrations,
  seeds demo data, simulates four weeks of history and creates trips around
  the current time (one on the way, one at the pickup, one with the driver
  ready, more coming up), then starts the server
- The web app's demo mode (`VITE_DEMO=1`): a "public demo" banner and a
  first-visit welcome with a short tour
- Link preview tags (WhatsApp, LinkedIn) with `frontend/public/og-preview.png`
- `render.yaml`: a Render Blueprint for the free plan
- `.github/workflows/demo-image.yml`: builds the image and smoke-tests it on
  every push to this branch

The database is SQLite on the container's own disk, so every restart is a
fresh demo. Everything is sample data: fictional people, phone numbers and
cabs.

## Deploy on Render

1. Sign in at https://render.com with your GitHub account.
2. **New > Blueprint**, pick `employee-shuttle-reliability-platform`.
   Render reads `render.yaml` (branch `demo`, free plan, Docker).
3. Click **Deploy Blueprint**. The first build takes a few minutes.
4. Open `https://<service-name>.onrender.com` and share that link.

Every push to `demo` redeploys automatically.

On the free plan the service sleeps after 15 minutes without visitors; the
next visit wakes it in about a minute and starts a fresh demo.

## Run the demo image locally

```bash
docker build -f Dockerfile.demo -t shuttle-demo .
docker run -p 8000:8000 shuttle-demo     # http://localhost:8000
```

## Sharing tips

- Link straight to a view: add `#driver`, `#employee`, `#analytics` or `#hr`.
- Everyone with the link shares the same data: one person can play driver
  while another watches the HR board.
- In the Driver view keep "Demo: report the pickup point's coordinates" on;
  otherwise arrival uses the phone's real location and fails the geofence.
