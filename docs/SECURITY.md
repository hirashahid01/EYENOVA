# Security and data protection

## Implemented controls
| Area | Control |
|---|---|
| Encryption at rest | Patient record payloads and names, saved results and contact messages are encrypted with Fernet (AES-128-CBC + HMAC-SHA256). Key from `EYENOVA_DATA_KEY` or `data/secret.key`. Legacy plaintext is migrated on start-up. |
| Passwords | PBKDF2-HMAC-SHA256, 600,000 iterations, random salt, constant-time comparison. Recovery codes hashed the same way. |
| Brute force | Patient and staff accounts lock for 15 min after 5 failed logins. |
| Access control | Staff roles: **admin** (all, incl. Administration) and **clinician** (records, validation). Patients see only their own data. |
| Sessions | Staff sessions expire after 30 min idle. |
| Audit trail | Sign-ins/outs, failures, lockouts, record views, PDF downloads, ZIP exports, deletions, validation entries, staff changes, retention runs, backups. |
| Data minimisation | Camera video never leaves the browser; only numeric summaries stored. Patient ID is a one-way hash. |
| Retention | Admin-set retention period; purge runs automatically at start-up. |
| Data rights | Patients can export and delete their data; staff can delete records. |
| Injection | All SQL parameterised; user text HTML-escaped in rendered pages. |
| Secrets | `.env`, keys, databases and backups are git-ignored. |

## Go-live checklist
- [ ] Serve only over **HTTPS** (reverse proxy such as Caddy or nginx) — required for privacy and camera access.
- [ ] Set `EYENOVA_DATA_KEY` as a deployment secret; store a copy of the key in a password manager / vault.
- [ ] Create named staff accounts; disable the default `admin` name or give it a strong password.
- [ ] Schedule `python scripts/backup.py` daily; test a restore.
- [ ] Set a data-retention period in Administration.
- [ ] Restrict server access (firewall, SSH keys only), keep the OS and Python packages updated.
- [ ] Run a dependency audit (`pip install pip-audit && pip-audit`) and an external penetration test.
- [ ] Sign data-processing agreements with any hosting provider.

## Known limits
- SQLite is suitable for a single clinic / single server. For many concurrent users, migrate to PostgreSQL.
- No multi-factor authentication yet; add an identity provider (OIDC via `st.login`) for larger deployments.
