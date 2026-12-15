import argparse

from mcp.server.fastmcp import FastMCP

from .APIClient import APIClient
from .Settings import ClientSettings


class DesktopMCP:
    def __init__(self, client):
        self._client = client
        self.server = FastMCP("desktop-intervention")
        for tool in (self.listDisplayEffects, self.getDisplayStatus, self.setDisplayEffect, self.restoreDisplay):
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


def main():
    parser = argparse.ArgumentParser(description="Desktop Intervention MCP server (stdio)")
    parser.parse_args()

    DesktopMCP(APIClient(ClientSettings.load())).server.run(transport="stdio")


if __name__ == "__main__":
    main()
