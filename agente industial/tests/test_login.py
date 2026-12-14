"""Login da equipe (app.py): a ficha do cookie e para onde a tela volta depois da senha."""

from types import SimpleNamespace

import app


def _pedido(cookie: str | None) -> SimpleNamespace:
    return SimpleNamespace(cookies={} if cookie is None else {app.COOKIE_EQUIPE: cookie})


def test_so_entra_com_a_ficha_certa(monkeypatch):
    monkeypatch.setattr(app, "FICHA_EQUIPE", "abc123")
    assert app.logado(_pedido("abc123"))
    assert not app.logado(_pedido("abc124"))
    assert not app.logado(_pedido(None))
    assert not app.logado(_pedido("ç"))  # cookie estranho não derruba o servidor


def test_so_a_equipe_ve_a_troca_de_tela(monkeypatch):
    monkeypatch.setattr(app, "FICHA_EQUIPE", "abc123")
    assert app.status(_pedido("abc123"))["equipe"]
    assert not app.status(_pedido(None))["equipe"]  # o cliente não vê a troca


def test_sem_senha_no_env_ninguem_entra(monkeypatch):
    monkeypatch.setattr(app, "FICHA_EQUIPE", "")
    assert not app.logado(_pedido(""))


def test_depois_do_login_so_volta_para_tela_da_equipe():
    assert app.para_onde_voltar("/empresa") == "/empresa"
    assert app.para_onde_voltar("/proposta/12") == "/proposta/12"
    assert app.para_onde_voltar("https://site-falso.com") == "/equipe"
    assert app.para_onde_voltar("//site-falso.com") == "/equipe"
    assert app.para_onde_voltar("/equipe/../x") == "/equipe"
    assert app.para_onde_voltar("") == "/equipe"
