# SPDX-License-Identifier: BSD-3-Clause
import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from desktop_intervention.Contracts import DisplayResource


class SubstituteServer(ThreadingHTTPServer):
    def __init__(self, address, handler):
        super().__init__(address, handler)
        self.commands = []
        self.rejectRed = True
        self.active = False
        self.visibleEffect = "Simple Inversion"
        self.readyAt = 0.0


class NegativeScreenSubstitute(BaseHTTPRequestHandler):
    def _writeResponse(self, body):
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._writeResponse(b"NegativeScreen test.\r\n")

    def do_POST(self):
        command = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self.server.commands.append(command)
        body = b"Ok.\r\n"
        if command == "SET Red" and self.server.rejectRed:
            body = b"Effect not found.\r\n"
        elif command.startswith("SET "):
            # Model the reported startup race: a newly enabled renderer can retain the old effect.
            if self.server.active and time.monotonic() >= self.server.readyAt:
                self.server.visibleEffect = command[4:]
        elif command == "ENABLE" and not self.server.active:
            self.server.active = True
            self.server.readyAt = time.monotonic() + 0.15
        elif command == "DISABLE":
            self.server.active = False

        self._writeResponse(body)


class CoreFlowTest(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def _availablePort():
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            return listener.getsockname()[1]

    def _stopProcess(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
            raise

    def _stopSubstitute(self):
        self.substitute.shutdown()
        self.substitute.server_close()
        self.thread.join(timeout=5)

    async def _waitFor(self, predicate, timeout=10):
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            if await predicate():
                return
            await asyncio.sleep(0.1)

        self.fail("Expected condition did not occur before timeout")

    async def _ready(self):
        try:
            response = await self.client.get(DisplayResource.EFFECTS)
            return response.status_code == 200
        except httpx.ConnectError:
            return False

    async def _restored(self):
        response = await self.client.get(DisplayResource.INTERVENTION)
        response.raise_for_status()
        return response.json()["mode"] is None

    async def asyncSetUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        upstreamURL = os.environ.get("DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL")
        self.substitute = None
        if not upstreamURL:
            self.substitute = SubstituteServer(("127.0.0.1", 0), NegativeScreenSubstitute)
            self.thread = threading.Thread(target=self.substitute.serve_forever, daemon=True)
            self.thread.start()
            self.addCleanup(self._stopSubstitute)
            upstreamURL = f"http://127.0.0.1:{self.substitute.server_port}/"

        self.directory = Path(temporary.name)
        self.alertLog = self.directory / "alerts.jsonl"
        executable = os.environ.get("DESKTOP_INTERVENTION_TEST_NIRCMD")
        if not executable and os.name == "posix":
            fixture = Path(__file__).parent / "fixtures" / "NirCmdSubstitute.py"
            substitute = self.directory / "nircmd"
            substitute.write_text(f"#!{sys.executable}\n" + fixture.read_text(encoding="utf-8"), encoding="utf-8")
            substitute.chmod(0o700)
            executable = str(substitute)

        self.alertExecutable = executable
        port = self._availablePort()
        config = Path(temporary.name) / "config.json"
        config.write_text(json.dumps({"api_port": port, "negative_screen_url": upstreamURL,
                                      "nircmd_executable": executable or "tools/nircmd.exe"}), encoding="utf-8")
        token = secrets.token_hex(32)
        self.environment = dict(os.environ, DESKTOP_INTERVENTION_CONFIG=str(config),
                                DESKTOP_INTERVENTION_TEST_ALERT_LOG=str(self.alertLog),
                                DESKTOP_INTERVENTION_TOKEN=token, DESKTOP_INTERVENTION_API_URL=f"http://127.0.0.1:{port}")

        binary = os.environ.get("DESKTOP_INTERVENTION_TEST_BINARY")
        self.apiCommand = [binary, "api"] if binary else [sys.executable, "-m", "desktop_intervention.API"]
        self.mcpCommand = [binary] if binary else [sys.executable, "-m", "desktop_intervention.MCP"]
        self.process = subprocess.Popen(self.apiCommand, env=self.environment)
        self.addCleanup(self._stopProcess)
        self.client = httpx.AsyncClient(base_url=self.environment["DESKTOP_INTERVENTION_API_URL"],
                                       headers={"Authorization": f"Bearer {token}"}, trust_env=False)
        self.addAsyncCleanup(self.client.aclose)
        await self._waitFor(self._ready)
        self.addAsyncCleanup(self.client.delete, DisplayResource.INTERVENTION)
        if self.alertExecutable:
            self.addAsyncCleanup(self.client.delete, "/api/v1/interventions")

    async def testAssistantInterventionCore(self):
        """An assistant discovers, applies, replaces and releases an effect through real MCP and HTTP."""
        parameters = StdioServerParameters(command=self.mcpCommand[0], args=self.mcpCommand[1:],
                                           env=self.environment)
        async with stdio_client(parameters) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tools = await session.list_tools()
                self.assertIn("setDisplayEffect", [tool.name for tool in tools.tools], "MCP must expose the display tool")
                result = await session.call_tool("listDisplayEffects", {})
                self.assertFalse(result.isError, "MCP must retrieve the API capabilities")

                result = await session.call_tool("setDisplayEffect", {"mode": "grayscale", "durationSeconds": 15})
                self.assertFalse(result.isError, "Authorized grayscale must succeed")
                response = await self.client.get(DisplayResource.INTERVENTION)
                self.assertEqual(response.json()["mode"], "grayscale", "API must track the requested effect")

                denied = await self.client.put(DisplayResource.INTERVENTION, headers={"Authorization": "Bearer wrong"},
                                               json={"mode": "inversion", "durationSeconds": 15})
                self.assertEqual(denied.status_code, 401, "An unauthorized assistant must not change the effect")
                invalid = await self.client.put(DisplayResource.INTERVENTION,
                                                json={"mode": "inversion", "durationSeconds": 901})
                self.assertEqual(invalid.status_code, 422, "Unbounded effects must be rejected")

                result = await session.call_tool("setDisplayEffect", {"mode": "inversion", "durationSeconds": 2})
                self.assertFalse(result.isError, "The assistant must be able to replace an active effect")
                await self._waitFor(self._restored)

                result = await session.call_tool("setDisplayEffect", {"mode": "grayscale", "durationSeconds": 15})
                self.assertFalse(result.isError, "A new effect must be possible after expiration")
                result = await session.call_tool("restoreDisplay", {})
                self.assertFalse(result.isError, "Explicit restoration must succeed")
                self.assertTrue(await self._restored(), "The managed lease must be cleared")

        if self.substitute is not None:
            self.assertEqual(self.substitute.commands,
                             ["SET Grayscale", "ENABLE", "SET Grayscale", "ENABLE",
                              "SET Simple Inversion", "ENABLE", "SET Simple Inversion", "ENABLE", "DISABLE",
                              "SET Grayscale", "ENABLE", "SET Grayscale", "ENABLE", "DISABLE"], "Backend commands must match the entire user flow")

    async def testFirstRedRequestAppliesAfterRendererStartup(self):
        """Regression: one API request must select red even if the first backend SET is lost."""
        if self.substitute is None:
            self.skipTest("This scenario requires the isolated timing substitute")

        self.substitute.rejectRed = False
        response = await self.client.put(DisplayResource.INTERVENTION, json={"mode": "red", "durationSeconds": 10})
        self.assertEqual(response.status_code, 200, "The assistant's single request must succeed")
        self.assertEqual(self.substitute.visibleEffect, "Red", "A successful request must not leave the previous inversion")
        restored = await self.client.delete(DisplayResource.INTERVENTION)
        self.assertEqual(restored.status_code, 200, "Restoration must remain available")
        self.assertFalse(self.substitute.active, "The display must be disabled after restoration")

    async def testRejectedEffectDoesNotLeaveAnActiveLease(self):
        """An external effect rejection must be reported and restored."""
        if self.substitute is None:
            self.skipTest("This scenario requires the isolated rejection substitute")

        response = await self.client.put(DisplayResource.INTERVENTION, json={"mode": "red", "durationSeconds": 15})
        self.assertEqual(response.status_code, 502, "A rejected NegativeScreen command must not report success")
        self.assertTrue(await self._restored(), "A failed apply must not leave an active lease")
        self.assertEqual(self.substitute.commands, ["SET Red", "DISABLE"], "Rollback must disable the display effect")

    async def testAssistantCombinesAndReleasesAlerts(self):
        """An assistant combines a display effect and multiple independent alerts through real MCP."""
        if not self.alertExecutable:
            self.skipTest("Requires the configured external NirCmd substitute")

        parameters = StdioServerParameters(command=self.mcpCommand[0], args=self.mcpCommand[1:],
                                           env=self.environment)
        async with stdio_client(parameters) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                result = await session.call_tool("listCapabilities", {})
                self.assertFalse(result.isError, "Assistant must discover available capabilities")
                result = await session.call_tool("setDisplayEffect", {"mode": "grayscale", "durationSeconds": 30})
                self.assertFalse(result.isError, "Display intervention must remain usable")
                for kind, options in (("beep", {"durationSeconds": 30}),
                                      ("speech", {"durationSeconds": 30, "message": "Example text"}),
                                      ("dialog", {"durationSeconds": 30, "message": "Example dialog"})):
                    result = await session.call_tool("setAlert", {"kind": kind, "options": options})
                    self.assertFalse(result.isError, f"The {kind} alert must succeed")

                async def commandsStarted():
                    if not self.alertLog.exists():
                        return False
                    return all(name in self.alertLog.read_text(encoding="utf-8")
                               for name in ('"beep"', '"speak"', '"infobox"'))

                await self._waitFor(commandsStarted)
                status = (await self.client.get("/api/v1/interventions")).json()
                self.assertEqual(status["display"]["mode"], "grayscale", "Alerts must not replace the display effect")
                self.assertEqual(set(status["alerts"]), {"beep", "speech", "dialog"}, "Independent alerts must coexist")
                denied = await self.client.put("/api/v1/alerts/speech", json={"message": "~$clipboard$", "durationSeconds": 5})
                self.assertEqual(denied.status_code, 422, "NirCmd variable expansion must be rejected")

                result = await session.call_tool("clearAllInterventions", {})
                self.assertFalse(result.isError, "Assistant must be able to release all interventions")
                status = (await self.client.get("/api/v1/interventions")).json()
                self.assertIsNone(status["display"]["mode"], "Color must be restored")
                self.assertEqual(status["alerts"], {}, "All owned alert processes must be stopped")

                (self.directory / "pause.request").touch()
                denied = await self.client.put("/api/v1/alerts/beep", json={"durationSeconds": 5})
                self.assertEqual(denied.status_code, 409, "Local pause must prevent remote intervention")
                (self.directory / "pause.request").unlink()
                result = await self.client.put("/api/v1/alerts/notification",
                                               json={"message": "Example", "durationSeconds": 1})
                self.assertEqual(result.status_code, 200, "Local resume must allow a new alert")

                async def alertExpired():
                    status = (await self.client.get("/api/v1/interventions")).json()
                    return status["alerts"] == {}

                await self._waitFor(alertExpired)
