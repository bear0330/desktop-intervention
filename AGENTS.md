# Desktop Intervention — Agent Instructions

Read README.md and the complete authorized CODE_PRINCIPLES.md and TESTING.md before modifying application or test code. Obtain the private originals from the owner; do not publish them. Use OO, DRY and separation of concerns for both production and tests. Use the repository's existing BSD-3-Clause license for new files.

The HTTP API owns authorization, validation, effect execution, restoration and local process lifecycle. Executable locations are local configuration only; never expose process launch or arbitrary command parameters through HTTP or MCP. Do not relaunch a backend after the user's local exit during the same API session. The independent MCP module uses only the HTTP API. Neither module knows about goal management or decides when an assistant should intervene. Reuse mcp-install for client registration. Do not add paid integrations without owner approval.

Tests use the real MCP stdio client, live HTTP API and a real HTTP connection to NegativeScreen (or an isolated external substitute when it is not configured). No browser is the product's entry point. Run `python -m unittest discover -s tests -p "*Test.py" -v`. For known bugs, reproduce red before fixing, then verify green and core flow. Re-run after refactoring. Use scenario assertions, CamelCase test module names, and shared setup. Before final delivery, review Rule 20 vertical spacing in production and test code, make formatting-only changes if needed, review the diff and re-run tests.

An opt-in Windows run may set DESKTOP_INTERVENTION_TEST_NEGATIVESCREEN_URL to a dedicated local NegativeScreen instance; it changes the actual desktop and must never run against an unsuspecting user. Run manual Windows verification before relying on a remote deployment.
