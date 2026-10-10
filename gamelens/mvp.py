"""Captura e OCR locais de uma região, independentes da tradução."""
from dataclasses import asdict, dataclass
import json
import logging
import math
from pathlib import Path
import threading
import time
import numpy as np
from PySide6.QtCore import QObject, Signal
from .core import Rect
from .ocr import LocalOCR, OCR_LANGUAGES
from .ollama_translation import OLLAMA_MODEL, LOCAL_MODELS, SOURCE_LANGUAGES
from .argos_translation import MENU_GLOSSARY


logger = logging.getLogger('gamelens.mvp')
RESOURCE_MODES = {'normal': 'Máxima rapidez', 'balanced': 'Equilibrado', 'video': 'Priorizar vídeo (tradução na CPU)'}


@dataclass(frozen=True)
class MVPOptions:
    interval_ms: int = 1000
    confidence_percent: int = 65
    translation_enabled: bool = True
    model: str = 'gpt-4.1-mini'
    stable_ms: int = 300
    ocr_language: str = 'japan'
    overlay_enabled: bool = True
    budget_usd: float = 1.0
    price_model: str = 'gpt-4.1-mini'
    input_price: float = .40
    cached_input_price: float = .10
    output_price: float = 1.60
    translation_backend: str = 'ollama'
    source_language: str = 'ja'
    ollama_model: str = OLLAMA_MODEL
    resource_mode: str = 'balanced'
    ocr_scale_percent: int = 100
    capture_region: tuple | None = None

    @property
    def source(self):
        if self.provider == 'argos':
            return 'en' if self.source_language == 'en' else 'ja'
        return self.source_language if self.provider == 'ollama' else 'auto'

    @property
    def target(self):
        return 'pt-BR'

    @property
    def provider(self):
        return self.translation_backend

    @property
    def translation_model(self):
        if self.provider == 'argos':
            return 'argos-en_pb-1.9' if self.source == 'en' else 'argos-ja_en-1.1-en_pb-1.9'
        if self.provider == 'google':
            return 'google-web'
        return self.ollama_model if self.provider == 'ollama' else self.model

    @property
    def glossary(self):
        return MENU_GLOSSARY.copy() if self.provider in ('argos', 'ollama') else {}

    def validate(self):
        if self.capture_region is not None:
            r = self.capture_region
            if (not isinstance(r, tuple) or len(r) != 4 or any(type(v) is not int for v in r)
                    or not 8 <= r[2] <= 16384 or not 8 <= r[3] <= 16384):
                raise ValueError('Área salva inválida.')
        if type(self.ocr_scale_percent) is not int or not 25 <= self.ocr_scale_percent <= 200:
            raise ValueError('A escala OCR precisa estar entre 25 e 200%.')
        if not isinstance(self.resource_mode, str) or self.resource_mode not in RESOURCE_MODES:
            raise ValueError('Escolha um modo de desempenho disponível.')
        if type(self.interval_ms) is not int or not 100 <= self.interval_ms <= 5000:
            raise ValueError('O intervalo precisa estar entre 100 e 5000 ms.')
        if type(self.confidence_percent) is not int or not 0 <= self.confidence_percent <= 100:
            raise ValueError('A confiança precisa estar entre 0 e 100%.')
        if type(self.translation_enabled) is not bool:
            raise ValueError('Tradução deve ser ON ou OFF.')
        if not isinstance(self.model, str) or not self.model.strip() or len(self.model) > 200 or any(c.isspace() for c in self.model):
            raise ValueError('Informe um identificador de modelo válido.')
        if type(self.stable_ms) is not int or not 100 <= self.stable_ms <= 1500:
            raise ValueError('A estabilização precisa estar entre 100 e 1500 ms.')
        if not isinstance(self.ocr_language, str) or self.ocr_language not in OCR_LANGUAGES:
            raise ValueError('Escolha um idioma/grupo OCR disponível.')
        if type(self.overlay_enabled) is not bool:
            raise ValueError('Sobreposição deve ser ON ou OFF.')
        if type(self.budget_usd) not in (int, float) or not math.isfinite(self.budget_usd) or not 0 <= self.budget_usd <= 10000:
            raise ValueError('Limite em USD precisa estar entre 0 e 10000. Zero bloqueia a API.')
        if not isinstance(self.price_model, str) or len(self.price_model) > 200:
            raise ValueError('Identificador do modelo das tarifas inválido.')
        for rate in (self.input_price, self.cached_input_price, self.output_price):
            if type(rate) not in (int, float) or not math.isfinite(rate) or not 0 <= rate <= 10000:
                raise ValueError('Tarifas precisam estar entre 0 e 10000 USD por milhão de tokens.')
        if self.cached_input_price > self.input_price:
            raise ValueError('A tarifa de entrada em cache não pode exceder a entrada normal.')
        if self.translation_backend not in ('ollama', 'openai', 'google', 'argos'):
            raise ValueError('Escolha Argos, Google Tradutor, Ollama local ou OpenAI explicitamente.')
        if self.ollama_model not in LOCAL_MODELS:
            raise ValueError('Escolha um modelo local disponível; não há fallback automático.')
        if self.source_language not in SOURCE_LANGUAGES:
            raise ValueError('Escolha um idioma de origem local disponível; não há detecção automática.')
        return self

    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.exists():
            return cls()
        if path.stat().st_size > 8192:
            raise ValueError('Arquivo de configurações grande demais.')
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('Configurações inválidas.')
        if data.get('capture_region') is not None:
            if not isinstance(data['capture_region'], list):
                raise ValueError('Área salva inválida.')
            data['capture_region'] = tuple(data['capture_region'])
        return cls(**data).validate()

    def save(self, path):
        self.validate()
        path = Path(path)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(asdict(self), indent=2), encoding='utf-8')
        temporary.replace(path)


def between(a, b):
    x, y = round(min(a[0], b[0])), round(min(a[1], b[1]))
    return Rect(x, y, round(max(a[0], b[0]))-x, round(max(a[1], b[1]))-y)


@dataclass
class Observation:
    image: np.ndarray
    detections: list
    image_changed: bool
    content_changed: bool
    ocr_ms: float


class FrameProcessor:
    """Compara pixels exatos; também evita atualizar a tabela se o resultado for igual."""
    def __init__(self, ocr):
        self.ocr = ocr
        self.image = None
        self.region = None
        self.detections = []
        self.signature = None

    @staticmethod
    def content(detections):
        return tuple((d.text, d.rect, round(d.confidence, 3)) for d in detections)

    def process(self, image, region):
        if region == self.region and self.image is not None and np.array_equal(image, self.image):
            return Observation(self.image, self.detections, False, False, 0)
        started = time.perf_counter()
        # Não agrupa frases ou filtra confiança: esta etapa é diagnóstico das caixas do OCR.
        detections = self.ocr.recognize(image, region, region='selected', confidence=0)
        ocr_ms = (time.perf_counter()-started)*1000
        signature = self.content(detections)
        content_changed = signature != self.signature
        self.image, self.region = image.copy(), region
        self.detections, self.signature = detections, signature
        return Observation(self.image, detections, True, content_changed, ocr_ms)


class OCRSession(QObject):
    captured = Signal(int, object, object)
    observed = Signal(int, object, object, object)
    metrics = Signal(int, object)
    status = Signal(int, str)
    failed = Signal(int, str)

    def __init__(self, ocr_factory=LocalOCR, capture_factory=None, interval=1.0):
        super().__init__()
        self.ocr_factory = ocr_factory
        self.capture_factory = capture_factory
        self.interval = interval
        self.condition = threading.Condition()
        self.state = 'stopped'
        self.region = None
        self.generation = 0
        self.epoch = 0
        self.shutdown = False
        self.thread = None
        self.language = 'japan'
        self.resource_mode = 'balanced'
        self.scale_percent = 100

    def set_language(self, language, resource_mode='balanced', scale_percent=100):
        if language not in OCR_LANGUAGES:
            raise ValueError('Idioma OCR inválido.')
        if not isinstance(resource_mode, str) or resource_mode not in RESOURCE_MODES:
            raise ValueError('Modo de desempenho inválido.')
        if type(scale_percent) is not int or not 25 <= scale_percent <= 200:
            raise ValueError('Escala OCR inválida.')
        with self.condition:
            if (language, resource_mode, scale_percent) != (self.language, self.resource_mode, self.scale_percent):
                self.language = language
                self.resource_mode = resource_mode
                self.scale_percent = scale_percent
                self.generation += 1
                self.epoch += 1
                self.condition.notify_all()

    def start(self, region):
        if not region.valid() or region.w < 8 or region.h < 8:
            raise ValueError('Selecione uma área com pelo menos 8 × 8 pixels.')
        with self.condition:
            if self.shutdown:
                raise RuntimeError('A sessão foi encerrada.')
            if self.state == 'running' and self.region == region:
                return self.generation
            if self.state != 'paused' or self.region != region:
                self.epoch += 1
            self.region = region
            self.state = 'running'
            self.generation += 1
            generation = self.generation
            self.prepare()
            self.condition.notify_all()
        return generation

    def prepare(self):
        """Carrega o OCR no mesmo worker, sem capturar a tela antes de Start."""
        with self.condition:
            if not self.shutdown and (self.thread is None or not self.thread.is_alive()):
                self.thread = threading.Thread(target=self.run, daemon=True, name='captura-ocr')
                self.thread.start()

    def pause(self):
        with self.condition:
            self.state = 'paused'
            self.generation += 1
            self.condition.notify_all()

    def stop(self):
        with self.condition:
            self.state = 'stopped'
            self.generation += 1
            self.epoch += 1
            self.condition.notify_all()

    def close(self):
        with self.condition:
            self.shutdown = True
            self.generation += 1
            self.condition.notify_all()

    def current(self, generation):
        with self.condition:
            return not self.shutdown and self.state == 'running' and generation == self.generation

    def run(self):
        generation = -1
        try:
            import mss
            factory = self.capture_factory or mss.MSS
            processor = None
            active_epoch = -1
            active_config = None
            delivered_generation = -1
            captures = calls = skipped = 0
            with factory() as capture:
                while True:
                    with self.condition:
                        self.condition.wait_for(lambda: self.shutdown or self.state == 'running'
                                                or active_config != (self.language, self.resource_mode, self.scale_percent))
                        if self.shutdown:
                            return
                        generation, region, epoch, language = self.generation, self.region, self.epoch, self.language
                        resource_mode = self.resource_mode
                        scale_percent = self.scale_percent
                    image = None
                    if self.current(generation):
                        started = time.perf_counter()
                        self.status.emit(generation, 'Capturando a área selecionada')
                        image = np.asarray(capture.grab({'left': round(region.x), 'top': round(region.y), 'width': round(region.w), 'height': round(region.h)}))[:, :, :3].copy()
                        capture_ms = (time.perf_counter()-started)*1000
                        if not self.current(generation):
                            continue
                        if delivered_generation != generation:
                            self.captured.emit(generation, region, image)
                    if processor is None or active_config != (language, resource_mode, scale_percent):
                        self.status.emit(generation, 'Carregando modelo OCR local: '+OCR_LANGUAGES[language][0])
                        processor = None  # Libera o modelo antigo antes de carregar a nova configuração.
                        ocr = self.ocr_factory(language, cpu_threads=4 if resource_mode == 'normal' else 2,
                                               scale_percent=scale_percent) if self.ocr_factory is LocalOCR else self.ocr_factory()
                        processor = FrameProcessor(ocr)
                        del ocr
                        active_config = (language, resource_mode, scale_percent)
                    if epoch != active_epoch:
                        processor = FrameProcessor(processor.ocr)
                        active_epoch = epoch
                        captures = calls = skipped = 0
                    if image is None or not self.current(generation):
                        continue
                    self.status.emit(generation, 'Reconhecendo texto')
                    observation = processor.process(image, region)
                    captures += 1
                    if observation.image_changed:
                        calls += 1
                    else:
                        skipped += 1
                    timings = {'capture_ms': round(capture_ms, 2), 'ocr_ms': round(observation.ocr_ms, 2), 'captures': captures, 'ocr_calls': calls, 'skipped': skipped}
                    logger.info('capture_ms=%.2f ocr_ms=%.2f ocr_skipped=%s', capture_ms, observation.ocr_ms, int(not observation.image_changed))
                    logger.info('%s OCR: %.2f ms', 'OCR_CHANGED' if observation.content_changed else 'OCR_UNCHANGED', observation.ocr_ms)
                    if self.current(generation):
                        self.metrics.emit(generation, timings)
                        if observation.image_changed or delivered_generation != generation:
                            self.observed.emit(generation, region, observation, timings)
                            delivered_generation = generation
                        self.status.emit(generation, 'Acompanhando' if observation.image_changed else 'Imagem igual — OCR reutilizado')
                    with self.condition:
                        if self.state == 'running' and generation == self.generation and not self.shutdown:
                            # Descanso proporcional evita OCR contínuo em fundos animados.
                            delay = self.interval
                            if resource_mode != 'normal':
                                delay = max(delay, .25 if resource_mode == 'balanced' else .75,
                                            observation.ocr_ms/1000 * (.5 if resource_mode == 'balanced' else 1))
                            self.condition.wait(timeout=delay)
        except Exception as exc:
            logger.error('worker_error=%s', type(exc).__name__)
            with self.condition:
                generation = self.generation
                report = not self.shutdown
                self.thread = None
                if report:
                    self.state = 'stopped'
            if report:
                self.failed.emit(generation, f'{type(exc).__name__}: não foi possível capturar/reconhecer. Consulte o README e execute o carregamento de modelos no terminal.')
