"""Base notifier interface and result type."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from app.models import Digest, User


@dataclass
class NotificationResult:
    """Outcome of a single notification send attempt."""

    success: bool
    channel_type: str
    error: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseNotifier(ABC):
    """Abstract base for all notification channel implementations."""

    channel_type: str = ""

    @abstractmethod
    async def send(
        self,
        config: dict[str, Any],
        digest: Digest,
        user: User,
    ) -> NotificationResult:
        """Send a digest notification. *config* comes from NotificationChannel.config."""
        ...

    @abstractmethod
    async def verify(self, config: dict[str, Any]) -> bool:
        """Verify that the channel configuration is valid / reachable."""
        ...
