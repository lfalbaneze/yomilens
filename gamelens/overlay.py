import copy
import uuid
from dataclasses import dataclass
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QWidget
from .core import Rect, Region
from .win32 import exclude, position


@dataclass(frozen=True)
class OverlayStyle:
    font: str = 'Segoe UI'
    font_size: int = 64
    min_font: int = 10
    margin: int = 3
    background: str = '#161b22'
    foreground: str = '#ffffff'
    opacity: int = 255
    outline: int = 0


def qrect(r):
    return QRectF(r.x, r.y, r.w, r.h)


def text_layout(text, font, width):
    layout = QTextLayout(text.replace('\n', '\u2028'), font)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    layout.setTextOption(option)
    layout.beginLayout()
    height = 0
    while True:
        line = layout.createLine()
        if not line.isValid():
            break
        line.setLineWidth(max(1, width))
        line.setPosition(QPointF(0, height))
        height += line.height()
    layout.endLayout()
    return layout, height


def fit_text(text, rect, obstacles, bounds, settings):
    """Fonte mínima, depois expansão sem colisão. None informa que a área precisa ser ampliada."""
    margin = settings.margin
    maximum = min(settings.font_size, max(settings.min_font, int(rect.h-2*margin)))
    for size in range(maximum, settings.min_font-1, -1):
        font = QFont(settings.font)
        font.setPixelSize(size)
        layout, height = text_layout(text, font, rect.w-2*margin)
        if height <= rect.h-2*margin:
            return rect, layout
    for width in dict.fromkeys((rect.w, min(bounds.w, rect.w*1.5), min(bounds.w, rect.w*2), bounds.w)):
        layout, height = text_layout(text, font, width-2*margin)
        height += margin*2
        for x, y in ((rect.x, rect.y), (rect.x, rect.y+rect.h-height), (rect.x+rect.w-width, rect.y)):
            # Reposiciona caixas junto às bordas antes de desistir da tradução.
            candidate = Rect(max(0, min(x, bounds.w-width)), max(0, min(y, bounds.h-max(rect.h, height))), width, max(rect.h, height))
            if candidate.x < 0 or candidate.y < 0 or candidate.x+candidate.w > bounds.w or candidate.y+candidate.h > bounds.h:
                continue
            if all(candidate.intersection(o) == 0 for o in obstacles):
                return candidate, layout
    return None


class Overlay(QWidget):
    overflow = Signal(int)

    def __init__(self, monitor, settings=None):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus
        super().__init__(None, flags)
        self.setWindowTitle('YomiLens — Sobreposição')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.monitor, self.settings = monitor, settings or OverlayStyle()
        self.blocks, self.probe = [], False
        self.last_overflow = -1
        self.show()
        position(self.winId(), monitor)
        try:
            exclude(self.winId())
        except OSError:
            self.close()
            raise

    def set_blocks(self, blocks):
        if blocks == self.blocks:
            return
        self.blocks = blocks
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.probe:
            painter.fillRect(self.rect(), QColor('#ff00ff'))
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        dpr = self.devicePixelRatioF()
        rectangles = [r.local(self.monitor, dpr) for r, _ in self.blocks]
        painted = []
        overflow = 0
        bounds = Rect(0, 0, self.width(), self.height())
        for index, (_, text) in enumerate(self.blocks):
            original = rectangles[index]
            obstacles = [r for i, r in enumerate(rectangles) if i != index] + painted
            fit = fit_text(text, original, obstacles, bounds, self.settings)
            if fit is None:
                overflow += 1
                continue
            rect, layout = fit
            # Originais sobrepostos também são suprimidos e sinalizados, nunca desenhados um sobre o outro.
            if any(rect.intersection(r) > 0 for r in painted):
                overflow += 1
                continue
            painted.append(rect)
            color = QColor(self.settings.background)
            color.setAlpha(self.settings.opacity)
            painter.fillRect(qrect(rect), color)
            point = QPointF(rect.x+self.settings.margin, rect.y+self.settings.margin)
            if self.settings.outline:
                painter.setPen(QColor('#000000'))
                n = self.settings.outline
                for dx, dy in ((-n, 0), (n, 0), (0, -n), (0, n)):
                    layout.draw(painter, point+QPointF(dx, dy))
            painter.setPen(QColor(self.settings.foreground))
            layout.draw(painter, point)
        painter.end()
        if overflow != self.last_overflow:
            self.last_overflow = overflow
            self.overflow.emit(overflow)


class RegionEditor(QWidget):
    confirmed = Signal(object)
    cancelled = Signal()

    def __init__(self, monitor, regions):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setWindowTitle('GameLens — Editar regiões')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.monitor, self.regions = monitor, copy.deepcopy(regions)
        self.selected = None
        self.drag = None
        self.setMouseTracking(True)
        self.show()
        position(self.winId(), monitor)
        exclude(self.winId())
        self.activateWindow()
        self.setFocus()

    def physical(self, point):
        dpr = self.devicePixelRatioF()
        return QPointF(self.monitor.x+point.x()*dpr, self.monitor.y+point.y()*dpr)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(10, 20, 30, 45))
        p.setPen(QColor('white'))
        p.setFont(QFont('Segoe UI', 12))
        p.drawText(20, 30, 'Arraste para criar • interior: mover • canto inferior direito: redimensionar • Enter: confirmar • Esc: cancelar • Delete: excluir')
        for region in self.regions:
            rect = region.rect.local(self.monitor, self.devicePixelRatioF())
            p.setPen(QColor('#50e3c2' if region.id == self.selected else '#ffffff'))
            p.drawRect(qrect(rect))
            p.fillRect(QRectF(rect.x+rect.w-9, rect.y+rect.h-9, 9, 9), QColor('#50e3c2'))
            p.drawText(QPointF(rect.x+4, rect.y+20), region.name)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = self.physical(event.position())
        found = next((r for r in reversed(self.regions) if r.rect.contains(point.x(), point.y())), None)
        if found:
            self.selected = found.id
            resize = abs(found.rect.x+found.rect.w-point.x()) < 16*self.devicePixelRatioF() and abs(found.rect.y+found.rect.h-point.y()) < 16*self.devicePixelRatioF()
            self.drag = ('resize' if resize else 'move', found, point, found.rect)
        elif len(self.regions) < 32:
            region = Region(uuid.uuid4().hex, f'Área {len(self.regions)+1}', Rect(point.x(), point.y(), 1, 1))
            self.regions.append(region)
            self.selected = region.id
            self.drag = ('new', region, point, region.rect)
        self.update()

    def mouseMoveEvent(self, event):
        if not self.drag:
            return
        action, region, start, old = self.drag
        point = self.physical(event.position())
        x = max(self.monitor.x, min(self.monitor.x+self.monitor.w, point.x()))
        y = max(self.monitor.y, min(self.monitor.y+self.monitor.h, point.y()))
        if action == 'new':
            region.rect = Rect(min(start.x(), x), min(start.y(), y), abs(x-start.x()), abs(y-start.y()))
        elif action == 'resize':
            region.rect = Rect(old.x, old.y, max(12, x-old.x), max(12, y-old.y))
        else:
            region.rect = Rect(max(self.monitor.x, min(self.monitor.x+self.monitor.w-old.w, old.x+x-start.x())), max(self.monitor.y, min(self.monitor.y+self.monitor.h-old.h, old.y+y-start.y())), old.w, old.h)
        self.update()

    def mouseReleaseEvent(self, event):
        self.drag = None
        self.regions = [r for r in self.regions if r.rect.w >= 12 and r.rect.h >= 12]
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self.drag:
                action, region, _, old = self.drag
                if action == 'new':
                    self.regions.remove(region)
                else:
                    region.rect = old
                self.drag = None
                self.update()
            else:
                self.cancelled.emit()
                self.close()
        elif event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
            self.regions = [r for r in self.regions if r.rect.w >= 12 and r.rect.h >= 12]
            self.confirmed.emit(self.regions)
            self.close()
        elif event.key() == Qt.Key.Key_Delete and self.selected:
            self.regions = [r for r in self.regions if r.id != self.selected]
            self.update()

    def closeEvent(self, event):
        self.cancelled.emit()
        super().closeEvent(event)
