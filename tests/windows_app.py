"""Interface + acompanhamento reais, sem chave e sem envio à API."""
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from gamelens.win32 import enable_dpi, position
from gamelens.core import Rect, Region
from gamelens.ui import MainWindow
from tests.windows_e2e import Source


def main():
    os.environ.pop('OPENAI_API_KEY',None)
    enable_dpi()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    window = MainWindow()
    source = Source()
    source.setWindowTitle('GameLens — Fonte do teste de acompanhamento')
    source.show()
    position(source.winId(),Rect(30,60,800,440))
    result = []
    def start():
        import ctypes
        from ctypes import wintypes
        from gamelens.win32 import user32
        r, p = wintypes.RECT(),wintypes.POINT(0,0)
        user32.GetClientRect.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        user32.ClientToScreen.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
        user32.GetClientRect(int(source.winId()),ctypes.byref(r))
        user32.ClientToScreen(int(source.winId()),ctypes.byref(p))
        window.set_region_table([Region('source','Área de teste',Rect(p.x,p.y,r.right,r.bottom))])
        window.mode_combo.setCurrentIndex(1)
        window.begin()
    def finish(ok,message):
        if result:
            return
        result.append(ok)
        print(message,flush=True)
        window.close()
        source.close()
        app.quit()
    def check():
        engine = window.engine
        if engine and engine.metrics['ocr_ms'] > 0 and engine.metrics['blocos'] >= 4:
            assert engine.metrics['captura_ms'] > 0
            assert engine.provider.attempts == 0
            assert all(not b.translation for b in engine.tracker.blocks.values())
            assert 'Sem chave' in window.status_label.text()
            window.pause()
            assert window.engine is None and window.overlay is None
            finish(True,'Interface, validação automática, acompanhamento OCR contínuo sem chave e pausa: passaram. Nenhuma requisição enviada.')
        elif window.status_label.text().startswith('Erro:'):
            finish(False,'Falha no acompanhamento real: '+window.status_label.text())
    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(200)
    QTimer.singleShot(300,start)
    QTimer.singleShot(90000,lambda:finish(False,'Timeout no acompanhamento real.'))
    app.exec()
    return 0 if result == [True] else 1


if __name__ == '__main__':
    sys.exit(main())
