"""Kanal-Abstraktion: Ereignisse sind von Zustellkanälen getrennt (Issue #209)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Recipient:
    """Kanal-spezifischer Empfänger; ``ref`` ist eine stabile, nicht-personenbezogene Kennung."""
    channel: str
    ref: str


@dataclass(frozen=True)
class Notice:
    """Kurzer Hinweis samt Link — nie Inhalte interner Nachrichten."""
    text: str
    url: str = ''


class DeliverySkipped(Exception):
    """Zustellung ist nicht (mehr) nötig, z. B. Empfänger gelöscht oder blockiert."""


class RecipientBlocked(Exception):
    """Der Empfänger ist dauerhaft nicht erreichbar (z. B. Bot blockiert) — kein Retry."""


class RateLimited(Exception):
    """Der Kanal verlangt eine Pause; ``retry_after`` in Sekunden."""

    def __init__(self, retry_after: int):
        super().__init__(retry_after)
        self.retry_after = retry_after


class Channel(ABC):
    key: str = ''

    def is_enabled(self) -> bool:
        return True

    @abstractmethod
    def resolve_recipients(self, event) -> list[Recipient]:
        """Empfänger dieses Kanals für ein Ereignis ermitteln."""

    @abstractmethod
    def send(self, recipient: Recipient, notice: Notice) -> None:
        """Hinweis zustellen; Fehler als Exception (Retry/Logging übernimmt die Zustellung)."""


_registry: dict[str, Channel] = {}


def register(channel: Channel) -> Channel:
    if not channel.key:
        raise ValueError('Channel braucht einen key')
    _registry[channel.key] = channel
    return channel


def unregister(key: str) -> None:
    _registry.pop(key, None)


def get_channels() -> list[Channel]:
    return [c for c in _registry.values() if c.is_enabled()]


def get_channel(key: str) -> Channel | None:
    return _registry.get(key)
