import argparse
import os
import sys
from importlib.metadata import version
from pathlib import Path

from mcp_install.Install import main as installMain

from .Runtime import main as runtimeMain
from .Installation import Installation
from .ClientRegistration import ClientRegistration
from .MCP import main as mcpMain
from .NegativeScreenConfig import NegativeScreenConfig
from .Settings import APISettings


class Entrypoint:
    def __init__(self, installation):
        self._installation = installation

    def _runInstaller(self, arguments):
        if not any(argument in ("--target", "--help", "-h") or argument.startswith("--target=")
                   for argument in arguments):
            raise SystemExit("Specify --target explicitly to select an MCP client.")

        self._installation.prepareEnvironment()
        os.environ["DESKTOP_INTERVENTION_MCP_BINARY"] = sys.executable

        sys.argv = [sys.argv[0], "--app-config", str(self._installation.manifestPath), *arguments]
        installMain()

    def run(self, arguments):
        parser = argparse.ArgumentParser(description="Desktop Intervention")
        parser.add_argument("--version", action="version", version=version("desktop-intervention"))
        commands = parser.add_subparsers(dest="command")
        commands.add_parser("api", help="Run the local API and HTTP MCP endpoint")
        commands.add_parser("mcp", help="Start the MCP stdio client")
        initialize = commands.add_parser("initialize", help="Create local configuration and credentials")
        initialize.add_argument("--negative-screen", dest="negativeScreen")
        initialize.add_argument("--nir-cmd", dest="nirCmd")
        initialize.add_argument("--auto-hotkey", dest="autoHotkey")
        commands.add_parser("pause", help="Locally pause all interventions")
        commands.add_parser("resume", help="Locally allow interventions again")
        commands.add_parser("deinitialize", help="Restore external tool configuration")
        cleanup = commands.add_parser("cleanup-legacy-clients", help="Remove previous automatic client registrations")
        cleanup.add_argument("--previous-version", dest="previousVersion", default="")
        commands.add_parser("unregister-clients", help="Remove all client registrations independently")
        commands.add_parser("install", add_help=False, help="Register MCP with AI clients")
        commands.add_parser("uninstall", add_help=False, help="Remove MCP registration")

        if arguments and arguments[0] in ("install", "uninstall"):
            installerArguments = arguments[1:]
            if arguments[0] == "uninstall":
                installerArguments = ["--uninstall", *installerArguments]

            self._runInstaller(installerArguments)
            return

        args = parser.parse_args(arguments)

        if args.command == "initialize":
            self._installation.initialize(args.negativeScreen, args.nirCmd, args.autoHotkey,
                                          provisionTools=sys.platform == "win32")
            self._installation.prepareEnvironment()
            settings = APISettings.load()
            if sys.platform == "win32":
                NegativeScreenConfig(self._installation.directory, os.environ["APPDATA"]).configure(
                    settings.negativeScreenExecutable, settings.negativeScreenURL)
            return

        if args.command == "pause":
            self._installation.pausePath.touch()
            return
        if args.command == "resume":
            self._installation.pausePath.unlink(missing_ok=True)
            return

        if args.command == "deinitialize":
            if sys.platform == "win32":
                NegativeScreenConfig(self._installation.directory, os.environ["APPDATA"]).restore(strict=False)
            return

        if args.command in ("cleanup-legacy-clients", "unregister-clients"):
            registration = ClientRegistration(self._installation)
            failures = (registration.cleanupLegacy(args.previousVersion) if args.command == "cleanup-legacy-clients"
                        else registration.run(uninstall=True))
            if failures:
                print("MCP client registration warnings; see mcp-registration.log")
                raise SystemExit(2)

            return

        self._installation.prepareEnvironment()
        sys.argv = [sys.argv[0]]
        if args.command == "api":
            runtimeMain(self._installation.directory / "stop.request")
            return

        mcpMain()


def main():
    Entrypoint(Installation(Path(sys.executable).resolve().parent)).run(sys.argv[1:])
