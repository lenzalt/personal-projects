"""
Testes do texto que vai para a IA (instruções + glossário).
Rodar: .venv\\Scripts\\python -m pytest
"""

from motor_ia.instrucoes import montar_instrucoes


def test_instrucoes_e_glossario_vao_juntos():
    texto = montar_instrucoes()
    assert "Você é a Dust AI" in texto           # instrucoes_sistema.md
    assert "Glossário de usinagem" in texto      # conhecimento/glossario.md
    assert "Metalon" in texto and "Tecnil" in texto


def test_instrucoes_vem_antes_do_glossario():
    texto = montar_instrucoes()
    assert texto.index("Você é a Dust AI") < texto.index("Glossário de usinagem")


def test_cadastro_entra_entre_instrucoes_e_glossario():
    from calculos.cadastro import carregar_oficina

    texto = montar_instrucoes(carregar_oficina("exemplo"))
    assert (texto.index("Você é a Dust AI") < texto.index("Cadastro da empresa")
            < texto.index("Glossário de usinagem"))


def test_comentarios_de_quem_edita_nao_chegam_na_ia():
    texto = montar_instrucoes()
    assert "<!--" not in texto
    assert "RASCUNHO" not in texto  # aviso que está só no comentário do glossário


def test_cada_tela_recebe_as_suas_instrucoes():
    cliente = montar_instrucoes(tela="cliente")
    equipe = montar_instrucoes(tela="equipe")
    assert "sempre com CLIENTES" in cliente and "calcular_orcamento" not in cliente
    assert "sempre com a EQUIPE" in equipe and "calcular_orcamento" in equipe
    assert "Você é a Dust AI" in cliente and "Você é a Dust AI" in equipe  # parte comum nas duas


def test_a_ia_recebe_o_dia_e_a_hora():
    from datetime import datetime

    from motor_ia.instrucoes import _agora

    assert "Hoje é domingo, 20/12/2026, e são 09:31" in _agora(datetime(2026, 12, 20, 9, 31))  # ela disse "sextou"
    for hora, cumprimento in ((4, "boa noite"), (5, "bom dia"), (12, "boa tarde"), (18, "boa noite")):
        assert f'desta hora é "{cumprimento}"' in _agora(datetime(2026, 12, 21, hora)), hora
    assert "## Agora" in montar_instrucoes()


def test_dicas_vao_para_a_ia_e_as_tabelas_nao():
    cliente = montar_instrucoes(tela="cliente")
    assert "Dicas de custo" in cliente and "Furo com medida de broca padrão" in cliente
    assert "Tabela de bitolas" not in cliente  # rascunhos/ não é lida: as tabelas ficam no código
