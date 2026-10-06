"""Execute manualmente em desktop Windows: captura real e teste da UI sem API."""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from gamelens.win32 import enable_dpi
from gamelens.config import Settings
from gamelens.core import Rect
from gamelens.diagnostics import CaptureProbe


def main():
    enable_dpi()
    import mss
    with mss.MSS() as capture:
        m = capture.monitors[1]
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    probe = CaptureProbe(Rect(m['left'],m['top'],m['width'],m['height']),Settings())
    result = []
    def finished(ok,message):
        print(message,flush=True)
        result.append(ok)
        app.quit()
    probe.completed.connect(finished)
    probe.start()
    QTimer.singleShot(10000,app.quit)
    app.exec()
    return 0 if result == [True] else 1


if __name__ == '__main__':
    sys.exit(main())
