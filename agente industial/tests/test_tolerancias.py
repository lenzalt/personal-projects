"""
Tolerância ISO 286. Gabarito: as tabelas prontas da ISO 286-2 (cópia oficial IS 919 Part 2),
que a norma calcula do mesmo jeito que o nosso código (desvio fundamental + grau IT).
Rodar: .venv\\Scripts\\python -m pytest
"""

import pytest

from calculos.cadastro import carregar_oficina
from calculos.tolerancias import desvios
from motor_ia.ferramentas import executar


@pytest.mark.parametrize("classe, diametro, esperado", [
    ("h7", 50, (0, -25)),        # tabela 22
    ("H7", 50, (25, 0)),         # tabela 6
    ("g6", 50, (-9, -25)),       # tabela 21
    ("k6", 40, (18, 2)),         # tabela 24
    ("r6", 70, (62, 43)),        # tabela 27, faixa fina 65-80
    ("K7", 25, (6, -15)),        # tabela 8 (com Δ)
    ("M6", 300, (-9, -41)),      # tabela 9, caso especial da norma
    ("N9", 2, (-4, -29)),        # tabela 9
    ("P7", 450, (-45, -108)),    # tabela 10
    ("S7", 60, (-42, -72)),      # tabela 12 (faixa fina + Δ)
    ("js7", 25, (10.5, -10.5)),
])
def test_valores_da_norma(classe, diametro, esperado):
    assert desvios(classe, diametro) == esperado


def test_medida_na_divisa_fica_na_faixa_de_baixo():
    assert desvios("h7", 30) == (0, -21)   # Ø30 está em "acima de 18 até 30"
    assert desvios("h7", 30.01) == (0, -25)


@pytest.mark.parametrize("classe, diametro", [("h7", 600), ("h7", 0), ("K9", 40), ("x7", 20), ("h3", 20)])
def test_fora_da_tabela_vira_erro(classe, diametro):
    with pytest.raises(ValueError):
        desvios(classe, diametro)


def test_ferramenta_diz_o_tipo_do_ajuste():
    oficina = carregar_oficina("exemplo")
    tela = lambda classe, d: executar("tolerancia_iso", {"classe": classe, "diametro_mm": d}, oficina).para_tela
    assert "Eixo Ø50 h7: de 49,975 a 50,000 mm" in tela("h7", 50)
    assert "com folga: de 0,009 a 0,050 mm" in tela("H7/g6", 50)
    assert "de transição" in tela("H7/k6", 40)
    assert "com interferência (prensado): de 0,001 a 0,035 mm" in tela("H7/p6", 30)
    erro = executar("tolerancia_iso", {"classe": "h7/g6", "diametro_mm": 50}, oficina).para_ia["erro"]
    assert "maiúscula" in erro


def test_trava_pega_interferencia_chamada_de_folga():
    from motor_ia.gemini import _folga_num_prensado
    prensado = ["Ajuste com interferência (prensado): de 0,001 a 0,035 mm"]
    assert _folga_num_prensado("A folga mínima é de 0,001 mm e a máxima de 0,035 mm.", prensado)
    assert _folga_num_prensado("com folga de 0,001 a 0,035 mm", prensado)
    assert not _folga_num_prensado("Não há folga: a interferência fica entre 0,001 e 0,035 mm.", prensado)
    assert not _folga_num_prensado("folga de 0,009 a 0,050 mm", ["Ajuste com folga: de 0,009 a 0,050 mm"])
