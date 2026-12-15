import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


class WindowsBuild:
    def __init__(self, root):
        self.root = root
        self.dist = root / "dist"
        self.payload = self.dist / "desktop-intervention"
        self.version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

    def _run(self, command):
        subprocess.run(command, cwd=self.root, check=True)

    def _findNSIS(self):
        candidates = [shutil.which("makensis"), r"C:\Program Files (x86)\NSIS\makensis.exe",
                      r"C:\Program Files\NSIS\makensis.exe"]

        for candidate in candidates:
            if candidate and Path(candidate).is_file():
                return candidate

        raise FileNotFoundError("NSIS makensis.exe was not found")

    def buildBinary(self):
        self._run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
                   "--name", "desktop-intervention", "--collect-all", "mcp.server",
                   "--collect-data", "mcp", "--exclude-module", "mcp.cli",
                   "--collect-all", "mcp_install", "--collect-all", "uvicorn",
                   "--recursive-copy-metadata", "mcp", "--recursive-copy-metadata", "mcp-install",
                   "--copy-metadata", "desktop-intervention", "scripts/Launcher.py"])

        for name in ("install.config.json", "config.example.json", "LICENSE"):
            shutil.copy2(self.root / name, self.payload / name)

        shutil.copy2(self.root / "scripts" / "Background.ps1", self.payload / "Background.ps1")
        self._run([str(self.payload / "desktop-intervention.exe"), "--version"])

    def buildBackgroundLauncher(self):
        self._run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
                   "--name", "desktop-intervention-background", "scripts/BackgroundLauncher.py"])
        shutil.copy2(self.dist / "desktop-intervention-background.exe", self.payload / "desktop-intervention-background.exe")

    def buildInstaller(self):
        self._run([self._findNSIS(), f"/DAPP_VERSION={self.version}", f"/DPAYLOAD={self.payload}",
                   f"/DOUTPUT_DIR={self.dist}", str(self.root / "scripts" / "Installer.nsi")])

        setup = self.dist / "desktop-intervention-setup.exe"
        if not setup.is_file():
            raise RuntimeError("NSIS did not produce the expected installer")

    def run(self):
        if sys.platform != "win32":
            raise RuntimeError("Windows installer builds require Windows")

        self.buildBinary()
        self.buildBackgroundLauncher()
        self.buildInstaller()


if __name__ == "__main__":
    WindowsBuild(Path(__file__).resolve().parent.parent).run()
