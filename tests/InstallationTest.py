# SPDX-License-Identifier: BSD-3-Clause
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import os

from desktop_intervention.Installation import Installation


class InstallationTest(unittest.TestCase):
    def testInstallAndUpgradePreserveLocalSettings(self):
        """A user installs, selects an executable, and upgrades without losing credentials."""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "config.example.json").write_text('{"api_port": 8765}', encoding="utf-8")
            executable = directory / "Negative Screen.exe"
            executable.touch()
            installation = Installation(directory)

            autoHotkey = directory / "Portable AutoHotkey.exe"
            autoHotkey.touch()
            installation.initialize(executable, autoHotkeyExecutable=autoHotkey)

            originalToken = installation.tokenPath.read_text(encoding="utf-8")
            config = json.loads(installation.configPath.read_text(encoding="utf-8"))
            self.assertEqual(config["negative_screen_executable"], str(executable.resolve()), "Chosen executable must be retained")
            self.assertEqual(config["autohotkey_executable"], str(autoHotkey.resolve()), "Chosen interpreter must be retained")
            self.assertEqual(len(originalToken.strip()), 64, "Installation must generate a strong random token")

            installation.initialize()
            self.assertEqual(installation.tokenPath.read_text(encoding="utf-8"), originalToken, "Upgrade must preserve the token")
            self.assertEqual(json.loads(installation.configPath.read_text(encoding="utf-8")), config, "Upgrade must preserve settings")

            with patch.dict(os.environ, {}, clear=True):
                installation.prepareEnvironment()
                self.assertEqual(os.environ["DESKTOP_INTERVENTION_TOKEN"], originalToken.strip(), "Packaged API and MCP must share the token")
                self.assertEqual(os.environ["DESKTOP_INTERVENTION_CONFIG"], str(installation.configPath), "Settings must be independent of working directory")
