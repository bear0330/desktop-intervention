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

        paths = {process["ProcessId"]: Path(process["ExecutablePath"])
                 for process in processes if process["ExecutablePath"]}
        self.assertNotIn(binary, paths.values(), "Background service must not launch the console executable")
        ids = [processID for processID, executable in paths.items() if executable == background]
        self.assertTrue(ids, "The GUI-subsystem background executable must be running")

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.FreeConsole()
        for processID in ids:
            attached = kernel.AttachConsole(processID)
            error = ctypes.get_last_error()
            if attached:
                kernel.FreeConsole()

            self.assertFalse(attached, "Background executable must not attach to a console")
            self.assertEqual(error, 6, f"Expected ERROR_INVALID_HANDLE for PID {processID}")


if __name__ == "__main__":
    unittest.main()
