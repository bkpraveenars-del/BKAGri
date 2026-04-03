import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib

from app.config import settings

logger = logging.getLogger(__name__)


def _build_reset_html(reset_url: str) -> str:
    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style="margin:0;padding:0;background-color:#f4f4f4;font-family:Arial,Helvetica,sans-serif;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;">
        <tr>
            <td style="background-color:#2e7d32;padding:30px 40px;text-align:center;">
                <h1 style="color:#ffffff;margin:0;font-size:28px;letter-spacing:1px;">PHENOVISTA</h1>
                <p style="color:#c8e6c9;margin:5px 0 0;font-size:14px;">Agricultural Data Analysis Platform</p>
            </td>
        </tr>
        <tr>
            <td style="background-color:#ffffff;padding:40px;">
                <h2 style="color:#333333;margin:0 0 20px;font-size:22px;">Password Reset Request</h2>
                <p style="color:#555555;font-size:15px;line-height:1.6;">
                    We received a request to reset the password associated with your PHENOVISTA account.
                    Click the button below to set a new password. This link will expire in 1 hour.
                </p>
                <table role="presentation" cellspacing="0" cellpadding="0" style="margin:30px auto;">
                    <tr>
                        <td style="border-radius:6px;background-color:#f9a825;">
                            <a href="{reset_url}"
                               target="_blank"
                               style="display:inline-block;padding:14px 36px;color:#333333;
                                      text-decoration:none;font-size:16px;font-weight:bold;
                                      letter-spacing:0.5px;">
                                Reset Password
                            </a>
                        </td>
                    </tr>
                </table>
                <p style="color:#888888;font-size:13px;line-height:1.5;">
                    If you did not request a password reset, please ignore this email.
                    Your account remains secure.
                </p>
                <hr style="border:none;border-top:1px solid #eeeeee;margin:30px 0;" />
                <p style="color:#aaaaaa;font-size:12px;">
                    If the button above does not work, copy and paste this URL into your browser:<br/>
                    <a href="{reset_url}" style="color:#2e7d32;word-break:break-all;">{reset_url}</a>
                </p>
            </td>
        </tr>
        <tr>
            <td style="background-color:#333333;padding:20px 40px;text-align:center;">
                <p style="color:#999999;font-size:12px;margin:0;">
                    &copy; 2026 PHENOVISTA. All rights reserved.
                </p>
            </td>
        </tr>
    </table>
</body>
</html>"""


async def send_reset_email(email: str, token: str, base_url: str) -> None:
    reset_url = f"{base_url.rstrip('/')}/reset-password?token={token}"

    message = MIMEMultipart("alternative")
    message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    message["To"] = email
    message["Subject"] = "PHENOVISTA - Password Reset"

    plain_text = (
        f"PHENOVISTA Password Reset\n\n"
        f"We received a request to reset your password.\n"
        f"Visit the following link to set a new password:\n\n"
        f"{reset_url}\n\n"
        f"This link expires in 1 hour.\n"
        f"If you did not request this, please ignore this email."
    )

    message.attach(MIMEText(plain_text, "plain", "utf-8"))
    message.attach(MIMEText(_build_reset_html(reset_url), "html", "utf-8"))

    try:
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER or None,
            password=settings.SMTP_PASSWORD or None,
            use_tls=settings.SMTP_TLS,
        )
        logger.info("Password reset email sent to %s", email)
    except Exception:
        logger.exception("Failed to send password reset email to %s", email)
        raise
