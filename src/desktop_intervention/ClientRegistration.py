import io
import os
import sys
from contextlib import redirect_stderr, redirect_stdout

from mcp_install.Install import InstallCommand, loadAppConfig, normalizeInstallTargets


class ClientRegistration:
    """Isolate client-specific registration failures from the runtime lifecycle."""

    def __init__(self, installation):
        self._installation = installation
        self._logPath = installation.directory / "mcp-registration.log"

    def _runTarget(self, target, uninstall):
        arguments = ["--app-config", str(self._installation.manifestPath), "--target", target, "--component", "mcp"]
        arguments.append("--uninstall" if uninstall else "--overwrite")

        args = InstallCommand.createParser().parse_args(arguments)
        config = loadAppConfig(args.appConfigPath)
        InstallCommand(args, config, self._installation.manifestPath).run()

    def run(self, uninstall=False, targets=None):
        self._installation.prepareEnvironment()
        os.environ["DESKTOP_INTERVENTION_MCP_BINARY"] = sys.executable
        token = os.environ["DESKTOP_INTERVENTION_TOKEN"]
        failures = []

        with self._logPath.open("a", encoding="utf-8") as log:
            log.write("\n=== " + ("Remove" if uninstall else "Register") + " MCP clients ===\n")

            for target in normalizeInstallTargets(targets or ["all"]):
                output = io.StringIO()
                try:
                    with redirect_stdout(output), redirect_stderr(output):
                        self._runTarget(target, uninstall)
                except (Exception, SystemExit) as error:
                    failures.append(target)
                    output.write(f"\nFAILED: {type(error).__name__}: {error}\n")

                log.write(f"\n[{target}]\n")
                log.write(output.getvalue().replace(token, "<redacted>"))
                log.flush()

        return failures
