"""Contrato HTTPS e falhas, com transporte simulado explicitamente nos testes."""
import json
import threading
from urllib.error import HTTPError, URLError
import pytest
from gamelens.config import Settings
from gamelens.core import Tracker, Detection, Rect
from gamelens.translator import OpenAIProvider, TranslationError


def jobs():
    tracker = Tracker(stable=0)
    tracker.update([Detection('こんにちは',Rect(0,0,100,30),.9)],now=0)
    return tracker.jobs(now=0)


def test_responses_contract(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only-key')
    batch = jobs()
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self,n):
            return json.dumps({'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps({'translations':[{'id':batch[0].block,'text':'Olá'}]})}]}]}).encode()
    def urlopen(req,timeout):
        payload = json.loads(req.data)
        assert req.full_url == 'https://api.openai.com/v1/responses'
        assert payload['store'] is False
        assert payload['text']['format']['strict'] is True
        assert 'image' not in payload
        assert json.loads(payload['input'])['blocks'][0]['id'] == batch[0].block
        return Response()
    monkeypatch.setattr('gamelens.translator.request.urlopen',urlopen)
    provider = OpenAIProvider()
    assert provider.translate(batch,Settings(),threading.Event(),lambda: True)[batch[0].block] == 'Olá'
    assert provider.attempts == 1


def test_authentication_disables_further_scheduling(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only-key')
    def reject(*args,**kwargs):
        raise HTTPError('https://api.openai.com',401,'Unauthorized',{},None)
    monkeypatch.setattr('gamelens.translator.request.urlopen',reject)
    provider = OpenAIProvider()
    with pytest.raises(TranslationError,match='Autenticação'):
        provider.translate(jobs(),Settings(),threading.Event(),lambda: True)
    assert provider.attempts == 1 and provider.disabled


def test_retries_are_bounded(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only-key')
    def reject(*args,**kwargs):
        raise URLError('simulated offline')
    monkeypatch.setattr('gamelens.translator.request.urlopen',reject)
    class NoWait:
        def is_set(self): return False
        def wait(self,n): return False
    provider = OpenAIProvider()
    with pytest.raises(TranslationError,match='conexão'):
        provider.translate(jobs(),Settings(),NoWait(),lambda: True)
    assert provider.attempts == 3


def test_missing_key_keeps_provider_unavailable(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    provider = OpenAIProvider()
    with pytest.raises(TranslationError,match='Sem OPENAI_API_KEY'):
        provider.translate(jobs(),Settings(),threading.Event(),lambda: True)
    assert provider.attempts == 0
