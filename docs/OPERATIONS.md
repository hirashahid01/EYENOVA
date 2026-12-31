# Operations guide

## Run locally (Windows / VS Code)
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Run with Docker
```bash
cp .env.example .env        # set EYENOVA_DATA_KEY
docker compose up -d        # http://localhost:8501
```
Data (database + key file if no env key) lives in the `eyenova-data` volume. Put an HTTPS reverse proxy in front.

## First start
1. Open **Staff → Administration**. With no staff accounts, it asks you to create the first administrator.
2. Add clinician accounts (Administration → Staff).
3. Set the data-retention period (Administration → Data & backups).

## Backups
* Manual: Administration → Data & backups → **Download database backup**.
* Scheduled: `python scripts/backup.py --keep 30` (Windows Task Scheduler / cron), daily.
* Keep the **encryption key** (`EYENOVA_DATA_KEY` or `data/secret.key`) in a separate safe place.
* Restore: stop the app, replace the database file with a backup, start the app.

## Logs
`data/logs/eyenova.log` (rotating, 5 × 2 MB). Logs never contain health data. Level via `EYENOVA_LOG_LEVEL`.

## Email notifications (optional)
Set `EYENOVA_SMTP_HOST`, `EYENOVA_SMTP_PORT`, `EYENOVA_SMTP_USER`, `EYENOVA_SMTP_PASSWORD`, `EYENOVA_NOTIFY_TO`.
New contact messages trigger a notification (without the message text).

## CI
`.github/workflows/ci.yml` runs the test suite on Python 3.12 and 3.13 and builds the Docker image on every push.
