r"""
Testes da proposta (orçamento aprovado pela equipe).
Rodar: .venv\Scripts\python -m pytest
"""

from calculos.cadastro import carregar_oficina
from motor_ia.ferramentas import executar
from propostas import PedidoProposta, buscar, pagina, salvar
from tests.test_ferramentas import EIXO

OFICINA = carregar_oficina("exemplo")


def _pedido(**extras):
    r = executar("calcular_orcamento", EIXO, OFICINA)  # os números vêm da calculadora
    campos = {"cliente": "Cliente Teste", "prazo": "15 dias úteis", "pagamento": "28 dias"} | extras
    return PedidoProposta(item=r.orcamento, **campos)


def test_orcamento_traz_os_numeros_para_a_proposta():
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert r.orcamento["quantidade"] == 20
    assert r.orcamento["preco_total"] == 4507.32


def test_propostas_ganham_numeros_em_sequencia(tmp_path):
    arquivo = tmp_path / "propostas.jsonl"
    assert salvar(_pedido(), OFICINA, arquivo).numero == 1
    assert salvar(_pedido(cliente="Metalúrgica Teste"), OFICINA, arquivo).numero == 2
    assert buscar(2, arquivo).cliente == "Metalúrgica Teste"
    assert buscar(3, arquivo) is None


def test_pagina_mostra_preco_de_venda_e_nao_mostra_custo(tmp_path):
    html = pagina(salvar(_pedido(), OFICINA, tmp_path / "p.jsonl"))
    assert "R$ 4.507,32" in html and "R$ 225,37" in html
    assert "Custo" not in html and "Margem" not in html and "R$ 140" not in html
    assert "15 dias úteis" in html and "28 dias" in html
    assert "valores fictícios" in html          # oficina exemplo sempre avisa
    assert "15 dias" in html


def test_pagina_nao_deixa_injetar_codigo(tmp_path):
    html = pagina(salvar(_pedido(cliente="<script>alert(1)</script>"), OFICINA, tmp_path / "p.jsonl"))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_proposta_exige_cliente_prazo_e_pagamento():
    import pytest
    from pydantic import ValidationError
    for campo in ("cliente", "prazo", "pagamento"):
        with pytest.raises(ValidationError):
            _pedido(**{campo: "   "})
    _pedido(observacoes="")  # observações continuam opcionais


def test_calculo_mostra_trabalho_parecido_ja_aprovado(propostas_de_teste):
    salvar(_pedido(), OFICINA, propostas_de_teste)  # eixo 1045, barra Ø50,8 x 505
    outro = {**EIXO, "materiais": [{**EIXO["materiais"][0], "material": "aco_4140"}]}
    salvar(PedidoProposta(item=executar("calcular_orcamento", outro, OFICINA).orcamento,
                          cliente="C", prazo="P", pagamento="P"), OFICINA, propostas_de_teste)
    longe = {**EIXO, "materiais": [{**EIXO["materiais"][0], "comprimento_mm": 1000}]}
    salvar(PedidoProposta(item=executar("calcular_orcamento", longe, OFICINA).orcamento,
                          cliente="C", prazo="P", pagamento="P"), OFICINA, propostas_de_teste)

    parecido = {**EIXO, "materiais": [{**EIXO["materiais"][0], "diametro_mm": 55, "comprimento_mm": 480}]}
    memoria = executar("calcular_orcamento", parecido, OFICINA).para_tela
    assert "TRABALHOS PARECIDOS" in memoria
    assert "nº 0001" in memoria and "R$ 225,37/pç" in memoria
    assert "nº 0002" not in memoria  # outro material
    assert "nº 0003" not in memoria  # comprimento quase o dobro


def test_sem_proposta_parecida_nao_mostra_nada():
    assert "PARECIDOS" not in executar("calcular_orcamento", EIXO, OFICINA).para_tela


def test_apagar_uma_proposta_nao_repete_numero(tmp_path):
    # Caso da auditoria: com 3 propostas e a nº 0002 apagada, a próxima virava nº 0003 de novo.
    arquivo = tmp_path / "propostas.jsonl"
    for _ in range(3):
        salvar(_pedido(), OFICINA, arquivo)
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    arquivo.write_text(linhas[0] + "\n" + linhas[2] + "\n", encoding="utf-8")
    assert salvar(_pedido(), OFICINA, arquivo).numero == 4


def test_arquivo_de_propostas_estragado_nao_derruba_o_orcamento(propostas_de_teste):
    # Caso da auditoria: uma linha cortada fazia todo orçamento virar "Erro interno na calculadora".
    salvar(_pedido(), OFICINA, propostas_de_teste)
    with propostas_de_teste.open("a", encoding="utf-8") as f:
        f.write('{"item": {"descricao_peca": "Eixo cort')
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert "erro" not in r.para_ia and r.orcamento["preco_total"] == 4507.32
