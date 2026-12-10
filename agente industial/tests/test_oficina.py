"""Tela Minha oficina: gravar o cadastro sem estragar o exemplo nem o arquivo."""

import pytest
from pydantic import ValidationError

from calculos import cadastro
from calculos.cadastro import Oficina, carregar_oficina, nome_oficina_ativa, salvar_oficina


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    """Pasta de oficinas de mentira, só com uma cópia do exemplo."""
    (tmp_path / "exemplo.toml").write_text(
        (cadastro.PASTA_OFICINAS / "exemplo.toml").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(cadastro, "PASTA_OFICINAS", tmp_path)
    monkeypatch.delenv("OFICINA", raising=False)
    return tmp_path


def test_salvar_grava_em_minha_oficina_e_o_exemplo_fica_igual(pasta):
    exemplo_antes = (pasta / "exemplo.toml").read_text(encoding="utf-8")
    dados = carregar_oficina("exemplo").model_dump()
    dados["nome"] = 'Usinagem "Silva" & Filhos'  # aspas e acento: o arquivo precisa continuar válido
    dados["ficticio"] = False
    dados["maquinas"]["torno_cnc"]["valor_hora"] = 155.5
    dados["maquinas"]["retifica_cilindrica"] = {"nome": "Retífica cilíndrica", "valor_hora": 130}
    del dados["materiais"]["celeron"]

    assert nome_oficina_ativa() == "exemplo"
    assert salvar_oficina(Oficina.model_validate(dados)) == "minha_oficina"
    assert nome_oficina_ativa() == "minha_oficina"
    assert (pasta / "exemplo.toml").read_text(encoding="utf-8") == exemplo_antes

    salva = carregar_oficina("minha_oficina")
    assert salva.nome == 'Usinagem "Silva" & Filhos'
    assert salva.maquinas["torno_cnc"].valor_hora == 155.5
    assert salva.maquinas["retifica_cilindrica"].nome == "Retífica cilíndrica"
    assert "celeron" not in salva.materiais
    assert salva.materiais["aco_1045"] == carregar_oficina("exemplo").materiais["aco_1045"]


def test_chave_que_quebraria_o_arquivo_e_recusada(pasta):
    dados = carregar_oficina("exemplo").model_dump()
    dados["maquinas"]['x]\nmargem_percentual = 0\n[y'] = {"nome": "Torno", "valor_hora": 1}
    with pytest.raises(ValidationError, match="Chave inválida"):
        Oficina.model_validate(dados)
    assert not (pasta / "minha_oficina.toml").exists()


def test_impostos_mais_margem_acima_de_100_e_recusado():
    dados = carregar_oficina("exemplo").model_dump()
    dados["margem_percentual"] = 90
    with pytest.raises(ValidationError, match="menos de 100%"):
        Oficina.model_validate(dados)


def test_com_oficina_exemplo_no_env_salvar_avisa_e_nao_grava(pasta, monkeypatch):
    # Caso da auditoria: o .env.exemplo trazia OFICINA=exemplo; salvar gravava em minha_oficina,
    # o exemplo continuava valendo e a tela dizia "Salvo".
    monkeypatch.setenv("OFICINA", "exemplo")
    with pytest.raises(ValueError, match="Apague essa linha do .env"):
        salvar_oficina(carregar_oficina("exemplo"))
    assert not (pasta / "minha_oficina.toml").exists()
