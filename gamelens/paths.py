"""Recursos do pacote e dados graváveis separados no aplicativo portátil."""
from pathlib import Path
import sys


FROZEN = bool(getattr(sys, 'frozen', False))
RESOURCE_ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
DATA_ROOT = Path(sys.executable).resolve().parent / 'data' if FROZEN else RESOURCE_ROOT
MODEL_ROOT = RESOURCE_ROOT / 'models' if FROZEN else RESOURCE_ROOT / '.models'


def data_path(name):
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    return DATA_ROOT / name


def paddle_model_options(name):
    if not FROZEN:
        return {}
    folder = MODEL_ROOT / 'official_models' / name
    if not (folder / 'inference.yml').is_file() or not (folder / 'inference.pdiparams').is_file():
        raise FileNotFoundError(f'Modelo OCR ausente: {name}. Extraia novamente o ZIP completo do YomiLens.')
    return {'model_dir': str(folder)}
