"""Captura, PaddleOCR, coordenadas e mudanças REAIS da única região selecionada."""
import argparse
import ctypes
import os
import json
from ctypes import wintypes
import sys
import tempfile
from pathlib import Path
import time
from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from gamelens.core import Rect
from gamelens.mvp import MVPOptions
from gamelens.ocr import OCR_LANGUAGES
from gamelens.ollama_translation import LOCAL_MODELS, OLLAMA_MODEL
from gamelens.mvp_ui import MVPWindow, configure_logging, cursor_pixels
from gamelens.mvp_demo import JapaneseSample, SAMPLES
from gamelens.win32 import enable_dpi, position, user32


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--monitor',type=int,default=1)
    parser.add_argument('--preview',help='Salvar explicitamente uma prévia da própria interface de teste.')
    parser.add_argument('--select',action='store_true',help='Testar arrasto real do seletor, movendo/restaurando o cursor brevemente.')
    parser.add_argument('--selection-only', action='store_true', help='Verificar a prévia imediata da seleção, sem esperar o resultado OCR.')
    parser.add_argument('--resource-mode', choices=('normal', 'balanced', 'video'), default='normal')
    parser.add_argument('--interval-ms', type=int, default=1000)
    parser.add_argument('--stable-ms', type=int, default=300)
    parser.add_argument('--ocr-language', choices=OCR_LANGUAGES, default='japan')
    parser.add_argument('--ocr-scale', type=int, default=100)
    parser.add_argument('--confidence', type=int, default=65)
    parser.add_argument('--model', choices=LOCAL_MODELS, default=OLLAMA_MODEL)
    parser.add_argument('--phrase', help='Testar somente esta frase desenhada na janela de demonstração, sem usar um print do jogo.')
    providers = parser.add_mutually_exclusive_group()
    providers.add_argument('--translate',action='store_true',help='Usar a OpenAI real; exige OPENAI_API_KEY e consome API.')
    providers.add_argument('--local',action='store_true',help='Usar Ollama/modelo local reais, sem chave nem API paga.')
    providers.add_argument('--google',action='store_true',help='Enviar somente as frases de teste ao Google Tradutor pela internet.')
    providers.add_argument('--argos',action='store_true',help='Usar Argos e modelos locais reais, com rede bloqueada no processo.')
    args = parser.parse_args()
    if not 0 <= args.confidence <= 100:
        parser.error('--confidence precisa estar entre 0 e 100.')
    if args.phrase:
        SAMPLES['Japonês'] = ('japan', [args.phrase], [])
    if args.argos:
        def offline(event, details):
            if event == 'socket.connect':
                raise RuntimeError('Teste Argos: conexão de rede inesperada.')
        sys.addaudithook(offline)
    if args.translate and not os.environ.get('OPENAI_API_KEY','').strip():
        parser.error('--translate exige OPENAI_API_KEY. Nenhuma tradução simulada será usada.')
    enable_dpi()
    configure_logging()
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    temporary_settings = tempfile.TemporaryDirectory()
    settings_path = Path(temporary_settings.name)/'settings.json'
    # Smoke OCR não consome API mesmo quando há chave real no ambiente.
    enabled = args.translate or args.local or args.google or args.argos
    MVPOptions(translation_enabled=enabled, translation_backend='argos' if args.argos else 'openai' if args.translate else 'google' if args.google else 'ollama', resource_mode=args.resource_mode,
               interval_ms=args.interval_ms, stable_ms=args.stable_ms,
               confidence_percent=args.confidence, ollama_model=args.model,
               ocr_language=args.ocr_language, ocr_scale_percent=args.ocr_scale).validate().save(settings_path)
    window = MVPWindow(settings_path=settings_path)
    source = JapaneseSample()
    source.setWindowFlags(source.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    source.show()
    import mss
    with mss.MSS() as capture:
        monitor = capture.monitors[args.monitor]
    position(source.winId(),Rect(monitor['left']+30,monitor['top']+60,1000,380))
    state = {'phase':0,'result':None,'ticks':0,'deadline':time.monotonic()+(240 if args.local else 120 if args.google or args.argos else 90)}
    def first_capture(generation, region, image):
        if 'selection_started' in state and 'selection_preview_ms' not in state and window.session.current(generation):
            assert window.preview.image is not None and window.preview.region == region
            state['selection_preview_ms'] = (time.perf_counter()-state['selection_started'])*1000
            print(f"Seleção até prévia da captura: {state['selection_preview_ms']:.2f} ms", flush=True)
            if args.selection_only:
                assert window.last_observation is None
                finish(True, 'Seleção passou: coordenadas e captura visíveis antes do resultado OCR.')
    window.session.captured.connect(first_capture)
    def finish(ok,message):
        if state['result'] is not None:
            return
        state['result'] = ok
        if not ok:
            print(f"phase={state['phase']} rows={window.table.rowCount()} region={window.region} timings={window.timings}",flush=True)
            if args.preview:
                window.grab().save(args.preview)
        print(message,flush=True)
        window.close()
        source.close()
        app.quit()
    def select():
        client, origin = wintypes.RECT(),wintypes.POINT(0,0)
        user32.GetClientRect.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        user32.ClientToScreen.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.POINT)]
        user32.GetClientRect(int(source.winId()),ctypes.byref(client))
        user32.ClientToScreen(int(source.winId()),ctypes.byref(origin))
        # O recorte deixa de fora botões/bordas: a imagem fica realmente estática entre frases.
        region = Rect(origin.x+15,origin.y+90,client.right-30,190)
        if not args.select:
            state['selection_started'] = time.perf_counter()
            window.selected(region)
            return
        previous = cursor_pixels()
        window.select_area()
        panel = next(p for p in window.selection.panels if p.monitor.contains(region.x,region.y))
        user32.SetCursorPos.argtypes = [ctypes.c_int,ctypes.c_int]
        try:
            for event_type, x, y, buttons in [(QMouseEvent.Type.MouseButtonPress,region.x,region.y,Qt.MouseButton.LeftButton),(QMouseEvent.Type.MouseButtonRelease,region.x+region.w,region.y+region.h,Qt.MouseButton.NoButton)]:
                assert user32.SetCursorPos(int(x),int(y))
                point = QPointF((x-panel.monitor.x)/panel.devicePixelRatioF(),(y-panel.monitor.y)/panel.devicePixelRatioF())
                event = QMouseEvent(event_type,point,point,Qt.MouseButton.LeftButton,buttons,Qt.KeyboardModifier.NoModifier)
                if event_type == QMouseEvent.Type.MouseButtonRelease:
                    state['selection_started'] = time.perf_counter()
                app.sendEvent(panel,event)
            assert window.region == region and window.selection is None
        finally:
            user32.SetCursorPos(*previous)
    def check():
        state['ticks'] += 1
        if time.monotonic() > state['deadline']:
            finish(False,'Timeout do teste MVP.')
            return
        if window.status_label.text().startswith('Erro:'):
            finish(False,window.status_label.text())
            return
        text = '\n'.join(window.table.item(r,1).text() for r in range(window.table.rowCount()))
        translated = not enabled or (bool(window.translation.blocks) and all(b.translation for b in window.translation.blocks))
        if enabled and any(b.error for b in window.translation.blocks):
            finish(False,window.translation.notice)
            return
        if args.phrase:
            if ''.join(args.phrase.split()) in ''.join(text.split()) and translated:
                if enabled:
                    assert window.overlays and all(o.isVisible() and o.last_overflow == 0 for o in window.overlays)
                    image = window.overlays[0].grab().toImage()
                    assert any(image.pixelColor(x,y).alpha() for y in range(0,image.height(),4) for x in range(0,image.width(),4))
                print(json.dumps({'original': text, 'translations': [b.translation for b in window.translation.blocks],
                                  'timings': window.timings, 'translation_ms': window.translation.translation_ms}, ensure_ascii=False), flush=True)
                finish(True, 'Frase passou: captura e OCR reais, tradução e sobreposição visível.' if enabled else 'Frase passou: captura e OCR reais, tradução OFF.')
            return
        if state['phase'] == 0 and 'こんにちは' in text and window.timings.get('skipped',0) >= 3 and translated:
            assert window.timings['ocr_calls'] == 1
            assert window.preview.image.width() == window.region.w
            for row in range(window.table.rowCount()):
                local = list(map(int,window.table.item(row,3).text().split(',')))
                desktop = list(map(int,window.table.item(row,4).text().split(',')))
                assert desktop[0] == local[0]+window.region.x and desktop[1] == local[1]+window.region.y
            source.advance()
            state['phase'] = 1
        elif state['phase'] == 1 and 'この剣' in text and translated:
            source.toggle_text()
            state['phase'] = 2
        elif state['phase'] == 2 and window.table.rowCount() == 0 and window.timings.get('ocr_calls',0) >= 3:
            window.pause()
            state['captures'] = window.timings['captures']
            state['resume_at'] = time.monotonic()+.6
            state['phase'] = 3
        elif state['phase'] == 3 and time.monotonic() >= state['resume_at']:
            assert window.timings['captures'] == state['captures']
            source.toggle_text()
            window.start()
            state['phase'] = 4
        elif state['phase'] == 4 and 'この剣' in text and translated:
            assert state['ticks'] >= 10
            source.scenario(2)
            state['phase'] = 5
        elif state['phase'] == 5 and source.step == 6 and 'こんにちは' in text and translated:
            source.scenario(3)
            state['phase'] = 6
        elif state['phase'] == 6 and 'セーブ' in text and 'ロード' in text and window.table.rowCount() >= 3 and translated:
            assert len({b.id for b in window.translation.blocks}) == window.table.rowCount()
            assert all(not b.context for b in window.translation.blocks), 'Menu herdou contexto do diálogo anterior.'
            source.index = 0
            source.scenario(0)
            state['phase'] = 7
        elif state['phase'] == 7 and 'こんにちは、旅人' in text and translated:
            if enabled:
                assert all(b.status == 'Cache' for b in window.translation.blocks)
                assert window.overlays and all(o.isVisible() and o.last_overflow == 0 for o in window.overlays), 'Tradução não desenhada no overlay.'
                if args.preview:
                    image = window.overlays[0].grab().toImage()
                    assert any(image.pixelColor(x, y).alpha() for y in range(0, image.height(), 4) for x in range(0, image.width(), 4)), 'Overlay sem pixels desenhados.'
                    image.save(str(Path(args.preview).with_name('overlay-light-smoke.png')))
            if args.preview:
                window.grab().save(args.preview)
            window.stop()
            assert window.preview.image is None and window.table.rowCount() == 0
            forbidden = ('gamelens.engine','gamelens.ui')
            assert not any(name in sys.modules for name in forbidden)
            if not enabled:
                assert window.translation.thread is None
            assert not window.overlays
            assert 'selection_preview_ms' in state
            finish(True,'MVP passou: captura/OCR reais, caixas e confiança, pixels iguais, troca/remoção, texto letra por letra, menus simultâneos, repetição, Pause/Start/Stop. '+('Argos real offline e cache passaram.' if args.argos else 'Google Tradutor real e cache passaram.' if args.google else 'Ollama local real e cache passaram.' if args.local else 'OpenAI real e cache passaram.' if args.translate else 'Tradução OFF: nenhuma chamada API.'))
    timer = QTimer()
    def guarded_check():
        try:
            check()
        except Exception as exc:
            finish(False,f'Falha do teste: {type(exc).__name__}: {exc}')
    timer.timeout.connect(guarded_check)
    timer.start(100)
    QTimer.singleShot(350,select)
    app.exec()
    temporary_settings.cleanup()
    return 0 if state['result'] else 1


if __name__ == '__main__':
    sys.exit(main())
