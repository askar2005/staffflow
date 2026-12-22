"""Secure initial HOD / Admin account provisioning CLI.

Usage:
    python -m scripts.setup_hod --email hod@university.edu --full-name "Dr. A. Kumar"
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

# Ensure backend root is on sys.path when executed directly
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.audit_log import AuditLog  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402


def create_initial_hod(email: str, full_name: str, password: str) -> None:
    normalized_email = email.strip().lower()
    if len(password) < 8:
        raise ValueError("HOD password must be at least 8 characters long.")

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            raise ValueError(f"A user with email '{normalized_email}' already exists.")

        hod_user = User(
            email=normalized_email,
            full_name=full_name.strip(),
            password_hash=hash_password(password),
            role=UserRole.HOD,
            is_active=True,
        )
        db.add(hod_user)
        db.flush()

        db.add(
            AuditLog(
                actor_user_id=hod_user.id,
                action="HOD_INITIAL_SETUP",
                entity_type="user",
                entity_id=str(hod_user.id),
                summary=f"Initial HOD account provisioned for {hod_user.email}",
                details={"email": hod_user.email, "role": UserRole.HOD.value},
            )
        )
        db.commit()
        print(f"HOD account created successfully: {hod_user.email} (id={hod_user.id})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision initial HOD / Admin user.")
    parser.add_argument("--email", required=True, help="HOD institutional email address")
    parser.add_argument("--full-name", required=True, help="HOD full name")
    parser.add_argument(
        "--password-env",
        default="HOD_INITIAL_PASSWORD",
        help="Optional environment variable holding the initial password",
    )
    args = parser.parse_args()

    password = os.getenv(args.password_env)
    if not password:
        password = getpass.getpass("Enter initial HOD password (min 8 chars): ")
        confirm = getpass.getpass("Confirm initial HOD password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    try:
        create_initial_hod(args.email, args.full_name, password)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
