from dataclasses import replace
from types import SimpleNamespace
import sys
import numpy as np
import pytest
from gamelens.core import Rect
from gamelens.mvp import MVPOptions
from gamelens.mvp_ui import SettingsDialog, MVPWindow
from gamelens.ocr import LocalOCR


def test_game_ocr_padding_preserves_small_text_and_clamps_clipped_boxes(monkeypatch):
    class Options:
        def add_session_config_entry(self, *args): pass
    class Game:
        def run_detection(self, image, conf_threshold):
            assert conf_threshold == .7
            return [{'bbox': box} for box in ([5, 5, 105, 55], [115, 5, 215, 55],
                    [5, 65, 105, 115], [115, 65, 215, 90], [130, 100, 180, 180], [0, 0, 0, 20])]
        def _preprocess_for_recognition(self, image, text_boxes, indices, is_vertical):
            assert indices == [0, 1, 2, 3, 4, 5] and not is_vertical
            return image
    monkeypatch.setitem(sys.modules, 'meikiocr', SimpleNamespace(MeikiOCR=Game))
    monkeypatch.setitem(sys.modules, 'onnxruntime', SimpleNamespace(
        SessionOptions=Options, InferenceSession=lambda *args, **kwargs: object()))
    monkeypatch.setattr('gamelens.ocr.game_model_paths', lambda: ['det', 'rec', 'vertical'])
    ocr = LocalOCR('japan_game')
    image = np.full((180, 220, 3), 200, np.uint8)
    image[5:30, 30:40] = 0  # Texto escuro cortado no topo.
    image[0:60, 110:220] = 20
    image[5:30, 130:145] = 255  # Texto claro cortado no topo.
    image[75:90, 25:35] = 0  # Caixa já contém o texto inteiro.
    image[65:75, 150:160] = 0  # Fonte pequena mantém a caixa.
    image[120:145, 130:145] = 0  # Texto vertical cortado à esquerda.
    original = image.copy()
    boxes = ocr.game.run_detection(image, .7)
    assert [box['bbox'] for box in boxes] == [
        [0, 0, 110, 60], [110, 0, 220, 60], [5, 65, 105, 115],
        [115, 65, 215, 90], [125, 95, 185, 180], [0, 0, 0, 20]]
    prepared = ocr.game._preprocess_for_recognition(image, boxes, list(range(6)), False)
    assert np.all(prepared[30:55, 115:215] == 0)
    assert np.all(prepared[5:30, 130:145] == 255)
    np.testing.assert_array_equal(prepared[65:], original[65:])
    np.testing.assert_array_equal(image, original)


def test_game_ocr_cpu_scale_confidence_and_configuration(monkeypatch, tmp_path):
    sessions = []
    class Options:
        def add_session_config_entry(self, *args): pass
    class Game:
        def run_ocr(self, image):
            assert image.shape == (10, 20, 3)
            return [{'text': 'テスト', 'chars': [
                {'bbox': [2, 1, 6, 3], 'conf': .9}, {'bbox': [6, 1, 10, 3], 'conf': .8}]},
                {'text': '', 'chars': []}]
    def session(path, sess_options, providers):
        sessions.append((path, sess_options, providers))
        return object()
    monkeypatch.setitem(sys.modules, 'meikiocr', SimpleNamespace(MeikiOCR=Game))
    monkeypatch.setitem(sys.modules, 'onnxruntime', SimpleNamespace(SessionOptions=Options, InferenceSession=session))
    monkeypatch.setattr('gamelens.ocr.game_model_paths', lambda: ['det', 'rec', 'vertical'])
    ocr = LocalOCR('japan_game', scale_percent=50)
    assert len(sessions) == 3
    assert all(o.intra_op_num_threads == 2 and o.inter_op_num_threads == 1 and p == ['CPUExecutionProvider']
               for _, o, p in sessions)
    image = np.zeros((20, 40, 3), np.uint8)
    detection = ocr.recognize(image, Rect(-100, -50, 40, 20), region='selected', confidence=.8)[0]
    assert detection.text == 'テスト' and detection.rect == Rect(-96, -48, 16, 4)
    assert detection.region == 'selected'
    assert not ocr.recognize(image, Rect(0, 0, 40, 20), confidence=.9)
    options = MVPOptions(ocr_language='japan_game', ocr_scale_percent=50)
    dialog = SettingsDialog(options)
    assert dialog.options() == options
    dialog.restore_defaults()
    assert dialog.options() == MVPOptions()
    dialog.close()
    monkeypatch.setattr('gamelens.mvp_ui.exclude', lambda *_: None)
    window = MVPWindow(settings_path=tmp_path/'settings.json')
    try:
        window.apply_options(options)
        generation = window.session.generation
        window.apply_options(replace(options, ocr_scale_percent=100))
        assert window.session.generation > generation and window.session.scale_percent == 100
        assert MVPOptions.load(tmp_path/'settings.json').ocr_scale_percent == 100
    finally:
        window.close()
    for invalid in (0, True, 201):
        with pytest.raises(ValueError):
            MVPOptions(ocr_scale_percent=invalid).validate()
