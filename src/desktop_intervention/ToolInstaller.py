import hashlib
import io
import os
import tempfile
import zipfile
from pathlib import Path

import httpx

from .ToolCatalog import ToolCatalog


class ToolInstaller:
    """Provision only the locally selected, verified portable tools."""

    _MAX_ARCHIVE_BYTES = 8 * 1024 * 1024

    def __init__(self, directory, packages=None):
        self._directory = Path(directory)
        self._packages = packages if packages is not None else ToolCatalog.PACKAGES

    def _download(self, package):
        data = bytearray()
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            with client.stream("GET", package.url) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > self._MAX_ARCHIVE_BYTES:
                        raise ValueError("Tool archive exceeds its size limit")

        if hashlib.sha256(data).hexdigest() != package.sha256:
            raise ValueError(f"Checksum mismatch for {package.defaultPath}; select a trusted local copy")

        return bytes(data)

    def _install(self, package, target):
        print(f"Downloading {target.name} {package.version}", flush=True)
        data = self._download(package)

        target.parent.mkdir(parents=True, exist_ok=True)
        distributions = target.parent / "distributions"
        distributions.mkdir(exist_ok=True)

        with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
            staging = Path(temporary)
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                member = archive.getinfo(target.name)
                if member.file_size > self._MAX_ARCHIVE_BYTES:
                    raise ValueError("Tool executable exceeds its size limit")

                executable = archive.read(member)

            if not executable.startswith(b"MZ"):
                raise ValueError("Tool archive does not contain a Windows executable")

            archivePath = staging / "distribution.zip"
            archivePath.write_bytes(data)
            executablePath = staging / target.name
            executablePath.write_bytes(executable)
            os.replace(archivePath, distributions / f"{target.stem}-{package.version}.zip")
            os.replace(executablePath, target)

    def provision(self, config):
        for package in self._packages:
            default = package.resolve(self._directory, {})
            selected = package.resolve(self._directory, config)
            if selected.is_file():
                continue
            if selected != default:
                raise FileNotFoundError(f"Selected tool was not found: {selected}")

            self._install(package, selected)
