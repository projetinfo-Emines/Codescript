"""Thread-safe 5-minute double-scan cooldown guard for attendance counter increments."""

from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Dict, Tuple


COOLDOWN_SECONDS = 300


class CooldownStore:
    """Tracks recent (id_participant, id_formation, target_field) commits in memory."""

    def __init__(self, ttl_seconds: int = COOLDOWN_SECONDS) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._lock = Lock()
        self._entries: Dict[Tuple[int, int, str], datetime] = {}

    def _prune_expired(self, now: datetime) -> None:
        expired = [k for k, ts in self._entries.items() if now - ts >= self._ttl]
        for key in expired:
            del self._entries[key]

    def is_recent(self, id_participant: int, id_formation: int, target_field: str) -> bool:
        """Return True if the exact tuple was committed within the cooldown window."""
        now = datetime.now(timezone.utc)
        key = (id_participant, id_formation, target_field)
        with self._lock:
            self._prune_expired(now)
            ts = self._entries.get(key)
            return ts is not None and (now - ts) < self._ttl

    def mark_committed(self, id_participant: int, id_formation: int, target_field: str) -> None:
        """Record a successful commit timestamp."""
        now = datetime.now(timezone.utc)
        key = (id_participant, id_formation, target_field)
        with self._lock:
            self._prune_expired(now)
            self._entries[key] = now

    def clear(self) -> None:
        """Clear all cooldown entries (useful in automated tests)."""
        with self._lock:
            self._entries.clear()


cooldown_store = CooldownStore()
