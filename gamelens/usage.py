"""Consumo desta abertura; somente contagens recebidas, sem estimar tokens."""
from decimal import Decimal
import logging
import threading


# OpenAI Docs, preços Standard em USD / 1M tokens, conferidos em 2026-10-06:
# https://developers.openai.com/api/docs/models/gpt-4.1-mini
MODEL_PRICES = dict.fromkeys(('gpt-4.1-mini', 'gpt-4.1-mini-2025-04-14'), (.40, .10, 1.60))


def prices(options):
    if options.price_model != options.model:
        return None
    rates = (options.input_price, options.cached_input_price, options.output_price)
    if rates[0] <= 0 or rates[2] <= 0 or not 0 <= rates[1] <= rates[0]:
        return None
    return tuple(Decimal(str(rate)) for rate in rates)


class UsageBudget:
    def __init__(self, options, changed=lambda: None):
        # ponytail: consumo por abertura; persistir se o teto precisar sobreviver a reinícios.
        self.lock = threading.Lock()
        self.changed = changed
        self.limit = Decimal(str(options.budget_usd))
        self.requests = self.input = self.output = self.cached = self.unknown = 0
        self.cost = Decimal(0)

    def configure(self, options):
        with self.lock:
            self.limit = Decimal(str(options.budget_usd))

    def _reason(self, options):
        if self.unknown:
            return 'Consumo incompleto: houve pedido sem usage completo ou tarifa aplicável. Novos pedidos bloqueados nesta abertura; confira o consumo na OpenAI.'
        if self.cost >= self.limit:
            return 'Limite de custo estimado atingido. Novos pedidos bloqueados; aumente o limite em Configurações para continuar.'
        if prices(options) is None:
            return 'Tarifa não configurada para este modelo. Novos pedidos bloqueados; informe seus preços em Configurações.'
        return ''

    def reason(self, options):
        with self.lock:
            return self._reason(options)

    def begin(self, options):
        with self.lock:
            reason = self._reason(options)
            if reason:
                return reason
            self.requests += 1
        self.changed()
        return ''

    def record(self, options, usage, uncertain=True):
        with self.lock:
            incoming = usage.get('input_tokens', 0)
            outgoing = usage.get('output_tokens', 0)
            cached = usage.get('cached_tokens', 0)
            self.input += incoming
            self.output += outgoing
            self.cached += cached
            rates = prices(options)
            if rates is not None:
                self.cost += ((incoming-cached)*rates[0] + cached*rates[1] + outgoing*rates[2])/1_000_000
            # Não representar timeout, JSON inválido ou usage parcial como custo zero.
            if ((uncertain or usage) and not {'input_tokens', 'output_tokens'} <= usage.keys()) or (usage and rates is None):
                self.unknown += 1
            logging.getLogger('gamelens.mvp').info('API_USAGE requests=%s input_tokens=%s cached_tokens=%s output_tokens=%s estimated_usd=%s incomplete=%s',
                                                 self.requests, self.input, self.cached, self.output, self.cost, self.unknown)
        self.changed()

    def snapshot(self):
        with self.lock:
            return dict(requests=self.requests, input=self.input, output=self.output,
                        cached=self.cached, unknown=self.unknown, cost=self.cost, limit=self.limit)
