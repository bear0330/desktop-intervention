import argparse

from mcp.server.fastmcp import FastMCP

from .APIClient import APIClient
from .Contracts import AlertRequest, OverlayRequest
from .Settings import ClientSettings


class DesktopMCP:
    def __init__(self, client):
        self._client = client
        self.server = FastMCP("desktop-intervention")
        for tool in (self.listDisplayEffects, self.getDisplayStatus, self.setDisplayEffect, self.restoreDisplay,
                     self.listCapabilities, self.getInterventionStatus, self.setAlert, self.stopAlert,
                     self.showOverlay, self.hideOverlay, self.clearAllInterventions):
            self.server.add_tool(tool)

    async def listDisplayEffects(self) -> dict:
        """List the allowed desktop color effects and maximum intervention duration."""
        return await self._client.effects()

    async def getDisplayStatus(self) -> dict:
        """Get the API's managed display lease; this is not live screen telemetry."""
        return await self._client.status()

    async def setDisplayEffect(self, mode: str, durationSeconds: int) -> dict:
        """Apply a user-authorized color effect for a bounded duration. Use listDisplayEffects first."""
        return await self._client.apply(mode, durationSeconds)

    async def restoreDisplay(self) -> dict:
        """Disable the desktop color effect immediately."""
        return await self._client.restore()

    async def listCapabilities(self) -> dict:
        """Discover available display, alert and overlay capabilities, limits and local pause state."""
        return await self._client.capabilities()

    async def getInterventionStatus(self) -> dict:
        """Read managed display and alert lifetimes; not live screen or audio telemetry."""
        return await self._client.interventions()

    async def setAlert(self, kind: str, options: AlertRequest) -> dict:
        """Apply or replace one bounded beep, speech, notification or dialog alert. Alerts coexist with color effects. Supply plain text for speech, notification and dialog. Zero repeat interval plays once."""
        return await self._client.applyAlert(kind, options)

    async def stopAlert(self, kind: str) -> dict:
        """Stop the owned alert of the selected kind, leaving other capabilities unchanged."""
        return await self._client.stopAlert(kind)

    async def showOverlay(self, options: OverlayRequest) -> dict:
        """Show a bounded banner, center or full-screen overlay. Supply plain text, colors, opacity, duration and monitor. dismissOnEscape controls ordinary Escape dismissal. Ctrl+Shift+F12 always pauses locally while the overlay is displayed."""
        return await self._client.showOverlay(options)

    async def hideOverlay(self) -> dict:
        """Hide only the managed overlay."""
        return await self._client.hideOverlay()

    async def clearAllInterventions(self) -> dict:
        """Release all managed color effects and alerts without changing the user's local pause state."""
        return await self._client.clear()


def main():
    parser = argparse.ArgumentParser(description="Desktop Intervention MCP server (stdio)")
    parser.parse_args()

    DesktopMCP(APIClient(ClientSettings.load())).server.run(transport="stdio")


if __name__ == "__main__":
    main()
