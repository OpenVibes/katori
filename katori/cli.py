"""`katori` CLI: serve, create-key, reset-password, demo."""

from __future__ import annotations

import argparse
import secrets
import sys
import tempfile
from pathlib import Path

from . import people as accounts


def unusable(folder: Path) -> str | None:
    """Why Katori can't keep its data there, or None."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            return None
    except OSError as e:
        return e.strerror or type(e).__name__


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="katori", description="Katori server and tools")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the server")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    k = sub.add_parser("create-key", help="create an API key and print it once")
    k.add_argument("--name", default="CLI")
    k.add_argument("--scope", choices=("read", "analyse", "full"), default="analyse")
    sub.add_parser("reset-password", help="set a new random password and print it")
    d = sub.add_parser("demo", help="a throwaway server with made-up meals")
    d.add_argument("--port", type=int, default=8671)
    d.add_argument("--host", default="127.0.0.1")
    accounts.add_command(sub)
    a = p.parse_args(argv)

    from .config import Settings

    if a.cmd != "demo":
        st = Settings.from_env()
        why = unusable(st.data)
        if why:
            print(f"Katori can't write to its data folder {st.data} ({why}). Set KATORI_DATA to a folder you own.", file=sys.stderr)
            return 1
    if a.cmd == "serve":
        import uvicorn

        from .app import create_app

        uvicorn.run(create_app(st), host=a.host or st.bind, port=a.port or st.port, proxy_headers=False, access_log=False,
                    timeout_keep_alive=60)
        return 0
    if a.cmd == "demo":
        from .demo import run_demo

        return run_demo(a.host, a.port, Settings.from_env())

    from .auth import Auth
    from .core import Core
    from .db import DB

    core = Core(st, DB(st.data / "katori.sqlite"))
    auth = Auth(core.db, st.session_days, core.clock.iso, core.new_links, st.registration)
    if a.cmd == "admin":
        return accounts.run_command(a, auth.people, auth.set_password)
    user = core.db.one("SELECT * FROM users ORDER BY id LIMIT 1")
    if not user:
        print("There is no account yet. Open the app to make it.", file=sys.stderr)
        return 2
    if a.cmd == "create-key":
        print(auth.issue(user["id"], a.scope, a.name)[0])
        return 0
    if a.cmd == "reset-password":
        new = secrets.token_urlsafe(14)
        auth.set_password(user["id"], new)
        print(f"New password for {user['email']}: {new}\nAll sessions were signed out. Change it after signing in.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
