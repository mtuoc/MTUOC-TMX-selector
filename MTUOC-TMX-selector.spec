# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_all, copy_metadata

block_cipher = None

# Recollim dades, binaris i hiddenimports de les biblioteques crítiques
datas = []
binaries = []
hiddenimports = [
    'tkinter',
    'tkinter.ttk',
    'tkinter.filedialog',
    'tkinter.messagebox',
    'xml.etree.ElementTree',
    'xml.sax.saxutils',
    'rapidfuzz',
    'rapidfuzz.distance',
    'rapidfuzz.distance.Levenshtein',
    'lingua',
    'sentence_transformers',
    'torch',
    'transformers',
    'huggingface_hub',
    'tokenizers',
    'safetensors',
    'scipy',
    'sklearn',
    'sklearn.utils._typedefs',
    'sklearn.neighbors._partition_nodes',
]

packages_to_collect = [
    'lingua',
    'sentence_transformers',
    'transformers',
    'tokenizers',
    'safetensors',
    'rapidfuzz',
]

for pkg in packages_to_collect:
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception:
        pass

# Metadades requerides per transformers / sentence-transformers en temps d'execució
metadata_packages = [
    'torch',
    'transformers',
    'sentence-transformers',
    'huggingface-hub',
    'tokenizers',
    'safetensors',
    'tqdm',
    'regex',
    'requests',
    'packaging',
    'filelock',
    'numpy',
]

for meta_pkg in metadata_packages:
    try:
        datas += copy_metadata(meta_pkg)
    except Exception:
        pass

# Opcional: si tens una carpeta local 'LaBSE' amb el model descarregat al costat del .spec,
# s'inclourà automàticament dins del paquet perquè funcioni 100% offline.
if os.path.isdir('LaBSE'):
    datas.append(('LaBSE', 'LaBSE'))

a = Analysis(
    ['MTUOC-TMX-selector.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Recomanat: format --onedir (COLLECT) perquè PyTorch + LaBSE arrenquin a l'instant
# sense haver de descomprimir gigabytes a TEMP cada vegada que s'obre el programa.
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MTUOC-TMX-selector',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX pot corrompre DLLs/dylibs de PyTorch a Windows i macOS
    console=False,  # Mode finestra sense terminal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='MTUOC-TMX-selector',
)

# Genera el paquet natiu .app automàticament quan s'executa a macOS
if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='MTUOC-TMX-selector.app',
        icon=None,
        bundle_identifier='org.mtuoc.tmxselector',
        info_plist={
            'NSHighResolutionCapable': True,
            'CFBundleShortVersionString': '1.3.0',
        },
    )
