"""Provedor controlado: sem inferência pesada ou downloads na suíte unitária."""
from dataclasses import replace
from types import SimpleNamespace
import threading
import pytest
from gamelens.argos_translation import ArgosProvider
from gamelens.core import Detection, Job, Rect, TranslationCache
from gamelens.mvp import MVPOptions
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.translator import TranslationError
from tests.mvp.test_diagnostics import spin


OPTIONS = MVPOptions(translation_backend='argos', stable_ms=100, budget_usd=0)
JOB = Job('session', 'item', 1, 'こんにちは', (), 'selected')


def test_argos_pipeline_cache_and_diagnostics_are_offline(monkeypatch, tmp_path):
    loads, calls = [], []
    def load(provider, source='ja'):
        loads.append(True)
        def first(text):
            calls.append(text)
            return 'Save'
        provider.stages = [SimpleNamespace(translate=first), SimpleNamespace(translate=lambda text: 'Salvar' if text == 'Save' else '')]
    monkeypatch.setattr(ArgosProvider, 'load', load)
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    path = tmp_path/'settings.json'
    OPTIONS.save(path)
    assert MVPOptions.load(path) == OPTIONS
    assert OPTIONS.source == 'ja' and OPTIONS.target == 'pt-BR'
    assert TranslationCache.key(JOB, OPTIONS) == TranslationCache.key(replace(JOB, context=(('old', 'antigo'),)), OPTIONS)
    dialog = SettingsDialog(OPTIONS)
    assert dialog.options() == OPTIONS and not dialog.argos_note.isHidden()
    assert dialog.paid_group.isHidden() and dialog.source.isEnabled()
    dialog.close()
    window = MVPWindow(settings_path=path)
    session = window.translation
    try:
        assert isinstance(session.provider, ArgosProvider) and not session.request_blocked
        session.set_running(True)
        detection = Detection('こんにちは', Rect(10, 10, 150, 30), .99)
        session.observe([detection])
        spin(lambda: bool(session.blocks[0].translation))
        assert session.blocks[0].translation == 'Salvar'
        session.observe([])
        session.observe([detection])
        spin(lambda: session.blocks[0].status == 'Cache')
        assert len(loads) == len(calls) == 1
        session.test_translation()
        spin(lambda: session.active_batch is None)
        assert session.test_result['translation'] == 'Salvar' and len(loads) == 1
        displayed = '\n'.join(label.text() for label in (window.diagnostic_label, window.test_warning_label,
                              window.test_result_label, window.usage_label, window.translation_label))
        assert 'Argos' in displayed and 'Salvar' in displayed
        assert not any(word in displayed.lower() for word in ('openai', 'ollama', 'google', 'tokens', 'us$'))
        assert session.budget.snapshot()['requests'] == 0
    finally:
        window.close()
        if session.thread:
            session.thread.join(2)


def test_argos_missing_models_and_cancellation_do_not_download_or_publish(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.argos_translation.SBD_DIR', tmp_path)
    provider, stop = ArgosProvider(), threading.Event()
    assert provider.translate((replace(JOB, text='セーブ'),), OPTIONS, stop, lambda: True)[JOB.block] == 'Salvar'
    assert provider.translate((replace(JOB, text='ロ一ド'),), OPTIONS, stop, lambda: True)[JOB.block] == 'Carregar'
    assert not provider.stages
    with pytest.raises(TranslationError, match='Modelos Argos ausentes'):
        provider.translate((JOB,), OPTIONS, stop, lambda: True)
    def cancel(text):
        stop.set()
        return 'old translation'
    provider.stages = [SimpleNamespace(translate=cancel), SimpleNamespace(translate=lambda _: pytest.fail('Segundo estágio cancelado'))]
    with pytest.raises(TranslationError, match='cancelada'):
        provider.translate((JOB,), OPTIONS, stop, lambda: True)
    stop.clear()
    provider.stages = [SimpleNamespace(translate=lambda _: '# #')]
    with pytest.raises(TranslationError, match='texto legível'):
        provider.translate((JOB,), OPTIONS, stop, lambda: True)
    assert 'Argos respondeu' not in provider.availability


def test_medarot_titles_and_menu_labels_do_not_depend_on_model_guesses(monkeypatch):
    expected = {'メダロット': 'Medarot', 'メダロット1': 'Medarot 1',
                'メダロット2': 'Medarot 2', 'メダロット3': 'Medarot 3',
                'メダロット4': 'Medarot 4', 'メダロット5': 'Medarot 5',
                'メダロットG': 'Medarot G', 'メダロットＧ': 'Medarot G',
                'メダロット・ナビ': 'Medarot Navi', 'メダロットナビ': 'Medarot Navi',
                'メダロット弐CORE': 'Medarot 2 Core',
                'メダアルバム': 'Álbum de Medarots', 'プレイ時間': 'Tempo de jogo',
                '取扱説明書': 'Manual de instruções'}
    monkeypatch.setattr(ArgosProvider, 'load', lambda _: pytest.fail('Glossário não precisa carregar modelos'))
    provider = ArgosProvider()
    jobs = tuple(replace(JOB, block=text, text=text) for text in expected)
    assert dict(provider.translate(jobs, OPTIONS, threading.Event(), lambda: True)) == expected
    assert not provider.stages and provider.requests == len(jobs)


def test_empty_japanese_translation_does_not_run_second_model_or_publish(monkeypatch):
    calls = []
    provider = ArgosProvider()
    def empty(text):
        calls.append(text)
        return ''
    provider.stages = [SimpleNamespace(translate=empty),
                       SimpleNamespace(translate=lambda _: pytest.fail('Não traduzir uma resposta vazia'))]
    job = replace(JOB, text='ちょっと みせてごらん')
    with pytest.raises(TranslationError, match='modelo offline falhou') as caught:
        provider.translate((job,), OPTIONS, threading.Event(), lambda: True)
    assert caught.value.kind == 'argos_response' and calls == [job.text]


def test_english_loads_only_direct_package_and_reloads_on_source_change(monkeypatch, tmp_path):
    import sys
    packages = [SimpleNamespace(from_code='en', to_code='pb', package_version='1.9', from_name='English', to_name='Portuguese')]
    loaded, detectors = [], []
    def make_stage(source, target, package):
        loaded.append((source, target))
        return SimpleNamespace(sentencizer=SimpleNamespace(), translate=lambda text: 'PT: '+text)
    fake_translate = SimpleNamespace(Language=lambda code, name: code, PackageTranslation=make_stage)
    monkeypatch.setitem(sys.modules, 'argostranslate', SimpleNamespace(
        package=SimpleNamespace(get_installed_packages=lambda: packages), translate=fake_translate))
    monkeypatch.setitem(sys.modules, 'minisbd', SimpleNamespace(SBDetect=lambda path, **kw: detectors.append((path, kw))))
    monkeypatch.setattr('gamelens.argos_translation.configure_argos', lambda: None)
    monkeypatch.setattr('gamelens.argos_translation.SBD_DIR', tmp_path)
    (tmp_path/'en.onnx').touch()
    provider = ArgosProvider()
    options = replace(OPTIONS, source_language='en')
    job = replace(JOB, text='Keep an eye\non him.')
    for _ in range(2):
        assert provider.translate((job,), options, threading.Event(), lambda: True)[job.block] == 'PT: Keep an eye on him.'
    assert loaded == [('en', 'pb')] and provider.source == 'en'
    assert detectors == [(str(tmp_path/'en.onnx'), {'use_gpu': False, 'max_threads': 2})]
    with pytest.raises(TranslationError, match='Modelos Argos ausentes'):
        provider.translate((JOB,), OPTIONS, threading.Event(), lambda: True)
    (tmp_path/'ja.onnx').touch()
    packages.append(SimpleNamespace(from_code='ja', to_code='en', package_version='1.1', from_name='Japanese', to_name='English'))
    assert provider.translate((JOB,), OPTIONS, threading.Event(), lambda: True)[JOB.block] == 'PT: PT: '+JOB.text
    assert loaded == [('en', 'pb'), ('ja', 'en'), ('en', 'pb')] and provider.source == 'ja'


def test_argos_english_settings_have_separate_cache_and_supported_language_choices():
    english = replace(OPTIONS, source_language='en', ocr_language='latin')
    assert english.source == 'en' and english.translation_model == 'argos-en_pb-1.9'
    assert TranslationCache.key(JOB, OPTIONS) != TranslationCache.key(JOB, english)
    dialog = SettingsDialog(english)
    try:
        assert dialog.options() == english and dialog.source.isEnabled()
        assert {dialog.source.itemData(i) for i in range(dialog.source.count())} == {'ja', 'en'}
        dialog.backend.setCurrentIndex(dialog.backend.findData('ollama'))
        assert dialog.source.currentData() == 'en' and dialog.source.findData('fr') >= 0
        dialog.source.setCurrentIndex(dialog.source.findData('fr'))
        dialog.backend.setCurrentIndex(dialog.backend.findData('argos'))
        assert dialog.options().source == 'ja'
    finally:
        dialog.close()
