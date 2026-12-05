import smtplib
from email.message import EmailMessage
from typing import Optional

import requests
from flask import current_app

from app.extensions import db
from app.models import Notification


def create_notification(
    user_id: int,
    title: str,
    message: str,
    category: str = "system",
    link_url: Optional[str] = None,
    commit: bool = True,
) -> Notification:
    """Create an in-app notification stored in the database."""
    notif = Notification(
        user_id=user_id,
        title=title[:140],
        message=message[:320],
        category=category,
        link_url=link_url,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def send_email_if_configured(to_email: str, subject: str, body: str) -> tuple[bool, str]:
    """
    Send email via SMTP when MAIL_ENABLED=true and credentials are configured.
    Never falsely claims delivery if SMTP is unconfigured.
    """
    cfg = current_app.config
    if not cfg.get("MAIL_ENABLED") or not cfg.get("MAIL_SERVER") or not cfg.get("MAIL_USERNAME"):
        return False, "SMTP email provider is not configured (set MAIL_ENABLED=true and SMTP credentials in .env)."

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("MAIL_DEFAULT_SENDER") or cfg["MAIL_USERNAME"]
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 587)), timeout=8) as server:
            if cfg.get("MAIL_USE_TLS", True):
                server.starttls()
            if cfg.get("MAIL_PASSWORD"):
                server.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
            server.send_message(msg)
        return True, "Email sent via configured SMTP provider."
    except Exception as exc:
        return False, f"SMTP send failed: {exc}"


def send_whatsapp_if_configured(phone: str, message: str) -> tuple[bool, str]:
    """
    Send WhatsApp notification via configured webhook/API when WHATSAPP_ENABLED=true.
    """
    cfg = current_app.config
    if not cfg.get("WHATSAPP_ENABLED") or not cfg.get("WHATSAPP_API_URL") or not cfg.get("WHATSAPP_API_TOKEN"):
        return False, "WhatsApp provider is not configured."

    if not phone:
        return False, "No phone number provided."

    try:
        resp = requests.post(
            cfg["WHATSAPP_API_URL"],
            headers={"Authorization": f"Bearer {cfg['WHATSAPP_API_TOKEN']}"},
            json={"to": phone, "message": message},
            timeout=6,
        )
        if resp.ok:
            return True, "WhatsApp notification delivered."
        return False, f"WhatsApp gateway returned HTTP {resp.status_code}."
    except Exception as exc:
        return False, f"WhatsApp request error: {exc}"
