import asyncio
import logging

from .AlertService import AlertError
from .NegativeScreen import DisplayError


class InterventionPausedError(RuntimeError):
    pass


class InterventionService:
    """Coordinate independent capabilities and the user's local override."""

    _logger = logging.getLogger(__name__)
    _POLL_SECONDS = 0.25

    def __init__(self, display, alerts, pausePath):
        self._display = display
        self._alerts = alerts
        self._pausePath = pausePath
        self._lock = asyncio.Lock()
        self._pauseApplied = False

    @property
    def paused(self):
        return self._pausePath is not None and self._pausePath.exists()

    def _requireEnabled(self):
        if self.paused:
            raise InterventionPausedError("Interventions are paused by the local user")

    async def _snapshot(self):
        return {"paused": self.paused, "display": await self._display.status(), "alerts": self._alerts.status()}

    async def _clear(self, forceDisplay=False):
        try:
            await self._alerts.clear()
        finally:
            status = await self._display.status()
            if forceDisplay or status["mode"] is not None or status["restorePending"]:
                await self._display.restore()

        return await self._snapshot()

    async def displayStatus(self):
        return await self._display.status()

    async def status(self):
        async with self._lock:
            return await self._snapshot()

    async def applyDisplay(self, effect, durationSeconds):
        async with self._lock:
            self._requireEnabled()
            return await self._display.apply(effect, durationSeconds)

    async def restoreDisplay(self):
        async with self._lock:
            return await self._display.restore()

    async def applyAlert(self, kind, options):
        async with self._lock:
            self._requireEnabled()
            return await self._alerts.apply(kind, options)

    async def stopAlert(self, kind):
        async with self._lock:
            return await self._alerts.stop(kind)

    async def clear(self):
        async with self._lock:
            return await self._clear(forceDisplay=True)

    async def _advance(self):
        async with self._lock:
            if self.paused:
                if not self._pauseApplied:
                    self._pauseApplied = True
                    try:
                        await self._clear()
                    except (AlertError, DisplayError):
                        self._logger.exception("Local pause cleanup remains pending")

                # The display's own monitor handles bounded restore retries.
                try:
                    await self._alerts.clear()
                except AlertError:
                    self._logger.exception("Local alert cleanup remains pending")

                return

            self._pauseApplied = False
            await self._alerts.advance()

    async def monitor(self, stopping):
        while not stopping.is_set():
            await self._advance()
            await asyncio.sleep(self._POLL_SECONDS)

    async def close(self):
        async with self._lock:
            try:
                await self._alerts.clear()
            finally:
                await self._display.close()
