from __future__ import annotations

from dataclasses import dataclass
from collections import OrderedDict
import json
import math
import time
import uuid


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    def intersection(self, other):
        w = max(0, min(self.x + self.w, other.x + other.w) - max(self.x, other.x))
        h = max(0, min(self.y + self.h, other.y + other.h) - max(self.y, other.y))
        return w * h

    def overlap(self, other):
        return self.intersection(other) / max(1, min(self.w * self.h, other.w * other.h))

    def contains(self, x, y):
        return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.h

    def valid(self):
        return all(math.isfinite(v) for v in (self.x, self.y, self.w, self.h)) and self.w > 0 and self.h > 0

    def local(self, origin, scale=1):
        return Rect((self.x - origin.x) / scale, (self.y - origin.y) / scale, self.w / scale, self.h / scale)


@dataclass
class Region:
    id: str
    name: str
    rect: Rect
    enabled: bool = True
    dialogue: bool = False


@dataclass(frozen=True)
class Detection:
    text: str
    rect: Rect
    confidence: float
    region: str = 'monitor'
    dialogue: bool = False


def deduplicate(detections):
    result = []
    for d in sorted(detections, key=lambda d: -d.confidence):
        if not any(d.rect.overlap(r.rect) > .65 for r in result):
            result.append(d)
    return sorted(result, key=lambda d: (d.rect.y, d.rect.x))


def group_dialogue(detections):
    """Só agrupa regiões explicitamente marcadas como diálogo; menus ficam independentes."""
    result = [d for d in detections if not d.dialogue]
    for region in {d.region for d in detections if d.dialogue}:
        lines = sorted((d for d in detections if d.region == region and d.dialogue), key=lambda d: (d.rect.y, d.rect.x))
        groups = []
        for line in lines:
            # ponytail: agrupamento horizontal conservador; layout semântico se fontes complexas exigirem.
            if groups and line.rect.h < line.rect.w and groups[-1][-1].rect.h < groups[-1][-1].rect.w:
                prev = groups[-1][-1].rect
                if abs(line.rect.x - prev.x) < max(prev.h, line.rect.h) and 0 <= line.rect.y - (prev.y + prev.h) < prev.h * .7:
                    groups[-1].append(line)
                    continue
            groups.append([line])
        for group in groups:
            x, y = min(d.rect.x for d in group), min(d.rect.y for d in group)
            right = max(d.rect.x + d.rect.w for d in group)
            bottom = max(d.rect.y + d.rect.h for d in group)
            result.append(Detection('\n'.join(d.text for d in group), Rect(x, y, right-x, bottom-y), min(d.confidence for d in group), region, True))
    return deduplicate(result)


def infer_wrapped_dialogue(detections):
    """No monitor inteiro, só junta continuação longa com pontuação final explícita."""
    ordered = sorted(detections, key=lambda d: (d.rect.y, d.rect.x))
    output = []
    index = 0
    while index < len(ordered):
        a = ordered[index]
        if index+1 < len(ordered):
            b = ordered[index+1]
            # ponytail: pontuação/alinhamento inferem quebra; use regiões marcadas para diálogos ambíguos.
            if (a.region == b.region and len(a.text) >= 10 and len(b.text) >= 5
                    and a.text[-1] not in '。！？?!.' and b.text[-1] in '。！？?!.'
                    and a.rect.w > a.rect.h*4 and b.rect.w > b.rect.h*3
                    and abs(a.rect.x-b.rect.x) < a.rect.h*.4
                    and 0 <= b.rect.y-a.rect.y-a.rect.h <= a.rect.h*.55):
                output.append(Detection(a.text+'\n'+b.text,Rect(a.rect.x,a.rect.y,max(a.rect.w,b.rect.w),b.rect.y+b.rect.h-a.rect.y),min(a.confidence,b.confidence),a.region,True))
                index += 2
                continue
        output.append(a)
        index += 1
    return output


@dataclass
class Block:
    id: str
    detection: Detection
    revision: int
    seen: float
    changed: float
    burst: float
    translation: str = ''
    pending: int = 0
    retry_at: float = 0
    context: tuple = ()
    status: str = 'Detectado'
    error: str = ''
    ocr_ms: float = 0
    capture_ms: float = 0


@dataclass(frozen=True)
class Job:
    session: str
    block: str
    revision: int
    text: str
    context: tuple
    region: str


class Tracker:
    def __init__(self, stable=.35, maximum=1.5, expiry=1.2):
        self.session = uuid.uuid4().hex
        self.blocks: dict[str, Block] = {}
        self.stable, self.maximum, self.expiry = stable, maximum, expiry

    def update(self, detections, now=None, *, snapshot=False):
        now = time.monotonic() if now is None else now
        used = set()
        for d in detections if snapshot else deduplicate(detections):
            candidates = [b for b in self.blocks.values() if b.id not in used and b.detection.rect.overlap(d.rect) > .45]
            b = max(candidates, key=lambda b: (b.detection.text == d.text, b.detection.rect.overlap(d.rect)), default=None)
            if b is None:
                b = Block(uuid.uuid4().hex, d, 1, now, now, now)
                self.blocks[b.id] = b
            else:
                old = b.detection
                # Recortes sobrepostos podem alternar a confiança: mantenha o dono espacial já escolhido.
                d = Detection(d.text, d.rect, d.confidence, d.region if snapshot else old.region, d.dialogue if snapshot else old.dialogue)
                if snapshot and not d.dialogue:
                    b.context = ()
                if d.text != old.text:
                    continuing = d.text.startswith(old.text) and now - b.changed < self.maximum
                    if old.dialogue and d.dialogue and b.translation and not continuing:
                        b.context = (*b.context, (old.text, b.translation))[-2:]
                    # Uma oscilação de OCR também pertence ao mesmo período de estabilização.
                    if b.translation or b.pending:
                        b.burst = now
                    b.revision += 1
                    b.changed = now
                    b.translation = ''
                    b.pending = 0
                    b.retry_at = 0
                    b.status, b.error = 'Detectado', ''
                # Segura pequenas oscilações sem impedir movimentação real.
                r = old.rect if not snapshot and abs(old.rect.x-d.rect.x) < 4 and abs(old.rect.y-d.rect.y) < 4 and abs(old.rect.w-d.rect.w) < 6 and abs(old.rect.h-d.rect.h) < 6 else d.rect
                b.detection = Detection(d.text, r, d.confidence, d.region, d.dialogue)
                b.seen = now
            used.add(b.id)
        if snapshot:
            # Snapshot de uma única área: texto ausente desaparece imediatamente.
            self.blocks = {k: b for k, b in self.blocks.items() if k in used}
        else:
            self.expire(now)

    def expire(self, now=None):
        now = time.monotonic() if now is None else now
        self.blocks = {k: b for k, b in self.blocks.items() if now - b.seen <= self.expiry}

    def jobs(self, now=None, limit=16):
        now = time.monotonic() if now is None else now
        jobs = []
        for b in self.blocks.values():
            if b.translation or b.pending == b.revision or now < b.retry_at:
                continue
            if now - b.changed < self.stable and now - b.burst < self.maximum:
                continue
            b.pending = b.revision
            b.burst = now
            jobs.append(Job(self.session, b.id, b.revision, b.detection.text, b.context, b.detection.region))
            if len(jobs) == limit:
                break
        return jobs

    def current(self, job):
        b = self.blocks.get(job.block)
        return bool(job.session == self.session and b and b.revision == job.revision and b.detection.text == job.text)

    def apply(self, job, text):
        if self.current(job):
            b = self.blocks[job.block]
            b.translation, b.pending = text, 0
            b.burst = b.changed
            return True
        return False

    def fail(self, job, now=None):
        if self.current(job):
            b = self.blocks[job.block]
            b.pending = 0
            b.retry_at = (time.monotonic() if now is None else now) + 5


class TranslationCache:
    def __init__(self, capacity=512):
        self.values = OrderedDict()
        self.capacity = capacity

    @staticmethod
    def key(job, settings):
        # Ollama recebe só a fala atual; histórico não deve impedir reaproveitamento.
        context = () if settings.provider in ('ollama', 'google', 'argos') else job.context
        return json.dumps([job.text, getattr(settings, 'source', 'ja'), getattr(settings, 'target', 'pt-BR'), settings.provider, getattr(settings, 'translation_model', settings.model), sorted(settings.glossary.items()), context], ensure_ascii=False)

    def get(self, key):
        value = self.values.get(key)
        if value is not None:
            self.values.move_to_end(key)
        return value

    def put(self, key, value):
        self.values[key] = value
        self.values.move_to_end(key)
        while len(self.values) > self.capacity:
            self.values.popitem(last=False)
