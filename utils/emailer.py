"""Optional email notifications via SMTP (STARTTLS). Disabled unless EYENOVA_SMTP_HOST is set."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage

from utils.logging_setup import get_logger


def enabled() -> bool:
    return bool(os.environ.get("EYENOVA_SMTP_HOST") and os.environ.get("EYENOVA_NOTIFY_TO"))


def send(subject: str, body: str) -> bool:
    """Send a notification to EYENOVA_NOTIFY_TO. Returns False (and logs) on any failure."""
    if not enabled():
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ.get("EYENOVA_SMTP_USER") or "eyenova@localhost"
    msg["To"] = os.environ["EYENOVA_NOTIFY_TO"]
    msg.set_content(body)
    try:
        with smtplib.SMTP(os.environ["EYENOVA_SMTP_HOST"], int(os.environ.get("EYENOVA_SMTP_PORT", "587")), timeout=10) as s:
            s.starttls()
            if os.environ.get("EYENOVA_SMTP_USER"):
                s.login(os.environ["EYENOVA_SMTP_USER"], os.environ.get("EYENOVA_SMTP_PASSWORD", ""))
            s.send_message(msg)
        return True
    except Exception as exc:  # network/auth problems must never break the app
        get_logger().warning("email notification failed: %s", exc)
        return False
