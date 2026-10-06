"""Fonte estática para testar mudança de texto e evitar OCR em imagens iguais."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QColor, QPainter, QIcon
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QComboBox
from .win32 import enable_dpi


PHRASES = ['こんにちは、旅人。村へようこそ。', 'この剣は千ゴールドです。買いますか？', '明日の朝、北の森へ行きましょう。', 'もう行かなくちゃ。', 'また明日。']


class JapaneseSample(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('YomiLens — Frases japonesas de teste')
        self.resize(880, 360)
        self.index = 0
        self.text_visible = True
        self.mode = 0
        self.step = 0
        self.typing = ''
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        next_button = QPushButton('Próxima frase')
        next_button.clicked.connect(self.advance)
        hide_button = QPushButton('Mostrar / ocultar texto')
        hide_button.clicked.connect(self.toggle_text)
        buttons.addWidget(next_button)
        buttons.addWidget(hide_button)
        scenarios = QComboBox()
        scenarios.addItems(['Frase simples', 'Troca rápida A → B', 'Letra por letra', 'Vários textos simultâneos', 'Repetir frase A → B → A'])
        scenarios.currentIndexChanged.connect(self.scenario)
        buttons.addWidget(scenarios)
        layout.addLayout(buttons)
        layout.addStretch()

    def advance(self):
        self.timer.stop()
        self.index = (self.index+1) % len(PHRASES)
        self.mode = 0
        self.update()

    def scenario(self, mode):
        self.timer.stop()
        self.mode, self.step, self.typing = mode, 0, ''
        if mode in (1, 2, 4):
            self.timer.start({1: 180, 2: 80, 4: 2000}[mode])
        self.update()

    def animate(self):
        self.step += 1
        if self.mode == 2:
            self.typing = 'こんにちは。'[:self.step]
        if self.step >= {1: 1, 2: 6, 4: 2}.get(self.mode, 0):
            self.timer.stop()
        self.update()

    def lines(self):
        if self.mode == 2:
            return [self.typing]
        if self.mode == 3:
            return ['セーブ', 'ロード', 'ゲームを終了しますか？']
        if self.mode in (1, 4):
            return [PHRASES[-2+(self.step % 2)]]
        return [PHRASES[self.index]]

    def toggle_text(self):
        self.text_visible = not self.text_visible
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#142437'))
        p.setPen(QColor('white'))
        font = QFont('Yu Gothic')
        font.setPixelSize(30)
        p.setFont(font)
        if self.text_visible:
            for row, text in enumerate(self.lines()):
                p.drawText(30, 140+row*45, text)
            if self.mode == 0:
                p.drawText(30, 230, 'はじめる        持ち物        設定')


def main():
    enable_dpi()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent.parent/'assets'/'yomilens.ico')))
    source = JapaneseSample()
    source.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
