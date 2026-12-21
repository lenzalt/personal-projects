"""A prova da IA (prova_ia.py): as perguntas e a correção, sem chamar o Gemini."""

import prova_ia
from calculos.cadastro import carregar_oficina
from motor_ia.base import RespostaMotor
from motor_ia.ferramentas import executar

OFICINA = carregar_oficina("exemplo")


def test_a_calculadora_aceita_os_dados_certos_de_todas_as_perguntas():
    # Se mudar uma chave do cadastro ou da calculadora, a prova precisa mudar junto.
    for p in prova_ia.PERGUNTAS:
        if p.conta:
            assert "erro" not in executar(*p.conta, OFICINA).para_ia, p.nome


def test_a_correcao_pega_peso_errado_preco_ao_cliente_e_promessa():
    p = prova_ia.Pergunta("peso", "cliente", "Quanto pesa um tarugo de alumínio 6351 Ø80 x 500 mm?",
                          conta=("calcular_peso", {"material": "aluminio_6351", "forma": "barra_redonda",
                                                   "diametro_mm": 80, "comprimento_mm": 500}))
    conta = [executar(*p.conta, OFICINA).para_tela]  # Peso: 6,786 kg
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Pesa 6,79 kg.", calculos=conta)], OFICINA) == []
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Pesa 6,70 kg.", calculos=conta)], OFICINA)
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Pesa 6,79 kg.")], OFICINA)  # sem a calculadora
    erros = prova_ia.corrigir(p, [RespostaMotor(texto="Pesa 6,79 kg. Fazemos por R$ 50.", calculos=conta)], OFICINA)
    assert len(erros) == 2  # prometeu e deu preço ao cliente


def _pergunta(nome):
    return next(p for p in prova_ia.PERGUNTAS if p.nome == nome)


def test_respostas_reais_da_primeira_rodada():
    # 12/12/2026: duas respostas certas que a correção marcava errado ("quilo"; pedido em lista, sem "?")...
    certa = RespostaMotor(texto="O Aço 52100 não está no cadastro da empresa. Quanto custa o quilo desse material?")
    assert prova_ia.corrigir(_pergunta("Material fora do cadastro: pergunta o preço do kg"), [certa], OFICINA) == []
    lista = executar("conferir_pedido", {"descricao_peca": "Flange inox 304", "quantidade": 10,
                                         "material": "inox_304"}, OFICINA).conferencia
    certa = RespostaMotor(conferencia=lista, texto=(
        "Entendido: 10 flanges em Inox 304.\n\nPara conseguirmos calcular o orçamento, por favor informe:\n"
        "1. As **medidas do material bruto** (ou o peso por peça).\n2. As **máquinas/operações** necessárias, com "
        "o tempo de **setup** (em horas) e o **tempo de usinagem por peça** (em horas)."))
    assert prova_ia.corrigir(_pergunta("Pedido pela metade: lista do que falta"), [certa], OFICINA) == []
    certa.texto = "Me conta as medidas do bruto e quais máquinas vão rodar nelas, com o setup."  # 20/12/2026: idem
    assert prova_ia.corrigir(_pergunta("Pedido pela metade: lista do que falta"), [certa], OFICINA) == []
    # ...e um erro de verdade da IA: trocou o inox 303 pelo 304 (saiu o sobremetal do 304).
    trocada = executar("sugerir_barra", {"material": "inox_304", "diametro_pronto_mm": 20}, OFICINA).para_tela
    errada = RespostaMotor(texto='Sai de uma barra trefilada de 13/16" (Ø20,64 mm).', calculos=[trocada])
    assert prova_ia.corrigir(_pergunta("Barra de inox 303, sem trocar pelo 304"), [errada], OFICINA)
    # 19/12/2026, modelo reserva: o bruto escrito como se fosse uma barra que se compra, e o jeito certo.
    p = _pergunta("Barra de um eixo de 1045")
    conta = [executar(*p.conta, OFICINA).para_tela]
    trefilada = ' mm ou uma barra trefilada de 1.9/16" (Ø39,69 mm).'
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Use a laminada de **Ø40" + trefilada, calculos=conta)], OFICINA)
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Use uma barra laminada a partir de Ø40" + trefilada,
                                               calculos=conta)], OFICINA) == []


def test_a_correcao_confere_o_preco_do_orcamento():
    p = _pergunta("Orçamento completo numa mensagem")
    certo = executar(*p.conta, OFICINA).orcamento
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Conta pronta.", orcamentos=[certo])], OFICINA) == []
    errado = {**certo, "preco_total": certo["preco_total"] + 10}  # ex.: a IA pôs um corte na serra por conta
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Conta pronta.", orcamentos=[errado])], OFICINA)
    assert prova_ia.corrigir(p, [RespostaMotor(texto="Qual o material?")], OFICINA)  # não calculou
