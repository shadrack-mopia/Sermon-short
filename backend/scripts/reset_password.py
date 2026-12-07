"""Make a one-time password reset link for any account (for an owner who is locked out).

Run on the computer that hosts Sermon Shorts:
    powershell -ExecutionPolicy Bypass -File scripts\\reset-password.ps1 -Email you@example.com
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app import password_reset as pr  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.migrations import migrate  # noqa: E402
from app.models import User  # noqa: E402
from app.security import audit  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", required=True, help="email address of the account")
    ap.add_argument("--minutes", type=int, default=60, help="how long the link works (default 60)")
    ap.add_argument("--base-url", default=None, help="address of the app, e.g. http://localhost:3100")
    a = ap.parse_args()

    migrate()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == a.email.strip().lower()))
        if user is None:
            print(f"No account with the email {a.email!r}.", file=sys.stderr)
            emails = [e for (e,) in db.execute(select(User.email).where(User.is_active.is_(True)).limit(20))]
            if emails:
                print("Accounts on this computer: " + ", ".join(emails), file=sys.stderr)
            return 1
        if not user.is_active:
            print("That account has been removed from its team and can't sign in.", file=sys.stderr)
            return 1
        token, row = pr.create_token(db, user, max(5, min(a.minutes, 24 * 60)), "cli", created_by="cli")
        audit(db, None, "user.reset_link_cli", user.id, user_id=user.id)
        db.commit()
        print()
        print(f"Reset link for {user.email} (works once, for {a.minutes} minutes):")
        print()
        print("  " + pr.reset_url(token, a.base_url))
        print()
        print("Open it in a browser on this computer, or on a device on the same network if you use the")
        print("laptop's address instead of localhost.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
