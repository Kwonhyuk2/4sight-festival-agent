# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parent
BRAND_DIR = ROOT / "foursight/resources/brand"
PACKAGE_DATA = [
    (str(ROOT / "foursight/resources/data/demo_input.json"), "foursight/resources/data"),
    (str(ROOT / "foursight/resources/data/verified_snapshot.json"), "foursight/resources/data"),
    (str(BRAND_DIR / "4sight.svg"), "foursight/resources/brand"),
    (str(BRAND_DIR / "festiq-sidebar.png"), "foursight/resources/brand"),
    (str(BRAND_DIR / "chevron.svg"), "foursight/resources/brand"),
]
PACKAGE_DATA += [
    (str(path), "foursight/resources/report")
    for path in (ROOT / "foursight/resources/report").glob("*.jpg")
]
PACKAGE_DATA += collect_data_files("qtawesome")
PACKAGE_DATA += [(str(ROOT / "presentations/4Sight_팀_역할분담도.html"), "presentations")]
PACKAGE_DATA += [(str(ROOT / "presentations/4Sight_팀_역할분담도.pdf"), "presentations")]
PACKAGE_DATA += [(str(ROOT / "THIRD_PARTY_NOTICES.md"), ".")]
PACKAGE_DATA += [(str(ROOT / "LICENSE"), "licenses/4Sight")]
for license_name in (
    "SIL-OFL-1.1.txt",
    "Apache-2.0.txt",
    "CC-BY-4.0.txt",
    "LGPL-3.0.txt",
    "GPL-2.0.txt",
    "GPL-3.0.txt",
    "Python-2.0.txt",
    "NumPy-LICENSE.txt",
    "QtPy-LICENSE.txt",
    "PyInstaller-COPYING.txt",
    "CC-BY-3.0.txt",
    "CC-BY-SA-3.0.txt",
    "CC-BY-SA-2.0.txt",
):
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
    icon=str(BRAND_DIR / "4sight.ico") if sys.platform == "win32" else None,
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
        icon=str(BRAND_DIR / "4sight.icns"),
        info_plist={
            "CFBundleDisplayName": "4Sight",
            "CFBundleShortVersionString": "0.5.0",
            "NSHighResolutionCapable": True,
        },
    )
