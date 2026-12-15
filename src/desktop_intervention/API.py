import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .Contracts import DisplayResource, Effect
from .DisplayService import DisplayService, RestorePendingError
from .NegativeScreen import DisplayError, NegativeScreen
from .NegativeScreenLifecycle import NegativeScreenLifecycle
from .Process import ManagedProcess
from .Settings import APISettings


class DisplayRequest(BaseModel):
    mode: str
    durationSeconds: int = Field(strict=True, ge=1, le=DisplayResource.MAX_DURATION_SECONDS)


class DesktopAPI:
    _logger = logging.getLogger(__name__)

    def __init__(self, settings):
        self._settings = settings
        self._client = httpx.AsyncClient(base_url=settings.negativeScreenURL, timeout=3, trust_env=False)
        display = NegativeScreen(self._client)
        self._lifecycle = NegativeScreenLifecycle(ManagedProcess(settings.negativeScreenExecutable), display)
        self._service = DisplayService(display)

        self.app = FastAPI(title="Desktop Intervention", version="0.1.0", lifespan=self._lifespan,
                           dependencies=[Depends(self._authenticate)])

        self.app.add_api_route(DisplayResource.EFFECTS, self.effects, methods=["GET"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.status, methods=["GET"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.apply, methods=["PUT"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.restore, methods=["DELETE"])

    async def _authenticate(self, credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
        if credentials is None or not hmac.compare_digest(credentials.credentials.encode(), self._settings.token.encode()):
            raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})

    @asynccontextmanager
    async def _lifespan(self, app):
        try:
            await self._lifecycle.start()
            stopping = asyncio.Event()
            monitor = asyncio.create_task(self._service.monitor(stopping))
            try:
                yield
            finally:
                stopping.set()
                await monitor
                await self._service.close()
                await self._lifecycle.close()
        finally:
            await self._client.aclose()

    async def effects(self):
        return {"effects": [effect.name.lower() for effect in Effect],
                "maxDurationSeconds": DisplayResource.MAX_DURATION_SECONDS}

    async def status(self):
        return await self._service.status()

    async def apply(self, request: DisplayRequest):
        try:
            effect = Effect.fromName(request.mode)
        except ValueError as error:
            self._logger.info("Rejected unknown display effect")
            raise HTTPException(status_code=422, detail=str(error)) from error

        try:
            return await self._service.apply(effect, request.durationSeconds)
        except RestorePendingError as error:
            self._logger.warning("Apply refused while restoration is pending")
            raise HTTPException(status_code=409, detail=str(error)) from error
        except DisplayError as error:
            self._logger.exception("Display apply request failed")
            raise HTTPException(status_code=502, detail=str(error)) from error

    async def restore(self):
        try:
            return await self._service.restore()
        except DisplayError as error:
            self._logger.exception("Display restore request failed")
            raise HTTPException(status_code=502, detail=str(error)) from error


def createApp():
    return DesktopAPI(APISettings.load()).app


def main():
    settings = APISettings.load()
    uvicorn.run(DesktopAPI(settings).app, host="127.0.0.1", port=settings.port)


if __name__ == "__main__":
    main()
