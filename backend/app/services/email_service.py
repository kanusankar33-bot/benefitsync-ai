import smtplib
from email.message import EmailMessage
from typing import Dict

from app.config import settings


def send_email(to_email: str, subject: str, body_text: str, body_html: str | None = None) -> Dict[str, str]:
    """
    Send transactional email via SMTP (STARTTLS) when SMTP_HOST is configured.
    When SMTP_HOST is empty (local/dev), returns 'logged_only' without failing.
    Never logs sensitive passwords or tokens to stdout.
    """
    if not settings.SMTP_HOST:
        return {"status": "logged_only", "recipient": to_email, "subject": subject}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.set_content(body_text)
    if body_html:
        msg.add_alternative(body_html, subtype="html")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return {"status": "sent", "recipient": to_email, "subject": subject}
    except Exception as exc:
        return {"status": "failed", "recipient": to_email, "error": str(exc)[:200]}


def send_verification_email(to_email: str, first_name: str, token: str) -> Dict[str, str]:
    verify_url = f"{settings.FRONTEND_URL}/login?verify_token={token}"
    text = (
        f"Hi {first_name},\n\n"
        f"Welcome to BenefitSync AI. Please verify your email address by visiting:\n{verify_url}\n\n"
        "If you did not create this account, you may ignore this email."
    )
    return send_email(to_email, "Verify your BenefitSync AI account", text)


def send_password_reset_email(to_email: str, first_name: str, token: str) -> Dict[str, str]:
    reset_url = f"{settings.FRONTEND_URL}/forgot-password?token={token}"
    text = (
        f"Hi {first_name},\n\n"
        f"A password reset was requested for your BenefitSync AI account.\n"
        f"Reset link (valid for 1 hour): {reset_url}\n\n"
        "If you did not request this, please ignore this email."
    )
    return send_email(to_email, "BenefitSync AI Password Reset", text)


def send_team_invitation_email(to_email: str, org_name: str, role: str, token: str) -> Dict[str, str]:
    invite_url = f"{settings.FRONTEND_URL}/register?invite_token={token}"
    text = (
        f"You have been invited to join {org_name} on BenefitSync AI as {role.replace('_', ' ').title()}.\n\n"
        f"Accept your invitation here: {invite_url}\n"
    )
    return send_email(to_email, f"Invitation to join {org_name} on BenefitSync AI", text)
