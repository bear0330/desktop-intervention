import tempfile
import unittest
from pathlib import Path

from desktop_intervention.NegativeScreenConfig import NegativeScreenConfig


class NegativeScreenConfigTest(unittest.TestCase):
    def testFreshInstallAndRemoval(self):
        """A user places the executable at the default location without a configuration."""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = directory / "NegativeScreen.exe"
            executable.touch()
            appData = directory / "appdata"
            target = appData / "NegativeScreen" / "negativescreen.conf"
            config = NegativeScreenConfig(directory, appData)

            config.configure(executable, "http://localhost:8990/")
            content = target.read_text(encoding="utf-8")
            self.assertIn("EnableApi=true", content, "Setup must enable the backend API")
            self.assertIn("ActiveOnStartup=false", content, "Login must not change screen colors")
            self.assertIn("Exit=win+alt+H", content, "Native emergency exit must remain available")
            self.assertIn("Grayscale=win+alt+F11", content, "The initial effect must be defined")

            config.restore()
            self.assertFalse(target.exists(), "Uninstall must remove the created configuration")

    def testExistingConfigurationIsPreservedOnRemoval(self):
        """Setup updates an existing user's configuration without losing custom effects."""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            executable = directory / "NegativeScreen.exe"
            executable.touch()
            appData = directory / "appdata"
            target = appData / "NegativeScreen" / "negativescreen.conf"
            target.parent.mkdir(parents=True)
            original = b"EnableApi=false\r\nActiveOnStartup=true\r\n# User customization\r\n"
            target.write_bytes(original)
            config = NegativeScreenConfig(directory, appData)

            config.configure(executable, "http://localhost:8990/")
            self.assertIn("# User customization", target.read_text(encoding="utf-8"), "Keep unrelated settings")
            config.restore()
            self.assertEqual(target.read_bytes(), original, "Uninstall must restore the exact original bytes")
