# -*- mode: python ; coding: utf-8 -*-
# 拾刻 PyInstaller 打包配置（文件夹模式：启动更快、QtWebEngine 更稳定）

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('ui', 'ui'),
        ('assets', 'assets'),
    ],
    hiddenimports=[
        'PyQt6.QtWebEngineWidgets',
        'PyQt6.QtWebEngineCore',
        'PyQt6.QtWebChannel',
        'PyQt6.QtNetwork',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        'tkinter', 'unittest', 'pydoc', 'numpy', 'pandas', 'matplotlib',
        'PyQt6.QtQuick3D', 'PyQt6.QtMultimedia',
        'PyQt6.QtBluetooth', 'PyQt6.QtSql', 'PyQt6.QtTest', 'PyQt6.QtDesigner',
        'PyQt6.Qt3DCore', 'PyQt6.QtCharts', 'PyQt6.QtDataVisualization',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Shike',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='assets/shike.ico',
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='Shike',
)
