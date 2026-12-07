# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

project_root = Path(SPECPATH)

for required in ("templates", "sample_data", "app"):
    if not (project_root / required).exists():
        raise SystemExit(f"Missing required folder for the build: {required}")

datas = [
    (str(project_root / "templates"), "templates"),
    (str(project_root / "sample_data"), "sample_data"),
]

hiddenimports = [
    # ingestion and Excel
    "openpyxl", "openpyxl.styles", "openpyxl.utils", "openpyxl.worksheet.datavalidation",
    "xlrd", "pandas", "numpy", "sqlite3",
    # charts and presentations
    "pptx", "pptx.chart.data", "pptx.enum.chart", "pptx.enum.shapes", "pptx.enum.text",
    "matplotlib.backends.backend_agg", "PIL", "PIL.Image",
]
hiddenimports += collect_submodules("app")

excludes = ["tkinter", "PyQt5", "PySide2", "PySide6", "IPython", "notebook", "pytest"]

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
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)