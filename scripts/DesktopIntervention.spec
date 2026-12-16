# SPDX-License-Identifier: BSD-3-Clause
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata


binaries = []
datas = collect_data_files("mcp")
datas.extend(collect_data_files("desktop_intervention", includes=["ScreenOverlay.ahk"]))
hiddenimports = []
for package in ("mcp.server", "mcp_install", "uvicorn"):
    packageDatas, packageBinaries, packageImports = collect_all(package)
    datas.extend(packageDatas)
    binaries.extend(packageBinaries)
    hiddenimports.extend(packageImports)

for package in ("mcp", "mcp-install"):
    datas.extend(copy_metadata(package, recursive=True))
datas.extend(copy_metadata("desktop-intervention"))

analysis = Analysis(
    [str(Path(SPECPATH) / "Launcher.py")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["mcp.cli"],
)
pyz = PYZ(analysis.pure)
cli = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="desktop-intervention", console=True)
background = EXE(pyz, analysis.scripts, [], exclude_binaries=True,
                 name="desktop-intervention-background", console=False)
collect = COLLECT(cli, background, analysis.binaries, analysis.datas, name="desktop-intervention")
