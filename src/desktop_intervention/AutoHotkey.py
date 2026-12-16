# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

from .ProcessAdapter import ProcessAdapter


class AutoHotkey(ProcessAdapter):
    """Invoke the packaged overlay script with data-only arguments."""

    _SCRIPT = Path(__file__).with_name("ScreenOverlay.ahk")

    def __init__(self, executable, pausePath):
        super().__init__(executable)
        self._pausePath = pausePath

    @property
    def available(self):
        return super().available and self._SCRIPT.is_file()

    def command(self, kind, options, remainingSeconds):
        return ["/ErrorStdOut", str(self._SCRIPT), str(max(1, int(remainingSeconds * 1000))),
                str(self._pausePath), options.mode, str(round(options.opacity * 255)),
                options.backgroundColor[1:], options.textColor[1:], str(options.fontSize),
                str(options.monitor if options.monitor is not None else -1),
                str(int(options.clickThrough)), str(int(options.dismissOnEscape)), options.message]
