"""Run the API locally without Docker or a system PostgreSQL.

Starts the embedded PostgreSQL from the ``pgserver`` package (dev-only dependency,
installed in ``backend/.venv``), points ``DATABASE_URL`` at it, applies migrations,
then runs uvicorn with autoreload.

    python scripts/dev_serve.py                 # http://127.0.0.1:8000
    python scripts/dev_serve.py --port 8001
    python scripts/dev_serve.py --embedded      # ignore Supabase/DATABASE_URL from .env
    python scripts/dev_serve.py --no-reload

``pgserver`` picks a free port on each start, so the URL is generated here instead
of being written into ``.env``. Data persists in ``backend/.pgtest`` (gitignored)
between runs, so uploads/users survive a restart.

If ``SUPABASE_DB_URL`` (preferred) or an external ``DATABASE_URL`` is present in the
environment or in ``backend/.env``, the embedded PostgreSQL is NOT started; the
script just migrates and serves against that database instead. Pass ``--embedded``
to ignore those and always run against the local embedded server.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PGDATA = BACKEND_DIR / ".pgtest"


def _read_env_url(env_path: Path) -> str | None:
    """Return an external DB URL from a .env file, or None to use embedded Postgres.

    SUPABASE_DB_URL always wins. A plain DATABASE_URL is only honored when it points
    to a non-local host (a real external Postgres); the docker-compose default
    ``...@localhost:5432/...`` is ignored so the embedded server is used instead.
    """
    if not env_path.exists():
        return None
    values: dict[str, str] = {}
    for raw in env_path.read_bytes().decode("utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        values[key.strip()] = val.strip().strip('"').strip("'")

    supabase = values.get("SUPABASE_DB_URL")
    if supabase:
        return supabase

    database = values.get("DATABASE_URL")
    if database and "@localhost" not in database and "@127.0.0.1" not in database:
        return database
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-reload", action="store_true")
    parser.add_argument(
        "--embedded",
        action="store_true",
        help="ignore SUPABASE_DB_URL/DATABASE_URL and always use the embedded PostgreSQL",
    )
    args = parser.parse_args()

    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")

    # An explicit URL from the process environment wins over backend/.env, so a caller
    # can override a stale/unreachable Supabase entry without editing files.
    explicit_url = None
    if not args.embedded:
        explicit_url = (
            os.environ.get("SUPABASE_DB_URL", "").strip()
            or os.environ.get("DATABASE_URL", "").strip()
            or _read_env_url(BACKEND_DIR / ".env")
        )
    if explicit_url:
        env["DATABASE_URL"] = explicit_url
        target = "Supabase" if "supabase" in explicit_url else "external PostgreSQL"
        print(f"Using {target} from .env (embedded PostgreSQL skipped).")
    else:
        try:
            import pgserver
        except ImportError:
            print(
                "pgserver chưa được cài. Chạy: pip install pgserver\n"
                "Hoặc đặt SUPABASE_DB_URL / DATABASE_URL trong backend/.env",
                file=sys.stderr,
            )
            return 1

        PGDATA.mkdir(parents=True, exist_ok=True)
        server = pgserver.get_server(str(PGDATA), cleanup_mode=None)
        uri = server.get_uri().replace("postgresql://", "postgresql+psycopg://", 1)
        print(f"PostgreSQL (embedded): {uri}")
        env["DATABASE_URL"] = uri
        # Settings also reads backend/.env, where SUPABASE_DB_URL would override this.
        env["SUPABASE_DB_URL"] = ""

    print("Applying migrations (alembic upgrade head)...")
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
    )
    if result.returncode != 0:
        print("Migration thất bại — xem log phía trên.", file=sys.stderr)
        return result.returncode

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        args.host,
        "--port",
        str(args.port),
        "--proxy-headers",
        "--forwarded-allow-ips=127.0.0.1",
    ]
    if not args.no_reload:
        cmd.append("--reload")

    print(f"API: http://{args.host}:{args.port}  (docs: /docs)")
    try:
        return subprocess.run(cmd, cwd=BACKEND_DIR, env=env).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
