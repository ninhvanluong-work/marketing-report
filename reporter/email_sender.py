"""
EmailSender — gửi báo cáo qua Gmail SMTP.

Sử dụng Gmail App Password (không phải mật khẩu chính).
Hướng dẫn tạo App Password:
  https://myaccount.google.com/apppasswords

Email gửi kèm:
  - Nội dung HTML (Markdown đã convert sang HTML)
  - File đính kèm: report.md (plaintext)
"""

import logging
import smtplib
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from utils.config import Config
from utils.markdown_to_html import markdown_to_html

logger = logging.getLogger(__name__)


class EmailSender:
    def __init__(self, config: Config):
        self.config = config

    async def send(
        self,
        recipients: list[str],
        report_markdown: str,
        generated_at: datetime,
    ) -> None:
        if not recipients:
            logger.warning("[email] No recipients configured, skipping.")
            return

        date_str = generated_at.strftime("%d/%m/%Y")
        subject = f"📊 Báo Cáo Thị Trường Tour — {date_str}"

        msg = self._build_message(
            subject=subject,
            recipients=recipients,
            markdown_body=report_markdown,
            attachment_filename=f"market_report_{generated_at.strftime('%Y%m%d')}.md",
            attachment_content=report_markdown,
        )

        self._send_smtp(msg, recipients)
        logger.info(f"[email] Sent to {len(recipients)} recipient(s).")

    def _build_message(
        self,
        subject: str,
        recipients: list[str],
        markdown_body: str,
        attachment_filename: str,
        attachment_content: str,
    ) -> MIMEMultipart:
        msg = MIMEMultipart("mixed")
        msg["From"] = self.config.smtp_user
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = subject

        # Phần body: HTML + plaintext fallback
        body_alt = MIMEMultipart("alternative")

        # Plaintext
        plain = MIMEText(markdown_body, "plain", "utf-8")
        body_alt.attach(plain)

        # HTML
        html_body = markdown_to_html(markdown_body)
        html_part = MIMEText(html_body, "html", "utf-8")
        body_alt.attach(html_part)

        msg.attach(body_alt)

        # File đính kèm .md
        attachment = MIMEBase("text", "markdown")
        attachment.set_payload(attachment_content.encode("utf-8"))
        encoders.encode_base64(attachment)
        attachment.add_header(
            "Content-Disposition",
            "attachment",
            filename=attachment_filename,
        )
        msg.attach(attachment)

        return msg

    def _send_smtp(self, msg: MIMEMultipart, recipients: list[str]) -> None:
        try:
            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(self.config.smtp_user, self.config.smtp_password)
                server.sendmail(
                    self.config.smtp_user,
                    recipients,
                    msg.as_string(),
                )
            logger.info(f"[email] SMTP send successful → {recipients}")
        except smtplib.SMTPException as e:
            logger.error(f"[email] SMTP error: {e}")
            raise
