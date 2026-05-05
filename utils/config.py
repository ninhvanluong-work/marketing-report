"""
Config — đọc tất cả cấu hình từ environment variables.
Khi deploy Azure Function, set các biến này trong Application Settings
hoặc lấy từ Azure Key Vault thông qua Key Vault references.
"""

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    # ── AI Provider: "claude" hoặc "gemini" ────────────────────────────────
    ai_provider: str = field(
        default_factory=lambda: os.getenv("AI_PROVIDER", "claude").lower()
    )

    # ── Anthropic ──────────────────────────────────────────────────────────
    anthropic_api_key: str = field(
        default_factory=lambda: (
            _require("ANTHROPIC_API_KEY")
            if os.getenv("AI_PROVIDER", "claude").lower() == "claude"
            else os.getenv("ANTHROPIC_API_KEY", "")
        )
    )
    claude_model: str = field(
        default_factory=lambda: os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")
    )

    # ── Google Gemini ───────────────────────────────────────────────────────
    gemini_api_key: str = field(
        default_factory=lambda: (
            _require("GEMINI_API_KEY")
            if os.getenv("AI_PROVIDER", "claude").lower() == "gemini"
            else os.getenv("GEMINI_API_KEY", "")
        )
    )
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    )

    # ── Gmail / SMTP ────────────────────────────────────────────────────────
    smtp_host: str = field(
        default_factory=lambda: os.getenv("SMTP_HOST", "smtp.gmail.com")
    )
    smtp_port: int = field(
        default_factory=lambda: int(os.getenv("SMTP_PORT", "587"))
    )
    smtp_user: str = field(
        default_factory=lambda: _require("SMTP_USER")        # your-account@gmail.com
    )
    smtp_password: str = field(
        default_factory=lambda: _require("SMTP_PASSWORD")    # Gmail App Password
    )

    # ── Recipients ──────────────────────────────────────────────────────────
    # Dạng: "a@gmail.com,b@gmail.com"
    recipients: list[str] = field(
        default_factory=lambda: [
            r.strip()
            for r in _require("REPORT_RECIPIENTS").split(",")
            if r.strip()
        ]
    )

    # ── Scraper settings ────────────────────────────────────────────────────
    # Từ khoá tìm kiếm (vd: "Hanoi tour,Ha Long Bay,Vietnam activity")
    search_keywords: list[str] = field(
        default_factory=lambda: [
            k.strip()
            for k in os.getenv(
                "SEARCH_KEYWORDS",
                "Vietnam tour,Hanoi tour,Ha Long Bay,Hoi An tour"
            ).split(",")
            if k.strip()
        ]
    )
    request_timeout: int = field(
        default_factory=lambda: int(os.getenv("REQUEST_TIMEOUT", "30"))
    )
    max_items_per_source: int = field(
        default_factory=lambda: int(os.getenv("MAX_ITEMS_PER_SOURCE", "20"))
    )

    # ── Report language ─────────────────────────────────────────────────────
    report_language: str = field(
        default_factory=lambda: os.getenv("REPORT_LANGUAGE", "Vietnamese")
    )


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set. "
            "Add it to Application Settings or local.settings.json."
        )
    return val
