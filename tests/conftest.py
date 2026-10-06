"""A suíte unitária nunca acessa serviços reais; scripts nativos são opt-in."""
import pytest


@pytest.fixture(autouse=True)
def forbid_real_http(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('HTTP real recusado na suíte unitária; use transporte controlado ou script opt-in.')
    monkeypatch.setattr('urllib.request.OpenerDirector.open', forbidden)
