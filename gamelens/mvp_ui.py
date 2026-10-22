"""Seleção única, inspeção OCR e tradução sobre as caixas originais."""
import ctypes
from dataclasses import replace
from ctypes import wintypes
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
import os
import subprocess
from PySide6.QtCore import Qt, QObject, Signal, QPointF, QRectF, QTimer
from PySide6.QtGui import QPainter, QColor, QImage, QPen, QIcon, QCursor
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QDialog, QDialogButtonBox, QFormLayout, QSpinBox, QDoubleSpinBox, QMessageBox, QLineEdit, QCheckBox, QComboBox, QGroupBox, QScrollArea)
from .core import Rect
from .mvp import OCRSession, MVPOptions, RESOURCE_MODES, between
from .mvp_translation import TranslationSession
from .usage import MODEL_PRICES, prices
from .ollama_translation import LOCAL_MODELS, SOURCE_LANGUAGES
from .ocr import OCR_LANGUAGES
from .overlay import Overlay
from .win32 import enable_dpi, position, exclude, user32
from .paths import FROZEN, RESOURCE_ROOT, data_path


def start_local_service():
    """O atalho abre o painel direto; prepara Ollama sem bloquear a janela."""
    script = RESOURCE_ROOT/'iniciar-ollama-local.ps1'
    try:
        result = subprocess.run([str(Path(os.environ['SystemRoot'])/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'),
                                 '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                                creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=30)
        if result.returncode:
            logging.getLogger('gamelens.mvp').warning('Ollama local não iniciou; use Testar tradução para diagnóstico.')
    except (OSError, subprocess.TimeoutExpired):
        logging.getLogger('gamelens.mvp').warning('Ollama local não iniciou; use Testar tradução para diagnóstico.')


def cursor_pixels():
    point = wintypes.POINT()
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    if not user32.GetCursorPos(ctypes.byref(point)):
        raise ctypes.WinError(ctypes.get_last_error())
    return point.x, point.y


class SelectionPanel(QWidget):
    def __init__(self, controller, monitor):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.controller, self.monitor = controller, monitor
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setWindowTitle('YomiLens — Selecionar área')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(10, 20, 30, 55))
        p.setPen(QColor('white'))
        p.drawText(20, 30, 'Arraste uma área para reconhecer e traduzir. Esc cancela.')
        if self.controller.anchor is not None:
            rect = between(self.controller.anchor, self.controller.pointer).local(self.monitor, self.devicePixelRatioF())
            p.setPen(QPen(QColor('#38d9a9'), 2))
            p.drawRect(QRectF(rect.x, rect.y, rect.w, rect.h))

    def event_pixels(self, event):
        point, scale = event.position(), self.devicePixelRatioF()
        return (round(self.monitor.x + point.x() * scale),
                round(self.monitor.y + point.y() * scale))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.controller.anchor = self.controller.pointer = self.event_pixels(event)
            self.controller.repaint()

    def mouseMoveEvent(self, event):
        if self.controller.anchor is not None:
            self.controller.pointer = self.event_pixels(event)
            self.controller.repaint()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.controller.anchor is not None:
            rect = between(self.controller.anchor, self.event_pixels(event))
            if rect.w < 8 or rect.h < 8:
                self.controller.anchor = None
                self.controller.repaint()
            else:
                self.controller.finish(rect)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.controller.finish(None)


class AreaSelection(QObject):
    completed = Signal(object)

    def __init__(self):
        super().__init__()
        import mss
        self.anchor = self.pointer = None
        with mss.MSS() as capture:
            monitors = [Rect(m['left'], m['top'], m['width'], m['height']) for m in capture.monitors[1:]]
        # Uma janela por monitor evita misturar DPI; o resultado continua sendo um único retângulo.
        self.panels = []
        try:
            if not monitors:
                raise RuntimeError('Nenhum monitor disponível para seleção.')
            for monitor in monitors:
                panel = SelectionPanel(self, monitor)
                self.panels.append(panel)
                panel.show()
                position(panel.winId(), monitor)
            screen = QApplication.screenAt(QCursor.pos())
            panel = next((p for p in self.panels if p.screen() == screen), self.panels[0])
            panel.raise_()
            panel.activateWindow()
            panel.setFocus()
        except Exception:
            for panel in self.panels:
                panel.close()
                panel.deleteLater()
            raise

    def repaint(self):
        for panel in self.panels:
            panel.update()

    def finish(self, rect):
        for panel in self.panels:
            panel.close()
            panel.deleteLater()
        self.completed.emit(rect)


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.image = None
        self.detections = []
        self.region = None
        self.setMinimumSize(320, 180)

    def set_observation(self, region, observation):
        self.set_capture(region, observation.image)
        self.detections = observation.detections

    def set_capture(self, region, image):
        # MSS fornece BGR; QImage.copy() mantém os dados válidos após a entrega do worker.
        self.image = QImage(image.data, image.shape[1], image.shape[0], image.strides[0], QImage.Format.Format_BGR888).copy()
        self.region, self.detections = region, []
        self.update()

    def clear(self):
        self.image = None
        self.detections = []
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#161b22'))
        if self.image is None:
            p.setPen(QColor('#ffffff'))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Selecione uma área para visualizar a captura e as caixas OCR.')
            return
        scale = min(self.width()/self.image.width(), self.height()/self.image.height())
        dx, dy = (self.width()-self.image.width()*scale)/2, (self.height()-self.image.height()*scale)/2
        p.translate(dx, dy)
        p.scale(scale, scale)
        p.drawImage(QPointF(0, 0), self.image)
        p.setPen(QPen(QColor('#38d9a9'), 2/scale))
        for index, d in enumerate(self.detections, 1):
            r = d.rect.local(self.region)
            p.drawRect(QRectF(r.x, r.y, r.w, r.h))
            p.drawText(QPointF(r.x+3, r.y+15), str(index))


class SettingsDialog(QDialog):
    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.capture_region = options.capture_region
        self.setWindowTitle('Configurações do YomiLens')
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        form = QFormLayout(body)
        scroll.setWidget(body)
        layout.addWidget(scroll)
        self.resize(550, 620)
        self.backend = QComboBox()
        if not FROZEN:
            self.backend.addItem('Argos — offline, inglês/japonês → português brasileiro', 'argos')
        self.backend.addItem('Google Tradutor — internet, sem modelo local', 'google')
        self.backend.addItem('Ollama local — sem API paga', 'ollama')
        self.backend.addItem('OpenAI — API paga, seleção explícita', 'openai')
        self.backend.setCurrentIndex(self.backend.findData(options.provider))
        form.addRow('Provedor de tradução', self.backend)
        self.online_note = QLabel('Envia somente os textos reconhecidos ao Google Tradutor; as imagens ficam no PC.\nSem chave de API. Integração web experimental, sujeita a limites e indisponibilidade.')
        self.online_note.setWordWrap(True)
        form.addRow(self.online_note)
        self.argos_note = QLabel('Inglês → português brasileiro direto na CPU, sem usar memória da GPU.\nJaponês passa pelo inglês e pode perder nuances. A primeira tradução carrega os modelos locais.')
        self.argos_note.setWordWrap(True)
        form.addRow(self.argos_note)
        self.local_model = QComboBox()
        for model, label in LOCAL_MODELS.items():
            self.local_model.addItem(label, model)
        self.local_model.setCurrentIndex(self.local_model.findData(options.ollama_model))
        form.addRow('Modelo local', self.local_model)
        form.addRow(QLabel(('Ollama incluído: 127.0.0.1:11435.' if FROZEN else 'Somente 127.0.0.1:11434.') + ' Tamanho do download não limita VRAM.'))
        self.source = QComboBox()
        for code, (label, _) in SOURCE_LANGUAGES.items():
            self.source.addItem(label, code)
        self.source.setCurrentIndex(self.source.findData(options.source_language))
        form.addRow('Origem da tradução local', self.source)
        self.resource_mode = QComboBox()
        for mode, label in RESOURCE_MODES.items():
            self.resource_mode.addItem(label, mode)
        self.resource_mode.setCurrentIndex(self.resource_mode.findData(options.resource_mode))
        form.addRow('Desempenho', self.resource_mode)
        resource_note = QLabel('Equilibrado reduz CPU e frequência do OCR. Somente no Ollama: também limita a GPU; Priorizar vídeo traduz na CPU. Google Tradutor não carrega modelo de tradução no PC.')
        resource_note.setWordWrap(True)
        form.addRow(resource_note)
        self.interval = QSpinBox()
        self.interval.setRange(100, 5000)
        self.interval.setSingleStep(50)
        self.interval.setSuffix(' ms')
        self.interval.setValue(options.interval_ms)
        form.addRow('Intervalo entre leituras', self.interval)
        form.addRow(QLabel('Menor: atualiza mais rápido e usa mais CPU.\nMaior: economiza recursos. O tempo do OCR é somado ao intervalo.'))
        self.confidence = QSpinBox()
        self.confidence.setRange(0, 100)
        self.confidence.setSuffix(' %')
        self.confidence.setValue(options.confidence_percent)
        form.addRow('Confiança mínima para exibir', self.confidence)
        form.addRow(QLabel('0% mostra todos os resultados para diagnóstico.\nValores maiores escondem leituras duvidosas; confiança alta não garante acerto.'))
        self.language = QComboBox()
        for code, (label, _) in OCR_LANGUAGES.items():
            self.language.addItem(label, code)
        self.language.setCurrentIndex(self.language.findData(options.ocr_language))
        form.addRow('Idioma / grupo do OCR', self.language)
        self.ocr_scale = QSpinBox()
        self.ocr_scale.setRange(25, 200)
        self.ocr_scale.setSuffix(' %')
        self.ocr_scale.setValue(options.ocr_scale_percent)
        form.addRow('Escala da imagem para OCR', self.ocr_scale)
        form.addRow(QLabel('Texto pixelado ampliado: experimente 50%. Texto pequeno: 100%.\nA prévia e a sobreposição mantêm o tamanho original.'))
        form.addRow(QLabel('Ollama usa a origem selecionada, sem detecção automática.\nPrepare o MeikiOCR antes de usar, conforme o README.\nGrupos Paddle ainda não instalados baixam modelos na primeira utilização.'))
        form.addRow('Idioma destino', QLabel('Português brasileiro (pt-BR)'))
        self.paid_group = QGroupBox('OpenAI opcional — API paga')
        paid = QFormLayout(self.paid_group)
        form.addRow(self.paid_group)
        self.model = QLineEdit(options.model)
        self.model.setMaxLength(200)
        paid.addRow('Modelo OpenAI', self.model)
        self.budget = QDoubleSpinBox()
        self.budget.setRange(0, 10000)
        self.budget.setDecimals(4)
        self.budget.setSingleStep(.10)
        self.budget.setPrefix('US$ ')
        self.budget.setValue(options.budget_usd)
        paid.addRow('Limite de custo nesta abertura', self.budget)
        self.rates = []
        for label, value in zip(('Entrada / 1M tokens (USD)', 'Entrada em cache / 1M (USD)', 'Saída / 1M tokens (USD)'),
                                (options.input_price, options.cached_input_price, options.output_price)):
            rate = QDoubleSpinBox()
            rate.setRange(0, 10000)
            rate.setDecimals(6)
            rate.setValue(value if options.price_model == options.model else 0)
            self.rates.append(rate)
            paid.addRow(label, rate)
        self.model.textChanged.connect(self.model_prices)
        note = QLabel('Tarifas Standard de gpt-4.1-mini: OpenAI Docs, 06/10/2026.\nAo trocar de modelo, confira e preencha as tarifas correspondentes.\nLimite zero bloqueia a API. Uma chamada em voo pode ultrapassá-lo.\nContadores zeram ao fechar; Pause/Stop/ON/OFF não zeram.')
        note.setWordWrap(True)
        paid.addRow(note)
        paid.addRow(QLabel('Chave: variável OPENAI_API_KEY.\nSomente este provedor exige chave e pode gerar cobrança.'))
        self.backend.currentIndexChanged.connect(self.provider_changed)
        self.provider_changed()
        self.stable = QSpinBox()
        self.stable.setRange(100, 1500)
        self.stable.setSingleStep(50)
        self.stable.setSuffix(' ms')
        self.stable.setValue(options.stable_ms)
        form.addRow('Intervalo de estabilização', self.stable)
        form.addRow(QLabel('Estabilização limitada a 1500 ms. A espera pelo provedor é separada.'))
        self.enabled = QCheckBox('Tradução ON')
        self.enabled.setChecked(options.translation_enabled)
        form.addRow('Tradução', self.enabled)
        self.overlay = QCheckBox('Mostrar por cima do texto original')
        self.overlay.setChecked(options.overlay_enabled)
        form.addRow('Sobreposição', self.overlay)
        form.addRow(QLabel('Ollama: instale e baixe o modelo conforme o README.\nSem fallback: falhas locais nunca acionam OpenAI.'))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.RestoreDefaults)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText('Salvar')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).setText('Restaurar padrão')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self.restore_defaults)
        layout.addWidget(buttons)

    def provider_changed(self):
        paid = self.backend.currentData() == 'openai'
        local = self.backend.currentData() == 'ollama'
        argos = self.backend.currentData() == 'argos'
        source = self.source.currentData()
        self.source.clear()
        for code, (label, _) in SOURCE_LANGUAGES.items():
            if not argos or code in ('ja', 'en'):
                self.source.addItem(label, code)
        self.source.setCurrentIndex(max(0, self.source.findData(source)))
        self.paid_group.setVisible(paid)
        self.online_note.setVisible(self.backend.currentData() == 'google')
        self.argos_note.setVisible(argos)
        self.source.setEnabled(local or argos)
        self.local_model.setEnabled(local)

    def restore_defaults(self):
        defaults = MVPOptions()
        self.capture_region = defaults.capture_region
        self.interval.setValue(defaults.interval_ms)
        self.resource_mode.setCurrentIndex(self.resource_mode.findData(defaults.resource_mode))
        self.confidence.setValue(defaults.confidence_percent)
        self.model.setText(defaults.model)
        self.stable.setValue(defaults.stable_ms)
        self.enabled.setChecked(defaults.translation_enabled)
        self.language.setCurrentIndex(self.language.findData(defaults.ocr_language))
        self.ocr_scale.setValue(defaults.ocr_scale_percent)
        self.overlay.setChecked(defaults.overlay_enabled)
        self.budget.setValue(defaults.budget_usd)
        self.model_prices(defaults.model)
        self.backend.setCurrentIndex(self.backend.findData(defaults.provider))
        self.source.setCurrentIndex(self.source.findData(defaults.source_language))
        self.local_model.setCurrentIndex(self.local_model.findData(defaults.ollama_model))

    def model_prices(self, model):
        for widget, value in zip(self.rates, MODEL_PRICES.get(model.strip(), (0, 0, 0))):
            widget.setValue(value)

    def options(self):
        return MVPOptions(self.interval.value(), self.confidence.value(), self.enabled.isChecked(),
                          self.model.text().strip(), self.stable.value(),
                          self.language.currentData(), self.overlay.isChecked(), self.budget.value(),
                          self.model.text().strip(), *(widget.value() for widget in self.rates),
                          self.backend.currentData(), self.source.currentData(), self.local_model.currentData(),
                          resource_mode=self.resource_mode.currentData(),
                          ocr_scale_percent=self.ocr_scale.value(), capture_region=self.capture_region).validate()


class MVPWindow(QMainWindow):
    closed = Signal()

    def __init__(self, session=None, settings_path=None, provider=None):
        super().__init__()
        self.setWindowTitle('YomiLens — Tradução de jogos → Português brasileiro')
        self.resize(1280, 800)
        self.region = None
        self.selection = None
        self.session = session or OCRSession()
        self.settings_path = Path(settings_path) if settings_path is not None else data_path('mvp-settings.json')
        configuration_error = ''
        try:
            self.options = MVPOptions.load(self.settings_path)
        except (ValueError, TypeError, OSError):
            self.options = MVPOptions()
            configuration_error = 'Configuração inválida ou inacessível. Usando valores padrão; abra Configurações para corrigir.'
        self.session.interval = self.options.interval_ms/1000
        if self.options.capture_region is not None:
            self.region = Rect(*self.options.capture_region)
        self.session.set_language(self.options.ocr_language, self.options.resource_mode, self.options.ocr_scale_percent)
        self.translation = TranslationSession(self.options, provider, self)
        self.overlays = []
        self.overlay_error = ''
        self.last_observation = None
        self.signature = None
        self.timings = {}
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.addWidget(QLabel('OCR multilíngue local • Uma única região • Tradução pt-BR sobre o original'))
        buttons = QHBoxLayout()
        self.select_button = QPushButton('Selecionar área')
        self.start_button = QPushButton('Start')
        self.pause_button = QPushButton('Pause')
        self.stop_button = QPushButton('Stop')
        self.settings_button = QPushButton('Configurações')
        self.translation_button = QPushButton()
        self.translation_button.setCheckable(True)
        self.overlay_button = QPushButton()
        self.overlay_button.setCheckable(True)
        for button, callback in [(self.select_button,self.select_area),(self.start_button,self.start),(self.pause_button,self.pause),(self.stop_button,self.stop),(self.settings_button,self.configure)]:
            buttons.addWidget(button)
            button.clicked.connect(callback)
        layout.addLayout(buttons)
        buttons.addWidget(self.translation_button)
        self.translation_button.clicked.connect(self.toggle_translation)
        buttons.addWidget(self.overlay_button)
        self.overlay_button.clicked.connect(self.toggle_overlay)
        self.screenshot_button = QPushButton('Copiar print traduzido')
        self.screenshot_button.setToolTip('Copia a última imagem reconhecida com a tradução visível. Cole com Ctrl+V.')
        self.screenshot_button.clicked.connect(self.copy_screenshot)
        buttons.addWidget(self.screenshot_button)
        self.options_label = QLabel()
        layout.addWidget(self.options_label)
        self.update_options_label()
        diagnostic = QGroupBox('Diagnóstico da tradução')
        diagnostic_layout = QVBoxLayout(diagnostic)
        self.diagnostic_label = QLabel()
        self.diagnostic_label.setWordWrap(True)
        diagnostic_layout.addWidget(self.diagnostic_label)
        test_row = QHBoxLayout()
        self.test_translation_button = QPushButton('Testar tradução')
        self.test_translation_button.clicked.connect(self.translation.test_translation)
        test_row.addWidget(self.test_translation_button)
        self.test_warning_label = QLabel()
        self.test_warning_label.setWordWrap(True)
        test_row.addWidget(self.test_warning_label, 1)
        diagnostic_layout.addLayout(test_row)
        self.test_result_label = QLabel()
        self.test_result_label.setWordWrap(True)
        self.test_result_label.setTextFormat(Qt.TextFormat.PlainText)
        self.test_result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        diagnostic_layout.addWidget(self.test_result_label)
        self.usage_label = QLabel()
        self.usage_label.setWordWrap(True)
        self.usage_label.setTextFormat(Qt.TextFormat.PlainText)
        diagnostic_layout.addWidget(self.usage_label)
        layout.addWidget(diagnostic)
        self.render_diagnostics()
        self.region_label = QLabel('Área: nenhuma. Selecione um retângulo sobre a tela.')
        if self.region is not None:
            self.region_label.setText(f'Última área: x={self.region.x}, y={self.region.y}, largura={self.region.w}, altura={self.region.h} px. Start retoma; Selecionar área muda o recorte.')
        layout.addWidget(self.region_label)
        self.preview = Preview()
        layout.addWidget(self.preview, 2)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['#', 'Texto original', 'Confiança OCR', 'Caixa no recorte (x, y, w, h)', 'Caixa no desktop (x, y, w, h)', 'Tradução pt-BR', 'Status', 'ID'])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 35)
        self.table.setColumnWidth(2, 85)
        self.table.setColumnWidth(3, 170)
        self.table.setColumnWidth(4, 170)
        self.table.setColumnWidth(6, 180)
        self.table.setColumnWidth(7, 85)
        layout.addWidget(self.table, 1)
        self.status_label = QLabel('Parado. Start retoma a última área.' if self.region is not None else
                                  'Parado. Selecione uma área; a seleção inicia o acompanhamento.')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.translation_label = QLabel(self.translation.notice)
        self.translation_label.setWordWrap(True)
        layout.addWidget(self.translation_label)
        self.overlay_label = QLabel('Sobreposição pronta. A tradução aparece nas caixas do texto original.')
        self.overlay_label.setWordWrap(True)
        layout.addWidget(self.overlay_label)
        self.metrics_label = QLabel('Captura: — | OCR: — | Chamadas OCR: 0 | Imagens iguais ignoradas: 0')
        layout.addWidget(self.metrics_label)
        self.translation_metrics_label = QLabel('Tradução: — | Total: —')
        layout.addWidget(self.translation_metrics_label)
        self.session.captured.connect(self.on_captured)
        self.session.observed.connect(self.on_observed)
        self.session.metrics.connect(self.on_metrics)
        self.session.status.connect(self.on_status)
        self.session.failed.connect(self.on_failure)
        self.translation.changed.connect(self.render_blocks)
        self.update_buttons()
        self.show()
        if configuration_error:
            self.status_label.setText(configuration_error)
        try:
            exclude(self.winId())
        except OSError:
            self.status_label.setText('Mova o painel para fora da área selecionada: este Windows não permitiu excluir o painel da captura.')

    def copy_screenshot(self):
        overlays = [overlay for overlay in self.overlays if overlay.isVisible()]
        if self.preview.image is None or not overlays:
            self.status_label.setText('Espere a tradução aparecer sobre o jogo antes de copiar o print.')
            return
        image = self.preview.image.convertToFormat(QImage.Format.Format_ARGB32)
        painter = QPainter(image)
        try:
            for overlay in overlays:
                rect = overlay.monitor.local(self.preview.region)
                # O destino usa pixels físicos; grab() pode vir de um monitor com outro DPI.
                painter.drawImage(QRectF(rect.x, rect.y, rect.w, rect.h), overlay.grab().toImage())
        finally:
            painter.end()
        QApplication.clipboard().setImage(image)
        self.status_label.setText('Print traduzido copiado! Cole com Ctrl+V.')

    def update_buttons(self):
        running = self.session.state == 'running'
        self.start_button.setEnabled(self.region is not None and not running and self.selection is None)
        self.pause_button.setEnabled(running)
        self.stop_button.setEnabled(self.session.state != 'stopped' or self.table.rowCount() > 0)

    def update_options_label(self):
        provider = 'Argos offline' if self.options.provider == 'argos' else 'Google Tradutor pela internet' if self.options.provider == 'google' else f'{self.options.provider} • Modelo: {self.options.translation_model}'
        self.options_label.setText(f'OCR: {OCR_LANGUAGES[self.options.ocr_language][0]} • Intervalo: {self.options.interval_ms} ms • Confiança: {self.options.confidence_percent}% • Estabilização: {self.options.stable_ms} ms • Provedor: {provider}')
        self.options_label.setWordWrap(True)
        self.options_label.setText(self.options_label.text() + ' • Desempenho: ' + RESOURCE_MODES[self.options.resource_mode])
        self.translation_button.setChecked(self.options.translation_enabled)
        self.translation_button.setText('Tradução: ON' if self.options.translation_enabled else 'Tradução: OFF')
        self.overlay_button.setChecked(self.options.overlay_enabled)
        self.overlay_button.setText('Sobreposição: ON' if self.options.overlay_enabled else 'Sobreposição: OFF')
        self.options_label.setToolTip('OCR: '+OCR_LANGUAGES[self.options.ocr_language][0])

    def toggle_overlay(self):
        try:
            self.apply_options(replace(self.options, overlay_enabled=self.overlay_button.isChecked()))
        except (ValueError, OSError) as exc:
            self.update_options_label()
            QMessageBox.warning(self, 'Configurações', f'Não foi possível salvar: {exc}')

    def toggle_translation(self):
        try:
            self.apply_options(replace(self.options, translation_enabled=self.translation_button.isChecked()))
        except (ValueError, OSError) as exc:
            self.update_options_label()
            QMessageBox.warning(self, 'Configurações', f'Não foi possível salvar: {exc}')

    def apply_options(self, options):
        options.save(self.settings_path)
        language_changed = (options.ocr_language, options.resource_mode, options.ocr_scale_percent) != (self.options.ocr_language, self.options.resource_mode, self.options.ocr_scale_percent)
        self.options = options
        if language_changed:
            self.clear_results()
            self.session.set_language(options.ocr_language, options.resource_mode, options.ocr_scale_percent)
        self.translation.configure(options)
        with self.session.condition:
            self.session.interval = options.interval_ms/1000
            self.session.condition.notify_all()
        self.update_options_label()
        if self.last_observation is not None:
            self.display_observation(*self.last_observation)

    def configure(self):
        was_running = self.session.state == 'running'
        if was_running:
            self.pause()
        dialog = SettingsDialog(self.options, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.apply_options(dialog.options())
                self.status_label.setText('Configurações salvas. Serão lembradas na próxima abertura.')
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, 'Configurações', f'Não foi possível salvar as configurações: {exc}')
        if was_running:
            self.start()

    def select_area(self):
        if self.selection is not None:
            return
        self.pause()
        self.hide()
        try:
            self.selection = AreaSelection()
            self.selection.completed.connect(self.selected)
        except Exception as exc:
            self.selection = None
            self.show()
            logging.getLogger('gamelens.mvp').exception('SELECTION_ERROR')
            self.status_label.setText(f'Não foi possível selecionar a área: {exc}. Tente novamente.')
        self.update_buttons()

    def selected(self, rect):
        self.selection = None
        self.show()
        if rect is not None:
            self.session.stop()
            self.translation.set_running(False)
            self.region = rect
            self.clear_results()
            self.region_label.setText(f'Área física do desktop: x={rect.x}, y={rect.y}, largura={rect.w}, altura={rect.h} px')
            options = replace(self.options, capture_region=tuple(round(v) for v in (rect.x, rect.y, rect.w, rect.h)))
            try:
                options.save(self.settings_path)
                self.options = options
            except (ValueError, OSError):
                logger = logging.getLogger('gamelens.mvp')
                logger.warning('Não foi possível salvar a última área.')
            self.start()
        else:
            self.status_label.setText('Seleção cancelada. A área anterior foi preservada; Start retoma.')
        self.update_buttons()

    def start(self):
        if self.region is None:
            return
        try:
            self.session.start(self.region)
            self.translation.set_running(True)
            self.status_label.setText('Área selecionada. Iniciando captura + OCR...')
        except (ValueError, RuntimeError) as exc:
            self.status_label.setText(str(exc))
        self.update_buttons()

    def pause(self):
        self.session.pause()
        self.translation.set_running(False)
        self.status_label.setText('Pausado. Start retoma a mesma área; resultados preservados.')
        self.update_buttons()

    def stop(self):
        self.session.stop()
        self.translation.set_running(False)
        self.clear_results()
        self.status_label.setText('Parado. Resultados limpos; Start inicia novamente na mesma área.')
        self.update_buttons()

    def clear_results(self):
        self.last_observation = None
        self.signature = None
        self.timings = {}
        self.preview.clear()
        self.translation.clear()
        self.table.setRowCount(0)
        self.metrics_label.setText('Captura: — | OCR: — | Chamadas OCR: 0 | Imagens iguais ignoradas: 0')

    def on_captured(self, generation, region, image):
        if self.session.current(generation):
            self.preview.set_capture(region, image)

    def on_observed(self, generation, region, observation, timings):
        if not self.session.current(generation):
            return
        self.last_observation = (region, observation)
        self.display_observation(region, observation)

    def display_observation(self, region, observation):
        observation = replace(observation, detections=[d for d in observation.detections if d.confidence*100 >= self.options.confidence_percent])
        self.preview.set_observation(region, observation)
        self.translation.observe(observation.detections, self.timings)

    def render_blocks(self):
        self.render_diagnostics()
        self.render_overlay()
        self.translation_label.setText(self.translation.notice)
        self.translation_metrics_label.setText(f'Tradução: {self.translation.translation_ms:.2f} ms | Total: {self.translation.total_ms:.2f} ms (captura + OCR + espera + tradução)')
        blocks = self.translation.blocks
        self.preview.detections = [b.detection for b in blocks]
        self.preview.update()
        signature = tuple((b.id,b.revision,b.detection,b.translation,b.status,b.error) for b in blocks)
        if signature == self.signature:
            return
        self.signature = signature
        self.table.setRowCount(len(blocks))
        for row, block in enumerate(blocks):
            d = block.detection
            local = d.rect.local(self.preview.region)
            def coordinates(r):
                return ', '.join(str(round(v)) for v in (r.x,r.y,r.w,r.h))
            for col, value in enumerate([str(row+1),d.text,f'{d.confidence:.1%}',coordinates(local),coordinates(d.rect),block.translation,block.status,block.id[:8]]):
                item = QTableWidgetItem(value)
                item.setToolTip(block.error or f'Área: {self.translation.tracker.session}\nBloco: {block.id}\nRevisão: {block.revision}')
                self.table.setItem(row, col, item)
        self.table.resizeRowsToContents()

    def render_diagnostics(self):
        self.diagnostic_label.setTextFormat(Qt.TextFormat.PlainText)
        local = self.options.provider == 'ollama'
        online = self.options.provider == 'google'
        argos = self.options.provider == 'argos'
        if argos:
            availability = getattr(self.translation.provider, 'availability', 'Provedor de teste.')
            language = SOURCE_LANGUAGES[self.options.source][0]
            route = 'direto' if self.options.source == 'en' else 'via inglês'
            diagnostic = f'Argos offline • {language} → português brasileiro ({route})\n{availability}'
            self.test_warning_label.setText(f'Traduz uma frase em {language.lower()} neste PC.\nA primeira execução inclui o carregamento dos modelos.')
        elif online:
            availability = getattr(self.translation.provider, 'availability', 'Provedor de teste.')
            diagnostic = f'Google Tradutor • Origem automática → português brasileiro\n{availability}\nSomente textos são enviados ao Google; as imagens e o OCR ficam neste computador.'
            self.test_warning_label.setText('Envia uma frase japonesa ao Google e mostra a tradução.\nO serviço pode limitar ou bloquear pedidos.')
        elif local:
            availability = getattr(self.translation.provider, 'availability', 'Provedor de teste.')
            diagnostic = f'Ollama local • Modelo: {self.options.translation_model} • Origem: {SOURCE_LANGUAGES[self.options.source][0]} → pt-BR\n{availability}\nChave OpenAI não é necessária. Sem detecção automática e sem fallback pago.'
            test_language = 'inglês' if self.options.source == 'en' else 'japonês'
            self.test_warning_label.setText(f'Testa uma frase em {test_language} → pt-BR no Ollama local. Usa CPU/GPU, sem cobrança de API.\nTradução experimental; o modelo escolhido pode errar. Só inicia ao clicar; não baixa modelos.')
        else:
            key = 'Chave OpenAI detectada' if self.translation.key_detected else 'Chave OpenAI não detectada'
            diagnostic = f'{key} (somente presença da variável; não confirma autenticação).\nOpenAI selecionada explicitamente • Modelo: {self.options.model} • Origem automática → pt-BR'
            self.test_warning_label.setText('OpenAI selecionada: este teste japonês chama a API e pode gerar cobrança. Só inicia ao clicar.\nNovos pedidos e retentativas respeitam o limite de custo; o OCR continua funcionando.')
        busy = self.translation.active_batch is not None
        blocked = self.translation.request_blocked
        failure = blocked or (getattr(self.translation.provider, 'availability', '') if getattr(self.translation.provider, 'disabled', False) else '') or self.translation.warning
        active_count = sum(batch is not None for batch in (self.translation.active_batch, self.translation.extra_batch))
        state = f'Envios bloqueados: {failure}' if blocked or getattr(self.translation.provider, 'disabled', False) else (
            f'Em andamento: {active_count} pedido(s).' if busy else f'Falha na tradução: {failure}' if failure else 'Sem pedido em andamento.')
        self.diagnostic_label.setText(f'Estado atual: {state}\n{diagnostic}' + ('' if online or argos else f'\nÚltima tentativa: {self.translation.last_attempt}'))
        self.test_translation_button.setEnabled(not busy and not blocked)
        self.test_translation_button.setText('Teste bloqueado' if blocked else 'Aguarde o pedido atual' if busy else 'Testar tradução')
        self.test_translation_button.setToolTip('Aguarde a tentativa atual terminar.' if busy else blocked or 'Traduz uma frase de exemplo pelo mesmo provedor do jogo.')
        result = self.translation.test_result
        elapsed = '—' if result['elapsed'] is None else f"{result['elapsed']:.2f} ms (inclui retentativas, se houver)"
        if online or argos:
            name = 'Argos' if argos else 'Google Tradutor'
            if result['provider'] == self.options.provider and (not argos or result['source'] == self.options.source):
                elapsed = '—' if result['elapsed'] is None else f"{result['elapsed']/1000:.2f} s"
                self.test_result_label.setText(f"Original: {result['original'] or '—'}\nTradução: {result['translation'] or '—'}\nResultado do teste: {result['state']}\nTempo: {elapsed}")
            else:
                self.test_result_label.setText(f'Nenhum teste realizado para o {name}.')
            count_label = 'Traduções locais' if argos else 'Pedidos ao Google'
            self.usage_label.setText(f"{count_label} nesta sessão: {getattr(self.translation.provider, 'requests', 0)}\nTextos já traduzidos nesta abertura são reaproveitados.")
            return
        names = {'input_tokens': 'entrada', 'output_tokens': 'saída', 'total_tokens': 'total', 'cached_tokens': 'entrada em cache'}
        tokens = ', '.join(f'{names[k]}: {v}' for k, v in result['usage'].items()) or 'não informados pelo serviço'
        previous = bool(result['provider']) and ((result['provider'], result['model']) != (self.options.provider, self.options.translation_model)
                                               or (local and result['source'] != self.options.source))
        scope = 'Teste de configuração anterior — não valida o serviço atual.' if previous else 'Teste de uma frase — não verifica OCR, caixas ou qualidade da tradução.'
        self.test_result_label.setText(f"{scope}\nOriginal: {result['original'] or '—'}\nTradução: {result['translation'] or '—'}\nResultado: {result['state']}\nServiço testado: {result['provider'] or '—'} • Modelo usado: {result['model'] or '—'}\nTempo da tentativa: {elapsed} • Tokens: {tokens}")
        usage = self.translation.budget.snapshot()
        cost = f"US$ {usage['cost']:.6f}" + (' (parcial)' if usage['unknown'] else '')
        if local:
            provider = self.translation.provider
            self.usage_label.setText(f"Local • Pedidos de tradução neste provedor: {getattr(provider, 'requests', 0)} • Tokens informados pelo Ollama: entrada {getattr(provider, 'input_tokens', 0)}, saída {getattr(provider, 'output_tokens', 0)}\nCusto de API: US$ 0. Usa recursos do computador; o limite financeiro só se aplica à OpenAI.\nOpenAI nesta abertura: custo estimado {cost} • Pedidos: {usage['requests']} • Consumo incompleto: {usage['unknown']}")
            return
        rate_text = 'Tarifa ausente para o modelo atual.' if prices(self.options) is None else f'Tarifas USD/1M: entrada {self.options.input_price:g}, cache {self.options.cached_input_price:g}, saída {self.options.output_price:g}.'
        self.usage_label.setText(f"Consumo nesta abertura • Pedidos API: {usage['requests']}\nTokens informados: entrada {usage['input']} (cache API {usage['cached']}) + saída {usage['output']} = {usage['input']+usage['output']}\nCusto estimado: {cost} / limite US$ {usage['limit']:.4f} • Pedidos com consumo incompleto: {usage['unknown']}\n{rate_text}\n{blocked or 'Limite local: não é o saldo/fatura da conta. Uma chamada em voo pode ultrapassá-lo.'}")

    def close_overlays(self):
        for overlay in self.overlays:
            overlay.close()
        self.overlays.clear()

    def render_overlay(self):
        blocks = [(b.detection.rect, b.translation) for b in self.translation.blocks if b.translation]
        if not (self.translation.running and self.options.translation_enabled and self.options.overlay_enabled and self.region and blocks):
            self.close_overlays()
            if not self.overlay_error:
                self.overlay_label.setText('Sobreposição OFF — traduções disponíveis na tabela.' if not self.options.overlay_enabled else 'Sobreposição aguardando acompanhamento ativo e textos traduzidos.')
                if self.translation.running and self.options.overlay_enabled and self.options.translation_enabled and self.translation.request_blocked:
                    self.overlay_label.setText('Sem novas caixas traduzidas: '+self.translation.request_blocked)
                elif self.translation.running and self.options.overlay_enabled and not self.translation.blocks and self.last_observation:
                    detected = len(self.last_observation[1].detections)
                    if detected:
                        self.overlay_label.setText(f'{detected} texto(s) abaixo do filtro de {self.options.confidence_percent}%. Leitura incerta: selecione só a caixa de diálogo e confira o original antes de reduzir o filtro.')
            return
        if self.overlay_error:
            return
        try:
            if not self.overlays:
                import mss
                with mss.MSS() as capture:
                    monitors = [Rect(m['left'], m['top'], m['width'], m['height']) for m in capture.monitors[1:]]
                for monitor in monitors:
                    x, y = max(monitor.x, self.region.x), max(monitor.y, self.region.y)
                    right = min(monitor.x+monitor.w, self.region.x+self.region.w)
                    bottom = min(monitor.y+monitor.h, self.region.y+self.region.h)
                    if right > x and bottom > y:
                        overlay = Overlay(Rect(x, y, right-x, bottom-y))
                        overlay.overflow.connect(self.on_overlay_overflow)
                        self.overlays.append(overlay)
            for overlay in self.overlays:
                visible = [(r, text) for r, text in blocks if r.intersection(overlay.monitor) > 0]
                overlay.set_blocks(visible)
                overlay.setVisible(bool(visible))
        except Exception as exc:
            self.close_overlays()
            self.overlay_error = f'Sobreposição indisponível ({type(exc).__name__}). A tradução continua na tabela. Reinicie para tentar novamente.'
            self.overlay_label.setText(self.overlay_error)
            logging.getLogger('gamelens.mvp').error('OVERLAY_ERROR error=%s', type(exc).__name__)

    def on_overlay_overflow(self, count):
        if not self.overlay_error:
            total = sum(max(0, o.last_overflow) for o in self.overlays)
            self.overlay_label.setText(f'{total} tradução(ões) sem espaço na sobreposição; veja a tabela ou selecione uma área maior.' if total else 'Tradução sobre o original • Cliques passam para o jogo • Overlay excluído do OCR')

    def on_metrics(self, generation, timings):
        if self.session.current(generation):
            self.timings = timings
            self.metrics_label.setText(f"Captura: {timings['capture_ms']:.2f} ms | OCR: {timings['ocr_ms']:.2f} ms | Chamadas OCR: {timings['ocr_calls']} | Imagens iguais ignoradas: {timings['skipped']}")

    def on_status(self, generation, text):
        if self.session.current(generation):
            self.status_label.setText(text)

    def on_failure(self, generation, text):
        if generation == self.session.generation:
            self.session.stop()
            self.translation.set_running(False)
            self.status_label.setText('Erro: '+text)
            self.update_buttons()

    def closeEvent(self, event):
        self.close_overlays()
        self.session.close()
        self.translation.close()
        if self.selection:
            for panel in self.selection.panels:
                panel.close()
        self.closed.emit()
        super().closeEvent(event)


def configure_logging():
    folder = data_path('logs')
    folder.mkdir(exist_ok=True)
    logger = logging.getLogger('gamelens.mvp')
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        formatter = logging.Formatter('%(asctime)s %(levelname)s %(message)s')
        handlers = [RotatingFileHandler(folder/'ocr.log', maxBytes=1_000_000, backupCount=1, encoding='utf-8')]
        if sys.stderr is not None:  # pythonw abre a interface sem um terminal.
            handlers.insert(0, logging.StreamHandler())
        for handler in handlers:
            handler.setFormatter(formatter)
            logger.addHandler(handler)


def main():
    enable_dpi()
    configure_logging()
    app = QApplication(sys.argv)
    # O painel fica oculto durante a seleção; fechar o último seletor não encerra o app.
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName('YomiLens')
    app.setWindowIcon(QIcon(str(RESOURCE_ROOT/'assets'/'yomilens.ico')))
    window = MVPWindow()
    window.closed.connect(app.quit)
    if FROZEN or window.options.provider == 'ollama':
        if FROZEN:
            from .portable_ollama import start, stop
            try:
                start()
                app.aboutToQuit.connect(stop)
            except (OSError, RuntimeError) as exc:
                QMessageBox.critical(window, 'Tradução local indisponível', str(exc))
        else:
            import threading
            threading.Thread(target=start_local_service, daemon=True, name='iniciar-ollama').start()
    if window.options.ocr_language == 'japan_game':
        QTimer.singleShot(0, window.session.prepare)
    return app.exec()

