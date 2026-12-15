import asyncio
import os
from pathlib import Path
import unittest

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


@unittest.skipUnless(os.environ.get("DESKTOP_INTERVENTION_TEST_INSTALLED_URL"), "Requires installed Windows runtime")
class InstalledRuntimeTest(unittest.IsolatedAsyncioTestCase):
    async def testInstalledAPIAndMCP(self):
        """Setup starts both authenticated transports without a separate launch."""
        url = os.environ["DESKTOP_INTERVENTION_TEST_INSTALLED_URL"]
        token = os.environ["DESKTOP_INTERVENTION_TEST_INSTALLED_TOKEN"]
        headers = {"Authorization": f"Bearer {token}"}

        async with httpx.AsyncClient(base_url=url, trust_env=False) as client:
            denied = await client.post("/mcp/", json={})
            self.assertEqual(denied.status_code, 401, "The mounted MCP endpoint must enforce authentication")

            capabilities = await client.get("/api/v1/display/effects", headers=headers)
            self.assertEqual(capabilities.status_code, 200, "Setup must start the API")

        async with streamablehttp_client(url + "/mcp/", headers=headers) as (reader, writer, _sessionID):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                try:
                    applied = await session.call_tool("setDisplayEffect", {"mode": "grayscale", "durationSeconds": 15})
                    self.assertFalse(applied.isError, "HTTP MCP must apply an effect through the API")
                    logPath = os.environ.get("DESKTOP_INTERVENTION_TEST_INSTALLED_ALERT_LOG")
                    if logPath:
                        await self._verifyInstalledAlerts(session, Path(logPath))
                finally:
                    restored = await session.call_tool("restoreDisplay", {})
                    self.assertFalse(restored.isError, "HTTP MCP must restore the display")

    async def _verifyInstalledAlerts(self, session, logPath):
        result = await session.call_tool("setAlert", {"kind": "dialog", "options": {
            "message": "Installed alert test", "durationSeconds": 15}})
        self.assertFalse(result.isError, "Installed MCP must launch the selected NirCmd executable")

        deadline = asyncio.get_running_loop().time() + 10
        try:
            while asyncio.get_running_loop().time() < deadline:
                if logPath.exists() and '"win", "settopmost", "process"' in logPath.read_text(encoding="utf-8"):
                    break

                await asyncio.sleep(0.1)
            else:
                self.fail("Selected executable must receive the dialog promotion command")

            status = await session.call_tool("getInterventionStatus", {})
            self.assertFalse(status.isError, "Installed MCP must report combined interventions")
        finally:
            cleared = await session.call_tool("clearAllInterventions", {})
            self.assertFalse(cleared.isError, "Installed MCP must clear the display and alert")
