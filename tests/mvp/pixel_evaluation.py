"""Compara OCR real em um print local; não traduz nem envia a imagem à rede."""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from gamelens.core import Rect
from gamelens.ocr import LocalOCR, OCR_LANGUAGES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--rect', type=int, nargs=4, metavar=('X', 'Y', 'W', 'H'))
    parser.add_argument('--models', nargs='+', choices=OCR_LANGUAGES,
                        default=['japan', 'japan_quality'])
    parser.add_argument('--confidence', type=int, default=85)
    parser.add_argument('--scale', type=int, default=100)
    args = parser.parse_args()
    if not args.image.is_file() or not 0 <= args.confidence <= 100 or not 25 <= args.scale <= 200:
        parser.error('Informe uma imagem existente e confiança entre 0 e 100.')
    image = cv2.imdecode(np.fromfile(args.image, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        parser.error('Não foi possível decodificar a imagem.')
    x, y, w, h = args.rect or (0, 0, image.shape[1], image.shape[0])
    if min(x, y) < 0 or min(w, h) <= 0 or x+w > image.shape[1] or y+h > image.shape[0]:
        parser.error('O recorte precisa estar dentro da imagem.')
    image = np.ascontiguousarray(image[y:y+h, x:x+w])

    def offline(event, _details):
        if event == 'socket.connect':
            raise RuntimeError('Teste offline: instale os modelos antes de executar.')

    sys.addaudithook(offline)
    sys.stdout.reconfigure(encoding='utf-8')
    for language in args.models:
        ocr = LocalOCR(language, cpu_threads=2, scale_percent=args.scale)
        # A terceira leitura altera só um pixel fora do texto, como um fundo animado.
        for run in range(3):
            if run == 2:
                image = image.copy()
                image[0, 0] ^= 1
            started = time.perf_counter()
            detections = ocr.recognize(image, Rect(x, y, w, h), confidence=0)
            print(json.dumps({
                'model': language, 'run': run+1,
                'background_changed': run == 2,
                'ocr_ms': round((time.perf_counter()-started)*1000, 2),
                'detections': [{'text': d.text, 'confidence': d.confidence,
                                'accepted': d.confidence*100 >= args.confidence}
                               for d in detections],
            }, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
