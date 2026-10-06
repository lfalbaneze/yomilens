"""Fonte estática para testar mudança de texto e evitar OCR em imagens iguais."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QColor, QPainter, QIcon
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QComboBox, QLabel
from .win32 import enable_dpi


PHRASES = ['こんにちは、旅人。村へようこそ。', 'この剣は千ゴールドです。買いますか？', '明日の朝、北の森へ行きましょう。', 'もう行かなくちゃ。', 'また明日。']
SAMPLES = {
    'Japonês': ('japan', PHRASES, ['セーブ', 'ロード', 'ゲームを終了しますか？']),
    'Inglês': ('latin', ['Welcome, traveler. Save your progress.', 'This sword costs a thousand gold.', 'Meet me in the northern forest.'], ['Save', 'Load', 'Exit game']),
    'Espanhol': ('latin', ['Bienvenido, viajero. Guarda tu partida.', 'Esta espada cuesta mil monedas.', 'Nos vemos mañana en el bosque.'], ['Guardar', 'Cargar', 'Salir']),
    'Francês': ('latin', ['Bienvenue, voyageur. Sauvegardez la partie.', 'Cette épée coûte mille pièces.', 'À demain dans la forêt.'], ['Sauvegarder', 'Charger', 'Quitter']),
    'Russo': ('ru', ['Добро пожаловать, путник.', 'Сохранить игру.', 'Этот меч стоит тысячу золотых.'], ['Сохранить', 'Загрузить', 'Выход']),
    'Árabe': ('arabic', ['مرحبا بك أيها المسافر', 'احفظ اللعبة', 'هذا السيف بألف قطعة ذهبية'], ['حفظ', 'تحميل', 'خروج']),
    'Coreano': ('korean', ['여행자님, 환영합니다.', '게임을 저장하세요.', '이 검은 천 골드입니다.'], ['저장', '불러오기', '종료']),
    'Chinês': ('ch', ['欢迎你，旅行者。', '请保存游戏。', '这把剑需要一千金币。'], ['保存', '读取', '退出']),
    'Hindi': ('devanagari', ['स्वागत है यात्री।', 'खेल सहेजें।', 'इस तलवार की कीमत एक हजार सोने के सिक्के है।'], ['सहेजें', 'लोड करें', 'बाहर निकलें']),
    'Grego': ('el', ['Καλώς ήρθες, ταξιδιώτη.', 'Αποθήκευση παιχνιδιού.', 'Αυτό το σπαθί κοστίζει χίλια χρυσά.'], ['Αποθήκευση', 'Φόρτωση', 'Έξοδος']),
    'Tailandês': ('th', ['ยินดีต้อนรับนักเดินทาง', 'บันทึกเกม', 'ดาบนี้ราคาหนึ่งพันทอง'], ['บันทึก', 'โหลด', 'ออก']),
}


class JapaneseSample(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('YomiLens — Textos multilíngues de teste')
        self.resize(880, 360)
        self.index = 0
        self.text_visible = True
        self.mode = 0
        self.step = 0
        self.typing = ''
        self.language_name = 'Japonês'
        self.clicks = 0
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
        self.click_label = QLabel('Cliques no texto: 0')
        buttons.addWidget(self.click_label)
        layout.addLayout(buttons)
        languages = QComboBox()
        languages.addItems(SAMPLES)
        languages.currentTextChanged.connect(self.set_language)
        layout.addWidget(languages)
        layout.addStretch()

    def set_language(self, language):
        self.language_name = language
        self.index = 0
        self.scenario(0)

    @property
    def phrases(self):
        return SAMPLES[self.language_name][1]

    def advance(self):
        self.timer.stop()
        self.index = (self.index+1) % len(self.phrases)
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
            self.typing = self.typing_phrase[:self.step]
        if self.step >= {1: 1, 2: len(self.typing_phrase), 4: 2}.get(self.mode, 0):
            self.timer.stop()
        self.update()

    def lines(self):
        if self.mode == 2:
            return [self.typing]
        if self.mode == 3:
            return SAMPLES[self.language_name][2]
        if self.mode in (1, 4):
            return [self.phrases[-2+(self.step % 2)]]
        return [self.phrases[self.index]]

    @property
    def typing_phrase(self):
        return 'こんにちは。' if self.language_name == 'Japonês' else self.phrases[0]

    def toggle_text(self):
        self.text_visible = not self.text_visible
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicks += 1
            self.click_label.setText(f'Cliques no texto: {self.clicks}')
        super().mousePressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor('#142437'))
        p.setPen(QColor('white'))
        font = QFont('Yu Gothic' if self.language_name == 'Japonês' else 'Segoe UI')
        font.setPixelSize(30)
        p.setFont(font)
        if self.text_visible:
            for row, text in enumerate(self.lines()):
                p.drawText(30, 140+row*45, text)
            if self.mode == 0:
                p.drawText(30, 230, '        '.join(SAMPLES[self.language_name][2]))


def main():
    enable_dpi()
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent.parent/'assets'/'yomilens.ico')))
    source = JapaneseSample()
    source.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
