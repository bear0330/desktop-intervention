import hashlib
import json
import logging
import re
from pathlib import Path


class NegativeScreenConfig:
    """Apply local API settings and restore the original file if it remains unchanged."""

    _logger = logging.getLogger(__name__)
    _DEFAULT_EFFECTS = {
        "Simple Inversion": ("win+alt+F1", ((-1, 0, 0), (0, -1, 0), (0, 0, -1)), (1, 1, 1)),
        "Grayscale": ("win+alt+F11", ((0.2126,)*3, (0.7152,)*3, (0.0722,)*3), (0, 0, 0)),
        "Red": ("win+alt+F10", ((0.2126, 0, 0), (0.7152, 0, 0), (0.0722, 0, 0)), (0, 0, 0)),
    }

    @staticmethod
    def _digest(data):
        return hashlib.sha256(data).hexdigest()

    @classmethod
    def _defaultContent(cls):
        lines = ["Toggle=win+alt+N", "Exit=win+alt+H", "InitialColorEffect=Grayscale",
                 "SmoothTransitions=false", "SmoothToggles=false", "MainLoopRefreshTime=100"]

        for name, (hotkey, colors, offset) in cls._DEFAULT_EFFECTS.items():
            lines.append(f"{name}={hotkey}")
            rows = [(*row, 0, 0) for row in colors] + [(0, 0, 0, 1, 0), (*offset, 0, 1)]
            lines.extend("{ " + ", ".join(map(str, row)) + " }" for row in rows)

        return "\n".join(lines) + "\n"

    @staticmethod
    def _readText(path):
        data = path.read_bytes()
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        return data.decode(encoding)

    @classmethod
    def _configure(cls, content, url):
        settings = {"ActiveOnStartup": "false", "EnableApi": "true", "ApiListeningUri": url,
                    "Exit": "win+alt+H"}

        for key, value in settings.items():
            pattern = rf"(?im)^\s*{re.escape(key)}\s*=[^\r\n]*"
            content, count = re.subn(pattern, lambda match: f"{key}={value}", content)
            if not count:
                content = f"{key}={value}\n" + content

        return content

    def __init__(self, directory, appData):
        self._directory = Path(directory)
        self._target = Path(appData) / "NegativeScreen" / "negativescreen.conf"
        self._state = self._directory / "negative-screen-config-state.json"
        self._backup = self._directory / "negative-screen-config-backup"

    def configure(self, executable, url):
        if not executable.is_file():
            raise FileNotFoundError(f"NegativeScreen executable not found: {executable}")

        if self._state.exists():
            self.restore()

        original = self._target.exists()
        sibling = executable.parent / "negativescreen.conf"
        source = self._target if original else sibling
        content = self._readText(source) if source.exists() else self._defaultContent()
        updated = self._configure(content, url).encode("utf-8")

        if original:
            self._backup.write_bytes(self._target.read_bytes())

        self._target.parent.mkdir(parents=True, exist_ok=True)
        self._state.write_text(json.dumps({"original_exists": original, "installed_digest": self._digest(updated)}),
                               encoding="utf-8")
        self._target.write_bytes(updated)

    def restore(self, strict=True):
        if not self._state.exists():
            return

        state = json.loads(self._state.read_text(encoding="utf-8"))
        if self._target.exists() and self._digest(self._target.read_bytes()) == state["installed_digest"]:
            if state["original_exists"]:
                self._target.write_bytes(self._backup.read_bytes())
            else:
                self._target.unlink()
        else:
            self._logger.warning("NegativeScreen configuration changed externally; preserving it and the backup")
            if strict:
                raise RuntimeError("NegativeScreen configuration changed after setup; review the saved backup")
            return

        self._state.unlink()
        self._backup.unlink(missing_ok=True)
