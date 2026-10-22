import numpy as np
import os
from collections import OrderedDict
from hashlib import blake2b
from pathlib import Path
from .core import Detection, Rect, deduplicate, group_dialogue, infer_wrapped_dialogue
from .paths import FROZEN, MODEL_ROOT, data_path, paddle_model_options


# Cada opção usa um modelo oficial compartilhado por idiomas do mesmo alfabeto.
OCR_LANGUAGES = {
    'japan_game': ('Japonês — jogos / pixelado (MeikiOCR)', 'meiki'),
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
PORTABLE_OCR_LANGUAGES = ('japan_game', 'japan', 'japan_quality', 'latin')
if FROZEN:
    OCR_LANGUAGES = {key: OCR_LANGUAGES[key] for key in PORTABLE_OCR_LANGUAGES}


def game_model_paths(download=False):
    from huggingface_hub import hf_hub_download
    from meikiocr.ocr import DET_MODEL_REPO, DET_MODEL_NAME, REC_MODEL_REPO, REC_MODEL_NAME, VREC_MODEL_NAME
    if FROZEN:
        paths = [MODEL_ROOT / 'meiki' / name for name in (DET_MODEL_NAME, REC_MODEL_NAME, VREC_MODEL_NAME)]
        if any(not path.is_file() for path in paths):
            raise FileNotFoundError('Modelos MeikiOCR ausentes. Extraia novamente o ZIP completo do YomiLens.')
        return [str(path) for path in paths]
    return [hf_hub_download(repo, name, cache_dir=MODEL_ROOT/'meiki',
                            local_files_only=not download)
            for repo, name in [(DET_MODEL_REPO, DET_MODEL_NAME), (REC_MODEL_REPO, REC_MODEL_NAME),
                               (REC_MODEL_REPO, VREC_MODEL_NAME)]]


class LocalOCR:
    def __init__(self, language='japan', cpu_threads=2, scale_percent=100):
        if type(cpu_threads) is not int or not 1 <= cpu_threads <= 64:
            raise ValueError('Threads OCR precisa estar entre 1 e 64.')
        if type(scale_percent) is not int or not 25 <= scale_percent <= 200:
            raise ValueError('Escala OCR precisa estar entre 25 e 200%.')
        self.scale_percent = scale_percent
        self.game = None
        import cv2
        cv2.setNumThreads(cpu_threads)
        if language == 'japan_game':
            import onnxruntime as ort
            from meikiocr import MeikiOCR
            class GameOCR(MeikiOCR):
                def run_detection(self, image, conf_threshold=.5):
                    boxes = super().run_detection(image, conf_threshold)
                    height, width = image.shape[:2]
                    for box in boxes:
                        x1, y1, x2, y2 = box['bbox']
                        crop = image[y1:y2, x1:x2]
                        if not crop.size:
                            continue
                        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
                        threshold, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
                        corners = gray[[0, 0, -1, -1], [0, -1, 0, -1]]
                        if np.median(corners) > threshold:
                            mask = 255-mask
                        edges = mask[:, [0, -1]] if y2-y1 > x2-x1 else mask[[0, -1]]
                        # A margem pode piorar fontes já na altura de 32 px do reconhecedor.
                        if min(x2-x1, y2-y1) > 32 and edges.any():
                            # O detector pode cortar traços de kanji e dakuten na borda.
                            pad = max(1, round(min(x2-x1, y2-y1)*.1))
                            box['bbox'] = [max(0, x1-pad), max(0, y1-pad),
                                           min(width, x2+pad), min(height, y2+pad)]
                    return boxes

                def _preprocess_for_recognition(self, image, text_boxes, indices, is_vertical):
                    pixels = image.copy()
                    for index in indices:
                        x1, y1, x2, y2 = text_boxes[index]['bbox']
                        crop = image[y1:y2, x1:x2]
                        if min(x2-x1, y2-y1) <= 32 or not crop.size:
                            continue
                        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
                        threshold, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY+cv2.THRESH_OTSU)
                        corners = gray[[0, 0, -1, -1], [0, -1, 0, -1]]
                        if np.median(corners) <= threshold:
                            # Preserva traços do texto claro pixelado antes de reduzir para 32 px.
                            pixels[y1:y2, x1:x2] = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
                    return super()._preprocess_for_recognition(pixels, text_boxes, indices, is_vertical)
            options = ort.SessionOptions()
            options.intra_op_num_threads, options.inter_op_num_threads = cpu_threads, 1
            options.add_session_config_entry('session.intra_op.allow_spinning', '0')
            options.add_session_config_entry('session.inter_op.allow_spinning', '0')
            # MeikiOCR 0.3.5 não expõe limites de threads no construtor.
            self.game = GameOCR.__new__(GameOCR)
            self.game.det_session, self.game.rec_session, self.game.vrec_session = [
                ort.InferenceSession(path, sess_options=options, providers=['CPUExecutionProvider'])
                for path in game_model_paths()]
            self.game.active_provider, self.game.max_batch_size = 'CPUExecutionProvider', 1
            return
        os.environ.setdefault('PADDLE_PDX_CACHE_HOME', str(data_path('.paddlex') if FROZEN else MODEL_ROOT))
        os.environ.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK', 'True')
        from paddleocr import TextDetection, TextRecognition
        from paddlex.inference.pipelines.components import CropByPolys, SortQuadBoxes
        recognition = OCR_LANGUAGES[language][1]
        version = 'PP-OCRv3' if 'v3' in recognition else 'PP-OCRv5'
        self.detector = TextDetection(model_name=f'{version}_mobile_det',
                                      device='cpu', cpu_threads=cpu_threads,
                                      limit_side_len=960, limit_type='max',
                                      thresh=.3, box_thresh=.6, unclip_ratio=1.5,
                                      **paddle_model_options(f'{version}_mobile_det'))
        self.recognizer = TextRecognition(model_name=recognition, device='cpu',
                                          cpu_threads=cpu_threads, mkldnn_cache_capacity=3,
                                          **paddle_model_options(recognition))
        self.crop, self.sort = CropByPolys(), SortQuadBoxes()
        self.cache = OrderedDict()

    def recognize(self, image, origin, region='monitor', dialogue=False, confidence=.65):
        import cv2
        height, width = image.shape[:2]
        if self.scale_percent != 100:
            image = cv2.resize(image, (max(1, round(width*self.scale_percent/100)),
                                      max(1, round(height*self.scale_percent/100))),
                               interpolation=cv2.INTER_AREA if self.scale_percent < 100 else cv2.INTER_CUBIC)
        sx, sy = width/image.shape[1], height/image.shape[0]
        detections = []
        if self.game is not None:
            for line in self.game.run_ocr(np.ascontiguousarray(image)):
                chars = line['chars']
                if not chars or not line['text'].strip():
                    continue
                score = sum(c['conf'] for c in chars)/len(chars)
                x1, y1 = min(c['bbox'][0] for c in chars), min(c['bbox'][1] for c in chars)
                x2, y2 = max(c['bbox'][2] for c in chars), max(c['bbox'][3] for c in chars)
                rect = Rect(origin.x+x1*sx, origin.y+y1*sy, (x2-x1)*sx, (y2-y1)*sy)
                if score >= confidence and rect.valid():
                    detections.append(Detection(line['text'].strip(), rect, score, region, dialogue))
            return detections
        for result in self.detector.predict(np.ascontiguousarray(image)):
            polygons = self.sort(result['dt_polys'])
            for polygon, crop in zip(polygons, self.crop(image, polygons)):
                key = (crop.shape, blake2b(crop.tobytes(), digest_size=16).digest())
                # A detecção continua em todo frame; só reutiliza recortes com pixels idênticos.
                if key not in self.cache:
                    recognized = next(iter(self.recognizer.predict(crop)))
                    self.cache[key] = (recognized['rec_text'], float(recognized['rec_score']))
                    if len(self.cache) > 128:
                        self.cache.popitem(last=False)
                self.cache.move_to_end(key)
                text, score = self.cache[key]
                if float(score) < confidence or not text.strip():
                    continue
                x1, y1 = map(float, np.min(polygon, axis=0))
                x2, y2 = map(float, np.max(polygon, axis=0))
                rect = Rect(origin.x+x1*sx, origin.y+y1*sy, (x2-x1)*sx, (y2-y1)*sy)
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

