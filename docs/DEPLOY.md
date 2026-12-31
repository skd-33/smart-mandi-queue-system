# Deploying (so friends can log in)

Set these environment variables on the host:
- `APP_ENV=production`  (secure cookies, refuses to start with a weak key)
- `SECRET_KEY=<long random string>`  (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `ADMIN_PASSWORD=<strong password>`  (used by `flask --app app seed`; do not keep admin123 online)
- `DATABASE_PATH=<path on a persistent disk>`  (SQLite file; default is `instance/`)

Start command: `gunicorn run:app --workers 2 --bind 0.0.0.0:$PORT`
First-time setup (once): `flask --app app seed`  (demo centre + demo farmers + admin)
or `flask --app app create-admin` for a real admin account.

SQLite needs a disk that survives restarts. On hosts with an ephemeral disk the data resets on redeploy,
so re-run the seed command after each deploy (fine for a demo).
