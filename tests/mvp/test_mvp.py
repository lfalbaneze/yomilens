"""Os fakes existem só nestes testes; o aplicativo sempre usa MSS e PaddleOCR."""
import logging
import threading
import time
import numpy as np
import pytest
from gamelens.core import Rect, Detection
from gamelens.mvp import FrameProcessor, OCRSession, MVPOptions, between


class FakeOCR:
    def __init__(self):
        self.calls = 0

    def recognize(self, image, origin, **kwargs):
        self.calls += 1
        return [Detection('こんにちは', Rect(origin.x+4,origin.y+6,40,20), .91, 'selected')]


def wait_until(predicate, timeout=2):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.005)
    assert predicate(), 'Timeout do teste.'


def test_identical_pixels_skip_ocr_but_changed_pixels_are_read():
    ocr = FakeOCR()
    processor = FrameProcessor(ocr)
    image = np.zeros((50,100,3),dtype=np.uint8)
    region = Rect(-1000,-200,100,50)
    first = processor.process(image,region)
    assert first.image_changed and first.content_changed
    same = processor.process(image.copy(),region)
    assert not same.image_changed and same.ocr_ms == 0 and ocr.calls == 1
    image[0,0,0] = 1
    changed = processor.process(image,region)
    assert changed.image_changed and not changed.content_changed and ocr.calls == 2
    assert processor.process(image,Rect(0,0,100,50)).content_changed
    assert ocr.calls == 3  # origem nova exige coordenadas novas, mesmo com pixels iguais


@pytest.mark.parametrize('scale',[1,1.25,1.5])
def test_crop_desktop_and_preview_coordinates(scale):
    origin = Rect(-1080,-544,300,150)
    physical = Rect(-1050,-504,60,30)
    local = physical.local(origin,scale)
    assert local.x*scale == 30
    assert local.y*scale == 40
    assert local.w*scale == 60


def test_drag_in_all_directions_and_negative_coordinates():
    assert between((-900,-300),(-1050,-400)) == Rect(-1050,-400,150,100)
    assert between((-1050,-400),(-900,-300)) == Rect(-1050,-400,150,100)
    assert between((-900,-300),(100,200)) == Rect(-900,-300,1000,500)


def test_worker_pause_resume_stop_and_timing_logs(caplog):
    ocr = FakeOCR()
    grabs = []
    class Capture:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def grab(self,region):
            grabs.append(region)
            return np.zeros((50,100,4),dtype=np.uint8)
    session = OCRSession(lambda:ocr,Capture,interval=.01)
    region = Rect(-500,200,100,50)
    with caplog.at_level(logging.INFO,logger='gamelens.mvp'):
        generation = session.start(region)
        wait_until(lambda:len(grabs)>=3)
        assert ocr.calls == 1
        assert all(r == {'left':-500,'top':200,'width':100,'height':50} for r in grabs)
        session.pause()
        assert not session.current(generation)
        time.sleep(.03)
        count = len(grabs)
        time.sleep(.03)
        assert len(grabs) == count
        session.start(region)
        wait_until(lambda:len(grabs)>count)
        assert ocr.calls == 1  # Pause/Start preserva cache de pixels
        session.stop()
        assert session.state == 'stopped'
        session.start(region)
        wait_until(lambda:ocr.calls==2)
        session.close()
        session.thread.join(1)
        assert not session.thread.is_alive()
    assert 'capture_ms=' in caplog.text and 'ocr_ms=' in caplog.text
    assert 'こんにちは' not in caplog.text


def test_inflight_ocr_is_invalidated_by_pause_and_region_change():
    began, release = threading.Event(), threading.Event()
    class SlowOCR(FakeOCR):
        def recognize(self,*args,**kwargs):
            began.set()
            assert release.wait(2)
            return super().recognize(*args,**kwargs)
    class Capture:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def grab(self,r): return np.zeros((50,100,4),dtype=np.uint8)
    session = OCRSession(SlowOCR,Capture,interval=.01)
    old = session.start(Rect(0,0,100,50))
    assert began.wait(1)
    session.pause()
    assert not session.current(old)
    new = session.start(Rect(-1000,-200,100,50))
    assert new != old and session.current(new)
    release.set()
    session.close()
    session.thread.join(1)
    assert not session.thread.is_alive()


def test_default_poll_waits_one_second_and_reuses_identical_image(monkeypatch):
    ocr = FakeOCR()
    frames = iter([0, 0, 1])
    class Capture:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def grab(self, region): return np.full((50, 100, 4), next(frames), dtype=np.uint8)
    session = OCRSession(lambda: ocr, Capture)
    session.region, session.state = Rect(0, 0, 100, 50), 'running'
    calls = []
    def rest(timeout):
        assert timeout == MVPOptions().interval_ms/1000 == 1
        calls.append(ocr.calls)
        if len(calls) == 3:
            session.shutdown = True
    monkeypatch.setattr(session.condition, 'wait', rest)
    session.run()
    assert calls == [1, 1, 2]


def test_invalid_area_does_not_start_a_worker():
    session = OCRSession()
    with pytest.raises(ValueError):
        session.start(Rect(0,0,0,50))
    assert session.thread is None


def test_settings_validate_and_preserve_previous_file_on_invalid_save(tmp_path):
    path = tmp_path/'settings.json'
    assert MVPOptions.load(path) == MVPOptions()
    options = MVPOptions(500,70)
    options.save(path)
    assert MVPOptions.load(path) == options
    for invalid in (MVPOptions(0,0),MVPOptions(250,101),MVPOptions(True,0)):
        with pytest.raises(ValueError):
            invalid.save(path)
        assert MVPOptions.load(path) == options
    path.write_text('{"interval_ms": "bad"}')
    with pytest.raises(ValueError):
        MVPOptions.load(path)
