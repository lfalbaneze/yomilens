"""Fonte estática para testar mudança de texto e evitar OCR em imagens iguais."""
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QHBoxLayout
from .win32 import enable_dpi


PHRASES = ['こんにちは、旅人。村へようこそ。', 'この剣は千ゴールドです。買いますか？', '明日の朝、北の森へ行きましょう。']


class JapaneseSample(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('YomiLens — Frases japonesas de teste')
        self.resize(880, 360)
        self.index = 0
        self.text_visible = True
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        next_button = QPushButton('Próxima frase')
        next_button.clicked.connect(self.advance)
        hide_button = QPushButton('Mostrar / ocultar texto')
        hide_button.clicked.connect(self.toggle_text)
        buttons.addWidget(next_button)
        buttons.addWidget(hide_button)
        layout.addLayout(buttons)
        layout.addStretch()

    def advance(self):
        self.index = (self.index+1) % len(PHRASES)
        self.update()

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
            p.drawText(30, 140, PHRASES[self.index])
            p.drawText(30, 230, 'はじめる        持ち物        設定')


def main():
    enable_dpi()
    app = QApplication(sys.argv)
    source = JapaneseSample()
    source.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
