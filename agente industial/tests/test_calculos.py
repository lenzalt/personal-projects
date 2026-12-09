"""
Testes automáticos da calculadora. Rodar com:  .venv\\Scripts\\python -m pytest

Cada resultado esperado foi calculado À MÃO (a conta está no comentário),
para conferir que o código faz exatamente a mesma conta.
Os valores em R$ daqui são FICTÍCIOS, só para testar a matemática.
"""

import pytest

from calculos import (
    Material, Operacao, PedidoOrcamento, Terceiro,
    calcular_orcamento, peso_barra_redonda, peso_bloco, peso_tubo_redondo,
)
from calculos.orcamento import _r


# --- Peso --------------------------------------------------------------------

def test_peso_barra_redonda_eixo_50x300_aco():
    # π × 25² × 300 = 589.048,6 mm³  ×  7,85 ÷ 1.000.000  = 4,624 kg
    assert peso_barra_redonda("aco_carbono", 50, 300) == pytest.approx(4.624, abs=0.001)


def test_peso_bloco_chapa_100x10x1000_aco():
    # 100 × 10 × 1000 = 1.000.000 mm³  ×  7,85 ÷ 1.000.000  = 7,85 kg
    assert peso_bloco("aco_carbono", 100, 10, 1000) == pytest.approx(7.85)


def test_peso_tubo_60_parede_5_por_1m_aco():
    # π/4 × (60² − 50²) = 863,94 mm²  × 1000 = 863.938 mm³  × 7,85 ÷ 1.000.000 = 6,782 kg
    assert peso_tubo_redondo("aco_carbono", 60, 5, 1000) == pytest.approx(6.782, abs=0.001)


def test_peso_barra_redonda_50x300_poliacetal():
    # 589.048,6 mm³  ×  1,41 ÷ 1.000.000  = 0,831 kg
    assert peso_barra_redonda("poliacetal", 50, 300) == pytest.approx(0.831, abs=0.001)


def test_peso_aluminio_e_mais_leve_que_aco():
    assert peso_barra_redonda("aluminio", 50, 300) < peso_barra_redonda("aco_carbono", 50, 300)


@pytest.mark.parametrize("chamada", [
    lambda: peso_barra_redonda("aco_carbono", 0, 300),        # medida zero
    lambda: peso_bloco("aco_carbono", 100, -5, 1000),         # medida negativa
    lambda: peso_tubo_redondo("aco_carbono", 20, 10, 1000),   # parede maior que o raio
    lambda: peso_barra_redonda("titanio", 50, 300),           # material fora da tabela
])
def test_peso_recusa_dados_invalidos(chamada):
    with pytest.raises(ValueError):
        chamada()


# --- Orçamento ---------------------------------------------------------------

def test_exemplo_do_markup_divisor():
    # custo 1.000, impostos 10%, margem 15% -> 1.000 ÷ 0,75 = 1.333,33
    pedido = PedidoOrcamento(
        descricao_peca="teste", quantidade=1,
        terceiros=[Terceiro(descricao="custo fechado", valor_lote=1000)],
        impostos_percentual=10, margem_percentual=15,
    )
    r = calcular_orcamento(pedido)
    assert r.custo_total == 1000.00
    assert r.preco_total == 1333.33
    assert r.valor_impostos == 133.33
    assert r.valor_margem == 200.00


def test_orcamento_completo_eixo():
    pedido = PedidoOrcamento(
        descricao_peca="Eixo (valores fictícios)", quantidade=20,
        # 5 kg × 1,10 × R$ 10 × 20 = 1.100,00
        materiais=[Material(descricao="Barra", peso_kg_por_peca=5, preco_kg=10, perda_percentual=10)],
        # (1 h + 0,5 h × 20) = 11 h × R$ 100 = 1.100,00
        operacoes=[Operacao(descricao="Torneamento", setup_horas=1, horas_por_peca=0.5, valor_hora=100)],
        # R$ 5 × 20 + R$ 50 = 150,00
        terceiros=[Terceiro(descricao="Tratamento", valor_por_peca=5, valor_lote=50)],
        impostos_percentual=10, margem_percentual=15,
    )
    r = calcular_orcamento(pedido)
    assert r.custo_material == 1100.00
    assert r.custo_processos == 1100.00
    assert r.custo_terceiros == 150.00
    assert r.custo_total == 2350.00
    assert r.preco_total == 3133.33          # 2.350 ÷ 0,75
    assert r.preco_unitario == 156.67        # 3.133,33 ÷ 20
    assert r.valor_impostos == 313.33
    assert r.valor_margem == 470.00
    assert len(r.linhas) == 3


def test_setup_entra_uma_vez_por_lote():
    # Setup de 2 h não deve multiplicar pela quantidade: (2 + 0 × 10) × 50 = 100
    pedido = PedidoOrcamento(
        descricao_peca="teste", quantidade=10,
        operacoes=[Operacao(descricao="Setup", setup_horas=2, horas_por_peca=0, valor_hora=50)],
    )
    assert calcular_orcamento(pedido).custo_processos == 100.00


def test_impostos_mais_margem_nao_podem_passar_de_100():
    with pytest.raises(ValueError):
        PedidoOrcamento(descricao_peca="teste", quantidade=1, impostos_percentual=40, margem_percentual=60)


def test_quantidade_precisa_ser_positiva():
    with pytest.raises(ValueError):
        PedidoOrcamento(descricao_peca="teste", quantidade=0)


def test_arredondamento_comercial():
    assert _r(2.675) == 2.68   # o round() comum daria 2.67
    assert _r(0.125) == 0.13
