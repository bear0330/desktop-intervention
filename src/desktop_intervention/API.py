import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from importlib.metadata import version

import httpx
import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .AutoHotkey import AutoHotkey
from .ProcessInterventionService import ProcessInterventionError, ProcessInterventionService
from .Contracts import AlertKind, AlertRequest, DisplayResource, Effect, InterventionResource, OverlayMode, OverlayRequest
from .DisplayService import DisplayService, RestorePendingError
from .InterventionService import InterventionPausedError, InterventionService
from .NegativeScreen import DisplayError, NegativeScreen
from .NirCmd import NirCmd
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
        self._display = DisplayService(display)
        self._nirCmd = NirCmd(settings.nirCmdExecutable)
        self._autoHotkey = AutoHotkey(settings.autoHotkeyExecutable, settings.pausePath)
        self._service = InterventionService(self._display, ProcessInterventionService(self._nirCmd),
                                            ProcessInterventionService(self._autoHotkey), settings.pausePath)

        self.app = FastAPI(title="Desktop Intervention", version=version("desktop-intervention"), lifespan=self._lifespan,
                           dependencies=[Depends(self._authenticate)])

        self.app.add_api_route(DisplayResource.EFFECTS, self.effects, methods=["GET"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.status, methods=["GET"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.apply, methods=["PUT"])
        self.app.add_api_route(DisplayResource.INTERVENTION, self.restore, methods=["DELETE"])
        self.app.add_api_route(InterventionResource.CAPABILITIES, self.capabilities, methods=["GET"])
        self.app.add_api_route(InterventionResource.INTERVENTIONS, self.interventions, methods=["GET"])
        self.app.add_api_route(InterventionResource.INTERVENTIONS, self.clear, methods=["DELETE"])
        self.app.add_api_route(InterventionResource.ALERT, self.applyAlert, methods=["PUT"])
        self.app.add_api_route(InterventionResource.ALERT, self.stopAlert, methods=["DELETE"])

        self.app.add_api_route(InterventionResource.OVERLAY, self.showOverlay, methods=["PUT"])
        self.app.add_api_route(InterventionResource.OVERLAY, self.hideOverlay, methods=["DELETE"])

        for error in (DisplayError, ProcessInterventionError):
            self.app.add_exception_handler(error, self._backendFailure)
        for error in (RestorePendingError, InterventionPausedError):
            self.app.add_exception_handler(error, self._conflict)

    async def _authenticate(self, credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
        if credentials is None or not hmac.compare_digest(credentials.credentials.encode(), self._settings.token.encode()):
            raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})

    @asynccontextmanager
    async def _lifespan(self, app):
        try:
            await self._lifecycle.start()
            stopping = asyncio.Event()
            monitors = [asyncio.create_task(service.monitor(stopping)) for service in (self._display, self._service)]
            try:
                yield
            finally:
                stopping.set()
                try:
                    await asyncio.gather(*monitors)
                finally:
                    try:
                        await self._service.close()
                    finally:
                        await self._lifecycle.close()
        finally:
            await self._client.aclose()

    async def _backendFailure(self, request, error):
        self._logger.error("Desktop backend request failed", exc_info=error)
        return JSONResponse({"detail": str(error)}, status_code=502)

    async def _conflict(self, request, error):
        self._logger.info("Intervention refused: %s", error)
        return JSONResponse({"detail": str(error)}, status_code=409)

    def _alertKind(self, kind):
        try:
            return AlertKind.fromName(kind)
        except ValueError as error:
            self._logger.info("Rejected unknown alert kind")
            raise HTTPException(status_code=422, detail=str(error)) from error

    async def effects(self):
        return {"effects": [effect.name.lower() for effect in Effect],
                "maxDurationSeconds": DisplayResource.MAX_DURATION_SECONDS}

    async def status(self):
        return await self._service.displayStatus()

    async def apply(self, request: DisplayRequest):
        try:
            effect = Effect.fromName(request.mode)
        except ValueError as error:
            self._logger.info("Rejected unknown display effect")
            raise HTTPException(status_code=422, detail=str(error)) from error

        return await self._service.applyDisplay(effect, request.durationSeconds)

    async def restore(self):
        return await self._service.restoreDisplay()

    async def capabilities(self):
        return {**await self.effects(),
                "alertKinds": [kind.name.lower() for kind in AlertKind] if self._nirCmd.available else [],
                "alertOptions": AlertRequest.model_json_schema(),
                "minRepeatIntervalSeconds": InterventionResource.MIN_REPEAT_SECONDS,
                "overlayAvailable": self._autoHotkey.available,
                "overlayModes": [mode.name.lower() for mode in OverlayMode],
                "overlayOptions": OverlayRequest.model_json_schema(),
                "paused": self._service.paused}

    async def interventions(self):
        return await self._service.status()

    async def applyAlert(self, kind: str, options: AlertRequest):
        alertKind = self._alertKind(kind)
        try:
            return await self._service.applyAlert(alertKind, options)
        except ValueError as error:
            self._logger.info("Rejected invalid alert options")
            raise HTTPException(status_code=422, detail=str(error)) from error

    async def stopAlert(self, kind: str):
        return await self._service.stopAlert(self._alertKind(kind))

    async def showOverlay(self, options: OverlayRequest):
        return await self._service.showOverlay(options)

    async def hideOverlay(self):
        return await self._service.hideOverlay()

    async def clear(self):
        return await self._service.clear()


def createApp():
    return DesktopAPI(APISettings.load()).app


def main():
    settings = APISettings.load()
    uvicorn.run(DesktopAPI(settings).app, host="127.0.0.1", port=settings.port)


if __name__ == "__main__":
    main()
