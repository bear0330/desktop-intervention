from .Contracts import AlertKind
from .Process import ManagedProcess


class NirCmd:
    """Translate typed alert options into fixed local NirCmd commands."""

    @staticmethod
    def command( kind, options, remainingSeconds):
        if kind == AlertKind.BEEP:
            milliseconds = min(options.toneMilliseconds, max(1, int(remainingSeconds * 1000)))
            return ["beep", str(options.frequencyHz), str(milliseconds)]
        if kind == AlertKind.SPEECH:
            return ["speak", "text", options.message, str(options.rate), str(options.volume)]
        if kind == AlertKind.NOTIFICATION:
            return ["trayballoon", options.title, options.message, "shell32.dll,22",
                    str(max(1, int(remainingSeconds * 1000)))]
        if kind == AlertKind.DIALOG:
            return ["infobox", options.message, options.title]

        raise ValueError("Unsupported alert kind")

    def __init__(self, executable):
        self._executable = executable

    @property
    def available(self):
        return self._executable.is_file()

    def start(self, arguments):
        process = ManagedProcess(self._executable)
        process.start(arguments)
        return process

    def promote(self, process):
        if not process.running:
            return None

        return self.start(["win", "settopmost", "process", f"/{process.pid}", "1"])
