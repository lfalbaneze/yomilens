"""OCR real, overlay nas coordenadas reais e exclusão MSS; sem uso/custo de API."""
import argparse
import ctypes
from ctypes import wintypes
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
import time
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
from gamelens.core import Rect
from gamelens.diagnostics import CaptureProbe
from gamelens.mvp import MVPOptions
from gamelens.mvp_demo import JapaneseSample, SAMPLES
from gamelens.mvp_ui import MVPWindow, configure_logging
from gamelens.overlay import OverlayStyle
from gamelens.win32 import enable_dpi, position, user32


CASES = [('Inglês', 'Welcome'), ('Espanhol', 'Bienvenido'), ('Francês', 'voyageur'),
         ('Russo', 'Добро'), ('Árabe', 'مرحبا')]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--monitor', type=int, default=1)
    parser.add_argument('--overlay-preview', help='Salvar apenas o próprio overlay de teste como PNG.')
    args = parser.parse_args()
    os.environ.pop('OPENAI_API_KEY', None)  # Nunca enviar os textos deste teste à API.
    enable_dpi()
    configure_logging()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    import mss
    with mss.MSS() as capture:
        m = capture.monitors[args.monitor]
    monitor = Rect(m['left'], m['top'], m['width'], m['height'])
    temporary = tempfile.TemporaryDirectory()
    path = Path(temporary.name)/'settings.json'
    MVPOptions(translation_enabled=False, ocr_language='latin').save(path)
    window = MVPWindow(settings_path=path)
    source = JapaneseSample()
    source.setWindowFlags(source.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    source.show()
    position(source.winId(), Rect(monitor.x+30, monitor.y+260, 1000, 380))
    state = {'case': 0, 'phase': 'probe', 'result': None, 'deadline': time.monotonic()+300}
    probe = CaptureProbe(monitor, OverlayStyle())

    def finish(ok, message):
        if state['result'] is not None: return
        state['result'] = ok
        print(message, flush=True)
        window.close()
        source.close()
        if probe.source: probe.source.close()
        if probe.cover: probe.cover.close()
        app.quit()

    def begin_case():
        name, _ = CASES[state['case']]
        window.stop()
        window.apply_options(replace(window.options, translation_enabled=False,
                                     ocr_language=SAMPLES[name][0]))
        source.set_language(name)
        source.repaint()
        client, origin = wintypes.RECT(), wintypes.POINT()
        user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        assert user32.GetClientRect(int(source.winId()), ctypes.byref(client))
        assert user32.ClientToScreen(int(source.winId()), ctypes.byref(origin))
        region = Rect(origin.x+15, origin.y+90, client.right-30, 190)
        window.selected(region)
        state['phase'] = 'ocr'
        print('Testando OCR real: '+name, flush=True)

    def after_probe(ok, message):
        print(message, flush=True)
        if not ok: finish(False, 'Falha da exclusão real do overlay da captura.')
        else: QTimer.singleShot(350, begin_case)

    def check():
        if state['result'] is not None or state['phase'] == 'probe': return
        if time.monotonic() > state['deadline']:
            finish(False, 'Timeout: '+str(state)+' status='+window.status_label.text())
            return
        if window.status_label.text().startswith('Erro:'):
            finish(False, window.status_label.text())
            return
        name, expected = CASES[state['case']]
        text = '\n'.join(b.detection.text for b in window.translation.blocks)
        if state['phase'] == 'ocr' and expected in text and window.timings.get('skipped', 0) >= 2:
            print(f'{name}: frase esperada reconhecida; OCR calls={window.timings["ocr_calls"]}', flush=True)
            assert window.timings['ocr_calls'] == 1
            state['baseline'] = window.last_observation[1].image.copy()
            window.apply_options(replace(window.options, translation_enabled=True))
            for block in window.translation.blocks:
                block.translation = '[TESTE VISUAL] Salvar jogo'
                block.status = 'Teste visual, sem API'
            window.translation.changed.emit()
            assert window.overlays and not window.overlay_error
            assert all(r in [b.detection.rect for b in window.translation.blocks]
                       for overlay in window.overlays for r, _ in overlay.blocks)
            state['check_at'] = time.monotonic()+1
            state['phase'] = 'overlay'
        elif state['phase'] == 'overlay' and time.monotonic() >= state['check_at']:
            region = window.region
            with mss.MSS() as capture:
                image = np.asarray(capture.grab({'left': int(region.x), 'top': int(region.y),
                                                'width': int(region.w), 'height': int(region.h)}))[:, :, :3]
            assert np.array_equal(image, state['baseline']), 'Overlay entrou na captura ou ocultou o original do OCR.'
            assert window.timings['ocr_calls'] == 1, 'O overlay provocou nova inferência OCR.'
            assert not window.translation.thread, 'O teste nunca deve chamar a API.'
            assert any(o.isVisible() and o.last_overflow == 0 for o in window.overlays)
            if args.overlay_preview and state['case'] == 0:
                window.overlays[0].grab().save(args.overlay_preview)
            print('Overlay real visível, caixas físicas corretas, pixels originais intactos e OCR reutilizado.', flush=True)
            window.pause()
            assert not window.overlays
            state['case'] += 1
            if state['case'] == len(CASES):
                finish(True, 'PASS: cinco idiomas, troca de modelo, sobreposição real e exclusão MSS. Traduções apenas de teste visual; nenhuma API chamada.')
            else:
                begin_case()

    def guarded_check():
        try: check()
        except Exception as exc: finish(False, f'FAIL: {type(exc).__name__}: {exc}')

    timer = QTimer()
    timer.timeout.connect(guarded_check)
    timer.start(100)
    probe.completed.connect(after_probe)
    QTimer.singleShot(350, probe.start)
    app.exec()
    temporary.cleanup()
    return 0 if state['result'] else 1


if __name__ == '__main__':
    sys.exit(main())
