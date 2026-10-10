"""Limites de recursos sem iniciar OCR ou inferência reais."""
from dataclasses import replace
import threading
from types import SimpleNamespace
import numpy as np
import pytest
from gamelens.core import Rect
from gamelens.mvp import MVPOptions, OCRSession, Observation
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.ocr import LocalOCR
from gamelens.ollama_translation import OllamaProvider
from tests.mvp.test_ollama import INFO, job, reply


@pytest.mark.parametrize('mode,threads,gpu,delay,interval,ocr_ms', [
    ('normal', 4, None, 1, 1, 2000), ('balanced', 2, 8, 1, 1, 2000),
    ('video', 2, 0, 2, 1, 2000), ('balanced', 2, 8, .3, .3, 200),
    ('balanced', 2, 8, 1, .3, 2000)])
def test_resource_modes_reach_workers_and_preserve_model(monkeypatch, tmp_path, mode, threads, gpu, delay, interval, ocr_ms):
    options = MVPOptions(resource_mode=mode, interval_ms=int(interval*1000))
    options.save(tmp_path/'settings.json')
    assert MVPOptions.load(tmp_path/'settings.json') == options
    dialog = SettingsDialog(options)
    assert dialog.options() == options
    dialog.restore_defaults()
    assert dialog.options() == MVPOptions()
    dialog.close()
    calls = []
    monkeypatch.setitem(__import__('sys').modules, 'paddleocr', SimpleNamespace(
        TextDetection=lambda **kw: calls.append(kw), TextRecognition=lambda **kw: calls.append(kw)))
    LocalOCR(cpu_threads=threads)
    assert calls[-1]['cpu_threads'] == threads
    assert calls[-1]['model_name'] == 'japan_PP-OCRv3_mobile_rec'
    assert calls[-2]['limit_side_len'] == 960
    assert calls[-2]['limit_type'] == 'max'
    assert calls[-1]['mkldnn_cache_capacity'] == 3
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.zeros((20, 100, 4), dtype=np.uint8)
    monkeypatch.setattr('gamelens.mvp.FrameProcessor.process',
        lambda self, image, region: Observation(image, [], True, False, ocr_ms))
    worker = OCRSession(capture_factory=Capture, interval=interval)
    worker.set_language('japan', mode)
    worker.region, worker.state = Rect(0, 0, 100, 20), 'running'
    def rest(timeout):
        assert timeout == delay
        worker.shutdown = True
    monkeypatch.setattr(worker.condition, 'wait', rest)
    worker.run()
    assert worker.shutdown and calls[-1]['cpu_threads'] == threads
    provider, payloads = OllamaProvider(), []
    def post(endpoint, payload):
        payloads.append(payload)
        return INFO if endpoint == '/api/show' else reply()
    monkeypatch.setattr(provider, 'post', post)
    provider.translate((job(),), options, threading.Event(), lambda: True)
    params = payloads[-1]['options']
    assert params.get('num_gpu') == gpu
    assert params.get('num_thread') == (None if mode == 'normal' else 2)
    assert params['num_ctx'] == 4096 and payloads[-1]['model'] == options.ollama_model


def test_resource_mode_change_invalidates_old_work_and_keeps_cache(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    MVPOptions(resource_mode='normal').save(tmp_path/'settings.json')
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        old_generation = window.session.generation
        old_session = window.translation.tracker.session
        window.translation.cache.put('key', 'preservar')
        window.apply_options(replace(window.options, resource_mode='balanced'))
        assert window.session.resource_mode == 'balanced'
        assert window.session.generation > old_generation
        assert window.translation.tracker.session != old_session
        assert window.translation.cache.get('key') == 'preservar'
        assert 'Equilibrado' in window.options_label.text()
    finally:
        window.close()
    for mode in (True, None, [], 'unknown'):
        with pytest.raises(ValueError):
            MVPOptions(resource_mode=mode).validate()
    for threads in (0, True, 65):
        with pytest.raises(ValueError):
            LocalOCR(cpu_threads=threads)
