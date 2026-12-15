# SPDX-License-Identifier: BSD-3-Clause
import json
import os
import sys
from pathlib import Path


class ClaudeCLISubstitute:
    def __init__(self, state):
        self._state = state

    def run(self, arguments):
        if len(arguments) < 5 or arguments[0] != "mcp" or arguments[2:5] != ["-s", "user", "desktop-intervention"]:
            raise ValueError("Unexpected Claude MCP command")

        operation = arguments[1]
        if operation == "remove":
            if not self._state.exists():
                print('No MCP server named "desktop-intervention" in user scope', file=sys.stderr)
                return 1

            self._state.unlink()
            return 0

        if operation == "add-json":
            entry = json.loads(arguments[5])
            if self._state.exists():
                raise RuntimeError("MCP server already exists")

            self._state.write_text(json.dumps(entry), encoding="utf-8")
            return 0

        raise ValueError("Unsupported Claude MCP command")


if __name__ == "__main__":
    raise SystemExit(ClaudeCLISubstitute(Path(os.environ["CLAUDE_TEST_STATE"])).run(sys.argv[1:]))
