import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .Contracts import DisplayResource


@dataclass(frozen=True)
class APISettings:
    token: str
    port: int
    negativeScreenURL: str
    negativeScreenExecutable: Path
    nirCmdExecutable: Path
    pausePath: Path | None = None

    @staticmethod
    def resolveExecutable(directory, value):
        path = Path(os.path.expandvars(value)).expanduser()
        return (directory / path).resolve()

    @classmethod
    def load(cls):
        path = Path(os.environ.get("DESKTOP_INTERVENTION_CONFIG", "config.json"))
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        port = data.get("api_port", 8765)
        negativeScreenURL = data.get("negative_screen_url", "http://localhost:8990/")
        parsed = urlsplit(negativeScreenURL)

        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid API port")
        if parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("NegativeScreen must use a local HTTP endpoint")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Invalid NegativeScreen endpoint")

        negativeScreenExecutable = cls.resolveExecutable(path.parent, data.get("negative_screen_executable", "tools/NegativeScreen.exe"))
        nirCmdExecutable = cls.resolveExecutable(path.parent, data.get("nircmd_executable", "tools/nircmd.exe"))

        return cls(ClientSettings.readToken(), port, negativeScreenURL, negativeScreenExecutable, nirCmdExecutable, path.parent / "pause.request")


@dataclass(frozen=True)
class ClientSettings:
    apiURL: str
    token: str

    @classmethod
    def readToken(cls):
        token = os.environ.get("DESKTOP_INTERVENTION_TOKEN", "")
        if len(token) < 32 or not token.isascii() or not token.isprintable() or any(char.isspace() for char in token):
            raise ValueError("DESKTOP_INTERVENTION_TOKEN must be a secret of at least 32 printable ASCII characters")
        return token

    @classmethod
    def load(cls):
        apiURL = os.environ.get("DESKTOP_INTERVENTION_API_URL", DisplayResource.DEFAULT_API_URL)
        parsed = urlsplit(apiURL)

        if parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.hostname:
            raise ValueError("Invalid intervention API URL")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1")):
            raise ValueError("Remote intervention API requires HTTPS")

        return cls(apiURL, cls.readToken())
