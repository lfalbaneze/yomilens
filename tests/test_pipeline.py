"""Provedor simulado somente em testes; produção não tem tradução fictícia."""
import queue
import threading
import time
from gamelens.config import Settings
from gamelens.core import Rect, Detection
from gamelens.engine import Engine, latest_put


def test_bounded_frame_queue():
    q = queue.Queue(1)
    for i in range(100):
        latest_put(q,i)
    assert q.qsize() == 1 and q.get() == 99


def test_real_worker_slow_provider_and_pause(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only-not-a-real-key')
    class SlowProvider:
        attempts = 0
        def translate(self,jobs,settings,stop,allowed):
            self.attempts += 1
            assert not stop.wait(.15)
            return {j.block:'Olá' for j in jobs}
    engine = Engine(Settings(),{},provider=SlowProvider())
    engine.allowed = lambda: not engine.stop_event.is_set()
    d = Detection('こんにちは',Rect(100,100,200,40),.95)
    engine.tracker.stable = 0
    engine.tracker.update([d])
    thread = threading.Thread(target=engine.translate_loop,daemon=True)
    thread.start()
    engine.schedule()
    deadline = time.monotonic()+2
    while time.monotonic() < deadline:
        with engine.lock:
            engine.tracker.update([d])
        engine.schedule()
        if any(b.translation for b in engine.tracker.blocks.values()):
            break
        time.sleep(.01)
    assert next(iter(engine.tracker.blocks.values())).translation == 'Olá'
    assert engine.provider.attempts == 1
    engine.stop()
    thread.join(1)
    assert not thread.is_alive() and not engine.tracker.blocks
