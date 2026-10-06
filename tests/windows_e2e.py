"""Captura/OCR/overlay REAIS; tradução FIXA APENAS NESTE TESTE, sem chamadas à API."""
import sys
import argparse
sys.stdout.reconfigure(encoding='utf-8')
import threading
import numpy as np
from PySide6.QtCore import QTimer, QObject, Signal, Qt
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import QApplication, QWidget
from gamelens.win32 import enable_dpi, position
from gamelens.config import Settings
from gamelens.core import Rect, Region
from gamelens.ocr import LocalOCR
from gamelens.overlay import Overlay


class Source(QWidget):
    vertical = False
    def __init__(self):
        super().__init__(None,Qt.WindowType.WindowStaysOnTopHint)
    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor('#122235'))
        font = QFont('Yu Gothic')
        font.setPixelSize(32)
        p.setFont(font)
        p.setPen(QColor('white'))
        p.drawText(30,90,'こんにちは、旅人。')
        p.drawText(30,220,'薬草：体力を回復する。')
        p.drawText(470,90,'はじめる')
        p.drawText(470,180,'持ち物')
        p.drawText(470,270,'設定')
        if self.vertical:
            for i, char in enumerate('北の森へ'):
                p.drawText(700,80+i*60,char)


class Harness(QObject):
    recognized = Signal(object)
    finished = Signal(bool,str)
    vertical_test = Signal()
    def __init__(self, app, monitor_index):
        super().__init__()
        self.app = app
        self.settings = Settings()
        self.source = Source()
        self.source.setWindowTitle('GameLens — Fonte japonesa do teste')
        self.source.show()
        self.source.move(100,100)
        self.source.resize(760,380)
        import mss
        with mss.MSS() as capture:
            monitor = capture.monitors[monitor_index]
        position(self.source.winId(),Rect(monitor['left']+30,monitor['top']+60,800,440))
        self.overlay = None
        self.before = None
        self.recognized.connect(self.show_overlay)
        self.finished.connect(self.done)
        self.vertical_test.connect(self.begin_vertical)
        QTimer.singleShot(500,self.run_before)

    def capture_rect(self):
        # Captura a área cliente usando Win32 em pixels físicos, inclusive com DPI misto.
        import ctypes
        from ctypes import wintypes
        from gamelens.win32 import user32
        user32.GetClientRect.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        user32.ClientToScreen.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
        rect, point = wintypes.RECT(),wintypes.POINT(0,0)
        user32.GetClientRect(int(self.source.winId()),ctypes.byref(rect))
        user32.ClientToScreen(int(self.source.winId()),ctypes.byref(point))
        return Rect(point.x,point.y,rect.right,rect.bottom)

    def run_before(self):
        self.rect = self.capture_rect()
        def worker():
            try:
                import mss
                self.ocr = LocalOCR()
                with mss.MSS() as capture:
                    image = np.asarray(capture.grab({'left':int(self.rect.x),'top':int(self.rect.y),'width':int(self.rect.w),'height':int(self.rect.h)})).copy()[:,:,:3]
                self.image = image
                detections = self.ocr.frame(image,self.rect,self.settings)
                print('OCR real: quantidade de blocos=',len(detections),flush=True)
                assert len(detections) >= 4, 'OCR não detectou os blocos independentes.'
                assert sum(any(expected in d.text for d in detections) for expected in ['こんにちは','はじめる','持ち物','薬草','設定']) >= 4, 'Fonte japonesa de teste encoberta ou reconhecimento incorreto.'
                self.before = detections
                self.recognized.emit(detections)
            except Exception as exc:
                self.finished.emit(False,f'{type(exc).__name__}: {exc}')
        threading.Thread(target=worker,daemon=True).start()

    def show_overlay(self,detections):
        from gamelens.win32 import user32
        self.foreground = user32.GetForegroundWindow()
        self.overlay = Overlay(self.rect,self.settings)
        self.overlay.set_blocks([(d.rect,'Tradução fixa de teste') for d in detections])
        QTimer.singleShot(500,self.verify_render)

    def verify_render(self):
        image = self.overlay.grab().toImage()
        painted = any(image.pixelColor(x,y).alpha() > 200 for x in range(0,image.width(),10) for y in range(0,image.height(),10))
        if not painted:
            self.done(False,'Overlay não desenhou nenhum bloco opaco.')
            return
        # WindowFromPoint precisa enxergar a janela original, nunca o overlay click-through.
        import ctypes
        from ctypes import wintypes
        from gamelens.win32 import user32
        if user32.GetForegroundWindow() != self.foreground:
            self.done(False,'Overlay roubou o foco da janela original.')
            return
        user32.WindowFromPoint.argtypes = [wintypes.POINT]
        user32.WindowFromPoint.restype = wintypes.HWND
        hwnd = user32.WindowFromPoint(wintypes.POINT(int(self.rect.x+20),int(self.rect.y+20)))
        if hwnd != int(self.source.winId()):
            self.done(False,'A janela original não recebeu o hit-test através do overlay.')
            return
        self.run_after()

    def run_after(self):
        def worker():
            try:
                import mss
                with mss.MSS() as capture:
                    image = np.asarray(capture.grab({'left':int(self.rect.x),'top':int(self.rect.y),'width':int(self.rect.w),'height':int(self.rect.h)})).copy()[:,:,:3]
                assert np.abs(image.astype(float)-self.image).mean() < 1, 'Overlay entrou na captura.'
                after = self.ocr.frame(image,self.rect,self.settings)
                assert [d.text for d in after] == [d.text for d in self.before]
                self.settings.mode = 'regions'
                r = self.rect
                self.settings.regions = [Region('a','Diálogo',Rect(r.x,r.y,r.w*.55,r.h*.4)),Region('b','Item',Rect(r.x,r.y+r.h*.4,r.w*.55,r.h*.6)),Region('c','Menu',Rect(r.x+r.w*.55,r.y,r.w*.45,r.h))]
                selected = self.ocr.frame(image,self.rect,self.settings)
                assert len({d.region for d in selected}) == 3, 'As três áreas não foram reconhecidas.'
                self.vertical_test.emit()
            except Exception as exc:
                self.finished.emit(False,f'{type(exc).__name__}: {exc}')
        threading.Thread(target=worker,daemon=True).start()

    def begin_vertical(self):
        self.overlay.close()
        self.overlay = None
        self.source.vertical = True
        self.source.update()
        QTimer.singleShot(350,self.run_vertical)

    def run_vertical(self):
        def worker():
            try:
                import mss
                with mss.MSS() as capture:
                    image = np.asarray(capture.grab({'left':int(self.rect.x),'top':int(self.rect.y),'width':int(self.rect.w),'height':int(self.rect.h)})).copy()[:,:,:3]
                detections = self.ocr.recognize(image,self.rect)
                vertical = [d for d in detections if d.rect.x > self.rect.x+self.rect.w*.85]
                assert all(d.rect.valid() and d.confidence >= self.settings.confidence for d in vertical)
                correct = sum(d.text in '北の森へ' for d in vertical)
                print('Caso vertical real: blocos=',len(vertical),'caracteres esperados reconhecidos=',correct,flush=True)
                self.finished.emit(True,'Captura real → OCR japonês → overlay excluído: passou; três regiões reais: passaram; mouse/foco: passaram. Caso vertical executado; precisão não garantida. Provedor não foi chamado.')
            except Exception as exc:
                self.finished.emit(False,f'{type(exc).__name__}: {exc}')
        threading.Thread(target=worker,daemon=True).start()

    def done(self,ok,message):
        print(message,flush=True)
        self.result = ok
        if self.overlay:
            self.overlay.close()
        self.source.close()
        self.app.quit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--monitor',type=int,default=1)
    args = parser.parse_args()
    enable_dpi()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    harness = Harness(app,args.monitor)
    QTimer.singleShot(600000,lambda: harness.done(False,'Timeout do teste real.'))
    app.exec()
    return 0 if getattr(harness,'result',False) else 1


if __name__ == '__main__':
    sys.exit(main())
