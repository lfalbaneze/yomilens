import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from types import SimpleNamespace
import numpy as np
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QApplication
from gamelens.core import Rect
from gamelens.mvp import Observation
from gamelens.mvp_ui import MVPWindow
from gamelens.overlay import Overlay


app = QApplication.instance() or QApplication([])


def test_copy_translation_pixels_and_empty_state(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.exclude', lambda *_: None)
    monkeypatch.setattr('gamelens.overlay.position', lambda *_: None)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        app.clipboard().setText('preservar')
        window.screenshot_button.click()
        assert app.clipboard().text() == 'preservar'
        region = Rect(-300, -100, 300, 100)
        window.preview.set_observation(region, Observation(
            np.full((100, 300, 3), 80, dtype=np.uint8), [], True, True, 0))
        overlay = Overlay(region)
        overlay.resize(300, 100)
        overlay.set_blocks([(Rect(-280, -80, 200, 50), 'Salvar jogo')])
        window.overlays = [overlay]
        window.screenshot_button.click()
        copied = app.clipboard().image()
        assert copied.size() == window.preview.image.size()
        assert copied.pixelColor(0, 0) == QColor(80, 80, 80)
        assert copied.pixelColor(20, 20) == QColor(overlay.settings.background)
        assert any(copied.pixelColor(x, y) == QColor('white')
                   for x in range(23, 210) for y in range(23, 65))
        assert window.preview.image.pixelColor(20, 20) == QColor(80, 80, 80)
        overlay.hide()
        app.clipboard().setText('preservar')
        window.screenshot_button.click()
        assert app.clipboard().text() == 'preservar'
    finally:
        window.close()


def test_copy_across_monitors_with_different_dpi(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        window.preview.region = Rect(-100, -50, 200, 80)
        window.preview.image = QImage(200, 80, QImage.Format.Format_ARGB32)
        window.preview.image.fill(QColor('black'))
        for left, dpi, color in [(-100, 1, 'red'), (0, 2, 'blue')]:
            pixmap = QPixmap(100, 80)
            pixmap.fill(QColor(color))
            pixmap.setDevicePixelRatio(dpi)
            window.overlays.append(SimpleNamespace(
                monitor=Rect(left, -50, 100, 80), isVisible=lambda: True,
                grab=lambda p=pixmap: p, close=lambda: None))
        window.screenshot_button.click()
        copied = app.clipboard().image()
        assert copied.pixelColor(0, 0) == QColor('red')
        assert copied.pixelColor(99, 79) == QColor('red')
        assert copied.pixelColor(100, 0) == QColor('blue')
        assert copied.pixelColor(199, 79) == QColor('blue')
    finally:
        window.close()
