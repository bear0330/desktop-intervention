import asyncio
import logging
import os
import subprocess


class ManagedProcess:
    """Owns only a process launched from a locally configured executable."""

    _logger = logging.getLogger(__name__)
    _STOP_TIMEOUT_SECONDS = 5

    def __init__(self, executable):
        self._executable = executable
        self._process = None

    @property
    def running(self):
        return self._process is not None and self._process.poll() is None

    @property
    def exitCode(self):
        return self._process.poll() if self._process is not None else None

    @property
    def pid(self):
        return self._process.pid if self._process is not None else None

    def start(self, arguments=()):
        if self.running:
            raise RuntimeError("The managed process is already running")
        if not self._executable.is_file():
            raise FileNotFoundError(f"Executable not found: {self._executable}")

        environment = dict(os.environ)
        environment.pop("DESKTOP_INTERVENTION_TOKEN", None)
        self._process = subprocess.Popen([str(self._executable), *arguments], cwd=self._executable.parent,
                                         env=environment, stdin=subprocess.DEVNULL,
                                         creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        self._logger.info("Started %s (PID %s)", self._executable.name, self._process.pid)

    async def stop(self):
        if not self.running:
            return

        self._process.terminate()
        try:
            await asyncio.to_thread(self._process.wait, timeout=self._STOP_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            self._logger.warning("Process did not terminate; killing owned PID %s", self._process.pid)
            self._process.kill()
            await asyncio.to_thread(self._process.wait)
