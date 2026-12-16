import asyncio
import logging

from .Contracts import AlertKind, OverlayKind
from .ProcessInterventionService import ProcessInterventionError
from .NegativeScreen import DisplayError


class InterventionPausedError(RuntimeError):
    pass


class InterventionService:
    """Coordinate independent capabilities and the user's local override."""

    _logger = logging.getLogger(__name__)
    _POLL_SECONDS = 0.25

    def __init__(self, display, alerts, overlay, pausePath):
        self._display = display
        self._alerts = alerts
        self._overlay = overlay
        self._pausePath = pausePath
        self._lock = asyncio.Lock()
        self._pauseApplied = False

    @property
    def paused(self):
        return self._pausePath.exists()

    def _requireEnabled(self):
        if self.paused:
            raise InterventionPausedError("Interventions are paused by the local user")

    async def _snapshot(self):
        return {"paused": self.paused, "display": await self._display.status(), "alerts": self._alerts.status(),
                "overlay": self._overlay.status().get(OverlayKind.OVERLAY.name.lower())}

    async def _clearProcesses(self):
        try:
            await self._alerts.clear()
        finally:
            await self._overlay.clear()

    async def _clear(self, forceDisplay=False):
        try:
            await self._clearProcesses()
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
            if kind != AlertKind.BEEP and not options.message.strip():
                raise ValueError("This alert requires a message")

            return await self._alerts.apply(kind, options, options.repeatIntervalSeconds)

    async def stopAlert(self, kind):
        async with self._lock:
            return await self._alerts.stop(kind)

    async def showOverlay(self, options):
        async with self._lock:
            self._requireEnabled()
            await self._overlay.apply(OverlayKind.OVERLAY, options)
            return await self._snapshot()

    async def hideOverlay(self):
        async with self._lock:
            await self._overlay.stop(OverlayKind.OVERLAY)
            return await self._snapshot()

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
                    except (ProcessInterventionError, DisplayError):
                        self._logger.exception("Local pause cleanup remains pending")

                # The display's own monitor handles bounded restore retries.
                try:
                    await self._clearProcesses()
                except ProcessInterventionError:
                    self._logger.exception("Local alert cleanup remains pending")

                return

            self._pauseApplied = False
            await self._alerts.advance()
            await self._overlay.advance()

    async def monitor(self, stopping):
        while not stopping.is_set():
            await self._advance()
            await asyncio.sleep(self._POLL_SECONDS)

    async def close(self):
        async with self._lock:
            try:
                await self._clearProcesses()
            finally:
                await self._display.close()
