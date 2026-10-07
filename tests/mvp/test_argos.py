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
    def load(provider):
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
    assert dialog.paid_group.isHidden() and not dialog.source.isEnabled()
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
