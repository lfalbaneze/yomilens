"""Tradução via Ollama loopback; sem proxy, cloud, chave ou fallback."""
import json
import logging
import re
import socket
import time
from urllib import request, error
from .translator import TranslationError, TranslationResult, validate_response
from .paths import FROZEN


OLLAMA_URL = 'http://127.0.0.1:11435' if FROZEN else 'http://127.0.0.1:11434'
OLLAMA_MODEL = 'qwen3:1.7b' if FROZEN else 'qwen3:8b'
LOCAL_MODELS = {'qwen3:8b': 'Qwen3 8B — 5,2 GB', 'translategemma:4b': 'TranslateGemma 4B — 3,3 GB'}
if FROZEN:
    LOCAL_MODELS = {OLLAMA_MODEL: 'Qwen3 1.7B — compacto, CPU — 1,4 GB'}
SOURCE_LANGUAGES = {
    'ja': ('Japonês', 'Japanese'), 'en': ('Inglês', 'English'),
    'es': ('Espanhol', 'Spanish'), 'fr': ('Francês', 'French'),
    'de': ('Alemão', 'German'), 'ko': ('Coreano', 'Korean'),
    'zh-Hans': ('Chinês simplificado', 'Chinese (Simplified)'),
    'ru': ('Russo', 'Russian'), 'ar': ('Árabe', 'Arabic'),
    'pt-BR': ('Português brasileiro', 'Brazilian Portuguese'),
}
if FROZEN:
    SOURCE_LANGUAGES = {key: SOURCE_LANGUAGES[key] for key in ('ja', 'en')}


def translation_prompt(text, source, glossary=None):
    name = SOURCE_LANGUAGES[source][1]
    instructions = ('This is video game dialogue. Use natural Brazilian Portuguese, translating idioms by meaning. '
                    'Preserve who performs each action and who is being addressed. ')
    if source == 'ja':
        terms = '; '.join(f'{key} = {value}' for key, value in (glossary or {}).items() if key in text)
        if terms:
            instructions += f'Use these term translations: {terms}. '
        # Exemplos de partículas evitam trocar o visitante pela pessoa visitada.
        instructions += ('Grammar examples: 先生に会いに来た = I came to see the teacher; '
                         '先生が会いに来た = The teacher came to see me; 見せて = Show me (not look). ')
    elif source == 'en':
        instructions += 'In game prices, gold is a currency (moedas de ouro). '
    # Formato oficial Ollama/TranslateGemma: uma mensagem, duas linhas vazias.
    return (f'You are a professional {name} ({source}) to Portuguese (pt-BR) translator. '
            f'Your goal is to accurately convey the meaning and nuances of the original {name} text '
            'while adhering to Portuguese grammar, vocabulary, and cultural sensitivities.\n'
            f'{instructions}'
            'Produce only the Portuguese translation, without any additional explanations or commentary. '
            f'Please translate the following {name} text into Portuguese:\n\n\n{text}')


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OllamaProvider:
    def __init__(self):
        self.opener = request.build_opener(request.ProxyHandler({}), NoRedirect())
        self.availability = 'Ainda não verificado. Clique Testar tradução; nenhum download é feito pelo app.'
        self.requests = self.input_tokens = self.output_tokens = 0

    def post(self, endpoint, payload):
        req = request.Request(OLLAMA_URL+endpoint, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                              headers={'Content-Type': 'application/json'})
        try:
            with self.opener.open(req, timeout=120) as response:
                raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise TranslationError('Resposta local grande demais.', 'local_response')
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get('error'):
                raise TranslationError('Ollama retornou uma resposta inválida ou falha de geração.', 'local_response')
            return data
        except error.HTTPError as exc:
            if exc.code == 404:
                raise TranslationError(f'Modelo local não encontrado. Execute: ollama pull {payload.get('model', OLLAMA_MODEL)}', 'local_model') from None
            if 300 <= exc.code < 400:
                raise TranslationError('Redirecionamento recusado: tradução local só acessa 127.0.0.1.', 'local_redirect') from None
            raise TranslationError(f'Ollama recusou o pedido (HTTP {exc.code}). Confira o serviço e a memória disponível.', 'local_service') from None
        except (error.URLError, TimeoutError, socket.timeout) as exc:
            timeout = isinstance(exc, (TimeoutError, socket.timeout)) or isinstance(getattr(exc, 'reason', None), (TimeoutError, socket.timeout))
            raise TranslationError('Timeout no Ollama. O modelo pode estar carregando ou sem recursos.' if timeout else
                                   f'Ollama indisponível em {OLLAMA_URL}. Aguarde o serviço local ou reinicie o aplicativo.', 'local_timeout' if timeout else 'local_connection') from None
        except (ValueError, TypeError):
            raise TranslationError('Ollama retornou JSON inválido.', 'local_response') from None

    def translate(self, jobs, settings, stop, allowed):
        def check():
            if stop.is_set() or not allowed():
                raise TranslationError('Envio local cancelado.', 'cancelled')
        model = settings.translation_model
        options = {'temperature': 0, 'num_ctx': 4096, 'num_predict': 1024}
        if settings.resource_mode != 'normal':
            # ponytail: limite de camadas, não de VRAM; ajustar após medir no jogo.
            options.update(num_gpu=8 if settings.resource_mode == 'balanced' else 0, num_thread=2)
        if FROZEN:
            options['num_gpu'] = 0
        usage, translations = {}, {}
        try:
            check()
            info = self.post('/api/show', {'model': model})
            if info.get('remote_host') or info.get('remote_model'):
                raise TranslationError(f'Modelo cloud/remoto recusado. Instale {model} localmente.', 'local_cloud')
            if not isinstance(info.get('details'), dict) or not info.get('model_info'):
                raise TranslationError('Ollama não confirmou os pesos locais do modelo.', 'local_model')
            self.availability = f'Ollama respondeu; modelo local {model} disponível.'
            # ponytail: um bloco por mensagem, como o modelo exige; paralelizar só após medir VRAM/latência.
            for job in jobs:
                check()
                known = settings.glossary.get(job.text.strip())
                if known is not None:
                    translations.update(validate_response({'translations': [{'id': job.block, 'text': known}]}, (job,)))
                    continue
                started = time.perf_counter()
                self.requests += 1
                data = self.post('/api/chat', {'model': model, 'stream': False, 'think': False,
                    'messages': [{'role': 'user', 'content': translation_prompt(job.text, settings.source, settings.glossary)}],
                    'options': options, 'keep_alive': '2m'})
                for native, common, attribute in (('prompt_eval_count', 'input_tokens', 'input_tokens'), ('eval_count', 'output_tokens', 'output_tokens')):
                    count = data.get(native)
                    if type(count) is int and count >= 0:
                        usage[common] = usage.get(common, 0)+count
                        setattr(self, attribute, getattr(self, attribute)+count)
                logging.getLogger('gamelens.mvp').info('LOCAL_TRANSLATION model=%s elapsed_ms=%.2f input_tokens=%s output_tokens=%s',
                    model, (time.perf_counter()-started)*1000, data.get('prompt_eval_count') if type(data.get('prompt_eval_count')) is int else 'unknown',
                    data.get('eval_count') if type(data.get('eval_count')) is int else 'unknown')
                message = data.get('message')
                if (data.get('model') != model or data.get('done') is not True or
                    data.get('done_reason', 'stop') != 'stop' or not isinstance(message, dict) or message.get('role') != 'assistant'):
                    raise TranslationError('Resposta local incompleta ou inválida; nenhuma tradução aplicada.', 'local_response')
                text = message.get('content')
                if isinstance(text, str):
                    # Qwen pode ecoar o controle ao final de uma tradução válida.
                    text = re.sub(r'\s*/(?:no_think|think)\s*$', '', text, flags=re.IGNORECASE).strip()
                if isinstance(text, str) and any(marker in text.lower() for marker in ('/no_think', '/think', '<think>', '</think>')):
                    raise TranslationError('Modelo retornou comandos internos em vez de uma tradução limpa.', 'local_response')
                translations.update(validate_response({'translations': [{'id': job.block, 'text': text}]}, (job,)))
            check()
            return TranslationResult(translations, usage)
        except TranslationError as exc:
            exc.usage = usage
            if exc.kind != 'cancelled':
                self.availability = str(exc)
            raise

