from .Contracts import AlertKind
from .ProcessAdapter import ProcessAdapter


class NirCmd(ProcessAdapter):
    """Translate typed alert options into fixed local NirCmd commands."""

    _PROMOTION_DELAY_SECONDS = 0.5

    @staticmethod
    def command(kind, options, remainingSeconds):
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

    def promotionDelay(self, kind):
        return self._PROMOTION_DELAY_SECONDS if kind == AlertKind.DIALOG else None

    def promote(self, process):
        if not process.running:
            return None

        return self.start(["win", "settopmost", "process", f"/{process.pid}", "1"])
