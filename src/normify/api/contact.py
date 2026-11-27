"""Anti-spam HMAC challenge, single-use nonce cache, and Resend email delivery for contact inquiries."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from normify.logger import get_logger

logger = get_logger(__name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_RESEND_EMAILS_URL = "https://api.resend.com/emails"
_EPHEMERAL_HMAC_SECRET = secrets.token_hex(32)

MIN_FILL_SECONDS = 2
TOKEN_TTL_SECONDS = 3600


class ContactTokenResponse(BaseModel):
    """Signed anti-spam challenge issued when the Contact modal opens."""

    nonce: str
    timestamp: int
    signature: str


class ContactRequest(BaseModel):
    """Payload submitted by the Contact modal."""

    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    subject: str = Field(min_length=3, max_length=150)
    message: str = Field(min_length=10, max_length=3000)
    nonce: str = Field(min_length=8, max_length=128)
    timestamp: int = Field(gt=0)
    signature: str = Field(min_length=32, max_length=128)
    contact_code: str = Field(default="", max_length=200)

    @field_validator("name", "subject", "message", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> str:
        return str(value).strip() if value is not None else ""

    @field_validator("email", mode="before")
    @classmethod
    def _validate_email(cls, value: object) -> str:
        cleaned = str(value).strip() if value is not None else ""
        if not _EMAIL_RE.fullmatch(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned


class ContactResponse(BaseModel):
    """Response returned after a contact inquiry is accepted and dispatched."""

    status: Literal["sent"] = "sent"
    message: str = "Your message has been sent. We'll get back to you soon."


class NonceCache:
    """Thread-safe single-use nonce cache with TTL pruning."""

    def __init__(self, ttl_seconds: int = TOKEN_TTL_SECONDS) -> None:
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._nonces: dict[str, float] = {}

    def consume(self, nonce: str, *, now: float | None = None) -> bool:
        """Record ``nonce`` once. Returns ``True`` if unused, ``False`` if already consumed."""
        current = time.time() if now is None else now
        with self._lock:
            expired = [key for key, exp in self._nonces.items() if exp <= current]
            for key in expired:
                del self._nonces[key]
            if nonce in self._nonces:
                return False
            self._nonces[nonce] = current + self._ttl_seconds
            return True

    def clear(self) -> None:
        with self._lock:
            self._nonces.clear()


def resolve_hmac_secret(configured_secret: str) -> str:
    """Return configured HMAC secret or a stable per-process ephemeral secret."""
    cleaned = configured_secret.strip()
    return cleaned if cleaned else _EPHEMERAL_HMAC_SECRET


def is_honeypot_triggered(contact_code: str) -> bool:
    """Return True if the hidden decoy honeypot field was populated by a bot."""
    return bool(contact_code.strip())


def sign_contact_token(
    secret: str,
    *,
    nonce: str | None = None,
    timestamp: int | None = None,
) -> ContactTokenResponse:
    """Generate an HMAC-SHA256 signed challenge binding a random nonce and timestamp."""
    active_nonce = nonce or str(uuid.uuid4())
    active_ts = int(time.time()) if timestamp is None else timestamp
    payload = f"{active_nonce}:{active_ts}".encode()
    signature = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return ContactTokenResponse(nonce=active_nonce, timestamp=active_ts, signature=signature)


def verify_contact_token(
    secret: str,
    *,
    nonce: str,
    timestamp: int,
    signature: str,
    now: float | None = None,
    min_fill_seconds: int = MIN_FILL_SECONDS,
    ttl_seconds: int = TOKEN_TTL_SECONDS,
) -> tuple[bool, str | None]:
    """Verify HMAC signature, minimum human fill time, and token TTL."""
    payload = f"{nonce}:{timestamp}".encode()
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return False, "Invalid contact verification token."

    current = time.time() if now is None else now
    elapsed = current - timestamp
    if elapsed < min_fill_seconds:
        return False, "Form submitted too quickly. Please wait a moment and try again."
    if elapsed > ttl_seconds:
        return False, "Contact form token expired. Please reopen the form and try again."
    return True, None


def send_resend_email(
    *,
    api_key: str,
    from_email: str,
    to_email: str,
    sender_name: str,
    sender_email: str,
    subject: str,
    message: str,
    timeout_seconds: float = 10.0,
) -> None:
    """Dispatch a contact inquiry via the Resend HTTP REST API using stdlib ``urllib``."""
    safe_name = html.escape(sender_name)
    safe_email = html.escape(sender_email)
    safe_subject = html.escape(subject)
    safe_message_html = html.escape(message).replace("\n", "<br/>")

    plain_body = (
        f"New contact inquiry from normify.dev\n"
        f"------------------------------------\n"
        f"Name: {sender_name}\n"
        f"Email: {sender_email}\n"
        f"Subject: {subject}\n\n"
        f"{message}\n"
    )
    html_body = (
        '<div style="font-family:system-ui,-apple-system,sans-serif;max-width:600px;color:#0f172a;">'
        '<h2 style="margin:0 0 12px;">New normify.dev Contact Inquiry</h2>'
        f"<p><strong>Name:</strong> {safe_name}<br/>"
        f"<strong>Email:</strong> {safe_email}<br/>"
        f"<strong>Subject:</strong> {safe_subject}</p>"
        f'<div style="padding:12px 14px;border-radius:8px;background:#f8fafc;border:1px solid #e2e8f0;">'
        f"{safe_message_html}</div>"
        "</div>"
    )

    body = json.dumps(
        {
            "from": from_email,
            "to": [to_email],
            "reply_to": sender_email,
            "subject": f"[normify.dev] {subject}",
            "text": plain_body,
            "html": html_body,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        _RESEND_EMAILS_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "normify-contact/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            status = getattr(resp, "status", 200)
            if not (200 <= status < 300):
                raise RuntimeError(f"Resend API returned unexpected status {status}.")
    except urllib.error.HTTPError as exc:
        err_detail = exc.read().decode("utf-8", errors="replace")[:300]
        logger.warning("Resend email dispatch failed with HTTP %d: %s", exc.code, err_detail)
        raise RuntimeError(f"Email delivery failed (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        logger.warning("Resend email dispatch failed: %s", exc)
        raise RuntimeError("Email delivery service is temporarily unavailable.") from exc
