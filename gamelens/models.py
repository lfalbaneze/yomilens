"""Baixa/carrega os modelos oficiais antes de jogar. Não captura nem envia texto."""
import argparse
from .ocr import LocalOCR, OCR_LANGUAGES, game_model_paths

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--language', choices=OCR_LANGUAGES, default='japan')
    language = parser.parse_args().language
    if language == 'japan_game':
        game_model_paths(download=True)
    LocalOCR(language)
    print('Modelos locais prontos: '+OCR_LANGUAGES[language][0])
