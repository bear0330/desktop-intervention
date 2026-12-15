import asyncio
import logging

from .NegativeScreen import DisplayError


class NegativeScreenLifecycle:
    _logger = logging.getLogger(__name__)
    _START_TIMEOUT_SECONDS = 15
    _POLL_SECONDS = 0.2
    _RESTORE_SETTLE_SECONDS = 1

    def __init__(self, process, display):
        self._process = process
        self._display = display

    async def _waitUntilReady(self):
        deadline = asyncio.get_running_loop().time() + self._START_TIMEOUT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            if not self._process.running:
                raise DisplayError("NegativeScreen exited before its API became ready")
            if await self._display.isReady():
                return

            await asyncio.sleep(self._POLL_SECONDS)

        raise DisplayError("NegativeScreen API did not become ready; check EnableApi and ApiListeningUri")

    async def start(self):
        if await self._display.isReady():
            self._logger.info("Using an existing NegativeScreen instance")
            return

        self._process.start()
        try:
            await self._waitUntilReady()
            await self._display.restore()
        except Exception:
            self._logger.exception("NegativeScreen startup failed")
            await self._process.stop()
            raise

    async def close(self):
        if not self._process.running:
            return

        # NegativeScreen acknowledges DISABLE before its desktop control loop finishes.
        await self._display.restore()
        await asyncio.sleep(self._RESTORE_SETTLE_SECONDS)
        await self._process.stop()
