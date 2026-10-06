"""Fonte japonesa local de teste. Não contém provedor de tradução simulado."""
import math
import sys
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QHBoxLayout, QVBoxLayout
from .win32 import enable_dpi


class Demo(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Jogo de teste japonês')
        self.resize(1000, 700)
        self.index, self.characters, self.phase = 0, 0, 0
        self.moving, self.visible_item, self.vertical, self.animated = False, True, False, True
        self.dialogues = ['こんにちは、旅人。村へようこそ。', 'この剣は千ゴールドです。買いますか？', '明日の朝、北の森へ行きましょう。']
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        for label, callback in [('Próxima fala',self.advance),('Letra por letra',self.typewriter),('Mover bloco',self.toggle_move),('Mostrar/ocultar item',self.toggle_item),('Horizontal/vertical',self.toggle_vertical),('Animar/pausar fundo',self.toggle_background),('Trocar menu',self.toggle_menu)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            controls.addWidget(button)
        layout.addLayout(controls)
        layout.addStretch()
        self.menu = 0
        self.characters = len(self.dialogues[0])
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(90)

    def advance(self):
        self.index = (self.index+1)%len(self.dialogues)
        self.characters = len(self.dialogues[self.index])
        self.update()

    def typewriter(self):
        self.characters = 0

    def toggle_move(self):
        self.moving = not self.moving

    def toggle_item(self):
        self.visible_item = not self.visible_item
        self.update()

    def toggle_vertical(self):
        self.vertical = not self.vertical
        self.update()

    def toggle_background(self):
        self.animated = not self.animated

    def toggle_menu(self):
        self.menu = 1-self.menu
        self.update()

    def tick(self):
        if self.animated:
            self.phase += .08
        self.characters = min(self.characters+1,len(self.dialogues[self.index]))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(25+int(10*math.sin(self.phase)), 40, 58))
        for i in range(12):
            p.setBrush(QColor(55,80,95))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF((i*93+self.phase*10)%self.width(),100+(i%4)*80,30,30))
        font = QFont('Yu Gothic')
        font.setPixelSize(32)
        p.setFont(font)
        p.setPen(QColor('white'))
        for i,text in enumerate(['はじめる','持ち物','設定'] if self.menu == 0 else ['つづける','装備','終了']):
            p.fillRect(QRectF(710,140+i*85,250,65),QColor('#101820'))
            p.drawText(730,185+i*85,text)
        if self.visible_item:
            x = 60+int(45*math.sin(self.phase)) if self.moving else 60
            p.fillRect(QRectF(x,130,500,100),QColor('#101820'))
            p.drawText(x+15,175,'薬草：体力を回復する。')
        p.fillRect(QRectF(40,480,self.width()-80,170),QColor('#101820'))
        p.drawText(65,535,self.dialogues[self.index][:self.characters])
        if self.vertical:
            for i,char in enumerate('北の森へ'):
                p.drawText(570,140+i*38,char)


def main():
    enable_dpi()
    app = QApplication(sys.argv)
    widget = Demo()
    widget.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
