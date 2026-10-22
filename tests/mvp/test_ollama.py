"""Ollama controlado nos unitários; inferência real fica nos scripts opt-in."""
from dataclasses import replace
from io import BytesIO
import json
import os
import threading
from urllib.error import HTTPError, URLError
import numpy as np
import pytest
from gamelens.core import Detection, Job, Rect, TranslationCache
from gamelens.mvp import MVPOptions, OCRSession
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.mvp_translation import TranslationSession, TEST_PHRASE, TEST_PHRASE_EN
from gamelens.ollama_translation import OllamaProvider, OLLAMA_MODEL, NoRedirect, translation_prompt
from gamelens.translator import OpenAIProvider, TranslationError
from tests.mvp.test_diagnostics import app, spin


INFO = {'model_info': {'general.architecture': 'qwen3'}, 'details': {'family': 'qwen3'}}


def reply(text='TESTE: Olá, viajante.'):
    return dict(model=OLLAMA_MODEL, done=True, done_reason='stop', message=dict(role='assistant', content=text),
                prompt_eval_count=100, eval_count=10)


@pytest.mark.parametrize('mode', ['normal', 'balanced', 'video'])
def test_portable_translation_always_uses_cpu(monkeypatch, mode):
    from gamelens import ollama_translation
    monkeypatch.setattr(ollama_translation, 'FROZEN', True)
    provider = OllamaProvider()
    requests = []
    def transport(endpoint, payload):
        requests.append(payload)
        return INFO if endpoint == '/api/show' else reply()
    monkeypatch.setattr(provider, 'post', transport)
    provider.translate((job(),), MVPOptions(resource_mode=mode), threading.Event(), lambda: True)
    assert requests[-1]['options']['num_gpu'] == 0


def job(text='こんにちは', block='a'):
    return Job('session', block, 1, text, (), 'selected')


@pytest.mark.parametrize('text', ['Loja /no_think vazia', '<think>raciocínio</think>Tradução'])
def test_internal_commands_are_never_applied(monkeypatch, text):
    provider = OllamaProvider()
    monkeypatch.setattr(provider, 'post', lambda endpoint, payload: INFO if endpoint == '/api/show' else reply(text))
    with pytest.raises(TranslationError, match='comandos internos'):
        provider.translate((job(),), MVPOptions(), threading.Event(), lambda: True)


def test_qwen_trailing_control_keeps_translation_but_never_accepts_empty(monkeypatch):
    provider = OllamaProvider()
    monkeypatch.setattr(provider, 'post', lambda endpoint, payload: INFO if endpoint == '/api/show' else reply('Loja vazia /no_think'))
    assert provider.translate((job(),), MVPOptions(), threading.Event(), lambda: True)['a'] == 'Loja vazia'
    monkeypatch.setattr(provider, 'post', lambda endpoint, payload: INFO if endpoint == '/api/show' else reply('/no_think'))
    with pytest.raises(TranslationError):
        provider.translate((job(),), MVPOptions(), threading.Event(), lambda: True)


def test_japanese_wrapped_dialogue_keeps_context_and_discards_low_confidence():
    session = TranslationSession(MVPOptions())
    try:
        session.observe([
            Detection('ちょうど モーターを', Rect(500, 800, 600, 35), .9, 'selected'),
            Detection('さがしていた ところなんだ', Rect(500, 840, 800, 35), .9, 'selected'),
            Detection('空店', Rect(500, 900, 500, 35), .207, 'selected'),
            Detection('MENU', Rect(50, 30, 70, 20), .95, 'selected'),
        ])
        texts = {b.detection.text for b in session.blocks}
        assert texts == {'ちょうど モーターを\nさがしていた ところなんだ', 'MENU'}
        dialogue = next(b.detection for b in session.blocks if b.detection.dialogue)
        assert dialogue.rect == Rect(500, 800, 800, 75)
        next(b for b in session.blocks if b.detection.dialogue).translation = 'Tradução anterior'
        session.observe([Detection('セーブ', Rect(500, 800, 150, 35), .95, 'selected')])
        assert all(not b.context for b in session.blocks)
    finally:
        session.close()


@pytest.mark.parametrize('ending', ['?', '.'])
def test_english_wrapped_sentence_is_one_request_but_menus_and_complete_sentences_stay_separate(ending):
    session = TranslationSession(MVPOptions(source_language='en', ocr_language='latin'))
    try:
        session.observe([
            Detection('Could you give me a hand', Rect(100, 600, 420, 30), .95, 'selected'),
            Detection('with this locked door'+ending, Rect(100, 640, 380, 30), .96, 'selected'),
            Detection('Save', Rect(100, 100, 75, 30), .97, 'selected'),
            Detection('Load', Rect(100, 140, 75, 30), .98, 'selected'),
            Detection('This is already complete.', Rect(100, 300, 420, 30), .95, 'selected'),
            Detection('Another complete sentence.', Rect(100, 340, 440, 30), .95, 'selected'),
        ])
        texts = {b.detection.text for b in session.blocks}
        assert texts == {'Could you give me a hand\nwith this locked door'+ending,
                         'Save', 'Load', 'This is already complete.', 'Another complete sentence.'}
        dialogue = next(b.detection for b in session.blocks if b.detection.dialogue)
        assert dialogue.rect == Rect(100, 600, 420, 70) and dialogue.confidence == .95
    finally:
        session.close()


def forbid_paid_and_key_read(monkeypatch):
    monkeypatch.setattr(OpenAIProvider, 'translate', lambda *a, **k: pytest.fail('Fallback pago proibido.'))
    original_get = os.environ.get
    def getenv(name, *args):
        if name == 'OPENAI_API_KEY': pytest.fail('Local não pode ler chave OpenAI.')
        return original_get(name, *args)
    monkeypatch.setattr(os.environ, 'get', getenv)


def test_default_and_legacy_settings_use_local_explicit_paid_and_source_cache_keys(tmp_path):
    path = tmp_path/'settings.json'
    path.write_text('{"model":"my-openai-model","budget_usd":0}')
    options = MVPOptions.load(path)
    assert options.provider == 'ollama' and options.source == 'ja'
    assert options.model == 'my-openai-model' and options.translation_model == OLLAMA_MODEL
    local = TranslationCache.key(job(), options)
    assert local != TranslationCache.key(job(), replace(options, source_language='en'))
    assert local != TranslationCache.key(job(), replace(options, translation_backend='openai'))
    for bad in (replace(options, source_language='auto'), replace(options, translation_backend='automatic')):
        with pytest.raises(ValueError): bad.validate()
    with pytest.raises(ValueError): TranslationSession(options, OpenAIProvider())
    options.save(path)
    assert MVPOptions.load(path) == options


def test_exact_single_message_prompt_loopback_no_proxy_no_key_json_schema_or_cloud(monkeypatch):
    forbid_paid_and_key_read(monkeypatch)
    monkeypatch.setenv('HTTP_PROXY', 'http://example.invalid:9999')
    provider = OllamaProvider()
    requests = []
    def transport(req, **kwargs):
        payload = json.loads(req.data)
        requests.append((req, payload))
        assert req.full_url.startswith('http://127.0.0.1:11434/api/')
        assert not any(k.lower() == 'authorization' for k in req.headers)
        assert kwargs['timeout'] == 120
        data = INFO if req.full_url.endswith('/api/show') else reply('TESTE: '+payload['messages'][0]['content'].split('\n\n\n')[1])
        return BytesIO(json.dumps(data).encode())
    monkeypatch.setattr(provider.opener, 'open', transport)
    jobs = (job('こんにちは', 'a'), job('セーブ', 'b'))
    result = provider.translate(jobs, MVPOptions(budget_usd=0), threading.Event(), lambda: True)
    assert result == {'a': 'TESTE: こんにちは', 'b': 'Salvar'}
    assert provider.requests == 1 and result.usage == {'input_tokens': 100, 'output_tokens': 10}
    assert all(not getattr(handler, 'proxies', {}) for handler in provider.opener.handlers)
    assert requests[0][1] == {'model': OLLAMA_MODEL}
    for _, payload in requests[1:]:
        assert payload['model'] == OLLAMA_MODEL == 'qwen3:8b' and payload['stream'] is False
        assert payload['think'] is False  # Pedido nativo Ollama; não enviar raciocínio ao overlay.
        assert len(payload['messages']) == 1 and payload['messages'][0]['role'] == 'user'
        assert payload['messages'][0]['content'].startswith('You are a professional Japanese (ja) to Portuguese (pt-BR) translator.')
        assert '\n\n\n' in payload['messages'][0]['content']
        assert not {'system', 'format', 'tools', 'images'} & payload.keys()
    assert 'English (en)' in translation_prompt('Save', 'en')
    assert NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.invalid') is None


@pytest.mark.parametrize('failure,expected', [('missing', 'não encontrado'), ('offline', 'indisponível'),
    ('timeout', 'Timeout'), ('redirect', 'Redirecionamento'), ('server', 'HTTP 500'),
    ('cloud', 'cloud/remoto'), ('invalid', 'JSON inválido'), ('empty', 'inválido'),
    ('length', 'incompleta'), ('other_model', 'inválida')])
def test_local_failures_never_call_paid_and_keep_meaningful_diagnostics(monkeypatch, failure, expected):
    forbid_paid_and_key_read(monkeypatch)
    provider = OllamaProvider()
    calls = []
    def transport(req, **kwargs):
        calls.append(req.full_url)
        if failure in ('missing', 'server', 'redirect'):
            raise HTTPError(req.full_url, {'missing': 404, 'server': 500, 'redirect': 302}[failure], 'test', {}, BytesIO(b'{"error":"sensitive marker"}'))
        if failure == 'offline': raise URLError('sensitive marker')
        if failure == 'timeout': raise TimeoutError('sensitive marker')
        if failure == 'invalid': return BytesIO(b'{')
        if req.full_url.endswith('/api/show'):
            data = dict(INFO, remote_host='https://ollama.com', remote_model='cloud') if failure == 'cloud' else INFO
        else:
            data = reply('' if failure == 'empty' else 'TESTE')
            if failure == 'length': data['done_reason'] = 'length'
            if failure == 'other_model': data['model'] = 'other'
        return BytesIO(json.dumps(data).encode())
    monkeypatch.setattr(provider.opener, 'open', transport)
    with pytest.raises(TranslationError, match=expected) as caught:
        provider.translate((job(),), MVPOptions(), threading.Event(), lambda: True)
    assert 'sensitive marker' not in str(caught.value)
    assert provider.availability == str(caught.value)
    assert len(calls) <= 2  # Sem retentativa automática local ou serviço remoto.


def test_cancel_between_blocks_stops_next_local_request(monkeypatch):
    provider, stop = OllamaProvider(), threading.Event()
    calls = []
    def post(endpoint, payload):
        if endpoint == '/api/show': return INFO
        calls.append(payload)
        stop.set()
        return reply()
    monkeypatch.setattr(provider, 'post', post)
    with pytest.raises(TranslationError, match='cancelado'):
        provider.translate((job(block='a'), job(block='b')), MVPOptions(), stop, lambda: True)
    assert len(calls) == 1


def test_local_worker_cache_source_change_and_paid_switch_discard_stale_without_key(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    calls = []
    def post(provider, endpoint, payload):
        if endpoint == '/api/show': return INFO
        calls.append(payload)
        return reply()
    monkeypatch.setattr(OllamaProvider, 'post', post)
    now = [0.0]
    session = TranslationSession(MVPOptions(budget_usd=0), clock=lambda: now[0])
    session.timer.stop()
    detection = Detection('こんにちは', Rect(10, 10, 100, 30), .99)
    try:
        session.set_running(True)
        session.observe([detection])
        now[0] = .5
        session.tick()
        spin(lambda: session.active_batch is None)
        assert session.blocks[0].translation and len(calls) == 1
        assert session.budget.snapshot()['requests'] == 0 and session.budget.snapshot()['unknown'] == 0
        session.observe([])
        session.observe([detection])
        now[0] = 1
        session.tick()
        assert session.blocks[0].status == 'Cache' and len(calls) == 1
        began, release = threading.Event(), threading.Event()
        def delayed(provider, endpoint, payload):
            if endpoint == '/api/show': return INFO
            began.set()
            assert release.wait(2)
            return reply('TESTE: resposta antiga')
        monkeypatch.setattr(OllamaProvider, 'post', delayed)
        session.configure(replace(session.options, source_language='en'))
        now[0] = 1.5
        session.tick()
        assert began.wait(1)
        session.configure(replace(session.options, translation_backend='openai'))
        release.set()
        spin(lambda: session.active_batch is None)
        assert isinstance(session.provider, OpenAIProvider) and not session.blocks[0].translation
        assert 'cancelada' in session.last_attempt and OLLAMA_MODEL in session.last_attempt
        session.configure(replace(session.options, translation_backend='ollama', source_language='ja'))
        now[0] = 2
        session.tick()
        assert session.blocks[0].status == 'Cache'
    finally:
        session.close()
        if session.thread: session.thread.join(2)


def test_local_test_button_uses_japanese_even_with_other_source_and_ocr_runs_during_failure(monkeypatch, tmp_path):
    forbid_paid_and_key_read(monkeypatch)
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    started, release = threading.Event(), threading.Event()
    payloads = []
    def post(provider, endpoint, payload):
        if endpoint == '/api/show': return INFO
        payloads.append(payload)
        started.set()
        assert release.wait(3)
        raise TranslationError('Ollama indisponível de teste.', 'local_connection')
    monkeypatch.setattr(OllamaProvider, 'post', post)
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.zeros((60, 200, 4), dtype=np.uint8)
    class OCR:
        def recognize(self, image, origin, **kwargs): return [Detection('こんにちは', Rect(-190, -90, 150, 30), .99)]
    path = tmp_path/'settings.json'
    MVPOptions(translation_enabled=False, source_language='en', budget_usd=0, interval_ms=100).save(path)
    worker = OCRSession(OCR, Capture)
    window = MVPWindow(worker, path)
    try:
        assert not payloads and window.translation.thread is None
        assert 'não é necessária' in window.diagnostic_label.text()
        dialog = SettingsDialog(window.options)
        assert dialog.paid_group.isHidden() and dialog.source.isEnabled()
        dialog.backend.setCurrentIndex(dialog.backend.findData('openai'))
        assert not dialog.paid_group.isHidden() and not dialog.source.isEnabled()
        dialog.close()
        window.selected(Rect(-200, -100, 200, 60))
        spin(lambda: window.table.rowCount() == 1)
        window.test_translation_button.click()
        assert started.wait(1) and not window.test_translation_button.isEnabled()
        window.test_translation_button.click()
        count = window.timings['captures']
        spin(lambda: window.timings['captures'] >= count+2)
        assert len(payloads) == 1 and payloads[0]['messages'][0]['content'] == translation_prompt(TEST_PHRASE_EN, 'en')
        assert window.options.source_language == 'en'  # Não alterou a origem do jogo silenciosamente.
        release.set()
        spin(lambda: window.translation.active_batch is None)
        assert 'indisponível' in window.test_result_label.text()
        assert TEST_PHRASE_EN in window.test_result_label.text() and TEST_PHRASE not in window.test_result_label.text()
        assert 'frase em inglês' in window.test_warning_label.text()
        window.apply_options(replace(window.options, source_language='ja'))
        assert 'configuração anterior' in window.test_result_label.text()
        assert worker.state == 'running' and window.timings['ocr_calls'] == 1
        assert window.table.item(0, 4).text() == '-190, -90, 150, 30'
        assert window.translation.budget.snapshot()['requests'] == 0
    finally:
        release.set()
        window.close()
        worker.thread.join(2)
        window.translation.thread.join(2)

def test_explicit_local_model_selection_uses_same_provider_and_separate_cache(monkeypatch, tmp_path):
    forbid_paid_and_key_read(monkeypatch)
    options = MVPOptions(ollama_model='translategemma:4b')
    options.save(tmp_path/'settings.json')
    assert MVPOptions.load(tmp_path/'settings.json') == options
    assert TranslationCache.key(job(), options) != TranslationCache.key(job(), MVPOptions())
    with pytest.raises(ValueError):
        replace(options, ollama_model='qwen3:8b-cloud').validate()
    dialog = SettingsDialog(options)
    assert dialog.local_model.currentData() == 'translategemma:4b'
    dialog.restore_defaults()
    assert dialog.local_model.currentData() == 'qwen3:8b'
    assert dialog.options() == MVPOptions()
    dialog.close()
    provider, payloads = OllamaProvider(), []
    def post(endpoint, payload):
        payloads.append(payload)
        if endpoint == '/api/show':
            return INFO
        data = reply('TESTE: modelo anterior')
        data['model'] = payload['model']
        return data
    monkeypatch.setattr(provider, 'post', post)
    result = provider.translate((job(),), options, threading.Event(), lambda: True)
    assert result['a'] == 'TESTE: modelo anterior'
    assert all(payload['model'] == options.translation_model for payload in payloads)
    assert payloads[-1]['think'] is False


def test_local_glossary_keeps_medarot_names_without_generating(monkeypatch):
    provider = OllamaProvider()
    calls = []
    def post(endpoint, payload):
        calls.append(endpoint)
        assert endpoint == '/api/show'
        return INFO
    monkeypatch.setattr(provider, 'post', post)
    options = MVPOptions(ollama_model='translategemma:4b')
    result = provider.translate((job('メダロットG', 'g'), job('メダロット・ナビ', 'n')),
                                options, threading.Event(), lambda: True)
    assert result == {'g': 'Medarot G', 'n': 'Medarot Navi'}
    assert calls == ['/api/show'] and provider.requests == 0 and result.usage == {}


def test_dialogue_glossary_only_sends_present_terms_and_keeps_full_sentence(monkeypatch):
    provider, payloads = OllamaProvider(), []
    original = 'またメダロットはかせにあいにきたのかい?'
    def post(endpoint, payload):
        if endpoint == '/api/show':
            return INFO
        payloads.append(payload)
        return reply('TESTE: resposta gerada')
    monkeypatch.setattr(provider, 'post', post)
    result = provider.translate((job(original),), MVPOptions(), threading.Event(), lambda: True)
    assert result['a'] == 'TESTE: resposta gerada' and provider.requests == 1
    prompt = payloads[0]['messages'][0]['content']
    assert 'メダロットはかせ = professor Medarot' in prompt
    assert 'Densuke Land' not in prompt and 'ensino fundamental' not in prompt
    assert prompt.endswith('\n\n\n'+original)
    assert payloads[0]['keep_alive'] == '2m'
    english = translation_prompt('Keep an eye on him.', 'en', MVPOptions().glossary)
    assert 'English (en)' in english and 'Brazilian Portuguese' in english
    assert '先生' not in english and 'Medarot' not in english

