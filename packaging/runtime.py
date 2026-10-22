"""Executado antes de importar Paddle/PaddleX no pacote congelado."""
import os
from pathlib import Path
import sys


data = Path(sys.executable).resolve().parent / 'data'
data.mkdir(parents=True, exist_ok=True)
os.environ['USERPROFILE'] = str(data)
os.environ['HOME'] = str(data)
os.environ['PADDLE_PDX_CACHE_HOME'] = str(data / '.paddlex')
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'
os.environ['HF_HUB_OFFLINE'] = '1'
if sys.stdout is None or sys.stderr is None:
    boot_log = (data / 'boot.log').open('a', encoding='utf-8')
    sys.stdout = sys.stdout or boot_log
    sys.stderr = sys.stderr or boot_log

# Algumas DLLs do Paddle carregam outras DLLs por nome, fora do import Python.
dll_handles = []
for relative in ('paddle/libs', 'paddle/base', 'onnxruntime/capi'):
    folder = Path(sys._MEIPASS) / relative
    if folder.is_dir():
        dll_handles.append(os.add_dll_directory(str(folder)))
