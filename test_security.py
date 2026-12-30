"""Checks that the server refuses missing, short and published secrets."""
import os
import secrets
import subprocess
import sys

BACKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
GOOD = secrets.token_hex(32)


def run(code, **env):
    base = {k: v for k, v in os.environ.items() if k not in ("JWT_SECRET", "SECRET_KEY", "ADMIN_PASSWORD")}
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={**base, **env}, capture_output=True, text=True)


LOAD = "import auth.security"
SEED = "import os, seed_admin; print(seed_admin.admin_password_hash(os.getenv('ADMIN_PASSWORD', ''))[:4])"
TOKEN = "from auth.security import create_access_token, verify_token; assert verify_token(create_access_token(7))"
DB = {"JWT_SECRET": GOOD}

CASES = [
    ("missing secret is refused", LOAD, {}, False),
    ("short secret is refused", LOAD, {"JWT_SECRET": "short"}, False),
    ("published secret is refused", LOAD, {"JWT_SECRET": "change-this-to-a-random-string-at-least-32-chars"}, False),
    ("old fallback secret is refused", LOAD, {"JWT_SECRET": "dev-only-insecure-jwt-secret-replace-me"}, False),
    ("random secret works", TOKEN, {"JWT_SECRET": GOOD}, True),
    ("SECRET_KEY works too", TOKEN, {"SECRET_KEY": GOOD}, True),
    ("missing admin password is refused", SEED, DB, False),
    ("published admin password is refused", SEED, {**DB, "ADMIN_PASSWORD": "Admin@1234"}, False),
    ("weak admin password is refused", SEED, {**DB, "ADMIN_PASSWORD": "password"}, False),
    ("private admin password works", SEED, {**DB, "ADMIN_PASSWORD": "Aa1!" + secrets.token_hex(8)}, True),
]

if __name__ == "__main__":
    failed = 0
    for name, code, env, should_work in CASES:
        result = run(code, **env)
        expected_error = "RuntimeError" in result.stderr or "ValueError" in result.stderr
        ok = result.returncode == 0 if should_work else (result.returncode != 0 and expected_error)
        failed += not ok
        print(("PASS " if ok else "FAIL ") + name)
        if not ok:
            print(result.stderr[-600:])
    sys.exit(1 if failed else 0)
