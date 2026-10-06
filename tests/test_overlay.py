import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from gamelens.config import Settings
from gamelens.core import Rect
from gamelens.overlay import fit_text, OverlayStyle
from gamelens.diagnostics import pattern_matches
import numpy as np


app = QApplication.instance() or QApplication([])


def test_fit_expands_without_collision_and_signals_no_space():
    settings = Settings()
    rect = Rect(20,20,160,30)
    bounds = Rect(0,0,1000,600)
    fitted = fit_text('Esta é uma tradução longa que precisa de várias linhas.',rect,[],bounds,settings)
    assert fitted and fitted[0].h > rect.h
    blocked = [Rect(0,50,1000,550),Rect(180,0,820,600)]
    assert fit_text('Uma tradução realmente extensa '*30,rect,blocked,bounds,settings) is None


def test_capture_probe_rejects_black_and_overlay():
    assert not pattern_matches(np.zeros((90,180,3),dtype=np.uint8))
    assert not pattern_matches(np.tile([255,0,255],(90,180,1)))
    image = np.zeros((90,180,3),dtype=np.uint8)
    image[:,:60] = [196,122,35]
    image[:,60:120] = [98,173,67]
    image[:,120:] = [55,174,219]
    assert pattern_matches(image)


def test_mvp_overlay_uses_large_dialogue_height_but_still_fits_small_menus():
    style = OverlayStyle()
    bounds = Rect(0, 0, 1000, 600)
    dialogue = Rect(20, 200, 700, 80)
    fitted, layout = fit_text('Parece que vai chorar...', dialogue, [], bounds, style)
    assert fitted == dialogue and 24 < layout.font().pixelSize() <= 64
    menu = Rect(20, 20, 160, 30)
    fitted, layout = fit_text('Salvar', menu, [dialogue], bounds, style)
    assert fitted == menu and style.min_font <= layout.font().pixelSize() <= 24
    assert style.opacity == 255
