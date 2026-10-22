# onedir: EXE e COLLECT mantêm Python, DLLs, Qt e modelos na mesma distribuição.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata

root = Path(SPECPATH)
models = root / 'build' / 'portable-models'
if not (models / 'official_models' / 'japan_PP-OCRv3_mobile_rec' / 'inference.yml').is_file():
    raise SystemExit('Execute packaging/prepare_models.py antes do PyInstaller.')

datas = [(str(models), 'models'), (str(root / 'assets'), 'assets'),
         (str(root / 'iniciar-ollama-local.ps1'), '.')]
binaries, hiddenimports = [], []
for package in ('paddle', 'paddleocr', 'paddlex', 'onnxruntime', 'meikiocr'):
    package_data, package_binaries, package_imports = collect_all(package, include_py_files=True)
    datas += package_data
    binaries += package_binaries
    hiddenimports += package_imports
# PaddleX checks installed distribution versions even when imports succeed.
for distribution in ('paddlepaddle', 'paddleocr', 'paddlex', 'meikiocr'):
    datas += copy_metadata(distribution, recursive=True)

a = Analysis([str(root / 'packaging' / 'launcher.py')], pathex=[str(root)],
             binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             runtime_hooks=[str(root / 'packaging' / 'runtime.py')],
             excludes=['PyQt5', 'PyQt6', 'PySide2', 'argostranslate', 'stanza', 'torch', 'spacy'],
             module_collection_mode={'paddle': 'py', 'paddlex': 'py', 'paddleocr': 'py'})
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='YomiLens',
          console=False, debug=False, upx=False, icon=str(root / 'assets' / 'yomilens.ico'))
coll = COLLECT(exe, a.binaries, a.datas, name='YomiLens', upx=False)
