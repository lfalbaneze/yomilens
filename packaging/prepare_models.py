"""Baixa somente os modelos OCR usados pelo aplicativo para uma pasta limpa."""
import os
from pathlib import Path
import shutil
import sys
import truststore

truststore.inject_into_ssl()


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ['PADDLE_PDX_CACHE_HOME'] = str(ROOT / 'build' / 'model-cache')
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'


def main():
    from gamelens.ocr import OCR_LANGUAGES, PORTABLE_OCR_LANGUAGES, game_model_paths
    from paddlex.inference.utils.official_models import official_models
    destination = ROOT / 'build' / 'portable-models'
    if not destination.resolve().is_relative_to((ROOT / 'build').resolve()):
        raise ValueError('Pasta de modelos fora do build.')
    if destination.exists():
        shutil.rmtree(destination)
    recognition = {OCR_LANGUAGES[key][1] for key in PORTABLE_OCR_LANGUAGES if key != 'japan_game'}
    for name in sorted(recognition | {'PP-OCRv3_mobile_det', 'PP-OCRv5_mobile_det'}):
        source = Path(official_models[name])
        if not (source / 'inference.yml').is_file() or not (source / 'inference.pdiparams').is_file():
            raise RuntimeError(f'Download incompleto: {name}')
        shutil.copytree(source, destination / 'official_models' / name, dirs_exist_ok=True)
    (destination / 'meiki').mkdir(parents=True, exist_ok=True)
    for source in map(Path, game_model_paths(download=True)):
        shutil.copyfile(source, destination / 'meiki' / source.name)


if __name__ == '__main__':
    main()
