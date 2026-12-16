# SPDX-License-Identifier: BSD-3-Clause
import sys
import time
from pathlib import Path


class OverlaySubstitute:
    def run(self, arguments):
        duration = int(arguments[2]) / 1000
        pausePath = Path(arguments[3])
        deadline = time.monotonic() + duration

        while time.monotonic() < deadline and not pausePath.exists():
            time.sleep(0.05)


if __name__ == "__main__":
    OverlaySubstitute().run(sys.argv[1:])
