# SPDX-License-Identifier: BSD-3-Clause
import asyncio
import os
import secrets
import socket
import tempfile
import unittest
from pathlib import Path

import httpx

from desktop_intervention.API import DesktopAPI
from desktop_intervention.Contracts import DisplayResource
from desktop_intervention.Process import ManagedProcess
from desktop_intervention.Settings import APISettings


@unittest.skipUnless(os.name == "posix", "Executable HTTP substitute requires a POSIX shebang")
class ProcessLifecycleTest(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def _availablePort():
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            return listener.getsockname()[1]

    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory(prefix="desktop intervention ")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.commandsPath = self.directory / "commands.txt"
        self.executable = self.directory / "Negative Screen"
        self.port = self._availablePort()
        self.upstreamURL = f"http://127.0.0.1:{self.port}/"

        fixture = Path(__file__).parent / "fixtures" / "NegativeScreenSubstitute.py"
        source = fixture.read_text(encoding="utf-8").replace("PORT = 8990", f"PORT = {self.port}")
        self.executable.write_text("#!/usr/bin/env python3\n" + source, encoding="utf-8")
        self.executable.chmod(0o700)

        self.upstream = httpx.AsyncClient(base_url=self.upstreamURL, timeout=1, trust_env=False)
        self.addAsyncCleanup(self.upstream.aclose)
        self.settings = APISettings(secrets.token_hex(32), self._availablePort(), self.upstreamURL,
                                    self.executable, self.directory / "nircmd.exe",
                                    self.directory / "AutoHotkey64.exe", self.directory / "pause.request")

    async def _waitForUpstream(self):
        deadline = asyncio.get_running_loop().time() + 10
        while asyncio.get_running_loop().time() < deadline:
            try:
                response = await self.upstream.get("")
                if response.is_success:
                    return
            except httpx.ConnectError:
                await asyncio.sleep(0.1)

        self.fail("External test process must become ready")

    async def testAPIStartsAndStopsConfiguredExecutable(self):
        """A user starts the API without manually starting NegativeScreen."""
        api = DesktopAPI(self.settings)
        async with api.app.router.lifespan_context(api.app):
            response = await self.upstream.get("")
            self.assertEqual(response.status_code, 200, "The configured executable must start its HTTP listener")

            transport = httpx.ASGITransport(app=api.app)
            headers = {"Authorization": f"Bearer {self.settings.token}"}
            async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers) as client:
                result = await client.put(DisplayResource.INTERVENTION, json={"mode": "grayscale", "durationSeconds": 15})
                self.assertEqual(result.status_code, 200, "The newly started executable must accept an intervention")

        with self.assertRaises(httpx.ConnectError, msg="API shutdown must terminate its own process"):
            await self.upstream.get("")

        commands = self.commandsPath.read_text(encoding="utf-8").splitlines()
        self.assertEqual(commands, ["DISABLE", "SET Grayscale", "ENABLE", "SET Grayscale", "ENABLE", "DISABLE", "DISABLE"],
                         "Startup and shutdown must disable the effect")

    async def testAPIDoesNotTerminateExistingExecutable(self):
        """A user has already started NegativeScreen before opening the API."""
        external = ManagedProcess(self.executable)
        external.start()
        self.addAsyncCleanup(external.stop)
        await self._waitForUpstream()

        api = DesktopAPI(self.settings)
        async with api.app.router.lifespan_context(api.app):
            self.assertTrue(external.running, "Existing process must remain running")

        self.assertTrue(external.running, "API shutdown must not terminate an external process")
        self.assertEqual((await self.upstream.get("")).status_code, 200, "External endpoint must remain available")
