"""Argos local, japonês → inglês → pt-BR. Downloads só no instalador explícito."""
import os
import logging
from pathlib import Path
from .translator import TranslationError, TranslationResult, validate_response


MODEL_DIR = Path(__file__).resolve().parent.parent / '.models' / 'argos'
PACKAGES = (('ja', 'en', '1.1'), ('en', 'pb', '1.9'))
SBD_DIR = MODEL_DIR / 'data' / 'argos-translate' / 'minisbd'
MENU_GLOSSARY = {'セーブ': 'Salvar', 'ロード': 'Carregar', '終了': 'Sair',
                 'ロ一ド': 'Carregar'}  # Confusão OCR observada entre 一 e ー neste menu.


def configure_argos():
    # Configuração restrita a este processo; nunca selecionar provedor remoto do Argos.
    os.environ.update({
        'XDG_DATA_HOME': str(MODEL_DIR / 'data'),
        'XDG_CACHE_HOME': str(MODEL_DIR / 'cache'),
        'XDG_CONFIG_HOME': str(MODEL_DIR / 'config'),
        'ARGOS_PACKAGES_DIR': str(MODEL_DIR / 'packages'),
        'ARGOS_MODEL_PROVIDER': 'OPENNMT', 'ARGOS_DEVICE_TYPE': 'cpu',
        'ARGOS_CHUNK_TYPE': 'MINISBD', 'ARGOS_COMPUTE_TYPE': 'int8',
        'ARGOS_INTER_THREADS': '1', 'ARGOS_INTRA_THREADS': '2',
        'ARGOS_BEAM_SIZE': '4', 'ARGOS_DEBUG': '0',
    })


class ArgosProvider:
    def __init__(self):
        self.availability = 'Offline. A primeira tradução carrega os modelos locais.'
        self.requests = 0
        self.stages = []

    def load(self):
        if any(not (SBD_DIR / f'{source}.onnx').is_file() for source, _, _ in PACKAGES):
            raise TranslationError('Modelos Argos ausentes. Execute python -m gamelens.argos_models.', 'argos_models')
        configure_argos()
        from argostranslate import package, translate
        from minisbd import SBDetect
        # O Argos registra frases completas em INFO; nossos logs guardam só IDs e tempos.
        logging.getLogger('argostranslate.utils').disabled = True
        installed = {(p.from_code, p.to_code, p.package_version): p for p in package.get_installed_packages()}
        stages = []
        for source, target, version in PACKAGES:
            pkg = installed.get((source, target, version))
            if pkg is None:
                raise TranslationError('Pacote Argos ausente. Execute python -m gamelens.argos_models.', 'argos_models')
            stage = translate.PackageTranslation(translate.Language(source, pkg.from_name),
                                                 translate.Language(target, pkg.to_name), pkg)
            # Arquivo local explícito evita download implícito durante uma tradução.
            stage.sentencizer.detector = SBDetect(str(SBD_DIR / f'{source}.onnx'), use_gpu=False, max_threads=2)
            stages.append(stage)
        self.stages = stages

    def translate(self, jobs, settings, stop, allowed):
        def check():
            if stop.is_set() or not allowed():
                raise TranslationError('Tradução Argos cancelada.', 'cancelled')
        try:
            check()
            if settings.source != 'ja' or settings.target != 'pt-BR':
                raise TranslationError('Estes pacotes Argos traduzem japonês para português brasileiro.', 'argos_language')
            if any(not isinstance(j.text, str) or not j.text.strip() or len(j.text) > 5000 for j in jobs):
                raise TranslationError('Texto vazio ou longo demais para o Argos (máximo: 5000 caracteres).', 'argos_input')
            values = []
            for job in jobs:
                check()
                self.requests += 1
                text = settings.glossary.get(job.text.strip())
                if text is None:
                    if not self.stages:
                        self.load()
                    text = job.text
                    for stage in self.stages:
                        check()
                        text = stage.translate(text)
                check()
                if not any(c.isalnum() for c in text):
                    raise TranslationError('Argos não produziu texto legível para este trecho.', 'argos_response')
                values.append({'id': job.block, 'text': text})
            result = validate_response({'translations': values}, jobs)
            self.availability = 'Argos respondeu localmente. Nenhum texto foi enviado pela internet.'
            return TranslationResult(result)
        except TranslationError as exc:
            if exc.kind != 'cancelled':
                self.availability = str(exc)
            raise
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            self.availability = f'Argos indisponível ({type(exc).__name__}). Confira a instalação e os modelos locais.'
            raise TranslationError(self.availability, 'argos_local') from exc
