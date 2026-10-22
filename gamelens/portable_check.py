"""Smoke test do executável, sem captura de tela, API paga ou rede externa."""
import json
from pathlib import Path
import tempfile
import traceback
import time
from unittest.mock import patch


def run(output):
    from .paths import FROZEN, RESOURCE_ROOT, DATA_ROOT
    report = {'ok': False, 'frozen': FROZEN, 'languages': []}
    try:
        import numpy as np
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QLibraryInfo
        from PySide6.QtGui import QIcon
        from .mvp_ui import MVPWindow
        from .ocr import LocalOCR, OCR_LANGUAGES
        from .core import Rect
        app = QApplication.instance() or QApplication([])
        assert not QIcon(str(RESOURCE_ROOT / 'assets' / 'yomilens.ico')).isNull()
        if FROZEN:
            assert (Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / 'platforms' / 'qwindows.dll').is_file()
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=DATA_ROOT) as temporary:
            window = MVPWindow(settings_path=Path(temporary) / 'settings.json')
            window.show()
            app.processEvents()
            window.close()
        image = np.full((64, 256, 3), 255, dtype=np.uint8)
        with patch('socket.socket.connect', side_effect=RuntimeError('Rede recusada no smoke test')):
            for language in OCR_LANGUAGES:
                ocr = LocalOCR(language)
                ocr.recognize(image, Rect(0, 0, 256, 64))
                if ocr.game is None:
                    next(iter(ocr.recognizer.predict(image)))
                report['languages'].append(language)
                del ocr
        report['ok'] = True
        if FROZEN:
            from .portable_ollama import start, stop
            from .ollama_translation import OLLAMA_MODEL, OllamaProvider, translation_prompt
            report['translation_model'] = OLLAMA_MODEL
            report['translation_runtime'] = 'cpu'
            provider = OllamaProvider()
            try:
                process = start()
                deadline = time.monotonic() + 60
                while True:
                    try:
                        provider.post('/api/show', {'model': OLLAMA_MODEL})
                        break
                    except Exception:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            raise
                        time.sleep(.25)
                report['translation_sources'] = []
                for source, text in (('ja', 'こんにちは'), ('en', 'Hello')):
                    reply = provider.post('/api/chat', {
                        'model': OLLAMA_MODEL, 'stream': False, 'think': False,
                        'messages': [{'role': 'user', 'content': translation_prompt(text, source)}],
                        'options': {'num_gpu': 0, 'num_ctx': 1024, 'num_predict': 32, 'num_thread': 2},
                        'keep_alive': 0})
                    assert reply.get('message', {}).get('content', '').strip()
                    report['translation_sources'].append(source)
            finally:
                stop()
    except Exception:
        report['ok'] = False
        report['error'] = traceback.format_exc()
    Path(output).write_text(json.dumps(report, indent=2), encoding='utf-8')
    return 0 if report['ok'] else 1
