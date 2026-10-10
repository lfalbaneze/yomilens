"""Animação fora do texto não repete reconhecimento; texto novo continua sendo lido."""
from collections import OrderedDict
import numpy as np
from gamelens.core import Rect
from gamelens.ocr import LocalOCR


def test_crop_cache_preserves_new_text_coordinates_filter_and_bound():
    ocr = LocalOCR.__new__(LocalOCR)
    ocr.scale_percent, ocr.game = 100, None
    calls = []
    class Detector:
        extra = False
        def predict(self, image):
            polygons = [np.array([[2, 2], [8, 2], [8, 6], [2, 6]])]
            if self.extra:
                polygons.append(np.array([[10, 2], [16, 2], [16, 6], [10, 6]]))
            return iter([{'dt_polys': polygons}])
    class Recognizer:
        def predict(self, image):
            calls.append(image.copy())
            return iter([{'rec_text': str(int(image[0, 0, 0])), 'rec_score': .8}])
    ocr.detector, ocr.recognizer = Detector(), Recognizer()
    ocr.sort = lambda polygons: polygons
    ocr.crop = lambda image, polygons: [image[p[0,1]:p[2,1], p[0,0]:p[2,0]] for p in polygons]
    ocr.cache = OrderedDict()
    image = np.zeros((20, 20, 3), dtype=np.uint8)
    origin = Rect(-100, -50, 20, 20)
    assert ocr.recognize(image, origin)[0].rect == Rect(-98, -48, 6, 4)
    image[19, 19] = 255  # fundo animado, fora do texto
    assert ocr.recognize(image, origin)[0].text == '0' and len(calls) == 1
    assert not ocr.recognize(image, origin, confidence=.9) and len(calls) == 1
    image[2, 2] = 1  # texto mudou
    assert ocr.recognize(image, origin)[0].text == '1' and len(calls) == 2
    ocr.detector.extra = True
    image[2, 10] = 2  # novo texto apareceu fora da caixa anterior
    found = ocr.recognize(image, Rect(100, 50, 20, 20))
    assert [d.text for d in found] == ['1', '2'] and len(calls) == 3
    assert found[0].rect == Rect(102, 52, 6, 4)
    ocr.detector.extra = False
    for value in range(130):
        image[2, 2] = value
        ocr.recognize(image, origin)
    assert len(ocr.cache) == 128
