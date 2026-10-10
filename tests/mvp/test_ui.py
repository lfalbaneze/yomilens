import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import threading
import numpy as np
from PySide6.QtCore import QTimer, QEventLoop, Qt, QPointF
from PySide6.QtGui import QMouseEvent, QKeyEvent
from PySide6.QtWidgets import QApplication, QDialog
from gamelens.core import Rect, Detection
from gamelens.mvp import OCRSession, MVPOptions, Observation
from gamelens.mvp_ui import MVPWindow, SelectionPanel, SettingsDialog


app = QApplication.instance() or QApplication([])


def test_selection_drag_and_escape(monkeypatch):
    monkeypatch.setattr('gamelens.mvp_ui.position',lambda *_:None)
    class Controller:
        anchor = pointer = None
        finished = []
        def repaint(self): pass
        def finish(self,rect): self.finished.append(rect)
    controller = Controller()
    panel = SelectionPanel(controller,Rect(-1080,-544,1080,1920))
    monkeypatch.setattr(panel, 'devicePixelRatioF', lambda: 2)
    def inaccessible_cursor():
        raise PermissionError('GetCursorPos: acesso negado')
    monkeypatch.setattr('gamelens.mvp_ui.cursor_pixels', inaccessible_cursor)
    press = QMouseEvent(QMouseEvent.Type.MouseButtonPress,QPointF(40,22),QPointF(40,22),Qt.MouseButton.LeftButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier)
    move = QMouseEvent(QMouseEvent.Type.MouseMove,QPointF(140,97),QPointF(140,97),Qt.MouseButton.NoButton,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier)
    release = QMouseEvent(QMouseEvent.Type.MouseButtonRelease,QPointF(140,97),QPointF(140,97),Qt.MouseButton.LeftButton,Qt.MouseButton.NoButton,Qt.KeyboardModifier.NoModifier)
    panel.mousePressEvent(press)
    panel.mouseMoveEvent(move)
    panel.mouseReleaseEvent(release)
    assert controller.finished == [Rect(-1000,-500,200,150)]
    panel.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress,Qt.Key.Key_Escape,Qt.KeyboardModifier.NoModifier))
    assert controller.finished[-1] is None
    panel.close()


def test_slow_ocr_keeps_qt_responsive_and_shows_coordinates(monkeypatch, tmp_path):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    monkeypatch.setattr('gamelens.mvp_ui.exclude',lambda *_:None)
    began, release = threading.Event(), threading.Event()
    class OCR:
        def recognize(self,image,origin,**kwargs):
            began.set()
            release.wait(2)
            return [Detection('こんにちは',Rect(origin.x+10,origin.y+15,100,30),.88,'selected')]
    class Capture:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def grab(self,r): return np.zeros((100,200,4),dtype=np.uint8)
    session = OCRSession(OCR,Capture,interval=.01)
    window = MVPWindow(session, settings_path=tmp_path/'settings.json')
    closed = []
    window.closed.connect(lambda:closed.append(True))
    window.region = Rect(-500,-200,200,100)
    window.start()
    assert began.wait(1)
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda:ticks.append(1))
    timer.start(5)
    loop = QEventLoop()
    QTimer.singleShot(80,loop.quit)
    loop.exec()
    assert len(ticks) >= 5 and window.table.rowCount() == 0
    assert window.preview.image.width() == 200 and window.preview.region == window.region
    assert window.preview.detections == []  # Captura disponível enquanto o OCR ainda está bloqueado.
    release.set()
    poll = QTimer()
    poll.timeout.connect(lambda:loop.quit() if window.table.rowCount() else None)
    poll.start(5)
    QTimer.singleShot(1500,loop.quit)
    loop.exec()
    assert window.table.rowCount() == 1
    assert window.table.item(0,1).text() == 'こんにちは'
    assert window.table.item(0,2).text() == '88.0%'
    assert window.table.item(0,3).text() == '10, 15, 100, 30'
    assert window.table.item(0,4).text() == '-490, -185, 100, 30'
    assert window.preview.image.width() == 200
    window.pause()
    assert window.table.rowCount() == 1 and window.start_button.isEnabled()
    window.stop()
    assert window.table.rowCount() == 0 and window.preview.image is None
    window.close()
    assert closed == [True]
    session.thread.join(1)
    timer.stop()
    poll.stop()


def test_settings_save_filter_cancel_and_restore_without_repeating_ocr(monkeypatch, tmp_path):
    monkeypatch.setattr('gamelens.mvp_ui.exclude',lambda *_:None)
    path = tmp_path/'settings.json'
    window = MVPWindow(settings_path=path)
    region = Rect(0,0,200,100)
    observation = Observation(np.zeros((100,200,3),dtype=np.uint8),[
        Detection('こんにちは',Rect(10,10,100,25),.95,'selected'),
        Detection('低信頼',Rect(10,50,100,25),.45,'selected'),
    ],True,True,10)
    window.last_observation = (region,observation)
    window.display_observation(region,observation)
    assert window.table.rowCount() == 1
    def save(dialog):
        dialog.interval.setValue(750)
        dialog.confidence.setValue(80)
        dialog.model.setText('test-model')
        dialog.stable.setValue(500)
        dialog.enabled.setChecked(False)
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(SettingsDialog,'exec',save)
    window.configure()
    saved_options = MVPOptions(750,80,False,'test-model',500, price_model='test-model', input_price=0, cached_input_price=0, output_price=0)
    assert window.options == saved_options
    assert 'Tradução OFF' in window.translation_label.text()
    assert window.session.interval == .75
    assert window.table.rowCount() == 1 and len(window.preview.detections) == 1
    assert window.session.thread is None
    assert MVPOptions.load(path) == window.options
    saved = path.read_text()
    def cancel(dialog):
        dialog.restore_defaults()
        assert dialog.options() == MVPOptions()
        return QDialog.DialogCode.Rejected
    monkeypatch.setattr(SettingsDialog,'exec',cancel)
    window.configure()
    assert window.options == saved_options and path.read_text() == saved
    window.apply_options(MVPOptions())
    assert window.table.rowCount() == 1 and len(window.preview.detections) == 1
    window.apply_options(MVPOptions(confidence_percent=0))
    assert window.table.rowCount() == 2 and len(window.preview.detections) == 2
    window.apply_options(MVPOptions())
    window.close()
    reopened = MVPWindow(settings_path=path)
    assert reopened.options == MVPOptions()
    reopened.close()


def test_selection_open_failure_cleanup_cancel_and_retry(monkeypatch, tmp_path):
    import pytest
    from gamelens.mvp_ui import AreaSelection

    class Capture:
        monitors = [{}, {'left': -1080, 'top': -544, 'width': 1080, 'height': 1920},
                    {'left': 0, 'top': 0, 'width': 1920, 'height': 1080}]
        def __enter__(self): return self
        def __exit__(self, *args): pass

    monkeypatch.setattr('mss.MSS', Capture)
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    panels = []
    def fail_second(hwnd, monitor):
        panels.append(next(p for p in app.topLevelWidgets()
                           if isinstance(p, SelectionPanel) and p.winId() == hwnd))
        if len(panels) == 2:
            raise OSError('falha ao posicionar monitor')
    monkeypatch.setattr('gamelens.mvp_ui.position', fail_second)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    previous = Rect(-500, -200, 200, 100)
    window.region = previous
    window.select_area()
    assert window.selection is None and window.isVisible()
    assert len(panels) == 2 and all(not p.isVisible() for p in panels)
    assert 'falha ao posicionar monitor' in window.status_label.text()
    assert window.start_button.isEnabled()

    def inaccessible_cursor():
        raise PermissionError('GetCursorPos: acesso negado')
    monkeypatch.setattr('gamelens.mvp_ui.cursor_pixels', inaccessible_cursor)
    monkeypatch.setattr('gamelens.mvp_ui.position', lambda *_: None)
    window.select_area()
    assert window.selection is not None and not window.isVisible()
    selection = window.selection
    selection.panels[0].keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert window.selection is None and window.isVisible() and window.region == previous
    assert all(not p.isVisible() for p in selection.panels)

    started = []
    monkeypatch.setattr(window, 'start', lambda: started.append(window.region))
    window.select_area()
    selected = Rect(-1000, -500, 200, 150)
    window.selection.finish(selected)
    assert window.selection is None and window.isVisible()
    assert window.region == selected and started == [selected]
    window.close()

    Capture.monitors = []
    with pytest.raises(RuntimeError, match='Nenhum monitor'):
        AreaSelection()
