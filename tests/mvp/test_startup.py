import threading
from dataclasses import replace
import numpy as np
import pytest
from gamelens.core import Rect
from gamelens.mvp import MVPOptions, OCRSession
from gamelens.mvp_ui import MVPWindow, SettingsDialog
from gamelens.mvp_ui import start_local_service
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from tests.mvp.test_mvp import FakeOCR, wait_until


def test_prepare_is_nonblocking_does_not_capture_and_reuses_worker():
    entered, release = threading.Event(), threading.Event()
    loads, grabs = [], []
    ocr = FakeOCR()
    def load():
        loads.append(1)
        entered.set()
        assert release.wait(2)
        return ocr
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region):
            grabs.append(region)
            return np.zeros((50, 100, 4), np.uint8)
    session = OCRSession(load, Capture, interval=.01)
    try:
        session.prepare()
        assert entered.wait(1)
        worker = session.thread
        session.prepare()
        assert session.thread is worker and session.state == 'stopped' and not grabs
        release.set()
        session.start(Rect(0, 0, 100, 50))
        wait_until(lambda: ocr.calls == 1)
        assert loads == [1] and session.thread is worker
    finally:
        release.set()
        session.close()
        worker.join(1)
    assert not worker.is_alive()


def test_selected_area_survives_reopen_without_starting_capture(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    path = tmp_path/'settings.json'
    region = Rect(-900, -200, 640, 240)
    window = MVPWindow(settings_path=path)
    monkeypatch.setattr(window, 'start', lambda: None)
    window.selected(region)
    options = MVPOptions.load(path)
    assert options.capture_region == (-900, -200, 640, 240)
    window.close()
    reopened = MVPWindow(settings_path=path)
    try:
        assert reopened.region == region and reopened.start_button.isEnabled()
        assert reopened.session.thread is None and not reopened.translation.running
        dialog = SettingsDialog(reopened.options)
        assert dialog.options() == options
        dialog.close()
        # Alterar idioma/filtro não perde as coordenadas salvas.
        changed = replace(options, confidence_percent=80, ocr_language='latin')
        reopened.apply_options(changed)
        assert MVPOptions.load(path) == changed
    finally:
        reopened.close()
    for region in ((0, 0, 0, 100), (0, 0, 100), (True, 0, 100, 100), (0, 0, 20000, 100)):
        with pytest.raises(ValueError):
            MVPOptions(capture_region=region).save(path)
        assert MVPOptions.load(path) == changed


def test_selection_shows_capture_before_model_load_and_ignores_old_capture(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    entered, release = threading.Event(), threading.Event()
    def load():
        entered.set()
        assert release.wait(2)
        return FakeOCR()
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.full((50, 100, 4), 37, np.uint8)
    path = tmp_path/'settings.json'
    MVPOptions(translation_enabled=False).save(path)
    session = OCRSession(load, Capture)
    window = MVPWindow(session, settings_path=path)
    region = Rect(-900, -200, 100, 50)
    try:
        window.selected(region)
        assert entered.wait(1)
        loop = QEventLoop()
        QTimer.singleShot(50, loop.quit)
        loop.exec()
        assert window.region == region and window.selection is None
        assert window.preview.image.width() == 100 and window.preview.region == region
        assert window.preview.image.pixelColor(0, 0).red() == 37
        assert window.preview.detections == [] and window.last_observation is None
        old = session.generation
        window.stop()
        window.on_captured(old, region, np.zeros((50, 100, 3), np.uint8))
        assert window.preview.image is None
    finally:
        release.set()
        window.close()
        session.thread.join(1)
        QApplication.instance().processEvents()


def test_local_service_uses_hidden_helper_and_handles_failure(monkeypatch, caplog):
    import subprocess
    calls = []
    def run(command, **kwargs):
        calls.append((command, kwargs))
        raise subprocess.TimeoutExpired(command, kwargs['timeout'])
    monkeypatch.setattr('gamelens.mvp_ui.subprocess.run', run)
    start_local_service()
    command, options = calls[0]
    assert command[-1].endswith('iniciar-ollama-local.ps1')
    assert options['creationflags'] == subprocess.CREATE_NO_WINDOW
    assert options['timeout'] == 30 and options['capture_output']
    assert 'Ollama local não iniciou' in caplog.text
