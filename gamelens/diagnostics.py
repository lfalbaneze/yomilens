"""Validação empírica MSS: janela original colorida deve sobreviver ao overlay magenta."""
import threading
import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from .core import Rect
from .overlay import Overlay
from .win32 import position


COLORS = ['#237ac4', '#43ad62', '#dbae37']


def pattern_matches(image):
    """Compara múltiplos patches interiores; preto ou overlay magenta não passam."""
    h, w = image.shape[:2]
    for index, hex_color in enumerate(COLORS):
        expected = np.array([int(hex_color[i:i+2], 16) for i in (5, 3, 1)])
        patch = image[h//3:2*h//3, int(w*(index+.25)/3):int(w*(index+.75)/3), :3]
        if patch.size == 0 or np.mean(np.abs(patch.astype(float)-expected)) > 12:
            return False
    return True


class Pattern(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setWindowTitle('GameLens — Fonte do teste de captura')
        self.setProperty('gamelens_capture_source', True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def paintEvent(self, event):
        p = QPainter(self)
        for index, color in enumerate(COLORS):
            p.fillRect(index*self.width()//3, 0, (self.width()+2)//3, self.height(), QColor(color))


class CaptureProbe(QObject):
    completed = Signal(bool, str)
    captured = Signal(bool, str)

    def __init__(self, monitor, settings):
        super().__init__()
        self.monitor, self.settings = monitor, settings
        self.source = self.cover = None
        self.phase = 0
        self.captured.connect(self.after_capture)

    def start(self):
        self.rect = Rect(self.monitor.x+40, self.monitor.y+40, 360, 180)
        self.source = Pattern()
        self.source.show()
        position(self.source.winId(), self.rect)
        QTimer.singleShot(350, self.capture)

    def capture(self):
        def work():
            try:
                import mss
                with mss.MSS() as capture:
                    image = np.asarray(capture.grab({'left': round(self.rect.x), 'top': round(self.rect.y), 'width': round(self.rect.w), 'height': round(self.rect.h)}))
                self.captured.emit(pattern_matches(image), '')
            except Exception as exc:
                self.captured.emit(False, type(exc).__name__)
        threading.Thread(target=work, daemon=True).start()

    def after_capture(self, ok, detail):
        if not ok:
            self.finish(False, 'MSS não recuperou o padrão original por trás da sobreposição. Captura bloqueada. ' + detail)
            return
        if self.phase == 0:
            try:
                self.cover = Overlay(self.rect, self.settings)
                self.cover.probe = True
                self.cover.update()
                self.phase = 1
                QTimer.singleShot(350, self.capture)
            except OSError:
                self.finish(False, 'Windows recusou WDA_EXCLUDEFROMCAPTURE. Captura bloqueada.')
        else:
            self.finish(True, 'MSS validado: três cores originais recuperadas sob overlay opaco; sem magenta ou retângulo preto.')

    def finish(self, ok, message):
        if self.cover:
            self.cover.close()
        if self.source:
            self.source.close()
        self.completed.emit(ok, message)
