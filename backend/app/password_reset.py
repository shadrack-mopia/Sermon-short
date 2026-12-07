"""Password reset tokens and (optional) reset emails.

Tokens are random, single-use and expire. Only their SHA-256 hash is stored, so a leaked
database can't be used to reset passwords. Using a token signs the user out everywhere.
"""
import hashlib
import logging
import secrets
import smtplib
from datetime import timedelta
from email.message import EmailMessage

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .models import PasswordReset, User, utcnow

log = logging.getLogger("password_reset")

RESET_PATH = "/reset-password"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(db: Session, user: User, minutes: int, method: str, created_by: str | None = None) -> tuple[str, PasswordReset]:
    """Create a reset token (older unused tokens for this user are cancelled). Returns (token, row)."""
    now = utcnow()
    db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))
               .values(used_at=now))
    token = secrets.token_urlsafe(32)
    row = PasswordReset(user_id=user.id, token_hash=_hash(token), expires_at=now + timedelta(minutes=minutes),
                        method=method, created_by=created_by)
    db.add(row)
    return token, row


def find_valid(db: Session, token: str) -> tuple[PasswordReset, User] | None:
    if not token or len(token) > 200:
        return None
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == _hash(token)))
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        return None
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        return None
    return row, user


def reset_url(token: str, base: str | None = None) -> str:
    base = (base or get_settings().public_url or "http://localhost:3100").rstrip("/")
    return f"{base}{RESET_PATH}?token={token}"


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    return (name[:1] + "•" * max(1, len(name) - 1) + "@" + domain) if domain else email


def send_reset_email(to: str, name: str, url: str, minutes: int) -> None:
    """Send the reset link. Runs in the background; failures are logged, never shown to the requester."""
    s = get_settings()
    msg = EmailMessage()
    msg["Subject"] = "Reset your Sermon Shorts password"
    msg["From"] = s.smtp_from or s.smtp_user
    msg["To"] = to
    msg.set_content(
        f"Hi {name or 'there'},\n\n"
        f"Someone (hopefully you) asked to reset the password for your Sermon Shorts account.\n\n"
        f"Open this link to choose a new password. It works once and expires in {minutes} minutes:\n\n"
        f"{url}\n\n"
        f"If you didn't ask for this, you can ignore this email. Your password won't change.\n"
    )
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20) as smtp:
            if s.smtp_tls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password or "")
            smtp.send_message(msg)
        log.info("Password reset email sent to %s", mask_email(to))
    except (OSError, smtplib.SMTPException) as e:
        log.error("Could not send password reset email to %s: %s", mask_email(to), e)
