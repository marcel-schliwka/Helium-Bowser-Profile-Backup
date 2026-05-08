# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec file für helium-backup
# Erzeugt eine einzelne, portable Binärdatei ohne Python-Abhängigkeit.

import platform

system = platform.system()

if system == "Windows":
    exe_name = "helium-backup"
    icon_file = None  # optional: "icon.ico"
elif system == "Darwin":
    exe_name = "helium-backup"
    icon_file = None  # optional: "icon.icns"
else:
    exe_name = "helium-backup"
    icon_file = None

a = Analysis(
    ["helium-backup.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "unittest", "email", "html", "http",
        "urllib", "xml", "xmlrpc", "pydoc", "doctest",
        "difflib", "logging", "multiprocessing",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=exe_name,
    debug=False,
    bootloader_ignore_signals=False,
    strip=True,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,      # Terminal-App → console=True
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file,
)
