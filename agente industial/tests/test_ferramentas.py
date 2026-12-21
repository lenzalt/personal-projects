"""
Testes do cadastro da oficina e das ferramentas que a IA usa.
Rodar: .venv\\Scripts\\python -m pytest
"""

import json
import re

from calculos.cadastro import MaterialCadastro, carregar_oficina
from motor_ia.ferramentas import FERRAMENTAS, descrever_cadastro, esquema_simples, executar

OFICINA = carregar_oficina("exemplo")

# O mesmo eixo da mensagem de teste (gabarito: R$ 4.507,40)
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
TEMPOS = "\nSerra: setup 0,2 h e 0,1 h por peça. Torno: setup 1,5 h e 0,4 h por peça."  # os do EIXO, como a pessoa diria


def test_cadastro_exemplo_e_ficticio():
    assert OFICINA.ficticio is True
    assert OFICINA.maquinas["torno_cnc"].valor_hora == 140
    assert OFICINA.materiais["aco_1045"].preco_kg == 9.50


def test_orcamento_com_valores_do_cadastro_bate_com_o_gabarito():
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert "erro" not in r.para_ia
    assert r.para_ia["preco_total"] == "R$ 4.507,40"
    assert r.para_ia["preco_por_peca"] == "R$ 225,37"
    assert "R$ 1.602,98" in r.para_tela          # material: 8,035 kg × 1,05 × 9,50 × 20
    assert "valores fictícios" in r.para_tela    # aviso sempre presente na oficina exemplo


def test_o_codigo_diz_o_que_mais_custou_e_se_o_setup_pesou():
    def para_ia(quantidade):
        return executar("calcular_orcamento", {**EIXO, "quantidade": quantidade}, OFICINA).para_ia
    # 20 peças: material R$ 1.602,98 de R$ 4.507,40 (torno: 9,5 h × 140 = 1.330); setup 1,7 h de 11,7 h
    assert para_ia(20)["o_que_mais_custou"] == "Aço SAE 1045, 36% do preço total"
    assert "O setup foi a menor parte do tempo de máquina: não fale dele." in para_ia(20)["aviso"]
    # 1 peça: torno 1,9 h × 140 = R$ 266 de R$ 535,51 (material: 80,15); setup 1,7 h de 2,2 h
    assert para_ia(1)["o_que_mais_custou"] == "Torno CNC, 50% do preço total"
    assert "O setup foi a maior parte do tempo de máquina (1,7 h de 2,2 h)." in para_ia(1)["aviso"]


def test_peso_informado_da_o_mesmo_resultado():
    pedido = {**EIXO, "materiais": [{"material": "aco_1045", "forma": "peso_informado", "peso_kg_por_peca": 8.035}]}
    assert executar("calcular_orcamento", pedido, OFICINA).para_ia["preco_total"] == "R$ 4.507,40"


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
    r = executar("calcular_orcamento", pedido, OFICINA, falas_da_pessoa="aço 52100 a R$ 22 o kg" + TEMPOS)
    assert "erro" not in r.para_ia
    assert "Aço 52100 (fora do cadastro)" in r.para_tela
    # o mesmo bruto do eixo (8,035 kg) com o preço dito: 8,035 × 1,05 × 22 × 20 = R$ 3.712,17
    assert "R$ 3.712,17" in r.para_tela


RETIFICA = {**EIXO, "operacoes": [{"maquina": "Retífica cilíndrica", "setup_horas": 0.5,
                                   "horas_por_peca": 0.2, "valor_hora": 120}]}


def test_trava_recusa_valor_da_hora_que_a_pessoa_nao_disse():
    # Caso real: a IA inventou R$ 120/h para uma retífica que não está no cadastro.
    falas = "Sou orçamentista. 5 pinos de aço 1045, bruto Ø30 x 100 mm, retífica: setup 0,5 h e 0,2 h por peça."
    r = executar("calcular_orcamento", RETIFICA, OFICINA, falas)
    assert "valor_hora de Retífica cilíndrica = 120" in r.para_ia["erro"]
    assert r.para_tela is None


def test_trava_aceita_valor_dito_pela_pessoa():
    falas = "Eixos de 1045. Retífica: setup 0,5 h e 0,2 h por peça.\nA hora da retífica é R$ 120,00."
    assert "erro" not in executar("calcular_orcamento", RETIFICA, OFICINA, falas).para_ia


def test_trava_confere_margem_e_preco_do_kg():
    pedido = {**EIXO, "margem_percentual": 25,
              "materiais": [{**EIXO["materiais"][0], "preco_kg": 11.4}]}
    assert "erro" not in executar("calcular_orcamento", pedido, OFICINA,
                                  "Refaz com margem de 25% e aço 1045 a R$ 11,40/kg" + TEMPOS).para_ia
    erro = executar("calcular_orcamento", pedido, OFICINA, "Refaz o 1045 com margem de 25%").para_ia["erro"]
    assert "preco_kg de aco_1045 = 11,4" in erro and "margem" not in erro


def test_trava_nao_atrapalha_quando_usa_o_cadastro():
    assert "erro" not in executar("calcular_orcamento", EIXO, OFICINA, "20 eixos de 1045, sem valores" + TEMPOS).para_ia


def test_avisa_quando_o_bruto_da_conta_a_pessoa_nao_disse():
    def aviso(diametro, comprimento, falas, com_arquivo=False):
        pedido = {**EIXO, "materiais": [{"material": "aco_1045", "forma": "barra_redonda",
                                         "diametro_mm": diametro, "comprimento_mm": comprimento}]}
        orcamento = executar("calcular_orcamento", pedido, OFICINA, "Eixo 1045, " + falas + TEMPOS, com_arquivo).orcamento
        assert orcamento["preco_total"]  # só avisa: a conta sai do mesmo jeito
        return orcamento.get("bruto_sem_confirmar", "")
    assert "barra redonda Ø33,34 x 125 mm" in aviso(33.34, 125, "Ø32 x 120")
    assert "Ø32 x 125" in aviso(32, 125, "bruto Ø32 x 120")  # o comprimento também conta
    for falas, d, c in (("bruto Ø32 x 120", 32, 120), ('barra de 1.5/16" x 125', 33.34, 125),
                        ('barra de 2" por 50 cm', 50.8, 500), ("barra 3/4 com 1,5 m", 19.05, 1500)):
        assert aviso(d, c, falas) == "", falas
    assert aviso(33.34, 125, "segue o desenho", com_arquivo=True) == ""  # a medida pode estar no desenho
    # aceitou a barra sugerida na última mensagem: não pergunta de novo. Na primeira, "pode" é só jeito de pedir
    pedido = {**EIXO, "materiais": [{**EIXO["materiais"][0], "diametro_mm": 33.34, "comprimento_mm": 125}]}
    for falas, avisa in ((f"Eixo 1045 Ø32 x 120{TEMPOS}\npode ser a trefilada", False),
                         ("Pode orçar eixo 1045 Ø32 x 120? " + TEMPOS.strip(), True)):
        assert ("bruto_sem_confirmar" in executar("calcular_orcamento", pedido, OFICINA, falas).orcamento) is avisa, falas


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


def test_trava_pega_peso_feito_de_cabeca():
    from motor_ia.ferramentas import pesos_sem_fonte
    # Caso real (07/12): a calculadora daria 5,947 kg e 23,788 kg; a IA escreveu 5,90 e 23,60 de cabeça.
    memoria = "Peso: 5,947 kg por peça × 4 pç = 23,788 kg"
    assert pesos_sem_fonte("Cada flange pesa 5,90 kg (total de 23,60 kg).", memoria) == ["5,90", "23,60"]
    assert pesos_sem_fonte("Pesa 5,95 kg (uns 6 kg, ou 5,9 kg); 23,79 kg no total.", memoria) == []
    assert pesos_sem_fonte("O inox fica R$ 32,00/kg.", "") == []  # preço do kg não é peso
    assert pesos_sem_fonte("Uns 2 quilos, como você disse.", "a peça tem 2 kg") == []


def test_so_ferro_pede_para_confirmar_o_material():
    peso = {"material": "aco_1020", "forma": "barra_redonda", "diametro_mm": 60, "comprimento_mm": 200}
    r = executar("calcular_peso", peso, OFICINA, falas_da_pessoa="peso de um tarugo de ferro Ø60 x 200")
    assert "ferro fundido" in r.para_ia["erro"]
    respondeu = "peso de um tarugo de ferro Ø60 x 200\naço 1020"
    assert "erro" not in executar("calcular_peso", peso, OFICINA, falas_da_pessoa=respondeu).para_ia


def test_inox_sem_o_tipo_pede_para_confirmar():
    # Erro real da prova (12/12/2026): a pessoa disse só "inox" e a IA pesou como 304.
    chapa = {"material": "inox_304", "forma": "chapa_ou_bloco", "largura_mm": 300, "espessura_mm": 6,
             "comprimento_mm": 200}
    pergunta = "Quanto pesa uma chapa de inox de 300 x 200 x 6 mm?"
    assert "pergunte qual" in executar("calcular_peso", chapa, OFICINA, falas_da_pessoa=pergunta).para_ia["erro"]
    livre = {**chapa, "material": "Inox", "densidade_parecida": "inox_304"}  # nem com um nome sem o tipo
    assert "pergunte qual" in executar("calcular_peso", livre, OFICINA, falas_da_pessoa=pergunta).para_ia["erro"]
    for disse in (pergunta + "\n304", "chapa de inox alimentício de 300 x 200 x 6"):
        assert "erro" not in executar("calcular_peso", chapa, OFICINA, falas_da_pessoa=disse).para_ia
    # A troca do 303 pelo 304 também é barrada; a tolerância não depende do material e passa.
    pino = "Vou fazer um pino de inox 303 com Ø20 pronto. De que barra ele sai?"
    trocou = executar("sugerir_barra", {"material": "inox_304", "diametro_pronto_mm": 20}, OFICINA, falas_da_pessoa=pino)
    assert "inox_304" in trocou.para_ia["erro"]
    assert "erro" not in executar("sugerir_barra", {"material": "inox_303", "diametro_pronto_mm": 20}, OFICINA,
                                  falas_da_pessoa=pino).para_ia
    assert "erro" not in executar("tolerancia_iso", {"classe": "h7", "diametro_mm": 25}, OFICINA,
                                  falas_da_pessoa="eixo de inox Ø25 h7").para_ia


def _peso_da_barra(material: str, falas: str, oficina=OFICINA, **extra) -> dict:
    pedido = {"material": material, "forma": "barra_redonda", "diametro_mm": 50, "comprimento_mm": 300}
    return executar("calcular_peso", pedido, oficina, falas, **extra).para_ia


def test_aco_e_aluminio_sem_o_tipo_pedem_para_confirmar():
    assert "pergunte qual (1020" in _peso_da_barra("aco_1020", "Quanto pesa uma barra de aço Ø50 x 300?")["erro"]
    assert "pergunte qual (6351" in _peso_da_barra("aluminio_6351", "Quanto pesa um tarugo de alumínio Ø50?")["erro"]
    # O tipo dito de vários jeitos passa; "13 peças" não é o aço H13.
    for material, disse in (("aco_1045", "eixo SAE1045"), ("aco_vc131", "aço VC-131"), ("aco_a36", "chapa ASTM A36"),
                            ("aluminio_5052", "alumínio naval")):
        assert "erro" not in _peso_da_barra(material, disse), material
    assert "erro" in _peso_da_barra("aco_h13", "13 peças de aço")
    # Com desenho na conversa, o tipo pode estar nele; e a empresa pode cadastrar o aço sem o tipo.
    assert "erro" not in _peso_da_barra("aco_1020", "Orça esse eixo de aço", com_arquivo=True)
    generico = OFICINA.model_copy(update={"materiais": {"aco_carbono": MaterialCadastro(
        nome="Aço carbono", densidade="aco_carbono", preco_kg=9)}})
    assert "erro" not in _peso_da_barra("aco_carbono", "Orça esse eixo de aço", generico)


def test_a_ferramenta_de_barra_mostra_os_materiais_da_tabela():
    # O 303 está na tabela de barras e não no cadastro: a IA precisa ver que ele existe.
    barra = next(f for f in FERRAMENTAS if f.nome == "sugerir_barra")
    assert "inox_303" in json.dumps(esquema_simples(barra.entrada))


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


def test_conferir_pedido_acha_o_comprimento_que_a_pessoa_ja_disse():
    def falta(diametro, fala):
        pedido = {"descricao_peca": "Pino", "material": "aco_1045", "forma": "barra_redonda", "diametro_mm": diametro}
        return "bruto: comprimento" in executar("conferir_pedido", pedido, OFICINA, fala).conferencia["falta"]
    assert not falta(32, "10 pinos de aço 1045, bruto Ø32 x 120, torno CNC")
    assert not falta(50.8, "aço 1045, bruto Ø50,8 mm X 305.")
    for duvida in ("aço 1045 Ø32", "aço 1045 Ø32 x 3 m", "aço 1045 Ø32 x 1.500", "aço 1045 Ø132 x 120"):
        assert falta(32, duvida)


def test_conferir_pedido_tempo_zero_e_tempo_que_falta():
    pedido = {"descricao_peca": "Pino", "operacoes": [{"maquina": "torno_cnc", "setup_horas": 0, "horas_por_peca": 0}]}
    assert "Torno CNC: setup, horas por peça" in executar("conferir_pedido", pedido, OFICINA).conferencia["falta"]


def test_conferir_pedido_completo_nao_falta_nada():
    r = executar("conferir_pedido", {**EIXO, "material": "aco_1045", "forma": "barra_redonda",
                                     "diametro_mm": 50.8, "comprimento_mm": 505}, OFICINA)
    assert r.conferencia["falta"] == []
    assert "Bruto: barra redonda Ø50,8 x 505 mm" in r.conferencia["tenho"]


def test_materiais_novos_tem_sobremetal():
    # Valores do Fernando (10/12/2026): A36 laminado 2 mm, sem trefilado; 5052 laminado 1,5 e trefilado 0,5.
    tela = executar("sugerir_barra", {"material": "aco_a36", "diametro_pronto_mm": 40}, OFICINA).para_tela
    assert "Barra laminada" in tela and "bruto de Ø42 mm" in tela and "trefilada" not in tela
    tela = executar("sugerir_barra", {"material": "aluminio_5052", "diametro_pronto_mm": 40}, OFICINA).para_tela
    assert "bruto de Ø41,5 mm" in tela and "bruto de Ø40,5 mm" in tela
    tela = executar("sugerir_barra", {"material": "inox_303", "diametro_pronto_mm": 45, "trefilada": False},
                    OFICINA).para_tela   # Fernando, 11/12/2026: 303 laminado 3 mm no diâmetro
    assert "bruto de Ø48 mm" in tela and 'menor barra comercial que serve: 1.15/16" (Ø49,21 mm)' in tela


def test_conferir_material_fora_do_cadastro_pede_preco():
    r = executar("conferir_pedido", {"descricao_peca": "", "material": "Aço 52100"}, OFICINA)
    assert "preço do kg de Aço 52100 (não está no cadastro)" in r.conferencia["falta"]
    assert "o que é a peça" in r.conferencia["falta"]  # texto vazio = a pessoa não disse


def test_barra_1045_trefilada_para_eixo_50():
    r = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 50, "trefilada": True}, OFICINA)
    assert "sobremetal de referência 1 mm no diâmetro: bruto de Ø51 mm" in r.para_tela  # 1045 trefilado: 1 mm
    assert 'menor barra comercial que serve: 2.1/16" (Ø52,39 mm)' in r.para_tela
    assert 'na barra 2" (Ø50,8 mm) cabe peça até Ø49,8 mm' in r.para_tela
    # A IA recebe a frase inteira: só com o número, ela trocava a barra menor pela indicada (19/12/2026).
    assert r.para_ia["casos"][0]["barra_menor"] == 'se a peça puder ter até Ø49,8 mm, serve a barra menor, 2" (Ø50,8 mm)'


def test_trefilado_sem_tabela_de_bitolas_so_da_o_bruto():
    r = executar("sugerir_barra", {"material": "aluminio_6061", "diametro_pronto_mm": 30, "trefilada": True}, OFICINA)
    assert "0,5 a 1 mm" in r.para_tela and "Ø30,5 a Ø31 mm" in r.para_tela
    assert "menor barra comercial" not in r.para_tela            # não há lista de alumínio trefilado


def test_inox_e_aluminio_tem_bitolas():
    # Elinox (inox polido) e Termoníquel (alumínio 6351 extrudado), lidas em 10/12/2026.
    inox = executar("sugerir_barra", {"material": "inox_304", "diametro_pronto_mm": 30, "trefilada": True},
                    OFICINA).para_tela
    assert 'menor barra comercial que serve: 1.1/4" (Ø31,75 mm)' in inox
    assert 'na barra 1.3/16" (Ø30,16 mm) cabe peça até Ø29,66 mm' in inox
    al = executar("sugerir_barra", {"material": "aluminio_6351", "diametro_pronto_mm": 40, "trefilada": False},
                  OFICINA).para_tela
    assert 'menor barra comercial que serve: 2" (Ø50,8 mm)' in al   # a lista pula de 1.1/2" para 2"
    grande = executar("sugerir_barra", {"material": "inox_420", "diametro_pronto_mm": 600, "trefilada": True},
                      OFICINA).para_tela
    assert 'passa da maior bitola da tabela (20")' in grande
    laminada = executar("sugerir_barra", {"material": "inox_304", "diametro_pronto_mm": 40, "trefilada": False},
                        OFICINA).para_tela
    assert 'menor barra comercial que serve: 1.11/16" (Ø42,86 mm)' in laminada   # 40 + 2 a 3 mm


def test_barra_laminada_so_da_o_bruto():
    r = executar("sugerir_barra", {"material": "aco_4340", "diametro_pronto_mm": 80, "trefilada": False}, OFICINA)
    assert "2 a 4 mm" in r.para_tela and "Ø82 a Ø84 mm" in r.para_tela
    assert "menor barra comercial" not in r.para_tela            # não há tabela de laminada
    # Sem tabela, a IA só recebe a frase pronta. Com o bruto solto, ela escrevia "barra laminada de Ø82" (14/12/2026).
    assert r.para_ia["casos"] == [
        {"tipo": "laminada", "barra": "a partir de Ø82 mm, bitola a confirmar com o fornecedor"}]
    bronze = executar("sugerir_barra", {"material": "bronze_tm23", "diametro_pronto_mm": 80}, OFICINA)
    assert "laminada" not in bronze.para_tela                    # bronze não é "laminada"


def test_barra_sem_referencia_pergunta():
    r = executar("sugerir_barra", {"material": "aco_52100", "diametro_pronto_mm": 50}, OFICINA)
    assert "Não há referência de sobremetal" in r.para_ia["erro"]
    ptfe = executar("sugerir_barra", {"material": "ptfe", "diametro_pronto_mm": 50}, OFICINA).para_tela
    assert "bruto de Ø53 mm" in ptfe and "bruto de Ø52 mm" in ptfe  # Fernando, 10/12/2026: PTFE 3 e 2 mm


def test_sem_dizer_o_tipo_mostra_laminada_e_trefilada():
    r = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 50}, OFICINA)
    assert "Barra laminada:" in r.para_tela and "bruto de Ø52 mm" in r.para_tela
    assert "Barra trefilada:" in r.para_tela and 'menor barra comercial que serve: 2.1/16"' in r.para_tela
    assert len(r.para_ia["casos"]) == 2


def test_bruto_fora_da_faixa_de_compra_avisa():
    r = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 100, "trefilada": True}, OFICINA)
    assert "fora da faixa comum de compra (Ø6 a Ø80 mm)" in r.para_tela   # 1045 trefilado vai até 80
    assert "menor barra comercial" not in r.para_tela
    assert "Barra laminada:" in r.para_tela and "bruto de Ø102 mm" in r.para_tela  # alternativa
    dentro = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 50, "trefilada": True}, OFICINA)
    assert "fora da faixa" not in dentro.para_tela


def test_com_comprimento_mostra_o_bruto_no_comprimento():
    r = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 40,
                                   "comprimento_pronto_mm": 300, "trefilada": True}, OFICINA)
    assert "Peça pronta Ø40 x 300 mm" in r.para_tela
    assert "Comprimento do bruto: 303 a 305 mm" in r.para_tela
    sem = executar("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 40}, OFICINA)
    assert "Comprimento do bruto" not in sem.para_tela


def test_trava_recusa_frete_que_a_pessoa_nao_disse():
    # Caso da auditoria (10/12/2026): a pessoa disse só "com frete CIF" e a IA pôs R$ 380.
    pedido = {**EIXO, "terceiros": [{"descricao": "Frete CIF", "valor_lote": 380}]}
    erro = executar("calcular_orcamento", pedido, OFICINA, "20 eixos 1045 Ø50 x 500, com frete CIF").para_ia["erro"]
    assert "valor_lote de Frete CIF = 380" in erro
    assert "erro" not in executar("calcular_orcamento", pedido, OFICINA,
                                  "20 eixos 1045, frete CIF de R$ 380,00" + TEMPOS).para_ia


def test_medida_da_peca_nao_vale_como_valor():
    # Caso da auditoria: o 50 do "Ø50" virou a hora do torno (R$ 50 em vez dos R$ 140 do cadastro).
    pedido = {**EIXO, "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1.5,
                                     "horas_por_peca": 0.4, "valor_hora": 50}], "margem_percentual": 20}
    erro = executar("calcular_orcamento", pedido, OFICINA,
                    "20 eixos 1045 Ø50 x 500, torno 1,5 h e 0,4 h").para_ia["erro"]
    assert "valor_hora de torno_cnc = 50" in erro and "margem_percentual = 20" in erro
    assert "erro" not in executar("calcular_orcamento", pedido, OFICINA,
                                  "20 eixos 1045 Ø50, torno a 50/h, margem de 20%" + TEMPOS).para_ia


def _erro_do_tempo(falas, *tempos):
    operacoes = [{"maquina": "torno_cnc", "setup_horas": setup, "horas_por_peca": peca} for setup, peca in tempos]
    falas = f"20 eixos de aço 1045, bruto Ø50,8 x 505 mm, torno CNC\n{falas}"
    return executar("calcular_orcamento", {**EIXO, "operacoes": operacoes}, OFICINA, falas).para_ia.get("erro", "")


def test_trava_recusa_tempo_que_a_pessoa_nao_disse():
    # Caso real (19/12/2026): só disseram "torno CNC" e saiu preço com tempo inventado, com zero e sem a máquina.
    assert "torno_cnc com 1 h; torno_cnc com 0,05 h" in _erro_do_tempo("", (1, 0.05))
    assert "tempo zero" in _erro_do_tempo("", (0, 0))
    assert "nenhuma máquina" in _erro_do_tempo("")
    assert "com 0,2 h" in _erro_do_tempo("setup 1 h", (1, 0.2))                        # o setup ela disse, a peça não
    assert "com 0,5 h" in _erro_do_tempo("hoje fiquei até as 19 h", (0.5, 0.1))        # hora de outro assunto
    assert "com 40 h" in _erro_do_tempo("setup 40 min e 12 min por peça", (40, 0.2))   # esqueceu de converter
    assert "com 0,02 h" in _erro_do_tempo("setup 1 h e 1 min por peça", (1, 0.02))     # arredondou demais: 1 min = 0,0167


def test_trava_do_tempo_aceita_os_jeitos_de_dizer():
    for falas, tempos in {
        "setup 1,5 h e 0,4 h por peça": (1.5, 0.4), "setup 40 min e 12 min por peça": (0.667, 0.2),
        "setup 1h30 e 5min/pç": (1.5, 0.0833), "1 hora e 20 min de setup, 0.3 h cada": (1.3333, 0.3),
        "1 e 0,2": (1, 0.2), "setup 1 e 0,25 por peça": (1, 0.25), "setup 2 horas, 90 segundos por peça": (2, 0.025),
        "uma hora e meia de setup e quinze minutos cada": (1.5, 0.25), "sem setup, 8 h para o lote todo": (0, 0.4),
        "setup 1 h e faz as 20 em 5 h": (1, 0.25), "setup 2h e meia, 4 peças por hora": (2.5, 0.25),
        "setup 1 h, 4 peças por hora": (1, 0.25),
    }.items():
        assert _erro_do_tempo(falas, tempos) == "", falas
    assert _erro_do_tempo("me passa só o material") == ""


def test_resposta_com_medida_escrita_como_reais_e_pega():
    from motor_ia.ferramentas import reais_sem_fonte
    assert reais_sem_fonte("A hora fica em R$ 50.", "eixo Ø50 x 300") == ["50"]
    assert reais_sem_fonte("A hora fica em R$ 50.", "torno a R$ 50 a hora") == []


def test_aluminio_6351_e_inox_420_tem_sobremetal():
    # Valores do Fernando (10/12/2026): 6351 laminado 1 a 3 mm, trefilado 0,2 a 0,5 mm; 420 laminado 2 a 4 mm.
    tela = executar("sugerir_barra", {"material": "aluminio_6351", "diametro_pronto_mm": 40}, OFICINA).para_tela
    assert "bruto de Ø41 a Ø43 mm" in tela and "bruto de Ø40,2 a Ø40,5 mm" in tela
    tela = executar("sugerir_barra", {"material": "inox_420", "diametro_pronto_mm": 40, "trefilada": False},
                    OFICINA).para_tela
    assert "Barra laminada" in tela and "bruto de Ø42 a Ø44 mm" in tela
