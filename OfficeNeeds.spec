# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

project_root = Path(SPECPATH)

datas = [
    (str(project_root / "templates"), "templates"),
    (str(project_root / "sample_data"), "sample_data"),
]
hiddenimports = ["openpyxl", "xlrd", "pandas", "numpy"]
excludes = ["matplotlib", "tkinter", "PyQt5", "PySide2", "IPython"]

a = Analysis(
    [str(project_root / "app" / "main.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="OfficeNeeds",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX often triggers antivirus false positives
    console=True,       # the wizard is console-driven
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)