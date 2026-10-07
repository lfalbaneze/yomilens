import numpy as np
import os
from pathlib import Path
from .core import Detection, Rect, deduplicate, group_dialogue, infer_wrapped_dialogue


# Cada opção usa um modelo oficial compartilhado por idiomas do mesmo alfabeto.
OCR_LANGUAGES = {
    'japan': ('Japonês — leve', 'japan_PP-OCRv3_mobile_rec'),
    'japan_quality': ('Japonês — maior precisão (mais lento)', 'PP-OCRv5_server_rec'),
    'ch': ('Chinês / japonês / inglês', 'PP-OCRv5_server_rec'),
    'latin': ('Latinos: inglês, espanhol, francês, alemão, português…', 'latin_PP-OCRv5_mobile_rec'),
    'korean': ('Coreano', 'korean_PP-OCRv5_mobile_rec'),
    'ru': ('Russo / ucraniano / bielorrusso', 'eslav_PP-OCRv5_mobile_rec'),
    'cyrillic': ('Outros cirílicos: búlgaro, sérvio, mongol…', 'cyrillic_PP-OCRv5_mobile_rec'),
    'arabic': ('Árabe / persa / urdu…', 'arabic_PP-OCRv5_mobile_rec'),
    'devanagari': ('Hindi / marathi / nepalês…', 'devanagari_PP-OCRv5_mobile_rec'),
    'th': ('Tailandês', 'th_PP-OCRv5_mobile_rec'),
    'el': ('Grego', 'el_PP-OCRv5_mobile_rec'),
    'ta': ('Tâmil', 'ta_PP-OCRv5_mobile_rec'),
    'te': ('Telugu', 'te_PP-OCRv5_mobile_rec'),
    'ka': ('Georgiano', 'ka_PP-OCRv3_mobile_rec'),
}


class LocalOCR:
    def __init__(self, language='japan', cpu_threads=10):
        if type(cpu_threads) is not int or not 1 <= cpu_threads <= 64:
            raise ValueError('Threads OCR precisa estar entre 1 e 64.')
        os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(Path(__file__).resolve().parent.parent / '.models'))
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
        from paddleocr import PaddleOCR
        recognition = OCR_LANGUAGES[language][1]
        version = 'PP-OCRv3' if 'v3' in recognition else 'PP-OCRv5'
        self.model = PaddleOCR(
            text_detection_model_name=f'{version}_mobile_det',
            text_recognition_model_name=recognition, device='cpu', cpu_threads=cpu_threads,
            use_doc_orientation_classify=False, use_doc_unwarping=False,
            use_textline_orientation=False,
            text_det_limit_side_len=960, text_det_limit_type='max',
            text_rec_score_thresh=0,
        )

    def recognize(self, image, origin, region='monitor', dialogue=False, confidence=.65):
        detections = []
        for result in self.model.predict(np.ascontiguousarray(image)):
            for text, score, box in zip(result['rec_texts'], result['rec_scores'], result['rec_boxes']):
                if float(score) < confidence or not text.strip():
                    continue
                x1, y1, x2, y2 = map(float, box)
                rect = Rect(origin.x+x1, origin.y+y1, x2-x1, y2-y1)
                if rect.valid():
                    detections.append(Detection(text.strip(), rect, float(score), region, dialogue))
        return detections

    def frame(self, image, monitor, settings):
        if settings.mode == 'monitor':
            return infer_wrapped_dialogue(self.recognize(image, monitor, confidence=settings.confidence))
        detections = []
        for region in settings.regions:
            if not region.enabled:
                continue
            r = region.rect.local(monitor)
            x1, y1 = max(0, round(r.x)), max(0, round(r.y))
            x2, y2 = min(image.shape[1], round(r.x+r.w)), min(image.shape[0], round(r.y+r.h))
            if x2 > x1 and y2 > y1:
                detections.extend(self.recognize(image[y1:y2, x1:x2], Rect(monitor.x+x1, monitor.y+y1, x2-x1, y2-y1), region.id, region.dialogue, settings.confidence))
        return group_dialogue(deduplicate(detections))
