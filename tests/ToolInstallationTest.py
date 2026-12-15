import hashlib
import io
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from desktop_intervention.ToolCatalog import ToolPackage
from desktop_intervention.ToolInstaller import ToolInstaller


class ToolArchiveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = self.server.archive
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ToolInstallationTest(unittest.TestCase):
    def testDownloadReuseAndExplicitSelection(self):
        """A clean installation downloads a verified package, then preserves local tools on upgrade."""
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w") as archive:
                archive.writestr("Example.exe", b"MZ test executable")
                archive.writestr("LICENSE.txt", "Example license")

            server = ThreadingHTTPServer(("127.0.0.1", 0), ToolArchiveHandler)
            server.archive = buffer.getvalue()
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)

            package = ToolPackage("example_executable", "tools/Example.exe", "1.0",
                                  f"http://127.0.0.1:{server.server_port}/tool.zip",
                                  hashlib.sha256(server.archive).hexdigest())
            installer = ToolInstaller(directory, (package,))
            installer.provision({})
            target = directory / package.defaultPath
            self.assertEqual(target.read_bytes(), b"MZ test executable", "The verified executable must be installed")
            self.assertTrue((directory / "tools/distributions/Example-1.0.zip").is_file(),
                            "The original distribution and license must be retained")

            server.archive = b"changed archive"
            installer.provision({})
            self.assertEqual(target.read_bytes(), b"MZ test executable", "An existing executable must be reused")
            custom = directory / "custom.exe"
            custom.write_bytes(b"local copy")
            installer.provision({"example_executable": str(custom)})
            self.assertEqual(custom.read_bytes(), b"local copy", "An explicitly selected executable must be preserved")

            target.unlink()
            with self.assertRaises(ValueError, msg="A changed download must be rejected"):
                installer.provision({})
            self.assertFalse(target.exists(), "An invalid archive must never be installed")
