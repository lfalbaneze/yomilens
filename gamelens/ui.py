import copy
from ctypes import wintypes
import json
import os
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QPushButton, QComboBox, QTabWidget, QSpinBox, QDoubleSpinBox, QLineEdit, QPlainTextEdit, QTableWidget, QTableWidgetItem, QCheckBox, QFileDialog, QMessageBox)
from .config import Settings
from .core import Rect
from .diagnostics import CaptureProbe
from .engine import Engine
from .overlay import Overlay, RegionEditor
from .win32 import exclude, Hotkeys, windows


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('GameLens Translator')
        self.resize(760, 720)
        self.settings = Settings()
        self.engine = self.overlay = self.editor = self.probe = None
        self.retiring = []
        self.pending_start = False
        self.validated = None
        self.hidden_overlay = False
        self.widgets = {}
        import mss
        with mss.MSS() as capture:
            self.monitors = [dict(m) for m in capture.monitors[1:]]
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        title = QLabel('GameLens Translator  •  Japonês → Português brasileiro')
        title.setStyleSheet('font-size: 20px; font-weight: 600; padding: 8px')
        layout.addWidget(title)
        privacy = QLabel('OCR local. Somente texto é enviado à OpenAI; a API pode gerar cobrança.\nTela inteira: qualquer texto visível no monitor pode ser processado. A captura começa somente ao iniciar.')
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        general = QWidget()
        form = QFormLayout(general)
        self.monitor_combo = QComboBox()
        for i, m in enumerate(self.monitors):
            self.monitor_combo.addItem(f"Monitor {i+1} — {m['width']}×{m['height']} em ({m['left']}, {m['top']})")
        form.addRow('Monitor', self.monitor_combo)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(['Tela inteira', 'Áreas selecionadas'])
        form.addRow('Modo', self.mode_combo)
        self.game_combo = QComboBox()
        self.game_combo.setEditable(True)
        self.refresh_windows()
        window_row = QHBoxLayout()
        window_row.addWidget(self.game_combo)
        refresh = QPushButton('Atualizar janelas')
        refresh.clicked.connect(self.refresh_windows)
        window_row.addWidget(refresh)
        form.addRow('Janela associada (título exato)', window_row)
        form.addRow(QLabel('Com janela associada, Alt+Tab/minimização suspende captura, envio e overlay.\nEm branco: acompanha o monitor mesmo quando você muda de janela.'))
        self.model_edit = QLineEdit(self.settings.model)
        form.addRow('Modelo OpenAI', self.model_edit)
        self.key_status = QLabel('Chave lida somente de OPENAI_API_KEY. Nunca é salva no perfil.')
        form.addRow(self.key_status)
        self.glossary_edit = QPlainTextEdit('{}')
        self.glossary_edit.setMaximumHeight(110)
        self.glossary_edit.setPlaceholderText('{"勇者": "Herói"}')
        form.addRow('Glossário JSON', self.glossary_edit)
        self.tabs.addTab(general, 'Jogo e provedor')
        regions = QWidget()
        region_layout = QVBoxLayout(regions)
        region_layout.addWidget(QLabel('Coordenadas em pixels físicos do desktop. Marque “Diálogo” só para linhas da mesma fala.'))
        self.region_table = QTableWidget(0, 8)
        self.region_table.setHorizontalHeaderLabels(['Nome', 'X', 'Y', 'Largura', 'Altura', 'Ativa', 'Diálogo', 'ID'])
        self.region_table.hideColumn(7)
        self.region_table.cellChanged.connect(lambda *_: self.pause())
        region_layout.addWidget(self.region_table)
        buttons = QHBoxLayout()
        edit = QPushButton('Desenhar / mover / redimensionar')
        edit.clicked.connect(self.edit_regions)
        delete = QPushButton('Excluir selecionada')
        delete.clicked.connect(self.delete_region)
        buttons.addWidget(edit)
        buttons.addWidget(delete)
        region_layout.addLayout(buttons)
        self.tabs.addTab(regions, 'Regiões')
        visual = QWidget()
        visual_form = QFormLayout(visual)
        for name, label, low, high in [('opacity','Opacidade (255 = opaco)',0,255),('font_size','Tamanho desejado (px lógicos)',14,72),('min_font','Tamanho mínimo legível',10,40),('margin','Margem',0,30),('outline','Contorno',0,5)]:
            self.add_spin(visual_form, name, label, low, high)
        for name, label in [('font','Fonte'),('foreground','Cor do texto (#RRGGBB)'),('background','Cor do fundo (#RRGGBB)')]:
            widget = QLineEdit(getattr(self.settings, name))
            visual_form.addRow(label, widget)
            self.widgets[name] = widget
        visual_form.addRow(QLabel('Se a tradução não couber, tenta expandir sem colisão.\nSem espaço: informa o número de blocos pendentes de ajuste; amplie a região ou reduza o mínimo.'))
        self.tabs.addTab(visual, 'Aparência')
        performance = QWidget()
        perf_form = QFormLayout(performance)
        for name, label, low, high in [('capture_ms','Intervalo captura (ms)',40,5000),('ocr_ms','Intervalo OCR (ms)',100,10000),('translation_ms','Intervalo tradução (ms)',100,10000),('stable_ms','Estabilização (ms)',100,5000),('maximum_ms','Espera máxima (ms)',200,10000),('expiry_ms','Expiração (ms)',200,30000),('requests_minute','Máximo de tentativas / minuto',1,1000),('requests_session','Máximo de tentativas / sessão',1,100000)]:
            self.add_spin(perf_form, name, label, low, high)
        confidence = QDoubleSpinBox()
        confidence.setRange(.1, 1)
        confidence.setSingleStep(.05)
        confidence.setValue(self.settings.confidence)
        perf_form.addRow('Confiança mínima OCR', confidence)
        self.widgets['confidence'] = confidence
        self.hotkey_edits = []
        for label, value in zip(['Iniciar / pausar','Editar regiões','Mostrar / ocultar'], self.settings.hotkeys):
            widget = QLineEdit(value)
            perf_form.addRow(label, widget)
            self.hotkey_edits.append(widget)
        self.tabs.addTab(performance, 'Desempenho e atalhos')
        actions = QHBoxLayout()
        self.start_button = QPushButton('Iniciar')
        self.start_button.clicked.connect(self.toggle)
        self.probe_button = QPushButton('Validar captura')
        self.probe_button.clicked.connect(lambda: self.validate_capture(False))
        save = QPushButton('Salvar perfil')
        save.clicked.connect(self.save_profile)
        load = QPushButton('Carregar perfil')
        load.clicked.connect(self.load_profile)
        self.apply_button = QPushButton('Aplicar ajustes')
        self.apply_button.clicked.connect(self.apply_settings)
        for button in [self.start_button,self.probe_button,self.apply_button,save,load]:
            actions.addWidget(button)
        layout.addLayout(actions)
        self.status_label = QLabel('Pausado. Nenhuma captura iniciada.')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.overflow_label = QLabel('')
        self.overflow_label.setWordWrap(True)
        layout.addWidget(self.overflow_label)
        self.metrics_label = QLabel('Captura: — | OCR: — | Tradução: — | Requisições: 0')
        layout.addWidget(self.metrics_label)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)
        self.last_schedule = 0
        self.show()
        exclude(self.winId())
        self.hotkeys = Hotkeys(self.winId())
        self.mode_combo.currentIndexChanged.connect(lambda _: self.pause())
        self.monitor_combo.currentIndexChanged.connect(self.screen_changed)
        self.model_edit.textChanged.connect(lambda _: self.pause())
        self.game_combo.currentTextChanged.connect(lambda _: self.pause())
        try:
            self.hotkeys.register(self.settings.hotkeys)
        except (ValueError, RuntimeError) as exc:
            self.status_label.setText(str(exc))

    def add_spin(self, form, name, label, low, high):
        widget = QSpinBox()
        widget.setRange(low, high)
        widget.setValue(getattr(self.settings, name))
        form.addRow(label, widget)
        self.widgets[name] = widget

    def refresh_windows(self):
        old = self.game_combo.currentText() if hasattr(self, 'game_combo') else ''
        self.game_combo.clear()
        self.game_combo.addItem('')
        self.game_combo.addItems(windows())
        self.game_combo.setCurrentText(old)

    def monitor_rect(self):
        m = self.monitors[self.monitor_combo.currentIndex()]
        return Rect(m['left'], m['top'], m['width'], m['height'])

    def read_settings(self):
        from .core import Region
        settings = copy.deepcopy(self.settings)
        settings.monitor = self.monitor_combo.currentIndex()
        settings.mode = 'monitor' if self.mode_combo.currentIndex() == 0 else 'regions'
        settings.model = self.model_edit.text().strip()
        settings.game_title = self.game_combo.currentText().strip()
        settings.glossary = json.loads(self.glossary_edit.toPlainText())
        settings.hotkeys = [w.text().strip() for w in self.hotkey_edits]
        for name, widget in self.widgets.items():
            setattr(settings, name, widget.text() if isinstance(widget, QLineEdit) else widget.value())
        settings.regions = []
        m = self.monitor_rect()
        for row in range(self.region_table.rowCount()):
            cells = [self.region_table.item(row, col).text() for col in range(5)]
            rect = Rect(*map(float, cells[1:]))
            enabled = self.region_table.cellWidget(row, 5).isChecked()
            if enabled and (rect.x < m.x or rect.y < m.y or rect.x+rect.w > m.x+m.w or rect.y+rect.h > m.y+m.h):
                raise ValueError('Região fora do monitor. Ajuste suas coordenadas antes de iniciar.')
            settings.regions.append(Region(self.region_table.item(row, 7).text(), cells[0], rect, enabled, self.region_table.cellWidget(row, 6).isChecked()))
        settings.reference = self.monitors[settings.monitor]
        return settings.validate()

    def screen_changed(self, index):
        self.pause()
        self.validated = None
        for row in range(self.region_table.rowCount()):
            self.region_table.cellWidget(row,5).setChecked(False)
        self.status_label.setText('Monitor alterado. Regiões desativadas: ajuste e confirme suas posições.')

    def set_region_table(self, regions):
        self.region_table.setRowCount(len(regions))
        for row, r in enumerate(regions):
            for col, value in enumerate([r.name,r.rect.x,r.rect.y,r.rect.w,r.rect.h]):
                self.region_table.setItem(row, col, QTableWidgetItem(str(value)))
            for col, checked in [(5,r.enabled),(6,r.dialogue)]:
                widget = QCheckBox()
                widget.setChecked(checked)
                widget.toggled.connect(lambda _: self.pause())
                self.region_table.setCellWidget(row, col, widget)
            self.region_table.setItem(row, 7, QTableWidgetItem(r.id))
        self.region_table.resizeColumnsToContents()

    def populate(self):
        self.monitor_combo.setCurrentIndex(self.settings.monitor)
        self.mode_combo.setCurrentIndex(0 if self.settings.mode == 'monitor' else 1)
        self.model_edit.setText(self.settings.model)
        self.game_combo.setCurrentText(self.settings.game_title)
        self.glossary_edit.setPlainText(json.dumps(self.settings.glossary, ensure_ascii=False, indent=2))
        self.set_region_table(self.settings.regions)
        for name, widget in self.widgets.items():
            value = getattr(self.settings, name)
            if isinstance(widget, QLineEdit):
                widget.setText(value)
            else:
                widget.setValue(value)
        for widget, value in zip(self.hotkey_edits,self.settings.hotkeys):
            widget.setText(value)

    def error(self, text):
        self.status_label.setText('Erro: ' + text)
        QMessageBox.warning(self, 'GameLens — Aviso', text)

    def apply_settings(self):
        was_running = self.engine is not None
        self.pause()
        try:
            self.settings = self.read_settings()
            self.hotkeys.register(self.settings.hotkeys)
        except (ValueError, TypeError, RuntimeError) as exc:
            self.error(str(exc))
            return
        if was_running:
            self.begin()
        else:
            self.status_label.setText('Pausado. Ajustes aplicados.')

    def toggle(self):
        if self.engine or self.pending_start:
            self.pause()
        else:
            self.begin()

    def begin(self):
        if self.probe or self.editor:
            return
        try:
            self.settings = self.read_settings()
            self.hotkeys.register(self.settings.hotkeys)
            if self.settings.mode == 'regions' and not any(r.enabled for r in self.settings.regions):
                raise ValueError('Desenhe e ative pelo menos uma região.')
        except (ValueError, TypeError, RuntimeError) as exc:
            self.error(str(exc))
            return
        if self.validated != self.settings.reference:
            self.validate_capture(True)
            return
        self.launch_engine()

    def validate_capture(self, start_after):
        self.pause()
        if self.probe:
            return
        self.validated = None
        self.start_button.setEnabled(False)
        self.probe_button.setEnabled(False)
        self.tabs.setEnabled(False)
        self.status_label.setText('Validando exclusão de captura com um padrão local...')
        self.probe = CaptureProbe(self.monitor_rect(), self.settings)
        def finished(ok, message):
            self.probe = None
            self.start_button.setEnabled(True)
            self.probe_button.setEnabled(True)
            self.tabs.setEnabled(True)
            self.status_label.setText(message)
            if ok:
                self.validated = dict(self.monitors[self.monitor_combo.currentIndex()])
                if start_after:
                    self.launch_engine()
        self.probe.completed.connect(finished)
        self.probe.start()

    def launch_engine(self):
        if any(t.is_alive() for e in self.retiring for t in e.threads):
            self.pending_start = True
            self.start_button.setText('Cancelar início')
            self.status_label.setText('Aguardando encerramento do OCR/requisição anterior para iniciar nova sessão...')
            return
        try:
            self.overlay = Overlay(self.monitor_rect(), self.settings)
        except OSError as exc:
            self.error(str(exc))
            return
        self.overlay.overflow.connect(lambda n: self.overflow_label.setText(f'{n} tradução(ões) sem espaço legível. Amplie a área ou ajuste a fonte; esses blocos não foram cortados.' if n else ''))
        if self.hidden_overlay:
            self.overlay.hide()
        engine = Engine(copy.deepcopy(self.settings), dict(self.monitors[self.settings.monitor]))
        self.engine = engine
        engine.changed.connect(lambda blocks, metrics: self.on_changed(engine, blocks, metrics))
        engine.status.connect(lambda text: self.on_status(engine, text))
        engine.failed.connect(lambda text: self.on_failure(engine, text))
        self.last_schedule = 0
        engine.start()
        self.start_button.setText('Pausar')

    def on_changed(self, engine, blocks, metrics):
        if self.engine is not engine:
            return
        self.overlay.set_blocks(blocks)
        self.metrics_label.setText(' | '.join(f'{k}: {v}' for k,v in metrics.items()))

    def on_status(self, engine, text):
        if self.engine is engine:
            if engine.warning:
                text += ' • ' + engine.warning
            if not os.environ.get('OPENAI_API_KEY', '').strip():
                text += ' • Sem chave: tradução indisponível, somente diagnóstico OCR.'
            self.status_label.setText(text)

    def on_failure(self, engine, text):
        if self.engine is engine:
            self.pause()
            self.status_label.setText('Erro: ' + text)

    def tick(self):
        import time
        self.retiring = [e for e in self.retiring if any(t.is_alive() for t in e.threads)]
        if self.pending_start and not self.retiring:
            self.pending_start = False
            self.launch_engine()
        if self.engine:
            now = time.monotonic()
            if now-self.last_schedule >= self.settings.translation_ms/1000:
                self.engine.schedule()
                self.last_schedule = now

    def pause(self):
        self.pending_start = False
        if self.engine:
            self.engine.stop()
            self.retiring.append(self.engine)
            self.engine = None
        if self.overlay:
            self.overlay.close()
            self.overlay = None
        self.start_button.setText('Iniciar')
        self.status_label.setText('Pausado')

    def edit_regions(self):
        if self.editor or self.probe:
            return
        self.pause()
        try:
            settings = self.read_settings()
            self.editor = RegionEditor(self.monitor_rect(), settings.regions)
            def confirmed(regions):
                self.settings.regions = regions
                self.set_region_table(regions)
                self.mode_combo.setCurrentIndex(1)
            self.editor.confirmed.connect(confirmed)
            self.editor.cancelled.connect(lambda: setattr(self, 'editor', None))
        except (ValueError, TypeError, OSError) as exc:
            self.error(str(exc))

    def delete_region(self):
        row = self.region_table.currentRow()
        if row >= 0:
            self.pause()
            self.region_table.removeRow(row)

    def save_profile(self):
        try:
            settings = self.read_settings()
            path, _ = QFileDialog.getSaveFileName(self, 'Salvar perfil', str(Path.cwd()/'perfil.json'), 'Perfil JSON (*.json)')
            if path:
                settings.save(path)
                self.status_label.setText('Perfil salvo sem credenciais.')
        except (ValueError, TypeError, OSError) as exc:
            self.error(str(exc))

    def load_profile(self):
        self.pause()
        path, _ = QFileDialog.getOpenFileName(self, 'Carregar perfil', str(Path.cwd()), 'Perfil JSON (*.json)')
        if not path:
            return
        try:
            settings = Settings.load(path)
            mismatch = settings.monitor >= len(self.monitors) or settings.reference != self.monitors[min(settings.monitor, len(self.monitors)-1)]
            if mismatch:
                settings.monitor = min(settings.monitor, len(self.monitors)-1)
                for r in settings.regions:
                    r.enabled = False
                self.status_label.setText('Configuração de tela diferente. Regiões desativadas: reposicione e valide antes de iniciar.')
                QMessageBox.warning(self, 'GameLens — Tela diferente', 'O monitor ou sua resolução mudou. Regiões foram desativadas. Ajuste suas coordenadas ou desenhe novas áreas e confirme antes de iniciar.')
            self.settings = settings
            self.populate()
            self.hotkeys.register(settings.hotkeys)
            self.validated = None
        except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
            self.error(str(exc))

    def nativeEvent(self, event_type, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 0x0312:  # WM_HOTKEY
            if msg.wParam == 1:
                self.toggle()
            elif msg.wParam == 2:
                self.edit_regions()
            elif msg.wParam == 3:
                self.hidden_overlay = not self.hidden_overlay
                if self.overlay:
                    self.overlay.setVisible(not self.hidden_overlay)
            return True, 0
        return super().nativeEvent(event_type, message)

    def closeEvent(self, event):
        self.pause()
        if self.editor:
            self.editor.close()
        self.hotkeys.close()
        super().closeEvent(event)
