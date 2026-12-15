# SPDX-License-Identifier: BSD-3-Clause
import ctypes
import os
import subprocess
import sys
import traceback
from pathlib import Path


class BackgroundLauncher:
    """Launch the console-capable runtime without allocating a console."""

    def __init__(self, directory):
        self._directory = directory

    def run(self):
        binary = self._directory / "desktop-intervention.exe"
        environment = dict(os.environ)
        environment["PYINSTALLER_RESET_ENVIRONMENT"] = "1"

        with (self._directory / "runtime.log").open("ab") as log:
            try:
                # Restore the Windows DLL search path before launching another frozen program.
                if not ctypes.windll.kernel32.SetDllDirectoryW(None):
                    raise ctypes.WinError()

                result = subprocess.run([str(binary), "api"], cwd=self._directory,
                                        env=environment, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                log.write(traceback.format_exc().encode("utf-8"))
                return 1

            return result.returncode


if __name__ == "__main__":
    raise SystemExit(BackgroundLauncher(Path(sys.executable).resolve().parent).run())
