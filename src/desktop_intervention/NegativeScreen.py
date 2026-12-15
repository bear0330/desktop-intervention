import asyncio
import logging

import httpx

from .Contracts import Effect


class DisplayError(RuntimeError):
    pass


class NegativeScreen:
    _logger = logging.getLogger(__name__)
    _SELECTION_SETTLE_SECONDS = 0.25
    _ENABLE_SETTLE_SECONDS = 0.5
    _EFFECT_NAMES = {
        Effect.GRAYSCALE: "Grayscale",
        Effect.INVERSION: "Simple Inversion",
        Effect.RED: "Red",
    }

    def __init__(self, client):
        self._client = client

    async def isReady(self):
        try:
            response = await self._client.get("")
        except httpx.ConnectError:
            self._logger.debug("NegativeScreen listener is not available")
            return False
        except httpx.HTTPError as error:
            raise DisplayError("NegativeScreen readiness request failed") from error

        if not response.is_success or not response.text.strip().startswith("NegativeScreen "):
            raise DisplayError("Configured endpoint did not identify itself as NegativeScreen")

        return True

    async def _send(self, command):
        try:
            response = await self._client.post("", content=command.encode("utf-8"))
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise DisplayError("NegativeScreen HTTP request failed") from error

        if response.text.strip() != "Ok.":
            raise DisplayError("NegativeScreen rejected the command")

    async def apply(self, effect):
        command = f"SET {self._EFFECT_NAMES[effect]}"
        # SET is queued on the renderer thread; acknowledgement is not completion.
        await self._send(command)
        await asyncio.sleep(self._SELECTION_SETTLE_SECONDS)
        await self._send("ENABLE")
        await asyncio.sleep(self._ENABLE_SETTLE_SECONDS)

        # Reassert after the renderer has had time to initialize its magnification context.
        await self._send(command)
        await self._send("ENABLE")

    async def restore(self):
        await self._send("DISABLE")
