"""Start a throwaway PostgreSQL for the test suite, then run pytest.

Usage:
    python tests/_run_tests.py [-q ...]      # full suite against embedded Postgres

Requires the optional ``pgserver`` package (installed in the dev venv only; it is
NOT in requirements.txt because CI uses a real postgres service). Data lives in
``backend/.pgtest`` (gitignored). Use this when no local PostgreSQL/Docker is
available; otherwise ``pytest`` with ``TEST_DATABASE_URL`` works directly.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pgserver

DATA_DIR = Path(
    os.environ.get("PGDATA_DIR", Path(__file__).resolve().parent.parent / ".pgtest-test")
)


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(str(DATA_DIR), cleanup_mode=None)
    uri = server.get_uri()
    # pgserver URI: postgresql://user@host:port/db - force the psycopg (v3) driver.
    uri = uri.replace("postgresql://", "postgresql+psycopg://", 1)
    print(f"pgserver uri: {uri}")
    env = os.environ.copy()
    env["TEST_DATABASE_URL"] = uri
    env["DATABASE_URL"] = uri
    backend_dir = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *sys.argv[1:]],
        cwd=backend_dir,
        env=env,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
