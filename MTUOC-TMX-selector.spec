# -*- mode: python ; coding: utf-8 -*-
import os
import sys
import tkinter as _tk
from PyInstaller.utils.hooks import collect_all, copy_metadata, collect_submodules

block_cipher = None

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
    'torch.kernels',
    'kernels',
    'transformers',
    'huggingface_hub',
    'tokenizers',
    'safetensors',
    'scipy',
    'sklearn',
    'sklearn.utils._typedefs',
    'sklearn.neighbors._partition_nodes',
]

# 1. Localitza i inclou explícitament les carpetes Tcl/Tk (evita "can't find usable init.tcl")
try:
    _root_tcl = _tk.Tcl()
    _tcl_dir = _root_tcl.eval('info library')
    _tk_ver = _root_tcl.eval('info tclversion')
    _tk_dir = os.path.join(os.path.dirname(_tcl_dir), 'tk' + _tk_ver)

    if os.path.isdir(_tcl_dir):
        datas.append((_tcl_dir, os.path.basename(_tcl_dir)))
    if os.path.isdir(_tk_dir):
        datas.append((_tk_dir, os.path.basename(_tk_dir)))
except Exception:
    pass

# 2. Recollim dades, binaris i submòduls de les biblioteques crítiques
packages_to_collect = [
    'kernels',
    'torch',
    'scipy',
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

try:
    hiddenimports += collect_submodules('torch.kernels')
except Exception:
    pass

# 3. Metadades requerides en temps d'execució
metadata_packages = [
    'kernels',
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
    'scipy',
]

for meta_pkg in metadata_packages:
    try:
        datas += copy_metadata(meta_pkg)
    except Exception:
        pass

# 4. Opcional: si tens una carpeta local 'LaBSE' al costat del .spec, s'inclou per a ús offline
if os.path.isdir('LaBSE'):
    datas.append(('LaBSE', 'LaBSE'))

# Dedupliquem entrades per evitar còpies innecessàries
datas = list(dict.fromkeys(datas))
binaries = list(dict.fromkeys(binaries))
hiddenimports = list(dict.fromkeys(hiddenimports))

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

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MTUOC-TMX-selector',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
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
