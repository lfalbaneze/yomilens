from dataclasses import asdict, dataclass, field
from pathlib import Path
import json
import os
from .core import Rect, Region


@dataclass
class Settings:
    monitor: int = 0
    mode: str = 'monitor'
    regions: list = field(default_factory=list)
    reference: dict = field(default_factory=dict)
    source: str = 'ja'
    target: str = 'pt-BR'
    provider: str = 'openai'
    model: str = field(default_factory=lambda: os.environ.get('GAMELENS_MODEL', 'gpt-4.1-mini'))
    glossary: dict = field(default_factory=dict)
    capture_ms: int = 100
    ocr_ms: int = 500
    translation_ms: int = 250
    stable_ms: int = 400
    maximum_ms: int = 1800
    expiry_ms: int = 2000
    confidence: float = .65
    requests_minute: int = 30
    requests_session: int = 200
    opacity: int = 255
    background: str = '#161b22'
    foreground: str = '#ffffff'
    font: str = 'Segoe UI'
    font_size: int = 22
    min_font: int = 14
    margin: int = 5
    outline: int = 1
    game_title: str = ''
    hotkeys: list = field(default_factory=lambda: ['Ctrl+Alt+F8', 'Ctrl+Alt+F9', 'Ctrl+Alt+F10'])

    def validate(self):
        if self.source != 'ja' or self.target != 'pt-BR' or self.provider != 'openai' or self.mode not in ('monitor', 'regions'):
            raise ValueError('Este aplicativo implementa somente japonês → pt-BR pela OpenAI.')
        bounds = {'monitor': (0, 30), 'capture_ms': (40, 5000), 'ocr_ms': (100, 10000), 'translation_ms': (100, 10000), 'stable_ms': (100, 5000), 'maximum_ms': (200, 10000), 'expiry_ms': (200, 30000), 'requests_minute': (1, 1000), 'requests_session': (1, 100000), 'opacity': (0, 255), 'font_size': (14, 72), 'min_font': (10, 40), 'margin': (0, 30), 'outline': (0, 5)}
        for name, (low, high) in bounds.items():
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'Valor inválido: {name}')
        if not isinstance(self.confidence, (int, float)) or not .1 <= self.confidence <= 1:
            raise ValueError('Confiança inválida.')
        if self.min_font > self.font_size or self.maximum_ms < self.stable_ms or self.expiry_ms < self.ocr_ms:
            raise ValueError('Mínimo da fonte, espera máxima ou expiração incompatível.')
        if not isinstance(self.reference, dict):
            raise ValueError('Referência de monitor inválida.')
        if self.reference and any(type(self.reference.get(k)) is not int for k in ('left','top','width','height')):
            raise ValueError('Geometria do monitor de referência inválida.')
        if not isinstance(self.model, str) or not self.model.strip() or len(self.model) > 200:
            raise ValueError('Modelo inválido.')
        if not isinstance(self.font, str) or len(self.font) > 200 or not isinstance(self.game_title, str) or len(self.game_title) > 300:
            raise ValueError('Fonte ou janela inválida.')
        for color in (self.foreground, self.background):
            if not isinstance(color, str) or len(color) != 7 or color[0] != '#':
                raise ValueError('Use cores no formato #RRGGBB.')
            int(color[1:], 16)
        if not isinstance(self.glossary, dict) or len(self.glossary) > 200 or any(not isinstance(k, str) or not isinstance(v, str) or len(k) > 200 or len(v) > 200 for k, v in self.glossary.items()):
            raise ValueError('Glossário inválido; máximo 200 entradas.')
        if not isinstance(self.hotkeys, list) or len(self.hotkeys) != 3 or any(not isinstance(k, str) for k in self.hotkeys):
            raise ValueError('São necessários três atalhos.')
        if len(self.regions) > 32 or len({r.id for r in self.regions}) != len(self.regions):
            raise ValueError('Regiões duplicadas ou acima do limite de 32.')
        for r in self.regions:
            if not r.rect.valid() or not isinstance(r.id, str) or not isinstance(r.name, str) or len(r.name) > 100 or type(r.enabled) is not bool or type(r.dialogue) is not bool:
                raise ValueError('Região inválida.')
        return self

    def save(self, path):
        self.validate()
        path = Path(path)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(path)

    @classmethod
    def load(cls, path):
        path = Path(path)
        if path.stat().st_size > 256_000:
            raise ValueError('Perfil grande demais.')
        data = json.loads(path.read_text(encoding='utf-8'))
        data['regions'] = [Region(**{**r, 'rect': Rect(**r['rect'])}) for r in data.get('regions', [])]
        return cls(**data).validate()
