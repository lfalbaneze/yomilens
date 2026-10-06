"""Transporte controlado somente nos testes; nenhuma credencial real é consultada."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from dataclasses import replace
from io import BytesIO
import json
import logging
import threading
import time
from urllib.error import HTTPError
import numpy as np
import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from gamelens.core import Detection, Rect
from gamelens.mvp import MVPOptions, OCRSession
from gamelens.mvp_ui import MVPWindow
from gamelens.mvp_translation import TranslationSession, TEST_PHRASE
from gamelens.translator import OpenAIProvider, TranslationError


app = QApplication.instance() or QApplication([])


def spin(predicate, timeout=2):
    deadline = time.monotonic()+timeout
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.002)
    assert predicate(), 'Timeout do teste Qt.'


def response(req, usage=None):
    blocks = json.loads(json.loads(req.data)['input'])['blocks']
    payload = {'status': 'completed', 'output': [{'type': 'message', 'content': [
        {'type': 'output_text', 'text': json.dumps({'translations': [
            {'id': block['id'], 'text': 'TESTE: Bem-vindo, viajante.'} for block in blocks]})}]}]}
    if usage is not None: payload['usage'] = usage
    return BytesIO(json.dumps(payload).encode())


def test_button_uses_same_provider_and_model_no_autocall_or_repeated_clicks(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-private-marker')
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    started, release = threading.Event(), threading.Event()
    calls = []
    def urlopen(req, timeout):
        calls.append(json.loads(req.data))
        started.set()
        assert release.wait(2)
        return response(req, {'input_tokens': 120, 'output_tokens': 14, 'total_tokens': 134})
    monkeypatch.setattr('gamelens.translator.request.urlopen', urlopen)
    path = tmp_path/'settings.json'
    MVPOptions(translation_backend='openai', model='configured-test-model', price_model='configured-test-model', translation_enabled=False).save(path)
    window = MVPWindow(settings_path=path)
    provider = window.translation.provider
    try:
        assert window.translation.thread is None and not calls
        assert 'Chave OpenAI detectada' in window.diagnostic_label.text()
        assert 'Nenhuma tentativa' in window.diagnostic_label.text()
        assert 'não confirma autenticação' in window.diagnostic_label.text()
        with caplog.at_level(logging.INFO, logger='gamelens.mvp'):
            window.test_translation_button.click()
            assert started.wait(1)
            assert not window.test_translation_button.isEnabled()
            window.test_translation_button.click()
            assert not window.translation.test_translation()
            assert len(calls) == 1 and calls[0]['model'] == 'configured-test-model'
            assert window.translation.active_batch.provider is provider
            assert json.loads(calls[0]['input'])['blocks'][0]['text'] == TEST_PHRASE
            release.set()
            spin(lambda: window.test_translation_button.isEnabled())
        assert 'Sucesso' in window.diagnostic_label.text()
        assert 'TESTE: Bem-vindo' in window.test_result_label.text()
        assert 'entrada: 120' in window.test_result_label.text() and 'total: 134' in window.test_result_label.text()
        assert window.translation.test_result['elapsed'] >= 0
        assert not window.translation.running and not window.translation.blocks and not window.overlays
        assert 'test-only-private-marker' not in caplog.text+window.diagnostic_label.text()+window.test_result_label.text()
        assert window.options.model == 'configured-test-model'
    finally:
        release.set()
        window.close()
        window.translation.thread.join(2)


@pytest.mark.parametrize('present', [False, True])
def test_key_presence_does_not_mean_authentication_and_missing_key_never_calls_api(monkeypatch, present):
    if present: monkeypatch.setenv('OPENAI_API_KEY', '')
    else: monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setattr('gamelens.translator.request.urlopen', lambda *a, **k: pytest.fail('Não deve chamar a API sem chave utilizável.'))
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        assert session.key_detected is present
        assert session.last_attempt.startswith('Nenhuma tentativa')
        assert session.test_translation()
        spin(lambda: session.active_batch is None)
        assert 'chave ausente ou vazia' in session.test_result['state']
        assert not session.test_result['translation'] and not session.test_result['usage']
    finally:
        session.close()
        session.thread.join(2)


@pytest.mark.parametrize('status,code,kind,calls', [
    (401, 'invalid_api_key', 'authentication', 1),
    (429, 'insufficient_quota', 'quota', 1),
    (429, 'credit_balance_exhausted', 'quota', 1),
    (429, 'project_spend_limit_exceeded', 'quota', 1),
    (429, 'rate_limit_exceeded', 'rate_limit', 3),
    (429, 'slow_down', 'rate_limit', 3),
    (429, None, 'http_429', 1),
    (404, 'model_not_found', 'model', 1),
    (403, 'model_access_denied', 'model', 1),
    (403, None, 'permission', 1),
    (500, None, 'service', 3),
])
def test_http_causes_classified_only_from_received_response_and_no_key_echo(monkeypatch, status, code, kind, calls):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-private-marker')
    count = []
    def fail(*args, **kwargs):
        count.append(1)
        raw = json.dumps({'error': {'code': code, 'message': 'Echo: test-only-private-marker'}}).encode()
        raise HTTPError('https://api.openai.com/v1/responses', status, 'test-only-private-marker', {}, BytesIO(raw))
    monkeypatch.setattr('gamelens.translator.request.urlopen', fail)
    class NoWait:
        def is_set(self): return False
        def wait(self, seconds): return False
    provider = OpenAIProvider()
    with pytest.raises(TranslationError) as caught:
        provider.translate([], MVPOptions(translation_backend='openai'), NoWait(), lambda: True)
    assert caught.value.kind == kind and len(count) == calls
    assert 'test-only-private-marker' not in str(caught.value)


@pytest.mark.parametrize('usage,expected', [(None, {}), ({'input_tokens': 3, 'output_tokens': True, 'total_tokens': -1, 'unknown': 100}, {'input_tokens': 3})])
def test_usage_is_reported_only_when_api_supplies_valid_counts(monkeypatch, usage, expected):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    monkeypatch.setattr('gamelens.translator.request.urlopen', lambda req, **kwargs: response(req, usage))
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert session.test_result['usage'] == expected and 'Sucesso' in session.last_attempt
    finally:
        session.close()
        session.thread.join(2)


def test_diagnostic_failure_keeps_ocr_and_qt_alive(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-private-marker')
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    started, release = threading.Event(), threading.Event()
    def fail(*args, **kwargs):
        started.set()
        assert release.wait(3)
        raise HTTPError('https://api.openai.com', 401, 'test-only-private-marker', {}, BytesIO(b'{"error":{"code":"invalid_api_key","message":"test-only-private-marker"}}'))
    monkeypatch.setattr('gamelens.translator.request.urlopen', fail)
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.zeros((100, 300, 4), dtype=np.uint8)
    class OCR:
        def recognize(self, image, origin, **kwargs): return [Detection('こんにちは', Rect(10, 10, 200, 30), .99)]
    path = tmp_path/'settings.json'
    MVPOptions(translation_backend='openai', interval_ms=100, translation_enabled=False).save(path)
    worker = OCRSession(OCR, Capture)
    window = MVPWindow(worker, path)
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(5)
    try:
        window.selected(Rect(0, 0, 300, 100))
        spin(lambda: window.table.rowCount() == 1)
        window.test_translation_button.click()
        assert started.wait(1)
        captures = window.timings['captures']
        spin(lambda: window.timings['captures'] >= captures+2)
        assert len(ticks) >= 10 and window.timings['ocr_calls'] == 1
        with caplog.at_level(logging.INFO, logger='gamelens.mvp'):
            release.set()
            spin(lambda: window.test_translation_button.isEnabled())
        assert 'Autenticação recusada' in window.test_result_label.text()
        assert worker.state == 'running' and window.table.rowCount() == 1
        assert 'test-only-private-marker' not in caplog.text+window.diagnostic_label.text()+window.test_result_label.text()
    finally:
        release.set()
        timer.stop()
        window.close()
        worker.thread.join(2)
        window.translation.thread.join(2)


def test_model_change_cancels_old_test_response_without_changing_configured_model(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    started, release = threading.Event(), threading.Event()
    def delayed(req, **kwargs):
        started.set()
        assert release.wait(2)
        return response(req)
    monkeypatch.setattr('gamelens.translator.request.urlopen', delayed)
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        session.test_translation()
        assert started.wait(1)
        session.configure(replace(session.options, model='other-configured-model'))
        release.set()
        spin(lambda: session.active_batch is None)
        assert not session.test_result['translation'] and 'cancelada' in session.last_attempt
        assert session.test_result['model'] == 'gpt-4.1-mini'
        assert session.options.model == 'other-configured-model'
    finally:
        release.set()
        session.close()
        session.thread.join(2)


def test_explicit_success_reenables_provider_without_changing_options(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    attempts = []
    def transport(req, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise HTTPError('https://api.openai.com', 429, 'test', {}, BytesIO(b'{"error":{"code":"insufficient_quota"}}'))
        return response(req)
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    options, provider = session.options, session.provider
    try:
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert provider.disabled and 'quota' in session.last_attempt
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert not provider.disabled and 'Sucesso' in session.last_attempt
        assert session.options == options and session.provider is provider
    finally:
        session.close()
        session.thread.join(2)


def test_invalid_response_can_report_api_usage_without_claiming_success(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    def transport(req, **kwargs):
        return BytesIO(json.dumps({'status': 'incomplete', 'usage': {
            'input_tokens': 12, 'output_tokens': 20, 'total_tokens': 32}}).encode())
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert session.test_result['usage'] == {'input_tokens': 12, 'output_tokens': 20, 'total_tokens': 32}
        assert not session.test_result['translation'] and 'incompleta' in session.last_attempt
        assert 'Sucesso' not in session.last_attempt
    finally:
        session.close()
        session.thread.join(2)
