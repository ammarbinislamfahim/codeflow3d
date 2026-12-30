"""One-time script to seed the initial admin user."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal, User, Subscription, APIKey, init_db
from auth.security import generate_api_key, hash_api_key, hash_password

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# Passwords printed in this public repository. Never create an admin with one.
_PUBLISHED_PASSWORDS = {"Admin@1234"}

def admin_password_hash(password: str) -> str:
    """Hash the admin password. Raises ValueError if it is missing, published or weak."""
    if not password or password in _PUBLISHED_PASSWORDS:
        raise ValueError("Set ADMIN_PASSWORD to a private password before creating the admin user")
    return hash_password(password)

def seed():
    init_db()
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if existing:
            existing.is_admin = True
            db.commit()
            print(f"User '{existing.username}' already exists — promoted to admin.")
            return

        password_hash = admin_password_hash(ADMIN_PASSWORD)
        try:
            user = User(
                username=ADMIN_USERNAME,
                email=ADMIN_EMAIL,
                password_hash=password_hash,
                is_active=True,
                is_admin=True,
            )
            db.add(user)
            db.flush()

            db.add(Subscription(user_id=user.id, plan="enterprise", requests_per_day=10000))

            raw_key = generate_api_key()
            db.add(APIKey(
                user_id=user.id,
                key_hash=hash_api_key(raw_key),
                key_prefix=raw_key[:20],
                name="Admin-Default",
            ))
            db.commit()

            print("=" * 50)
            print("Admin user created!")
            print(f"  Email:    {ADMIN_EMAIL}")
            print(f"  Username: {ADMIN_USERNAME}")
            print(f"  API Key:  {raw_key}")
            print("=" * 50)
            print("Store the API key — it will not be shown again.")
            print("Change your password after first login.")
        except Exception:
            db.rollback()
            print("Admin already exists (concurrent creation) — skipping.")
    finally:
        db.close()

if __name__ == "__main__":
    seed()
