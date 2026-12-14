import httpx

from .Contracts import Effect


class DisplayError(RuntimeError):
    pass


class NegativeScreen:
    _EFFECT_NAMES = {
        Effect.GRAYSCALE: "Grayscale",
        Effect.INVERSION: "Simple Inversion",
        Effect.RED: "Red",
    }

    def __init__(self, client):
        self._client = client

    async def _send(self, command):
        try:
            response = await self._client.post("", content=command.encode("utf-8"))
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise DisplayError("NegativeScreen HTTP request failed") from error

        if response.text.strip() != "Ok.":
            raise DisplayError("NegativeScreen rejected the command")

    async def apply(self, effect):
        await self._send(f"SET {self._EFFECT_NAMES[effect]}")
        await self._send("ENABLE")

    async def restore(self):
        await self._send("DISABLE")
