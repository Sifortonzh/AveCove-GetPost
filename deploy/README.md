# Deployment

Production uses a dedicated non-login `gopost` account, Python venv, systemd and Caddy.
The backend binds only to `127.0.0.1:8765`. Releases are immutable directories under
`/opt/avecove-gopost/releases`; `current` points at the active release.
SQLite data resides in `/var/lib/gopost/gopost.sqlite3`, outside the release and web root.
The root-readable `/etc/gopost/gopost.env` holds `GOPOST_PASSWORD_HASH` (salted PBKDF2),
`GOPOST_ORIGIN=https://gopost.avecove.com`, and `GOPOST_SECURE_COOKIE=1`.

## Release

1. Run Python tests and frontend build. Record the Git commit and archive `backend`,
   `frontend/dist` and `deploy` to a new release directory on the server.
2. Install locked requirements into the venv. Create the system user and environment
   on the first installation. Generate a strong unique password and its hash using
   `backend.auth.hash_password`; never save plaintext on the server or in Git.
3. Back up the database using SQLite's online backup API before migrating or replacing
   releases. Store backups with root-only permissions and test `PRAGMA integrity_check`.
4. Point `current` at the release; install the service unit if needed, then
   `systemctl daemon-reload && systemctl enable --now gopost`.
   For subsequent releases, restart the service and check its local health endpoint.
5. For initial deployment, inspect existing sites, back up /etc/caddy, install only
   `/etc/caddy/sites/gopost.caddy`, run `caddy validate --config /etc/caddy/Caddyfile`
   and then `systemctl reload caddy`. Verify HTTPS and existing services.
6. Test authenticated login and private endpoints; confirm no unauthenticated task reads,
   writes or exports. Verify service is enabled and restart recovery. Record deploy commit.

## Rollback

Repoint `current` to a prior tested release and restart GoPost. If the migration
is incompatible, stop GoPost and restore the verified database backup (including
removing stale WAL/SHM files only while stopped). On first installation, disable
GoPost, remove its site file and validate/reload Caddy. Preserve the database.
Inspect `journalctl -u gopost` and `journalctl -u caddy` for errors.

On ten_m1 the standard Python installation lacks ensurepip. The isolated environment
was created with `python3 -m venv --without-pip /opt/avecove-gopost/venv` and
dependencies installed using
`python3 -m pip --python /opt/avecove-gopost/venv/bin/python install -r backend/requirements.txt`.

Create a consistent, verified manual snapshot with:
```sh
sudo python3 /opt/avecove-gopost/current/deploy/backup.py \
  --source /var/lib/gopost/gopost.sqlite3 --directory /var/backups/gopost
```

## Memos
Set GOPOST_MEMOS_API and GOPOST_MEMOS_TOKEN in the root-only service
environment file (0600), then restart GoPost. For v0.30.0 use the HTTPS
root ending in /api/v1. Verify /notes with an authenticated browser.
Grant notes separately to each approved client and revoke obsolete grants.
