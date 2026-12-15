# SPDX-License-Identifier: BSD-3-Clause
import ctypes
import json
import os
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(os.name == "nt" and os.environ.get("DESKTOP_INTERVENTION_TEST_BACKGROUND"),
                     "Requires the installed Windows background runtime")
class WindowlessRuntimeTest(unittest.TestCase):
    def testInstalledRuntimeHasNoConsole(self):
        """The installed task and API run without allocating a Windows console."""
        background = Path(os.environ["DESKTOP_INTERVENTION_TEST_BACKGROUND"])
        binary = Path(os.environ["DESKTOP_INTERVENTION_TEST_BINARY"])
        command = ("Get-CimInstance Win32_Process | "
                   "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
        result = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                                capture_output=True, text=True, check=True)
        processes = json.loads(result.stdout)

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.FreeConsole()
        for executable in (background, binary):
            ids = [process["ProcessId"] for process in processes
                   if process["ExecutablePath"] and Path(process["ExecutablePath"]) == executable]
            self.assertTrue(ids, f"{executable.name} must be running")
            for processID in ids:
                attached = kernel.AttachConsole(processID)
                if attached:
                    kernel.FreeConsole()
                self.assertFalse(attached, f"{executable.name} must not own or attach to a console")
                self.assertEqual(ctypes.get_last_error(), 6, f"Expected ERROR_INVALID_HANDLE for PID {processID}")


if __name__ == "__main__":
    unittest.main()
