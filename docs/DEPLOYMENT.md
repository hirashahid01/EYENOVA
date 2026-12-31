# Deployment

## 1. Push to GitHub

```powershell
git init
git add .
git commit -m "EyeNova AI initial release"
git branch -M main
git remote add origin https://github.com/<your-user>/EyeNova_AI.git
git push -u origin main
```

`.gitignore` already excludes `.venv/`, `data/` (the SQLite database with personal data) and secrets.

## 2. Streamlit Community Cloud (free)

1. Sign in at <https://share.streamlit.io> with GitHub → **Create app**.
2. Repository: `EyeNova_AI`, branch `main`, main file `app.py`. Python 3.12+ in *Advanced settings*.
3. Deploy. The app is served over HTTPS, so the camera features work.

**Important:** Community Cloud storage is ephemeral — the SQLite file is reset when the app restarts. For a
persistent account database, deploy on a server with a persistent disk (below) or move to a hosted database.

## 3. Your own server / VM

```bash
git clone https://github.com/<your-user>/EyeNova_AI.git && cd EyeNova_AI
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
EYENOVA_DB_PATH=/var/lib/eyenova/eyenova.db .venv/bin/python -m streamlit run app.py --server.port 8501
```

Put it behind a reverse proxy with HTTPS (Caddy or nginx + Let's Encrypt); browsers only allow camera access on
HTTPS or `localhost`. Back up the database file regularly.

## 4. Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `EYENOVA_DB_PATH` | `data/eyenova.db` | SQLite file location |
| `EYENOVA_PBKDF2_ITERATIONS` | `600000` | Password-hash cost (lower only for tests) |
