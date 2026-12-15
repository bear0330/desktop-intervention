import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ToolPackage:
    configKey: str
    defaultPath: str
    version: str
    url: str
    sha256: str

    def resolve(self, directory, config):
        value = config.get(self.configKey, self.defaultPath)
        path = Path(os.path.expandvars(value)).expanduser()
        return (directory / path).resolve()


class ToolCatalog:
    NEGATIVE_SCREEN = ToolPackage("negative_screen_executable", "tools/NegativeScreen.exe", "2.6.1",
                                  "https://github.com/mlaily/NegativeScreen/releases/download/Release_2.6.1/Binary.zip",
                                  "0587e8f7df30b242f554894e35d8eb77d0eec4175d783d811b0134430c1977d4")
    NIR_CMD = ToolPackage("nircmd_executable", "tools/nircmd.exe", "2.87",
                          "https://www.nirsoft.net/utils/nircmd-x64.zip",
                          "51e34ed379dd099a96bbf0a2266003361e2864fe3ef2f8baed76634909763a7c")
    PACKAGES = (NEGATIVE_SCREEN, NIR_CMD)
