"""Transporte controlado: nenhum texto da suíte é enviado para a internet."""
from dataclasses import replace
from io import BytesIO
import json
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs
import pytest
from gamelens.core import Detection, Job, Rect, TranslationCache
from gamelens.google_translation import GoogleWebProvider, GOOGLE_URL
from gamelens.mvp import MVPOptions
from gamelens.mvp_translation import TranslationSession, TranslationBatch
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.ollama_translation import OllamaProvider
from gamelens.translator import OpenAIProvider, TranslationError
from tests.mvp.test_diagnostics import spin


OPTIONS = MVPOptions(translation_backend='google', budget_usd=0)
JOB = Job('session', 'item', 1, 'セーブ & ロード', (), 'selected')


def test_google_sends_only_text_and_returns_segments_without_local_or_paid_model(monkeypatch):
    provider, calls = GoogleWebProvider(), []
    def transport(req, timeout):
        calls.append(req)
        assert req.full_url == GOOGLE_URL and req.get_method() == 'POST' and timeout == 12
        assert parse_qs(req.data.decode()) == {'client': ['gtx'], 'sl': ['auto'], 'tl': ['pt-BR'], 'dt': ['t'], 'q': [JOB.text]}
        assert 'Authorization' not in req.headers
        return BytesIO(json.dumps([[['Salvar ', None], ['e carregar', None]], None, 'ja']).encode())
    monkeypatch.setattr(provider.opener, 'open', transport)
    result = provider.translate((JOB,), OPTIONS, threading.Event(), lambda: True)
    assert result == {'item': 'Salvar e carregar'} and result.usage == {}
    assert provider.requests == 1 and len(calls) == 1
    assert OPTIONS.source == 'auto' and OPTIONS.translation_model == 'google-web'
    assert TranslationCache.key(JOB, OPTIONS) == TranslationCache.key(replace(JOB, context=(('old', 'antigo'),)), OPTIONS)
    assert TranslationCache.key(JOB, OPTIONS) != TranslationCache.key(JOB, replace(OPTIONS, translation_backend='ollama'))


@pytest.mark.parametrize('failure', ['offline', 'timeout', 302, 403, 429, 500, 'html', 'empty', 'malformed', 'large'])
def test_google_errors_do_not_retry_or_fall_back(monkeypatch, failure):
    provider, calls = GoogleWebProvider(), []
    monkeypatch.setattr(OllamaProvider, 'translate', lambda *a: pytest.fail('Ollama inesperado'))
    monkeypatch.setattr(OpenAIProvider, 'translate', lambda *a: pytest.fail('OpenAI inesperada'))
    def transport(*args, **kwargs):
        calls.append(1)
        if failure == 'offline': raise URLError('private detail')
        if failure == 'timeout': raise TimeoutError('private detail')
        if isinstance(failure, int): raise HTTPError(GOOGLE_URL, failure, 'private detail', {}, None)
        return BytesIO({'html': b'<html>private detail</html>', 'empty': b'[[[""]]]',
                        'malformed': b'[[[null]]]', 'large': b'x'*1_000_001}[failure])
    monkeypatch.setattr(provider.opener, 'open', transport)
    with pytest.raises(TranslationError) as caught:
        provider.translate((JOB,), OPTIONS, threading.Event(), lambda: True)
    assert 'private detail' not in str(caught.value) and len(calls) == 1
    assert provider.disabled == (failure in (302, 403, 429))
    if provider.disabled:
        with pytest.raises(TranslationError):
            provider.translate((JOB,), OPTIONS, threading.Event(), lambda: True)
        assert len(calls) == 1


def test_google_cancellation_never_publishes_stale_response(monkeypatch):
    provider, stop = GoogleWebProvider(), threading.Event()
    def transport(*args, **kwargs):
        stop.set()
        return BytesIO(b'[[["Salvar"]]]')
    monkeypatch.setattr(provider.opener, 'open', transport)
    with pytest.raises(TranslationError, match='cancelada'):
        provider.translate((JOB,), OPTIONS, stop, lambda: True)
    assert provider.requests == 1
    with pytest.raises(TranslationError, match='cancelada'):
        provider.translate((JOB,), OPTIONS, stop, lambda: True)
    assert provider.requests == 1


def test_google_ui_persistence_pipeline_and_cache_without_keys_or_local_model(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    original_get = __import__('os').environ.get
    def getenv(name, *args):
        if name == 'OPENAI_API_KEY': pytest.fail('Google não deve ler chave OpenAI')
        return original_get(name, *args)
    monkeypatch.setattr(__import__('os').environ, 'get', getenv)
    monkeypatch.setattr(OllamaProvider, '__init__', lambda *a: pytest.fail('Google não deve criar Ollama'))
    path = tmp_path/'settings.json'
    OPTIONS.save(path)
    assert MVPOptions.load(path) == OPTIONS
    dialog = SettingsDialog(OPTIONS)
    assert dialog.options() == OPTIONS and dialog.paid_group.isHidden()
    assert not dialog.source.isEnabled() and not dialog.local_model.isEnabled()
    assert not dialog.online_note.isHidden()
    dialog.close()
    window = MVPWindow(settings_path=path)
    session = window.translation
    def assert_google_diagnostics():
        displayed = '\n'.join(label.text() for label in (window.diagnostic_label, window.test_warning_label,
                                                       window.test_result_label, window.usage_label, window.translation_label))
        assert 'Google' in displayed
        assert not any(word in displayed.lower() for word in ('openai', 'ollama', 'llm', 'tokens', 'modelo usado', 'us$'))
    try:
        assert isinstance(session.provider, GoogleWebProvider) and not session.request_blocked
        assert 'Google Tradutor' in window.diagnostic_label.text()
        assert_google_diagnostics()
        monkeypatch.setattr(session.provider.opener, 'open', lambda *a, **k: BytesIO(b'[[["Salvar"]]]'))
        session.set_running(True)
        session.observe([Detection('セーブ', Rect(0, 0, 100, 30), .99)])
        spin(lambda: bool(session.blocks[0].translation))
        assert session.blocks[0].translation == 'Salvar'
        session.observe([])
        session.observe([Detection('セーブ', Rect(0, 0, 100, 30), .99)])
        spin(lambda: bool(session.blocks[0].translation))
        assert session.blocks[0].status == 'Cache' and session.provider.requests == 1
        assert session.budget.snapshot()['requests'] == 0
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert session.test_result['translation'] == 'Salvar' and session.provider.requests == 2
        assert 'Salvar' in window.test_result_label.text()
        assert_google_diagnostics()
        def blocked(*args, **kwargs):
            raise HTTPError(GOOGLE_URL, 302, 'test', {}, None)
        monkeypatch.setattr(session.provider.opener, 'open', blocked)
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert 'HTTP 302' in window.diagnostic_label.text()
        assert 'HTTP 302' in window.test_result_label.text()
        assert window.test_translation_button.text() == 'Teste bloqueado'
        assert_google_diagnostics()
        session.test_result = dict(session.test_result, provider='ollama', model='old-local-model', translation='old local result')
        session.last_attempt = 'Old OpenAI attempt'
        window.render_diagnostics()
        assert 'Nenhum teste realizado para o Google' in window.test_result_label.text()
        assert_google_diagnostics()
    finally:
        window.close()
        if session.thread:
            session.thread.join(2)
        if session.extra_thread:
            session.extra_thread.join(2)


def test_slow_first_item_does_not_block_others_and_duplicate_uses_cache(monkeypatch):
    session = TranslationSession(replace(OPTIONS, stable_ms=100))
    release = threading.Event()
    calls, started = [], []
    def transport(req, **kwargs):
        text = parse_qs(req.data.decode())['q'][0]
        calls.append(text)
        started.append(time.monotonic())
        if text == 'slow':
            assert release.wait(3)
        return BytesIO(json.dumps([[[text+' translated']]]).encode())
    monkeypatch.setattr(session.provider.opener, 'open', transport)
    detections = [Detection(text, Rect(i*200, 0, 150, 30), .99)
                  for i, text in enumerate(('slow', 'fast', 'third'))]
    try:
        session.set_running(True)
        session.observe(detections)
        spin(lambda: any(b.translation == 'third translated' for b in session.blocks))
        assert not session.blocks[0].translation and not release.is_set()
        assert session.active_batch and session.extra_batch is None
        # A cópia que chega enquanto o original está em voo não cria outro pedido.
        session.observe(detections+[Detection('slow', Rect(0, 60, 150, 30), .99)])
        spin(lambda: session.blocks[-1].status == 'Aguardando estabilização')
        release.set()
        spin(lambda: all(b.translation for b in session.blocks))
        assert calls == ['slow', 'fast', 'third']
        assert all(b-a >= .23 for a, b in zip(started, started[1:]))
        assert session.blocks[-1].status == 'Cache'
    finally:
        release.set()
        session.close()
        for thread in (session.thread, session.extra_thread):
            if thread:
                thread.join(2)
                assert not thread.is_alive()


def test_pause_cancels_both_google_requests_and_discards_their_results(monkeypatch):
    session = TranslationSession(replace(OPTIONS, stable_ms=100))
    release, calls = threading.Event(), []
    def transport(*args, **kwargs):
        calls.append(1)
        assert release.wait(3)
        return BytesIO(b'[[["old translation"]]]')
    monkeypatch.setattr(session.provider.opener, 'open', transport)
    try:
        session.set_running(True)
        session.observe([Detection(t, Rect(i*200, 0, 150, 30), .99) for i, t in enumerate(('one', 'two'))])
        spin(lambda: len(calls) == 2)
        batches = (session.active_batch, session.extra_batch)
        session.set_running(False)
        assert all(b.cancel.is_set() for b in batches)
        release.set()
        spin(lambda: session.active_batch is None)
        assert not session.extra_batch and all(not b.translation for b in session.blocks)
    finally:
        release.set()
        session.close()
        for thread in (session.thread, session.extra_thread):
            if thread:
                thread.join(2)


def test_blocked_google_reports_stale_failure_and_still_draws_cached_boxes(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.position', lambda *_: None)
    class Monitors:
        monitors = [{}, {'left': 0, 'top': 0, 'width': 500, 'height': 500}]
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr('mss.MSS', Monitors)
    path = tmp_path/'settings.json'
    OPTIONS.save(path)
    window = MVPWindow(settings_path=path)
    session = window.translation
    session.timer.stop()
    now = [0.0]
    session.clock = lambda: now[0]
    monkeypatch.setattr(session.provider.opener, 'open', lambda *a, **k: pytest.fail('Provedor bloqueado não envia.'))
    try:
        window.region = Rect(0, 0, 500, 200)
        session.set_running(True)
        session.observe([Detection('old', Rect(0, 0, 100, 30), .99)])
        jobs = tuple(session.tracker.jobs(now=1))
        batch = TranslationBatch(jobs, jobs, {}, OPTIONS, session.provider, threading.Event())
        session.observe([])  # A tela mudou antes de chegar o bloqueio do serviço.
        session.provider.disabled = True
        session.provider.availability = 'Google Tradutor bloqueou o acesso (HTTP 302).'
        session.complete(batch, None, session.provider.availability, 400)
        assert not session.warning and 'HTTP 302' in session.notice
        assert 'HTTP 302' in window.overlay_label.text()
        assert not window.test_translation_button.isEnabled()
        assert not session.test_translation() and session.thread is None

        cached = Detection('Save', Rect(10, 10, 150, 30), .99)
        session.observe([cached, Detection('new', Rect(10, 60, 150, 30), .99)])
        job = Job(session.tracker.session, session.blocks[0].id, session.blocks[0].revision,
                  cached.text, (), cached.region)
        session.cache.put(session.cache.key(job, OPTIONS), 'Salvar')
        now[0] = 1
        session.tick()
        assert session.blocks[0].status == 'Cache'
        assert window.overlays[0].blocks == [(cached.rect, 'Salvar')]
        assert session.blocks[1].status == 'API bloqueada' and not session.blocks[1].pending
        changes = []
        session.changed.connect(lambda: changes.append(True))
        for _ in range(20):
            session.tick()
        assert not changes and session.provider.requests == 0 and session.thread is None
        assert session.provider.disabled
    finally:
        window.close()
