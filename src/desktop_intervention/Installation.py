import json
import os
import secrets
from pathlib import Path

from .ToolCatalog import ToolCatalog
from .ToolInstaller import ToolInstaller


class Installation:
    """Per-user settings and credentials for the packaged executable."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.configPath = self.directory / "config.json"
        self.tokenPath = self.directory / "api-token.txt"
        self.manifestPath = self.directory / "install.config.json"
        self.pausePath = self.directory / "pause.request"

    def initialize(self, negativeScreenExecutable=None, nirCmdExecutable=None, autoHotkeyExecutable=None, provisionTools=False):
        self.directory.mkdir(parents=True, exist_ok=True)
        if not self.configPath.exists():
            example = self.directory / "config.example.json"
            self.configPath.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")

        config = json.loads(self.configPath.read_text(encoding="utf-8"))
        for package, value in ((ToolCatalog.NEGATIVE_SCREEN, negativeScreenExecutable),
                               (ToolCatalog.NIR_CMD, nirCmdExecutable),
                               (ToolCatalog.AUTO_HOTKEY, autoHotkeyExecutable)):
            if not value:
                continue

            executable = Path(value).resolve()
            if not executable.is_file():
                raise FileNotFoundError(f"Selected tool was not found: {executable}")

            config[package.configKey] = str(executable)

        if provisionTools:
            ToolInstaller(self.directory).provision(config)

        self.configPath.write_text(json.dumps(config, indent=4) + "\n", encoding="utf-8")

        if not self.tokenPath.exists():
            with self.tokenPath.open("x", encoding="utf-8") as output:
                output.write(secrets.token_hex(32) + "\n")

    def prepareEnvironment(self):
        os.environ.setdefault("DESKTOP_INTERVENTION_CONFIG", str(self.configPath))
        if os.environ.get("DESKTOP_INTERVENTION_TOKEN"):
            return

        configPath = Path(os.environ["DESKTOP_INTERVENTION_CONFIG"])
        config = json.loads(configPath.read_text(encoding="utf-8"))
        localURL = f"http://127.0.0.1:{config.get('api_port', 8765)}"
        apiURL = os.environ.setdefault("DESKTOP_INTERVENTION_API_URL", localURL)
        if apiURL != localURL:
            raise ValueError("A remote API requires an explicitly configured token")

        os.environ["DESKTOP_INTERVENTION_TOKEN"] = self.tokenPath.read_text(encoding="utf-8").strip()
