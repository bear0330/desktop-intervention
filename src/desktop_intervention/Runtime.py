import asyncio
import hmac
import logging
from contextlib import asynccontextmanager

import uvicorn
from starlette.responses import JSONResponse

from .API import DesktopAPI
from .APIClient import APIClient
from .MCP import DesktopMCP
from .Settings import APISettings, ClientSettings


class BearerProtectedMCP:
    def __init__(self, app, token):
        self._app = app
        self._expected = ("Bearer " + token).encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            credentials = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(credentials, self._expected):
                response = JSONResponse({"detail": "Authentication required"}, status_code=401,
                                        headers={"WWW-Authenticate": "Bearer"})
                await response(scope, receive, send)
                return

        await self._app(scope, receive, send)


class DesktopRuntime:
    _logger = logging.getLogger(__name__)

    def __init__(self, settings, stopPath):
        self._stopPath = stopPath
        self._api = DesktopAPI(settings)

        clientSettings = ClientSettings(f"http://127.0.0.1:{settings.port}", settings.token)
        self._mcp = DesktopMCP(APIClient(clientSettings)).server
        self._mcp.settings.streamable_http_path = "/"
        self._mcp.settings.stateless_http = True
        self._mcp.settings.json_response = True

        mcpApp = self._mcp.streamable_http_app()
        self._api.app.mount("/mcp", BearerProtectedMCP(mcpApp, settings.token))

        self._apiLifespan = self._api.app.router.lifespan_context
        self._api.app.router.lifespan_context = self._lifespan
        config = uvicorn.Config(self._api.app, host="127.0.0.1", port=settings.port, timeout_graceful_shutdown=10)
        self._server = uvicorn.Server(config)

    async def _watchStop(self):
        while not self._server.should_exit:
            if self._stopPath.exists():
                self._logger.info("Local shutdown requested")
                self._server.should_exit = True
                return

            await asyncio.sleep(0.25)

    @asynccontextmanager
    async def _lifespan(self, app):
        async with self._apiLifespan(app), self._mcp.session_manager.run():
            watcher = asyncio.create_task(self._watchStop())
            try:
                yield
            finally:
                self._server.should_exit = True
                await watcher

    def run(self):
        self._server.run()
        if not self._server.started:
            raise RuntimeError("Desktop Intervention did not start")


def main(stopPath):
    DesktopRuntime(APISettings.load(), stopPath).run()
