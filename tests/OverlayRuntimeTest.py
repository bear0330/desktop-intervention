# SPDX-License-Identifier: BSD-3-Clause
import asyncio
import ctypes
import os
import tempfile
import unittest
from ctypes import wintypes
from pathlib import Path

from desktop_intervention.AutoHotkey import AutoHotkey
from desktop_intervention.Contracts import OverlayKind, OverlayRequest


class OverlayWindows:
    """Inspect actual windows owned by the dedicated test process."""

    _ENUM_CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if os.name == "nt" else None
    _WS_EX_TOPMOST = 0x8
    _WS_EX_TRANSPARENT = 0x20

    def __init__(self):
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.EnumWindows.argtypes = (self._ENUM_CALLBACK, wintypes.LPARAM)
        self._user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self._user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self._user32.IsWindowVisible.argtypes = (wintypes.HWND,)
        self._user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
        self._user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
        self._user32.GetLayeredWindowAttributes.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD),
                                                            ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(wintypes.DWORD))
        self._user32.keybd_event.argtypes = (ctypes.c_ubyte, ctypes.c_ubyte, wintypes.DWORD, ctypes.c_size_t)

    def find(self, pid):
        windows = []

        @self._ENUM_CALLBACK
        def collect(hwnd, parameter):
            processID = wintypes.DWORD()
            self._user32.GetWindowThreadProcessId(hwnd, ctypes.byref(processID))
            if processID.value != pid or not self._user32.IsWindowVisible(hwnd):
                return True

            title = ctypes.create_unicode_buffer(128)
            self._user32.GetWindowTextW(hwnd, title, len(title))
            if title.value == "Desktop Intervention Overlay":
                windows.append(hwnd)

            return True

        self._user32.EnumWindows(collect, 0)
        return windows

    def attributes(self, hwnd):
        style = self._user32.GetWindowLongW(hwnd, -20)
        rectangle = wintypes.RECT()
        if not self._user32.GetWindowRect(hwnd, ctypes.byref(rectangle)):
            raise ctypes.WinError(ctypes.get_last_error())

        alpha = ctypes.c_ubyte()
        flags = wintypes.DWORD()
        if not self._user32.GetLayeredWindowAttributes(hwnd, None, ctypes.byref(alpha), ctypes.byref(flags)):
            raise ctypes.WinError(ctypes.get_last_error())

        return {"topmost": bool(style & self._WS_EX_TOPMOST), "clickThrough": bool(style & self._WS_EX_TRANSPARENT),
                "opacity": alpha.value, "width": rectangle.right - rectangle.left,
                "height": rectangle.bottom - rectangle.top}

    def pressKeys(self, *keys):
        for key in keys:
            self._user32.keybd_event(key, 0, 0, 0)
        for key in reversed(keys):
            self._user32.keybd_event(key, 0, 2, 0)


@unittest.skipUnless(os.name == "nt" and os.environ.get("DESKTOP_INTERVENTION_TEST_AUTOHOTKEY"),
                     "Requires a dedicated Windows desktop and portable AutoHotkey")
class OverlayRuntimeTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.pausePath = Path(temporary.name) / "pause.request"
        self.adapter = AutoHotkey(Path(os.environ["DESKTOP_INTERVENTION_TEST_AUTOHOTKEY"]), self.pausePath)
        self.windows = OverlayWindows()

    async def _waitFor(self, predicate, message, timeout=10):
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            result = predicate()
            if result:
                return result

            await asyncio.sleep(0.05)

        self.fail(message)

    async def _show(self, **options):
        request = OverlayRequest(message="Overlay test 中文 & text", **options)
        process = self.adapter.start(self.adapter.command(OverlayKind.OVERLAY, request, request.durationSeconds))
        self.addAsyncCleanup(process.stop)
        windows = await self._waitFor(lambda: self.windows.find(process.pid),
                                      "The real AutoHotkey script must show its own window")
        return process, windows

    async def testOverlayExpiresAndDistinguishesOrdinaryAndEmergencyDismissal(self):
        """A reminder can be dismissed; a stronger overlay retains a separate local emergency exit."""
        process, windows = await self._show(mode="fullscreen", monitor=0, opacity=0.65, durationSeconds=5)
        fullscreen = self.windows.attributes(windows[0])
        self.assertTrue(fullscreen["topmost"], "Full-screen overlay must be topmost")
        self.assertTrue(fullscreen["clickThrough"], "Default overlay must preserve underlying mouse access")
        self.assertEqual(fullscreen["opacity"], round(0.65 * 255), "Requested alpha must be applied")
        self.assertGreater(fullscreen["width"], 0, "The window must have a visible width")

        await self._waitFor(lambda: not process.running, "Overlay must expire independently of the API")
        self.assertEqual(process.exitCode, 0, "Independent timeout must exit normally")
        self.assertFalse(self.windows.find(process.pid), "The timed-out overlay must have no remaining windows")
        self.assertFalse(self.pausePath.exists(), "Normal expiry must not pause subsequent requests")

        process, windows = await self._show(mode="center", opacity=0.8, clickThrough=False, durationSeconds=15)
        center = self.windows.attributes(windows[0])
        self.assertTrue(center["topmost"], "Center overlay must remain topmost")
        self.assertFalse(center["clickThrough"], "Explicit mouse interception must be applied only to the overlay")
        self.assertLess(center["width"], fullscreen["width"], "Center mode must use less than a full monitor")

        self.windows.pressKeys(0x1B)
        await self._waitFor(lambda: not process.running, "Escape must close a dismissible overlay")
        self.assertFalse(self.pausePath.exists(), "Ordinary Escape dismissal must not pause subsequent interventions")

        process, windows = await self._show(mode="fullscreen", opacity=0.8, dismissOnEscape=False,
                                           durationSeconds=15)
        self.windows.pressKeys(0x1B)
        await asyncio.sleep(0.5)
        self.assertTrue(process.running, "Ordinary Escape must leave a timed overlay active when disabled")
        self.assertTrue(self.windows.find(process.pid), "The timed overlay must remain visible")
        self.assertFalse(self.pausePath.exists(), "Ordinary Escape must not create a global pause")

        self.windows.pressKeys(0x11, 0x10, 0x7B)
        await self._waitFor(lambda: not process.running, "Emergency shortcut must close even a timed overlay")
        self.assertTrue(self.pausePath.exists(), "Emergency shortcut must persist the user's local pause")
