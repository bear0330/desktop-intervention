# SPDX-License-Identifier: BSD-3-Clause
import ctypes
import os
import time
import unittest
from ctypes import wintypes


class SetupWindows:
    """Navigate only the isolated setup process and inspect its actual controls."""

    _ENUM_CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if os.name == "nt" else None

    def __init__(self, pid):
        self._pid = pid
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.EnumWindows.argtypes = (self._ENUM_CALLBACK, wintypes.LPARAM)
        self._user32.EnumChildWindows.argtypes = (wintypes.HWND, self._ENUM_CALLBACK, wintypes.LPARAM)
        self._user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self._user32.IsWindowVisible.argtypes = (wintypes.HWND,)
        self._user32.SendMessageTimeoutW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                                    wintypes.LPARAM, wintypes.UINT, wintypes.UINT,
                                                    ctypes.POINTER(ctypes.c_size_t))
        self._user32.SendMessageTimeoutW.restype = wintypes.LPARAM
        self._user32.GetParent.argtypes = (wintypes.HWND,)
        self._user32.GetParent.restype = wintypes.HWND
        self._user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        self._user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        self._user32.GetDlgCtrlID.argtypes = (wintypes.HWND,)

    def _enumerate(self, parent=None):
        windows = []

        @self._ENUM_CALLBACK
        def collect(hwnd, parameter):
            processID = wintypes.DWORD()
            self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(processID))
            if processID.value == self._pid and self._user32.IsWindowVisible(hwnd):
                windows.append(hwnd)

            return True

        if parent is None:
            self._user32.EnumWindows(collect, 0)
        else:
            self._user32.EnumChildWindows(parent, collect, 0)

        return windows

    def text(self, hwnd):
        buffer = ctypes.create_unicode_buffer(256)
        result = ctypes.c_size_t()
        # WM_GETTEXT retrieves control captions across process boundaries.
        if not self._user32.SendMessageTimeoutW(hwnd, 0x000D, len(buffer), ctypes.addressof(buffer),
                                                0x0002, 1000, ctypes.byref(result)):
            raise ctypes.WinError(ctypes.get_last_error())

        return buffer.value.replace("&", "")

    def rectangle(self, hwnd):
        rectangle = wintypes.RECT()
        if not self._user32.GetWindowRect(hwnd, ctypes.byref(rectangle)):
            raise ctypes.WinError(ctypes.get_last_error())

        return rectangle

    def find(self, label):
        for window in self._enumerate():
            for control in self._enumerate(window):
                if self.text(control) == label:
                    return control

        return None

    def navigateNext(self, button):
        parent = self._user32.GetParent(button)
        identifier = self._user32.GetDlgCtrlID(button)
        if not self._user32.PostMessageW(parent, 0x0111, identifier, button):
            raise ctypes.WinError(ctypes.get_last_error())

    def pageControls(self, control):
        parent = self._user32.GetParent(control)
        return parent, self._enumerate(parent)


@unittest.skipUnless(os.name == "nt" and os.environ.get("DESKTOP_INTERVENTION_TEST_SETUP_PID"),
                     "Requires an isolated interactive setup launched by installer CI")
class InstallerLayoutTest(unittest.TestCase):
    def _waitForControl(self, windows, label):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            control = windows.find(label)
            if control is not None:
                return control

            time.sleep(0.1)

        self.fail(f"Setup must present the {label} control")

    def testAllToolSelectionControlsFitBeforeInstallation(self):
        """A user navigates to tool selection and can see every field and button."""
        windows = SetupWindows(int(os.environ["DESKTOP_INTERVENTION_TEST_SETUP_PID"]))
        nextButton = self._waitForControl(windows, "Next >")
        windows.navigateNext(nextButton)
        folderButton = self._waitForControl(windows, "Open tools folder")
        parent, controls = windows.pageControls(folderButton)
        page = windows.rectangle(parent)

        labels = [windows.text(control) for control in controls]
        for label in ("NegativeScreen", "NirCmd", "AutoHotkey"):
            self.assertTrue(any(text.startswith(label) for text in labels), f"{label} must be present")

        self.assertEqual(labels.count("Browse..."), 3, "All three tool selection buttons must be present")
        for control in controls:
            bounds = windows.rectangle(control)
            self.assertGreaterEqual(bounds.left, page.left, "Setup control must fit within page width")
            self.assertLessEqual(bounds.right, page.right, "Setup control must fit within page width")
            self.assertGreaterEqual(bounds.top, page.top, "Setup control must fit within page height")
            self.assertLessEqual(bounds.bottom, page.bottom,
                                 f"Setup control {windows.text(control)} must not be clipped at the bottom")
