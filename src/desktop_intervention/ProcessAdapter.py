# SPDX-License-Identifier: BSD-3-Clause
from .Process import ManagedProcess


class ProcessAdapter:
    """Launch only a locally configured executable."""

    def __init__(self, executable):
        self._executable = executable

    @property
    def available(self):
        return self._executable.is_file()

    def start(self, arguments):
        process = ManagedProcess(self._executable)
        process.start(arguments)
        return process

    def promotionDelay(self, kind):
        return None

    def promote(self, process):
        raise NotImplementedError("This adapter has no window promotion operation")
