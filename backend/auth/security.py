# backend/auth/security.py - PASSWORD & API KEY HASHING

import bcrypt
import hashlib
import secrets
import os
from datetime import datetime, timedelta, timezone
import jwt
from typing import Optional

_BCRYPT_ROUNDS = 12

# Placeholders that have appeared in this public repository. Anyone can read them,
# so a server that signs with one of them would accept forged admin tokens.
_KNOWN_INSECURE_SECRETS = {
    "change-in-production-min-32-chars",
    "codeflow3d-dev-secret-key-min32chars!!",
    "dev-jwt-secret-min-32-chars-replace-in-prod",
    "dev-only-insecure-jwt-secret-replace-me",
    "change-this-to-a-random-string-at-least-32-chars",
    "your-secret-jwt-key-min-32-chars",
    "my-super-secret-jwt-key-min-32-chars!!",
}
_MIN_SECRET_LENGTH = 32


def load_jwt_secret() -> str:
    """Return the signing key, or stop the server if it is missing or guessable."""
    secret = (os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY") or "").strip()
    if secret in _KNOWN_INSECURE_SECRETS or len(secret) < _MIN_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET is missing, shorter than 32 characters, or a published example. "
            "Set it to a random value, for example the output of: openssl rand -hex 32"
        )
    return secret


JWT_SECRET = load_jwt_secret()
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


def validate_password_strength(password: str) -> list[str]:
    """Return list of failed password rules. Empty list = strong password."""
    failures = []
    if len(password) < 8:
        failures.append("At least 8 characters")
    if not any(c.isupper() for c in password):
        failures.append("At least one uppercase letter")
    if not any(c.islower() for c in password):
        failures.append("At least one lowercase letter")
    if not any(c.isdigit() for c in password):
        failures.append("At least one number")
    if not any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?/~`' for c in password):
        failures.append("At least one special character (!@#$%^&*...)")
    return failures


def hash_password(password: str) -> str:
    """Hash password using bcrypt after strength check"""
    failures = validate_password_strength(password)
    if failures:
        raise ValueError("Weak password: " + "; ".join(failures))
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def generate_api_key() -> str:
    """Generate a new API key with cf_live_ prefix"""
    random_part = secrets.token_urlsafe(40)
    return f"cf_live_{random_part}"


def hash_api_key(key: str) -> str:
    """Hash API key for storage - NEVER store plaintext"""
    return hashlib.sha256(key.encode()).hexdigest()


def verify_api_key(provided_key: str, stored_hash: str) -> bool:
    """Verify provided key against hash using timing-safe comparison"""
    try:
        provided_hash = hash_api_key(provided_key)
        return secrets.compare_digest(provided_hash, stored_hash)
    except Exception:
        return False


def create_access_token(
    user_id: int,
    expires_delta: Optional[timedelta] = None
) -> str:
    """Create JWT access token for user"""
    if expires_delta is None:
        expires_delta = timedelta(hours=JWT_EXPIRATION_HOURS)

    expire = datetime.now(timezone.utc) + expires_delta

    payload = {
        "sub": str(user_id),
        "exp": expire,
        "iat": datetime.now(timezone.utc)
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token


def verify_token(token: str) -> Optional[int]:
    """Verify JWT token and return user_id"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            return None
        return int(user_id)
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, ValueError, TypeError):
        return None
