import numpy as np
import os
from pathlib import Path
from .core import Detection, Rect, deduplicate, group_dialogue, infer_wrapped_dialogue


class LocalOCR:
    def __init__(self):
        os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(Path(__file__).resolve().parent.parent / '.models'))
        from paddleocr import PaddleOCR
        self.model = PaddleOCR(
            lang='japan', ocr_version='PP-OCRv3', device='cpu',
            use_doc_orientation_classify=False, use_doc_unwarping=False,
            use_textline_orientation=False,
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
