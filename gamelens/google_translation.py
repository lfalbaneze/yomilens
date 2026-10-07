"""Google Tradutor web: somente texto, sem modelo local ou chave de API.

Endpoint web não documentado como API pública: pode mudar ou limitar acesso.
Não contorna bloqueios e não troca de serviço automaticamente.
"""
import json
import socket
import time
import threading
from urllib import error, parse, request
from .translator import TranslationError, TranslationResult, validate_response
from .ollama_translation import NoRedirect


GOOGLE_URL = 'https://translate.googleapis.com/translate_a/single'


class GoogleWebProvider:
    def __init__(self):
        self.opener = request.build_opener(NoRedirect())
        self.availability = 'Ainda não testado. Precisa de internet; envia somente os textos ao Google.'
        self.requests = 0
        self.disabled = False
        self.last_request = 0
        self.send_lock = threading.Lock()

    def translate(self, jobs, settings, stop, allowed):
        def check():
            if stop.is_set() or not allowed():
                raise TranslationError('Tradução pela internet cancelada.', 'cancelled')
            if self.disabled:
                raise TranslationError(self.availability, 'web_blocked')

        translations = {}
        try:
            for job in jobs:
                check()
                if not isinstance(job.text, str) or not job.text.strip() or len(job.text) > 5000:
                    raise TranslationError('Texto vazio ou longo demais para o Google Tradutor (máximo: 5000 caracteres).', 'web_input')
                # Sem rajadas, retentativas automáticas ou tentativas de contornar limites.
                with self.send_lock:
                    stop.wait(max(0, .25-(time.monotonic()-self.last_request)))
                    check()
                    self.requests += 1
                    self.last_request = time.monotonic()
                payload = parse.urlencode({'client': 'gtx', 'sl': settings.source, 'tl': settings.target,
                                           'dt': 't', 'q': job.text}).encode('utf-8')
                req = request.Request(GOOGLE_URL, data=payload,
                                      headers={'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
                with self.opener.open(req, timeout=12) as response:
                    raw = response.read(1_000_001)
                check()
                if len(raw) > 1_000_000:
                    raise TranslationError('Resposta do Google Tradutor grande demais.', 'web_response')
                data = json.loads(raw)
                if not isinstance(data, list) or not data or not isinstance(data[0], list) or not data[0]:
                    raise TranslationError('Resposta do Google Tradutor inválida; o serviço web pode ter mudado.', 'web_response')
                segments = data[0]
                if any(not isinstance(s, list) or not s or not isinstance(s[0], str) for s in segments):
                    raise TranslationError('Texto de tradução inválido no Google Tradutor.', 'web_response')
                text = ''.join(s[0] for s in segments)
                translations.update(validate_response({'translations': [{'id': job.block, 'text': text}]}, (job,)))
            check()
            if not self.disabled:
                self.availability = 'Google Tradutor respondeu à última solicitação.'
            return TranslationResult(translations)
        except error.HTTPError as exc:
            if 300 <= exc.code < 400 or exc.code in (403, 429):
                self.disabled = True
                self.availability = f'Google Tradutor limitou ou bloqueou o acesso (HTTP {exc.code}). Pause a tradução e aguarde; não haverá novos envios automáticos. Desligue/ligue Tradução para tentar novamente mais tarde.'
            elif not self.disabled:
                self.availability = f'Google Tradutor indisponível (HTTP {exc.code}).'
            raise TranslationError(self.availability, 'web_http') from None
        except (error.URLError, TimeoutError, socket.timeout):
            if not self.disabled:
                self.availability = 'Sem resposta do Google Tradutor. Confira a conexão com a internet e tente novamente.'
            raise TranslationError(self.availability, 'web_connection') from None
        except (ValueError, TypeError):
            if not self.disabled:
                self.availability = 'Resposta do Google Tradutor inválida; o serviço web pode ter mudado.'
            raise TranslationError(self.availability, 'web_response') from None
        except TranslationError as exc:
            if exc.kind != 'cancelled' and not self.disabled:
                self.availability = str(exc)
            raise
