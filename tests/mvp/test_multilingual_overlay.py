"""Traduções controladas somente nos testes; não fazem chamadas à API."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from dataclasses import replace
import json
from types import SimpleNamespace
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from gamelens.core import Detection, Job, Rect, TranslationCache
from gamelens.mvp import MVPOptions, Observation
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.ocr import LocalOCR, OCR_LANGUAGES
from gamelens.overlay import fit_text, OverlayStyle


app = QApplication.instance() or QApplication([])


def test_translated_item_at_selection_edge_moves_inside_instead_of_disappearing():
    bounds = Rect(0, 0, 300, 70)
    original = Rect(260, 55, 35, 12)
    fitted = fit_text('Poção de cura superior', original, [], bounds, OverlayStyle())
    assert fitted is not None
    rect, layout = fitted
    assert rect.x >= 0 and rect.y >= 0
    assert rect.x+rect.w <= bounds.w and rect.y+rect.h <= bounds.h
    assert rect.intersection(original) > 0
    assert layout.font().pixelSize() >= OverlayStyle().min_font


def test_multilingual_settings_models_and_cache(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setitem(__import__('sys').modules, 'paddleocr', SimpleNamespace(
        TextDetection=lambda **kwargs: calls.append(kwargs),
        TextRecognition=lambda **kwargs: calls.append(kwargs)))
    for language, (_, model) in OCR_LANGUAGES.items():
        if language == 'japan_game':
            continue  # O caminho ONNX é verificado em test_ocr_games.py.
        LocalOCR(language)
        assert calls[-1]['model_name'] == model
        assert calls[-2]['model_name'].endswith('_mobile_det')
    options = MVPOptions(ocr_language='arabic', overlay_enabled=False)
    dialog = SettingsDialog(options)
    assert dialog.options() == options
    dialog.restore_defaults()
    assert dialog.options() == MVPOptions()
    dialog.close()
    path = tmp_path/'settings.json'
    options.save(path)
    assert MVPOptions.load(path) == options
    with pytest.raises(ValueError):
        replace(options, ocr_language='unknown').validate()
    with pytest.raises(ValueError):
        replace(options, overlay_enabled='true').validate()
    job = Job('session', 'block', 1, 'Save', (), 'selected')
    assert json.loads(TranslationCache.key(job, options))[1:3] == ['ja', 'pt-BR']


def test_overlay_coordinates_flags_lifecycle_and_language_invalidation(monkeypatch, tmp_path):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.position', lambda *_: None)
    class Monitors:
        monitors = [{}, {'left': -500, 'top': -200, 'width': 500, 'height': 500}]
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr('mss.MSS', Monitors)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        region = window.region = Rect(-400, -100, 300, 120)
        rect = Rect(-380, -80, 150, 30)
        observation = Observation(np.zeros((120, 300, 3), dtype=np.uint8),
                                  [Detection('Save game', rect, .99)], True, True, 1)
        window.translation.set_running(True)
        window.last_observation = (region, observation)
        window.display_observation(region, observation)
        block = window.translation.blocks[0]
        block.translation = 'TESTE: Salvar jogo'
        window.translation.changed.emit()
        overlay = window.overlays[0]
        assert overlay.monitor == region
        assert overlay.blocks == [(rect, 'TESTE: Salvar jogo')]
        assert overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
        assert overlay.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
        assert overlay.settings.opacity == 255
        window.overlay_button.click()
        assert not window.overlays and block.translation
        window.overlay_button.click()
        assert window.overlays
        window.pause()
        assert not window.overlays and block.translation
        window.translation.set_running(True)
        assert window.overlays
        changed = replace(window.options, ocr_language='latin')
        generation = window.session.generation
        window.apply_options(changed)
        assert window.session.language == 'latin'
        assert window.session.generation > generation
        assert window.table.rowCount() == 0 and not window.overlays
        assert window.last_observation is None
        window.on_observed(generation, region, observation, {})
        assert window.table.rowCount() == 0
        low = replace(observation, detections=[Detection('Item', rect, .4)])
        window.last_observation = (region, low)
        window.display_observation(region, low)
        assert not window.overlays and 'abaixo do filtro' in window.overlay_label.text()
    finally:
        window.close()


def test_overlay_exclusion_failure_closes_window_and_keeps_table(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.position', lambda *_: None)
    def refuse(*args): raise OSError('Test: WDA unavailable')
    monkeypatch.setattr('gamelens.overlay.exclude', refuse)
    class Monitors:
        monitors = [{}, {'left': 0, 'top': 0, 'width': 500, 'height': 500}]
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr('mss.MSS', Monitors)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        window.region = Rect(0, 0, 300, 100)
        window.preview.region = window.region
        window.translation.set_running(True)
        window.translation.observe([Detection('Load', Rect(10, 10, 150, 30), .99)])
        window.translation.blocks[0].translation = 'TESTE: Carregar'
        window.translation.changed.emit()
        assert not window.overlays and 'indisponível' in window.overlay_label.text()
        assert window.table.item(0, 5).text() == 'TESTE: Carregar'
        assert not any(w.isVisible() and w.windowTitle() == 'YomiLens — Sobreposição' for w in app.topLevelWidgets())
    finally:
        window.close()
