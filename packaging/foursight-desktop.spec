# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent
PACKAGE_DATA = collect_data_files("foursight", includes=["resources/data/*.json"])
PACKAGE_DATA += collect_data_files("qtawesome")
PACKAGE_DATA += [(str(ROOT / "THIRD_PARTY_NOTICES.md"), ".")]
for license_name in ("SIL-OFL-1.1.txt", "Apache-2.0.txt", "CC-BY-4.0.txt"):
    PACKAGE_DATA.append((str(ROOT / "licenses" / license_name), "licenses"))

analysis = Analysis(
    [str(ROOT / "packaging/desktop_entry.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=PACKAGE_DATA,
    hiddenimports=["PySide6.QtCharts", "pyqtgraph", "qtawesome"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(analysis.pure)

executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="4Sight",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

application = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="4Sight",
)

if sys.platform == "darwin":
    app = BUNDLE(
        application,
        name="4Sight.app",
        bundle_identifier="com.foursight.festival-agent",
        info_plist={
            "CFBundleDisplayName": "4Sight",
            "CFBundleShortVersionString": "0.4.0",
            "NSHighResolutionCapable": True,
        },
    )
