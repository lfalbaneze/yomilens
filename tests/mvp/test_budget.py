"""Limites monetários com HTTPS controlado; nunca usa credenciais reais."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from dataclasses import replace
from decimal import Decimal
from io import BytesIO
import json
import threading
import numpy as np
from urllib.error import HTTPError
import pytest
from gamelens.core import Detection, Rect
from gamelens.mvp import MVPOptions, OCRSession
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.mvp_translation import TranslationSession
from gamelens.translator import OpenAIProvider, TranslationError, token_usage
from gamelens.usage import UsageBudget
from tests.mvp.test_diagnostics import app, response, spin


def test_cost_cached_tokens_actual_usage_and_budget_validation(tmp_path):
    options = MVPOptions(translation_backend='openai', budget_usd=.001)
    budget = UsageBudget(options)
    usage = token_usage({'input_tokens': 1000, 'output_tokens': 200, 'total_tokens': 1200,
                         'input_tokens_details': {'cached_tokens': 600}})
    assert budget.begin(options) == ''
    budget.record(options, usage)
    assert budget.snapshot() == dict(requests=1, input=1000, output=200, cached=600,
                                     unknown=0, cost=Decimal('.00054'), limit=Decimal('.001'))
    budget.record(options, usage)
    assert 'Limite' in budget.reason(options)
    budget.configure(replace(options, budget_usd=.002))
    assert budget.begin(options) == ''  # Limite atual; não o de um lote antigo.
    assert token_usage({'input_tokens': 3, 'input_tokens_details': {'cached_tokens': 4}}) == {'input_tokens': 3}
    for invalid in (float('nan'), float('inf'), -1, True, 10001):
        with pytest.raises(ValueError): replace(options, budget_usd=invalid).save(tmp_path/'settings.json')
        with pytest.raises(ValueError): replace(options, input_price=invalid).validate()
    with pytest.raises(ValueError): replace(options, cached_input_price=2).validate()
    zero = replace(options, budget_usd=0).validate()
    assert 'Limite' in UsageBudget(zero).reason(zero)


def test_limit_stops_game_and_test_cache_survives_pause_stop_off_and_provider_reset(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    calls = []
    def transport(req, **kwargs):
        calls.append(1)
        return response(req, {'input_tokens': 100, 'output_tokens': 100, 'total_tokens': 200})
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    now = [0.0]
    session = TranslationSession(MVPOptions(translation_backend='openai', budget_usd=.0001), clock=lambda: now[0])
    session.timer.stop()
    a = Detection('こんにちは', Rect(10, 10, 100, 30), .99)
    try:
        session.set_running(True)
        session.observe([a])
        now[0] = .5
        session.tick()
        spin(lambda: session.active_batch is None)
        assert session.blocks[0].translation and len(calls) == 1
        assert session.budget.snapshot()['cost'] == Decimal('.00020')  # Pedido em voo ultrapassa limite.
        assert not session.test_translation() and 'Limite' in session.test_result['state']
        session.observe([])
        session.observe([a])
        now[0] = 1
        session.tick()
        assert session.blocks[0].status == 'Cache' and len(calls) == 1
        session.observe([replace(a, text='次の言葉')])
        now[0] = 1.5
        session.tick()
        assert session.blocks[0].status == 'API bloqueada' and not session.blocks[0].pending
        session.set_running(False)
        session.clear()
        session.provider.disabled = True
        session.configure(replace(session.options, translation_enabled=False))
        session.configure(replace(session.options, translation_enabled=True))
        session.set_running(True)
        assert session.provider.budget is session.budget
        assert not session.test_translation() and len(calls) == 1
        session.configure(replace(session.options, budget_usd=.001))
        assert session.test_translation()
        spin(lambda: session.active_batch is None)
        assert len(calls) == 2 and session.budget.snapshot()['input'] == 200
    finally:
        session.close()
        if session.thread: session.thread.join(2)


def test_stale_cancelled_reply_counts_with_original_model_and_rates(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    began, release = threading.Event(), threading.Event()
    def transport(req, **kwargs):
        began.set()
        assert release.wait(2)
        return response(req, {'input_tokens': 1000, 'output_tokens': 500, 'total_tokens': 1500})
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        session.test_translation()
        assert began.wait(1)
        session.configure(replace(session.options, model='other-model', price_model='other-model', input_price=8, output_price=20))
        session.clear()
        release.set()
        spin(lambda: session.active_batch is None)
        assert 'cancelada' in session.last_attempt and not session.test_result['translation']
        assert session.budget.snapshot()['cost'] == Decimal('.0012')
        assert session.budget.snapshot()['input'] == 1000
    finally:
        release.set()
        session.close()
        session.thread.join(2)


def test_budget_blocked_cache_after_sixteen_uncached_boxes_is_still_used(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    monkeypatch.setattr('gamelens.translator.request.urlopen', lambda *a, **k: pytest.fail('Limite zero não envia.'))
    session = TranslationSession(MVPOptions(translation_backend='openai', budget_usd=0), clock=lambda: 1.0)
    session.timer.stop()
    try:
        session.set_running(True)
        session.observe([Detection(str(i), Rect(10, 40*i, 100, 30), .99) for i in range(17)])
        jobs = session.tracker.jobs(now=2, limit=17)
        session.cache.put(session.cache.key(jobs[-1], session.options), 'TESTE: cache')
        for block in session.blocks: block.pending = 0
        session.clock = lambda: 2.0
        session.tick()
        assert session.blocks[-1].status == 'Cache'
        assert all(b.status == 'API bloqueada' for b in session.blocks[:-1])
        assert session.thread is None and session.budget.snapshot()['requests'] == 0
    finally:
        session.close()


@pytest.mark.parametrize('failure', ['timeout', 'http_timeout', 'invalid_json', 'missing_usage', 'partial_usage', 'server'])
def test_unknown_consumption_blocks_new_calls_and_retry_without_faking_zero(monkeypatch, failure):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    calls = []
    def transport(req, **kwargs):
        calls.append(1)
        if failure == 'timeout': raise TimeoutError()
        if failure == 'server': raise HTTPError('https://api.openai.com', 500, 'test', {}, BytesIO(b'{}'))
        if failure == 'http_timeout': raise HTTPError('https://api.openai.com', 408, 'test', {}, BytesIO(b'{}'))
        if failure == 'invalid_json': return BytesIO(b'{')
        return response(req, {'input_tokens': 10} if failure == 'partial_usage' else None)
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    session = TranslationSession(MVPOptions(translation_backend='openai'))
    try:
        assert session.test_translation()
        spin(lambda: session.active_batch is None)
        assert session.budget.snapshot()['unknown'] == 1 and len(calls) == 1
        assert not session.test_translation() and len(calls) == 1
        session.configure(replace(session.options, budget_usd=10))
        assert not session.test_translation()  # Aumentar teto não transforma consumo desconhecido em zero.
        if failure == 'timeout': assert 'Timeout' in session.last_attempt or 'Consumo incompleto' in session.last_attempt
    finally:
        session.close()
        session.thread.join(2)


def test_each_http_retry_uses_same_guard_rejected_requests_do_not_invent_tokens(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    options = MVPOptions(translation_backend='openai')
    budget = UsageBudget(options)
    provider = OpenAIProvider(budget)
    class NoWait:
        def is_set(self): return False
        def wait(self, seconds): return False
    calls = []
    def reject(*args, **kwargs):
        calls.append(1)
        raise HTTPError('https://api.openai.com', 429, 'test', {}, BytesIO(b'{"error":{"code":"rate_limit_exceeded"}}'))
    monkeypatch.setattr('gamelens.translator.request.urlopen', reject)
    with pytest.raises(TranslationError, match='temporário'):
        provider.translate([], options, NoWait(), lambda: True)
    assert len(calls) == budget.snapshot()['requests'] == 3
    assert budget.snapshot()['unknown'] == 0 and budget.snapshot()['cost'] == 0
    def lower_limit(*args, **kwargs):
        budget.configure(replace(options, budget_usd=0))
        return reject()
    monkeypatch.setattr('gamelens.translator.request.urlopen', lower_limit)
    with pytest.raises(TranslationError): provider.translate([], options, NoWait(), lambda: True)
    assert len(calls) == 4  # Sem segunda tentativa com teto reduzido durante o envio.


def test_ui_prices_limits_saved_and_model_switch_does_not_reuse_wrong_rates(monkeypatch, tmp_path):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.translator.request.urlopen', lambda *a, **k: pytest.fail('Não deve enviar API.'))
    path = tmp_path/'settings.json'
    MVPOptions(translation_backend='openai').save(path)
    window = MVPWindow(settings_path=path)
    try:
        assert 'Tokens informados' in window.usage_label.text() and 'US$ 0.000000' in window.usage_label.text()
        dialog = SettingsDialog(window.options)
        dialog.model.setText('custom-model')
        assert [r.value() for r in dialog.rates] == [0, 0, 0]
        dialog.budget.setValue(.25)
        window.apply_options(dialog.options())
        assert not window.test_translation_button.isEnabled()
        assert 'Tarifa' in window.usage_label.text()
        for r, value in zip(dialog.rates, [2, .5, 8]): r.setValue(value)
        window.apply_options(dialog.options())
        assert window.test_translation_button.isEnabled()
        assert MVPOptions.load(window.settings_path).budget_usd == .25
        window.apply_options(replace(window.options, budget_usd=0))
        assert not window.test_translation_button.isEnabled()
        assert not window.translation.test_translation() and window.translation.thread is None
        assert 'Limite' in window.usage_label.text() and window.session.state == 'stopped'
        dialog.restore_defaults()
        assert dialog.options() == MVPOptions()
        dialog.close()
    finally:
        window.close()


def test_budget_blocks_new_api_calls_while_capture_ocr_and_coordinates_continue(monkeypatch, tmp_path):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    calls = []
    def transport(req, **kwargs):
        calls.append(1)
        return response(req, {'input_tokens': 1000, 'output_tokens': 500, 'total_tokens': 1500})
    monkeypatch.setattr('gamelens.translator.request.urlopen', transport)
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.zeros((60, 200, 4), dtype=np.uint8)
    class OCR:
        def recognize(self, image, origin, **kwargs):
            return [Detection('こんにちは', Rect(origin.x+10, origin.y+10, 150, 30), .99)]
    path = tmp_path/'settings.json'
    MVPOptions(translation_backend='openai', budget_usd=.0001, translation_enabled=False, interval_ms=100).save(path)
    worker = OCRSession(OCR, Capture)
    window = MVPWindow(worker, path)
    try:
        window.selected(Rect(-200, -100, 200, 60))
        spin(lambda: window.table.rowCount() == 1)
        window.test_translation_button.click()
        spin(lambda: window.translation.active_batch is None)
        assert not window.test_translation_button.isEnabled() and len(calls) == 1
        window.apply_options(replace(window.options, translation_enabled=True))
        count = window.timings['captures']
        spin(lambda: window.timings['captures'] >= count+6)
        assert worker.state == 'running' and window.timings['ocr_calls'] == 1
        assert window.table.item(0, 1).text() == 'こんにちは'
        assert window.table.item(0, 4).text() == '-190, -90, 150, 30'
        assert window.table.item(0, 6).text() == 'API bloqueada' and len(calls) == 1
        assert 'US$ 0.001200' in window.usage_label.text()
    finally:
        window.close()
        worker.thread.join(2)
        window.translation.thread.join(2)
