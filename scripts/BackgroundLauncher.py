# SPDX-License-Identifier: BSD-3-Clause
import os
import sys
import traceback

from desktop_intervention.Entrypoint import Entrypoint
from desktop_intervention.Installation import Installation


class BackgroundLauncher:
    """Run the desktop service directly in the Windows GUI subsystem."""

    def __init__(self, directory):
        self._directory = directory

    def run(self, arguments):
        previousStreams = sys.stdin, sys.stdout, sys.stderr
        with open(os.devnull, "r", encoding="utf-8") as inputStream, \
                (self._directory / "runtime.log").open("a", encoding="utf-8", buffering=1) as log:
            sys.stdin, sys.stdout, sys.stderr = inputStream, log, log
            try:
                if arguments not in (["api"], ["pause"], ["resume"]):
                    raise ValueError("Unsupported background command")

                Entrypoint(Installation(self._directory)).run(arguments)
            except Exception:
                traceback.print_exc(file=log)
                return 1
            finally:
                sys.stdin, sys.stdout, sys.stderr = previousStreams

        return 0
