"""Baixa/carrega os modelos oficiais antes de jogar. Não captura nem envia texto."""
from .ocr import LocalOCR

if __name__ == '__main__':
    LocalOCR()
    print('Modelos locais de detecção e reconhecimento japonês prontos.')
