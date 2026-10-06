import hashlib
import os
import queue
import threading
import time
import numpy as np
from PySide6.QtCore import QObject, Signal
from .core import Rect, Tracker, TranslationCache
from .ocr import LocalOCR
from .translator import OpenAIProvider, TranslationError
from .win32 import game_active


def latest_put(q, value):
    try:
        q.put_nowait(value)
    except queue.Full:
        try:
            q.get_nowait()
        except queue.Empty:
            pass
        try:
            q.put_nowait(value)
        except queue.Full:
            pass


class Engine(QObject):
    changed = Signal(object, object)
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, settings, monitor, provider=None, ocr_factory=LocalOCR):
        super().__init__()
        self.settings, self.monitor = settings, monitor
        self.provider = provider or OpenAIProvider()
        self.ocr_factory = ocr_factory
        self.stop_event = threading.Event()
        self.frames, self.translations = queue.Queue(1), queue.Queue(1)
        self.results = queue.Queue(2)
        self.metrics = {'captura_ms': 0, 'ocr_ms': 0, 'tradução_ms': 0, 'requisições': 0, 'blocos': 0, 'cache': 0}
        self.lock = threading.RLock()
        self.tracker = Tracker(settings.stable_ms / 1000, settings.maximum_ms / 1000, settings.expiry_ms / 1000)
        self.cache = TranslationCache()
        self.threads = []
        self.busy = False
        self.focus_ok = True
        self.warning = ''

    def allowed(self):
        return not self.stop_event.is_set() and game_active(self.settings.game_title)

    def start(self):
        for function in (self.capture_loop, self.ocr_loop, self.translate_loop):
            thread = threading.Thread(target=function, daemon=True, name=function.__name__)
            self.threads.append(thread)
            thread.start()

    def stop(self):
        self.stop_event.set()
        with self.lock:
            self.tracker.session = 'stopped'
            self.tracker.blocks.clear()

    def capture_loop(self):
        import mss
        try:
            with mss.MSS() as capture:
                while not self.stop_event.is_set():
                    started = time.monotonic()
                    allowed = self.allowed()
                    if not allowed:
                        with self.lock:
                            if self.focus_ok:
                                self.tracker = Tracker(self.settings.stable_ms/1000, self.settings.maximum_ms/1000, self.settings.expiry_ms/1000)
                                self.focus_ok = False
                        latest_put(self.frames, None)
                        self.status.emit('Pausado: janela associada sem foco ou minimizada')
                    else:
                        with self.lock:
                            self.focus_ok = True
                            session = self.tracker.session
                        self.status.emit('Capturando')
                        image = np.asarray(capture.grab(self.monitor)).copy()[:, :, :3]
                        self.metrics['captura_ms'] = round((time.monotonic()-started)*1000, 1)
                        latest_put(self.frames, (image, session, time.monotonic()))
                    self.stop_event.wait(max(.01, self.settings.capture_ms/1000-(time.monotonic()-started)))
        except Exception as exc:
            self.failed.emit(f'Falha de captura: {type(exc).__name__}. Execute o diagnóstico de captura.')
            self.stop()

    def ocr_loop(self):
        try:
            self.status.emit('Reconhecendo: carregando modelos locais (primeira execução baixa os modelos)')
            ocr = self.ocr_factory()
            previous_hash = None
            previous_detections = []
            last_ocr = 0
            while not self.stop_event.is_set():
                started = time.monotonic()
                try:
                    frame = self.frames.get(timeout=.1)
                except queue.Empty:
                    continue
                if frame is None or not self.allowed():
                    previous_hash = None
                    continue
                image, session, captured_at = frame
                if started-captured_at > max(2, self.settings.ocr_ms/500):
                    continue
                digest = hashlib.blake2b(image.tobytes(), digest_size=8).digest()
                if digest != previous_hash or started-last_ocr > 2:
                    self.status.emit('Reconhecendo')
                    m = self.monitor
                    detections = ocr.frame(image, Rect(m['left'], m['top'], m['width'], m['height']), self.settings)
                    previous_hash, previous_detections, last_ocr = digest, detections, started
                    self.metrics['ocr_ms'] = round((time.monotonic()-started)*1000, 1)
                else:
                    detections = previous_detections
                with self.lock:
                    if self.stop_event.is_set() or session != self.tracker.session or not self.allowed():
                        continue
                    self.tracker.update(detections)
                self.stop_event.wait(max(.01, self.settings.ocr_ms/1000-(time.monotonic()-started)))
        except Exception as exc:
            self.failed.emit(f'Falha do OCR ({type(exc).__name__}). Verifique instalação/modelos; consulte README.')
            self.stop()

    def schedule(self):
        """Chamado pela thread Qt: drena respostas e envia só a revisão atual."""
        if self.stop_event.is_set():
            return
        with self.lock:
            while True:
                try:
                    jobs, result, message = self.results.get_nowait()
                except queue.Empty:
                    break
                self.busy = False
                for job in jobs:
                    if result is not None and self.allowed():
                        value = result[job.block]
                        self.cache.put(self.cache.key(job, self.settings), value)
                        self.tracker.apply(job, value)
                    else:
                        self.tracker.fail(job)
                if message and self.allowed():
                    self.status.emit(message)
            # Expiração ocorre na próxima observação OCR; CPU lenta não apaga texto ainda visível.
            if not self.busy and self.allowed() and not getattr(self.provider, 'disabled', False) and os.environ.get('OPENAI_API_KEY', '').strip():
                jobs = self.tracker.jobs()
                missing = []
                for job in jobs:
                    cached = self.cache.get(self.cache.key(job, self.settings))
                    if cached:
                        self.tracker.apply(job, cached)
                        self.metrics['cache'] += 1
                    else:
                        missing.append(job)
                if missing:
                    self.busy = True
                    latest_put(self.translations, missing)
            snapshot = [(b.detection.rect, b.translation) for b in self.tracker.blocks.values() if b.translation and self.allowed()]
            self.metrics['blocos'] = len(self.tracker.blocks)
            self.metrics['requisições'] = getattr(self.provider, 'attempts', 0)
        self.changed.emit(snapshot, dict(self.metrics))

    def translate_loop(self):
        while not self.stop_event.is_set():
            try:
                jobs = self.translations.get(timeout=.1)
            except queue.Empty:
                continue
            with self.lock:
                jobs = [j for j in jobs if self.tracker.current(j)]
            result, message = None, ''
            started = time.monotonic()
            if jobs and self.allowed():
                self.status.emit('Traduzindo')
                try:
                    def request_allowed():
                        with self.lock:
                            return self.allowed() and all(self.tracker.current(j) for j in jobs)
                    result = self.provider.translate(jobs, self.settings, self.stop_event, request_allowed)
                except TranslationError as exc:
                    message = str(exc)
                except Exception:
                    message = 'Falha inesperada no provedor; nenhum resultado foi aplicado.'
            self.metrics['tradução_ms'] = round((time.monotonic()-started)*1000, 1)
            if message:
                self.warning = message
            elif result:
                self.warning = ''
            latest_put(self.results, (jobs, result, message))
