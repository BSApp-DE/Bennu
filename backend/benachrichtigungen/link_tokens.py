"""Einmal-Tokens zum Verknüpfen eines Telegram-Chats mit einem Benutzerkonto (Issue #213)."""
import datetime
import hashlib
import re

LINK_TOKEN_TTL = datetime.timedelta(minutes=10)
LINK_TOKEN_PATTERN = re.compile(r'^[A-Za-z0-9_-]{20,64}$')  # token_urlsafe(24) → 32 Zeichen


def hash_link_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
