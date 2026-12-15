import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .Contracts import Effect
from .NegativeScreen import DisplayError


@dataclass(frozen=True)
class DisplayLease:
    effect: Effect
    deadline: float
    expiresAt: datetime


class RestorePendingError(RuntimeError):
    pass


class DisplayService:
    """Owns requested effects, not the user's actual Windows display state."""

    _MAX_RESTORE_ATTEMPTS = 3
    _POLL_SECONDS = 1
    _logger = logging.getLogger(__name__)

    def __init__(self, display):
        self._display = display
        self._lock = asyncio.Lock()
        self._lease = None
        self._restorePending = False
        self._restoreAttempts = 0

    def _snapshot(self):
        return {
            "mode": self._lease.effect.name.lower() if self._lease else None,
            "expiresAt": self._lease.expiresAt.isoformat() if self._lease else None,
            "restorePending": self._restorePending,
        }

    async def _restore(self):
        self._restorePending = True
        self._restoreAttempts += 1
        await self._display.restore()

        self._lease = None
        self._restorePending = False
        self._restoreAttempts = 0

    async def status(self):
        async with self._lock:
            return self._snapshot()

    async def apply(self, effect, durationSeconds):
        async with self._lock:
            if self._restorePending:
                raise RestorePendingError("Restore the previous display effect first")

            self._lease = DisplayLease(effect, time.monotonic() + durationSeconds,
                                       datetime.now(timezone.utc) + timedelta(seconds=durationSeconds))

            try:
                await self._display.apply(effect)
            except DisplayError:
                self._logger.exception("Display apply failed; attempting restoration")
                try:
                    await self._restore()
                except DisplayError:
                    self._logger.exception("Immediate display restoration failed")
                raise

            return self._snapshot()

    async def restore(self):
        async with self._lock:
            self._restoreAttempts = 0
            await self._restore()
            return self._snapshot()

    async def _expire(self):
        async with self._lock:
            expired = self._lease is not None and time.monotonic() >= self._lease.deadline
            if not (expired or self._restorePending) or self._restoreAttempts >= self._MAX_RESTORE_ATTEMPTS:
                return

            try:
                await self._restore()
            except DisplayError:
                self._logger.exception("Automatic restoration failed (attempt %s)", self._restoreAttempts)

    async def monitor(self, stopping):
        while not stopping.is_set():
            await self._expire()
            await asyncio.sleep(self._POLL_SECONDS)

    async def close(self):
        async with self._lock:
            if self._lease is not None or self._restorePending:
                await self._restore()
