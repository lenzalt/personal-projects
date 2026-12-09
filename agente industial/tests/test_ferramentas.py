"""
Testes do cadastro da oficina e das ferramentas que a IA usa.
Rodar: .venv\\Scripts\\python -m pytest
"""

import json
import re

from calculos.cadastro import carregar_oficina
from motor_ia.ferramentas import FERRAMENTAS, descrever_cadastro, esquema_simples, executar

OFICINA = carregar_oficina("exemplo")

# O mesmo eixo da mensagem de teste (gabarito: R$ 4.507,32)
EIXO = {
    "descricao_peca": "Eixo SAE 1045 Ø50 x 500, pontas Ø40 h7",
    "quantidade": 20,
    "materiais": [{"material": "aco_1045", "forma": "barra_redonda",
                   "diametro_mm": 50.8, "comprimento_mm": 505}],
    "operacoes": [
        {"maquina": "serra_fita", "setup_horas": 0.2, "horas_por_peca": 0.1},
        {"maquina": "torno_cnc", "descricao": "desbaste e acabamento", "setup_horas": 1.5, "horas_por_peca": 0.4},
    ],
}


def test_cadastro_exemplo_e_ficticio():
    assert OFICINA.ficticio is True
    assert OFICINA.maquinas["torno_cnc"].valor_hora == 140
    assert OFICINA.materiais["aco_1045"].preco_kg == 9.50


def test_orcamento_com_valores_do_cadastro_bate_com_o_gabarito():
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert "erro" not in r.para_ia
    assert r.para_ia["preco_total"] == "R$ 4.507,32"
    assert r.para_ia["preco_por_peca"] == "R$ 225,37"
    assert "R$ 1.602,98" in r.para_tela          # material: 8,035 kg × 1,05 × 9,50 × 20
    assert "valores fictícios" in r.para_tela    # aviso sempre presente na oficina exemplo


def test_peso_informado_da_o_mesmo_resultado():
    pedido = {**EIXO, "materiais": [{"material": "aco_1045", "forma": "peso_informado", "peso_kg_por_peca": 8.035}]}
    assert executar("calcular_orcamento", pedido, OFICINA).para_ia["preco_total"] == "R$ 4.507,32"


def test_valor_dito_pela_pessoa_substitui_o_cadastro():
    pedido = {**EIXO, "margem_percentual": 25,
              "terceiros": [{"descricao": "Frete CIF", "valor_lote": 150}]}
    r = executar("calcular_orcamento", pedido, OFICINA)
    assert "Margem (25% do preço)" in r.para_tela
    assert "Frete CIF" in r.para_tela


def test_maquina_fora_do_cadastro_sem_valor_vira_erro_claro():
    pedido = {**EIXO, "operacoes": [{"maquina": "retifica", "setup_horas": 1, "horas_por_peca": 0.2}]}
    r = executar("calcular_orcamento", pedido, OFICINA)
    assert "não está no cadastro" in r.para_ia["erro"]
    assert r.para_tela is None


def test_maquina_fora_do_cadastro_com_valor_dito_funciona():
    pedido = {**EIXO, "operacoes": [{"maquina": "Retífica cilíndrica", "setup_horas": 1,
                                     "horas_por_peca": 0.2, "valor_hora": 200}]}
    assert "erro" not in executar("calcular_orcamento", pedido, OFICINA).para_ia


AÇO_52100 = {"material": "Aço 52100", "densidade_parecida": "aco_carbono",
             "forma": "barra_redonda", "diametro_mm": 50.8, "comprimento_mm": 505}


def test_material_fora_do_cadastro_sem_preco_pede_o_preco():
    r = executar("calcular_orcamento", {**EIXO, "materiais": [AÇO_52100]}, OFICINA)
    assert "pergunte à pessoa o preço do kg" in r.para_ia["erro"]


def test_material_fora_do_cadastro_sem_densidade_nao_vira_outro():
    r = executar("calcular_peso", {"material": "Aço 52100", "forma": "barra_redonda",
                                    "diametro_mm": 50, "comprimento_mm": 300}, OFICINA)
    assert "não troque por um parecido" in r.para_ia["erro"]


def test_material_fora_do_cadastro_com_preco_dito_funciona():
    pedido = {**EIXO, "materiais": [{**AÇO_52100, "preco_kg": 22}]}
    r = executar("calcular_orcamento", pedido, OFICINA, falas_da_pessoa="aço 52100 a R$ 22 o kg")
    assert "erro" not in r.para_ia
    assert "Aço 52100 (fora do cadastro)" in r.para_tela
    # o mesmo bruto do eixo (8,035 kg) com o preço dito: 8,035 × 1,05 × 22 × 20 = R$ 3.712,17
    assert "R$ 3.712,17" in r.para_tela


RETIFICA = {**EIXO, "operacoes": [{"maquina": "Retífica cilíndrica", "setup_horas": 0.5,
                                   "horas_por_peca": 0.2, "valor_hora": 120}]}


def test_trava_recusa_valor_da_hora_que_a_pessoa_nao_disse():
    # Caso real: a IA inventou R$ 120/h para uma retífica que não está no cadastro.
    falas = "Sou orçamentista. 5 pinos de aço 1020, bruto Ø30 x 100 mm, retífica: setup 0,5 h e 0,2 h por peça."
    r = executar("calcular_orcamento", RETIFICA, OFICINA, falas)
    assert "valor_hora de Retífica cilíndrica = 120" in r.para_ia["erro"]
    assert r.para_tela is None


def test_trava_aceita_valor_dito_pela_pessoa():
    falas = "Retífica: setup 0,5 h e 0,2 h por peça.\nA hora da retífica é R$ 120,00."
    assert "erro" not in executar("calcular_orcamento", RETIFICA, OFICINA, falas).para_ia


def test_trava_confere_margem_e_preco_do_kg():
    pedido = {**EIXO, "margem_percentual": 25,
              "materiais": [{**EIXO["materiais"][0], "preco_kg": 11.4}]}
    assert "erro" not in executar("calcular_orcamento", pedido, OFICINA,
                                  "Refaz com margem de 25% e aço a R$ 11,40/kg").para_ia
    erro = executar("calcular_orcamento", pedido, OFICINA, "Refaz com margem de 25%").para_ia["erro"]
    assert "preco_kg de aco_1045 = 11,4" in erro and "margem" not in erro


def test_trava_nao_atrapalha_quando_usa_o_cadastro():
    assert "erro" not in executar("calcular_orcamento", EIXO, OFICINA, "20 eixos, sem valores").para_ia


def test_numeros_escritos_de_varios_jeitos():
    from motor_ia.ferramentas import _numeros_no_texto
    numeros = _numeros_no_texto('R$ 150, 0,3 h, 1.500,50, 2.5 e Ø2"')
    assert {150, 0.3, 1500.5, 2.5, 2} <= numeros


def test_maquina_fora_do_cadastro_aparece_com_nome_legivel():
    pedido = {**EIXO, "operacoes": [{"maquina": "retifica_cilindrica", "descricao": "acabamento",
                                     "setup_horas": 1, "horas_por_peca": 0.2, "valor_hora": 200}]}
    memoria = executar("calcular_orcamento", pedido, OFICINA).para_tela
    assert "Retifica cilindrica: acabamento" in memoria
    assert "retifica_cilindrica" not in memoria


def test_chapa_mostra_a_espessura_por_extenso():
    r = executar("calcular_peso", {"material": "inox_304", "forma": "chapa_ou_bloco", "comprimento_mm": 250,
                                   "largura_mm": 250, "espessura_mm": 12}, OFICINA)
    assert r.para_ia["bruto"] == "Inox 304, chapa/bloco 250 x 250 mm, 12 mm de espessura"


def test_medida_faltando_vira_erro_claro():
    pedido = {**EIXO, "materiais": [{"material": "aco_1045", "forma": "barra_redonda", "diametro_mm": 50.8}]}
    assert "faltou: comprimento_mm" in executar("calcular_orcamento", pedido, OFICINA).para_ia["erro"]


def test_tempo_faltando_vira_erro_claro():
    pedido = {**EIXO, "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1.5}]}
    assert "horas_por_peca" in executar("calcular_orcamento", pedido, OFICINA).para_ia["erro"]


def test_calcular_peso():
    r = executar("calcular_peso", {"material": "aco_1045", "forma": "barra_redonda",
                                   "diametro_mm": 50, "comprimento_mm": 500, "quantidade": 20}, OFICINA)
    assert r.para_ia["peso_kg_por_peca"] == "7,707"
    assert r.para_ia["peso_total_kg"] == "154,14"
    # A conta vai para a tela escrita pelo código, sem preço (pode aparecer para cliente).
    assert "7,707 kg por peça × 20 pç = 154,14 kg" in r.para_tela
    assert "Densidade: 7,85 g/cm³" in r.para_tela
    assert "R$" not in r.para_tela


def test_a_ia_nunca_ve_os_valores_do_cadastro():
    texto = descrever_cadastro(OFICINA)
    assert "torno_cnc" in texto and "aco_1045" in texto
    assert not re.search(r"R\$\s*\d", texto)          # nenhum valor em reais
    assert "140.0" not in texto and "9.5" not in texto and "/h" not in texto and "/kg" not in texto


def test_esquemas_sem_referencias_internas():
    for ferramenta in FERRAMENTAS:
        texto = json.dumps(esquema_simples(ferramenta.entrada))
        assert "$ref" not in texto and "anyOf" not in texto


def test_trava_pega_preco_inventado_pela_ia():
    from motor_ia.ferramentas import reais_sem_fonte
    # Caso real: a IA escreveu R$ 380,48 sem usar a calculadora (o certo era R$ 345,25).
    memoria = "PREÇO TOTAL: R$ 345,25 (R$ 69,05 por peça)"
    falas = "Zincagem a R$ 1,50 por peça, frete de R$ 1.200,00"
    assert reais_sem_fonte("O valor total é de R$ 380,48.", memoria + falas) == ["380,48"]
    assert reais_sem_fonte("Total R$ 345,25 (R$ 69,05 por peça), zincagem R$ 1,50, frete R$ 1.200,00.",
                           memoria + falas) == []
    assert reais_sem_fonte("Sem valores aqui.", "") == []


def test_so_ferro_pede_para_confirmar_o_material():
    peso = {"material": "aco_1020", "forma": "barra_redonda", "diametro_mm": 60, "comprimento_mm": 200}
    r = executar("calcular_peso", peso, OFICINA, falas_da_pessoa="peso de um tarugo de ferro Ø60 x 200")
    assert "ferro fundido" in r.para_ia["erro"]
    respondeu = "peso de um tarugo de ferro Ø60 x 200\naço 1020"
    assert "erro" not in executar("calcular_peso", peso, OFICINA, falas_da_pessoa=respondeu).para_ia


def test_conferir_pedido_lista_o_que_falta():
    r = executar("conferir_pedido", {
        "descricao_peca": "Eixo 1045", "material": "aco_1045", "forma": "barra_redonda", "diametro_mm": 50.8,
        "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1.5}, {"maquina": "retifica_cilindrica"}],
    }, OFICINA)
    assert r.conferencia["falta"] == [
        "quantidade",
        "bruto: comprimento",
        "Torno CNC: horas por peça",
        "retifica cilindrica: setup, horas por peça, valor da hora (máquina fora do cadastro)",
    ]
    assert "Material: Aço SAE 1045" in r.conferencia["tenho"]


def test_conferir_pedido_completo_nao_falta_nada():
    r = executar("conferir_pedido", {**EIXO, "material": "aco_1045", "forma": "barra_redonda",
                                     "diametro_mm": 50.8, "comprimento_mm": 505}, OFICINA)
    assert r.conferencia["falta"] == []
    assert "Bruto: barra redonda Ø50,8 x 505 mm" in r.conferencia["tenho"]


def test_conferir_material_fora_do_cadastro_pede_preco():
    r = executar("conferir_pedido", {"material": "Aço 52100", "material_do_cliente": False}, OFICINA)
    assert "preço do kg de Aço 52100 (não está no cadastro)" in r.conferencia["falta"]
