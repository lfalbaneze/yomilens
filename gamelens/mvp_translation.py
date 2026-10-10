"""Tradução independente do OCR. Estado na thread Qt; somente HTTP no worker."""
from dataclasses import dataclass, replace
import logging
import os
import queue
import threading
import time
import uuid
from PySide6.QtCore import QObject, Signal, QTimer
from .core import Tracker, TranslationCache, Job, group_dialogue, infer_wrapped_dialogue
from .translator import OpenAIProvider, TranslationError, TranslationResult, validate_response
from .usage import UsageBudget
from .ollama_translation import OllamaProvider, SOURCE_LANGUAGES
from .google_translation import GoogleWebProvider
from .argos_translation import ArgosProvider


logger = logging.getLogger('gamelens.mvp')
MISSING_KEY = 'Tradução indisponível — configure uma API key.'
TEST_PHRASE = 'こんにちは、旅人。村へようこそ。'
TEST_PHRASE_EN = 'Hello, traveler. Welcome to the village.'


@dataclass(frozen=True)
class TranslationBatch:
    jobs: tuple
    requests: tuple
    keys: dict
    options: object
    provider: object
    cancel: threading.Event
    diagnostic: bool = False


class TranslationSession(QObject):
    changed = Signal()
    completed = Signal(object, object, str, float)

    def __init__(self, options, provider=None, parent=None, clock=time.monotonic):
        super().__init__(parent)
        self.options = options
        self.budget = UsageBudget(options, self.changed.emit)
        self.provider = provider or (OpenAIProvider(self.budget) if options.provider == 'openai' else
                                     ArgosProvider() if options.provider == 'argos' else
                                     GoogleWebProvider() if options.provider == 'google' else OllamaProvider())
        if isinstance(self.provider, OpenAIProvider) and options.provider != 'openai':
            raise ValueError('OpenAI exige seleção explícita do provedor.')
        if isinstance(self.provider, OpenAIProvider):
            self.provider.budget = self.budget
        self.clock = clock
        self.tracker = Tracker(stable=options.stable_ms/1000, maximum=1.5)
        self.cache = TranslationCache()
        self.running = False
        self.warning = ''
        self.translation_ms = self.total_ms = 0
        self.active_batch = None
        self.extra_batch = None
        self.inbox = queue.Queue(maxsize=2)
        self.shutdown = threading.Event()
        self.thread = None
        self.extra_thread = None
        self.last_attempt = 'Nenhuma tentativa nesta abertura.'
        self.test_result = {'state': 'Não executado', 'original': '', 'source': '', 'translation': '', 'provider': '', 'model': '', 'elapsed': None, 'usage': {}}
        self.completed.connect(self.complete)
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    @property
    def blocks(self):
        return list(self.tracker.blocks.values())

    @property
    def key_detected(self):
        # Diagnóstico de presença somente; não lê o conteúdo nem autentica.
        return 'OPENAI_API_KEY' in os.environ

    def submit(self, batch):
        reason = self.request_blocked
        if reason:
            self.last_attempt = reason
            if batch.diagnostic:
                self.test_result['state'] = reason
            for job in batch.jobs:
                if self.tracker.current(job):
                    block = self.tracker.blocks[job.block]
                    block.pending, block.status = 0, 'API bloqueada'
            self.changed.emit()
            return False
        if self.active_batch is None:
            self.active_batch = batch
        else:
            self.extra_batch = batch
        self.last_attempt = f'Em andamento ({"teste" if batch.diagnostic else "jogo"}) • {batch.options.provider} • modelo: {batch.options.translation_model}'
        self.inbox.put_nowait(batch)
        if self.thread is None:
            self.thread = threading.Thread(target=self.run, daemon=True, name='traducao-api')
            self.thread.start()
        if batch.options.provider == 'google' and self.extra_thread is None:
            self.extra_thread = threading.Thread(target=self.run, daemon=True, name='traducao-google-2')
            self.extra_thread.start()
        self.changed.emit()
        return True

    def test_translation(self):
        if self.shutdown.is_set() or self.active_batch is not None:
            return False
        source = 'en' if self.options.source == 'en' else 'ja'
        original = TEST_PHRASE_EN if source == 'en' else TEST_PHRASE
        self.test_result = {'state': 'Em andamento', 'original': original, 'source': source, 'translation': '', 'provider': self.options.provider, 'model': self.options.translation_model, 'elapsed': None, 'usage': {}}
        job = Job(uuid.uuid4().hex, uuid.uuid4().hex, 0, original, (), 'test')
        options = replace(self.options, source_language=source)
        batch = TranslationBatch((job,), (job,), {}, options, self.provider, threading.Event(), diagnostic=True)
        return self.submit(batch)

    @property
    def request_blocked(self):
        if self.options.provider == 'google' and getattr(self.provider, 'disabled', False):
            return self.provider.availability
        return self.budget.reason(self.options) if self.options.provider == 'openai' else ''

    @property
    def notice(self):
        if not self.options.translation_enabled:
            return 'Tradução OFF — captura e OCR continuam funcionando.'
        if self.options.provider == 'argos':
            return self.warning or f'Argos ON — {SOURCE_LANGUAGES[self.options.source][0]} → português brasileiro, offline neste PC.'
        if self.options.provider == 'ollama':
            return self.warning or f'Tradução local ON — {SOURCE_LANGUAGES[self.options.source][0]} → pt-BR. Sem chave, sem API paga, sem fallback.'
        if self.options.provider == 'google':
            return self.request_blocked or self.warning or 'Google Tradutor ON — texto enviado pela internet; OCR local.'
        if not os.environ.get('OPENAI_API_KEY', '').strip():
            return MISSING_KEY
        return self.budget.reason(self.options) or self.warning or 'Tradução ON — idioma automático → português brasileiro. Somente texto é enviado à OpenAI.'

    def invalidate(self):
        self.tracker.session = uuid.uuid4().hex
        for batch in (self.active_batch, self.extra_batch):
            if batch:
                batch.cancel.set()
        for block in self.blocks:
            block.pending = 0
            block.retry_at = 0
            block.error = ''
            if not block.translation:
                block.status = 'Detectado'
            block.changed = block.burst = self.clock()

    def set_running(self, running):
        if running != self.running:
            self.invalidate()
            self.running = running
            self.changed.emit()

    def clear(self):
        self.invalidate()
        self.tracker.blocks.clear()
        self.warning = ''
        self.translation_ms = self.total_ms = 0
        self.changed.emit()

    def configure(self, options):
        provider_changed = options.provider != self.options.provider
        model_changed = (options.translation_model, options.source, options.provider, options.ocr_language) != (self.options.translation_model, self.options.source, self.options.provider, self.options.ocr_language)
        reset = model_changed or options.translation_enabled != self.options.translation_enabled or options.resource_mode != self.options.resource_mode
        self.options = options
        self.budget.configure(options)
        self.tracker.stable = options.stable_ms/1000
        if reset:
            self.invalidate()
            self.warning = ''
            if provider_changed or getattr(self.provider, 'disabled', False):
                self.provider = (OpenAIProvider(self.budget) if options.provider == 'openai' else
                                 ArgosProvider() if options.provider == 'argos' else
                                 GoogleWebProvider() if options.provider == 'google' else OllamaProvider())
            if model_changed:
                for block in self.blocks:
                    block.translation, block.status = '', 'Detectado'
        self.changed.emit()

    def observe(self, detections, timings=None):
        detections = [d for d in detections if d.confidence*100 >= self.options.confidence_percent]
        if self.options.source == 'ja' or (self.options.provider == 'google' and self.options.ocr_language.startswith('japan')):
            explicit_dialogue = {d.rect for d in detections if d.dialogue}
            # ponytail: linhas japonesas largas e alinhadas; layout semântico se houver colunas ambíguas.
            detections = group_dialogue([
                replace(d, dialogue=True) if d.rect.w > d.rect.h*3 and
                any('\u3040' <= c <= '\u30ff' for c in d.text) else d
                for d in detections])
            # Uma linha isolada de menu não vira diálogo só por conter kana.
            detections = [replace(d, dialogue=False) if d.dialogue and '\n' not in d.text
                          and d.rect not in explicit_dialogue else d for d in detections]
        elif self.options.source == 'en':
            detections = infer_wrapped_dialogue(detections)
        now = self.clock()
        revisions = {b.id: b.revision for b in self.blocks}
        self.tracker.update(detections, now, snapshot=True)
        for block in self.blocks:
            if revisions.get(block.id) != block.revision:
                block.ocr_ms = (timings or {}).get('ocr_ms', 0)
                block.capture_ms = (timings or {}).get('capture_ms', 0)
        for batch in (self.active_batch, self.extra_batch):
            if batch and not batch.diagnostic and not any(self.tracker.current(j) for j in batch.jobs):
                batch.cancel.set()
        self.changed.emit()

    def tick(self):
        if self.shutdown.is_set() or not self.running or not self.options.translation_enabled:
            return
        if self.options.provider == 'openai' and (not os.environ.get('OPENAI_API_KEY', '').strip() or getattr(self.provider, 'disabled', False)):
            return
        if self.options.provider != 'google' and getattr(self.provider, 'disabled', False):
            return
        # Dois pedidos Google evitam que um item lento bloqueie todos os demais.
        blocked = self.request_blocked
        waiting_status = 'API bloqueada' if blocked else 'Aguardando estabilização'
        changed = False
        for block in self.blocks:
            if not block.translation and not block.pending and not block.error and block.status != waiting_status:
                block.status = waiting_status
                changed = True
        busy = self.active_batch is not None and (
            self.options.provider != 'google' or self.extra_batch is not None
            or self.active_batch.options.provider != 'google' or self.active_batch.diagnostic)
        # Consultar cache não ocupa o worker nem reinicia a estabilização dos textos sem cache.
        bursts = {b.id: b.burst for b in self.blocks}
        # Ollama já traduz em série: publicar cada resposta e reavaliar a tela antes da próxima.
        limit = 16 if self.options.provider == 'openai' else 1
        jobs = self.tracker.jobs(now=self.clock(), limit=len(self.blocks))
        inflight_keys = {key for batch in (self.active_batch, self.extra_batch)
                         if batch and not batch.cancel.is_set() for key in batch.keys.values()}
        missing, keys, unique = [], {}, {}
        for job in jobs:
            key = self.cache.key(job, self.options)
            cached = self.cache.get(key)
            block = self.tracker.blocks[job.block]
            if cached is not None:
                self.tracker.apply(job, cached)
                block.status = 'Cache'
                self.translation_ms = 0
                self.total_ms = (self.clock()-block.changed)*1000 + block.ocr_ms + block.capture_ms
                logger.info('CACHE_HIT CACHE HIT block_id=%s revision_id=%s Translation: 0.00 ms Total: %.2f ms', job.block, job.revision, self.total_ms)
                changed = True
            elif blocked or busy or key in inflight_keys or (key not in unique and len(unique) >= limit):
                block.pending, block.burst = 0, bursts[block.id]
            else:
                missing.append(job)
                keys[job.block] = key
                unique.setdefault(key, job)
                block.status = 'Traduzindo'
        if missing:
            batch = TranslationBatch(tuple(missing), tuple(unique.values()), keys, self.options, self.provider, threading.Event())
            self.submit(batch)
        elif changed:
            self.changed.emit()

    def run(self):
        while not self.shutdown.is_set():
            batch = self.inbox.get()
            if batch is None or self.shutdown.is_set():
                return
            started = time.perf_counter()
            result, message = None, ''
            try:
                logger.info('TRANSLATION_REQUEST %s REQUEST blocks=%s model=%s', batch.options.provider, len(batch.requests), batch.options.translation_model)
                result = batch.provider.translate(batch.requests, batch.options, batch.cancel,
                                                  lambda: not self.shutdown.is_set() and not batch.cancel.is_set())
                # Valida o contrato mesmo para implementações futuras de TranslationProvider.
                if not isinstance(result, dict):
                    raise TranslationError('Resposta de tradução inválida.')
                result = TranslationResult(validate_response({'translations': [{'id': k, 'text': v} for k, v in result.items()]}, batch.requests), getattr(result, 'usage', None))
            except TranslationError as exc:
                # Uma resposta inválida pode ter consumido tokens: preservar usage sem aplicar texto.
                result, message = TranslationResult({}, exc.usage), str(exc)
            except Exception:
                result, message = None, 'Falha inesperada na tradução. O OCR continua funcionando.'
            elapsed = (time.perf_counter()-started)*1000
            if not self.shutdown.is_set():
                self.completed.emit(batch, result, message, elapsed)

    def complete(self, batch, result, message, elapsed):
        if self.active_batch is batch:
            self.active_batch, self.extra_batch = self.extra_batch, None
        elif self.extra_batch is batch:
            self.extra_batch = None
        if self.shutdown.is_set():
            return
        usage = getattr(result, 'usage', {})
        if batch.cancel.is_set():
            result, message = None, 'Tentativa cancelada; resposta não aplicada.'
        outcome = message or 'Sucesso — resposta recebida e estrutura validada.'
        self.last_attempt = f'{outcome} • {batch.options.provider} • modelo: {batch.options.translation_model} • {elapsed:.2f} ms'
        if batch.diagnostic:
            if batch.provider is self.provider and not batch.cancel.is_set():
                self.warning = getattr(self.provider, 'availability', '') if getattr(self.provider, 'disabled', False) else message
            self.test_result = {'state': outcome, 'translation': result[batch.requests[0].block] if result is not None and not message else '',
                                'original': batch.requests[0].text, 'source': batch.options.source_language,
                                'provider': batch.options.provider, 'model': batch.options.translation_model, 'elapsed': elapsed, 'usage': usage}
            logger.info('TRANSLATION_TEST_RESULT provider=%s model=%s elapsed_ms=%.2f success=%s', batch.options.provider, batch.options.translation_model, elapsed, int(not message))
            self.changed.emit()
            return
        values = {batch.keys[j.block]: result[j.block] for j in batch.requests} if result is not None and not message else {}
        for job in batch.jobs:
            if not self.running or not self.options.translation_enabled or not self.tracker.current(job):
                logger.info('TRANSLATION_DISCARDED_STALE block_id=%s revision_id=%s', job.block, job.revision)
                continue
            block = self.tracker.blocks[job.block]
            self.translation_ms = elapsed
            self.total_ms = (self.clock()-block.changed)*1000 + block.ocr_ms + block.capture_ms
            if message:
                block.pending, block.status, block.error = 0, 'Erro', message
                # Sem loop de cobrança em uma frase com erro; ON/OFF ou texto novo permite tentar novamente.
                block.retry_at = float('inf')
                self.warning = message
                logger.error('TRANSLATION_ERROR block_id=%s Translation: %.2f ms Total: %.2f ms error=%s', job.block, elapsed, self.total_ms, message)
            else:
                text = values[batch.keys[job.block]]
                self.cache.put(batch.keys[job.block], text)
                self.tracker.apply(job, text)
                block.status, block.error = 'Traduzido', ''
                self.warning = getattr(self.provider, 'availability', '') if getattr(self.provider, 'disabled', False) else ''
                logger.info('TRANSLATION_COMPLETED block_id=%s revision_id=%s OCR: %.2f ms Translation: %.2f ms Total: %.2f ms',
                            job.block, job.revision, block.ocr_ms, elapsed, self.total_ms)
        self.changed.emit()

    def close(self):
        self.timer.stop()
        self.running = False
        self.invalidate()
        self.shutdown.set()
        for _ in range(2 if self.extra_thread else 1):
            try:
                self.inbox.put_nowait(None)
            except queue.Full:
                break
