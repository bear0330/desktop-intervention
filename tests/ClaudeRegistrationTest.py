# SPDX-License-Identifier: BSD-3-Clause
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_intervention.ClientRegistration import ClientRegistration
from desktop_intervention.Installation import Installation


@unittest.skipUnless(os.name == "posix", "Windows runs the executable substitute in the packaged setup scenario")
class ClaudeRegistrationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        root = Path(__file__).resolve().parent.parent
        for name in ("install.config.json", "config.example.json"):
            shutil.copy2(root / name, directory / name)

        fixture = root / "tests" / "fixtures" / "ClaudeCLISubstitute.py"
        executable = directory / "claude"
        executable.write_text(f"#!{sys.executable}\n" + fixture.read_text(encoding="utf-8"), encoding="utf-8")
        executable.chmod(0o700)

        self.state = directory / "claude-state.json"
        installation = Installation(directory)
        installation.initialize()
        environment = {"CLAUDE_CLI_PATH": str(executable), "CLAUDE_TEST_STATE": str(self.state)}
        self.enterContext(patch.dict(os.environ, environment, clear=True))
        self.registration = ClientRegistration(installation)
        self.logPath = directory / "mcp-registration.log"

    def testFirstRegistrationWithNoExistingServer(self):
        """Regression: Claude Code returns a new missing-server message on first installation."""
        failures = self.registration.run(targets=["claude-code"])
        self.assertEqual(failures, [], "A missing old server must not prevent installation")
        self.assertTrue(self.state.exists(), "Claude Code must receive the new MCP registration")
        entry = json.loads(self.state.read_text(encoding="utf-8"))
        self.assertEqual(entry["command"], sys.executable, "The installed executable must be registered")

        failures = self.registration.run(targets=["claude-code"])
        self.assertEqual(failures, [], "An existing registration must also support overwrite")
        self.assertTrue(self.state.exists(), "Upgrade must leave the server registered")

        failures = self.registration.run(uninstall=True, targets=["claude-code"])
        self.assertEqual(failures, [], "Uninstall must remove the registered server")
        self.assertFalse(self.state.exists(), "Claude Code registration must be removed")
        self.assertNotIn(os.environ["DESKTOP_INTERVENTION_TOKEN"], self.logPath.read_text(encoding="utf-8"),
                         "Registration logs must not expose the API token")
