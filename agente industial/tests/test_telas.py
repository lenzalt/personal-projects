"""
Telas do cliente e da equipe, e a nova tentativa quando o Google falha.
Rodar: .venv\\Scripts\\python -m pytest
"""

import pytest
from google.genai import errors

from motor_ia.ferramentas import FERRAMENTAS_POR_TELA
from motor_ia.gemini import MotorGemini


def test_cliente_so_tem_peso_barra_e_tolerancia():
    assert [f.nome for f in FERRAMENTAS_POR_TELA["cliente"]] == ["calcular_peso", "sugerir_barra", "tolerancia_iso"]
    assert {f.nome for f in FERRAMENTAS_POR_TELA["equipe"]} == {
        "calcular_peso", "calcular_orcamento", "conferir_pedido", "sugerir_barra", "tolerancia_iso"}


class _ModelsFalso:
    """Faz de conta que é o Google: falha com os códigos da lista, depois responde."""

    def __init__(self, falhas):
        self.falhas = list(falhas)
        self.chamadas = 0
        self.modelos = []

    def generate_content(self, model, **_):
        self.chamadas += 1
        self.modelos.append(model)
        if self.falhas:
            falha = self.falhas.pop(0)
            if isinstance(falha, Exception):
                raise falha
            raise errors.APIError(falha, {"error": {"message": "teste"}})
        return "resposta"


def _motor(falhas):
    motor = MotorGemini.__new__(MotorGemini)  # sem chave: só o pedaço que tenta de novo
    motor.modelo = "principal"
    motor.reserva = "reserva"
    motor.cliente = type("Cliente", (), {"models": _ModelsFalso(falhas)})()
    return motor


def test_google_sobrecarregado_passa_para_o_modelo_reserva():
    motor = _motor([503])
    assert motor._gerar([], None) == "resposta"
    assert motor.cliente.models.modelos == ["principal", "reserva"]


def test_sem_cota_passa_para_o_modelo_reserva():
    motor = _motor([429])
    assert motor._gerar([], None) == "resposta"
    assert motor.cliente.models.modelos == ["principal", "reserva"]


def test_google_demorando_passa_para_o_modelo_reserva():
    class ReadTimeout(Exception):  # mesmo nome do erro da biblioteca do Google
        pass

    motor = _motor([ReadTimeout()])
    assert motor._gerar([], None) == "resposta"
    assert motor.cliente.models.modelos == ["principal", "reserva"]


def test_erro_que_nao_e_passageiro_nao_tenta_de_novo(monkeypatch):
    monkeypatch.setattr("motor_ia.gemini.time.sleep", lambda _: None)
    motor = _motor([400])
    with pytest.raises(errors.APIError):
        motor._gerar([], None)
    assert motor.cliente.models.chamadas == 1


def _chamada(nome, **args):
    """A IA pedindo uma ferramenta em vez de responder com texto."""
    from types import SimpleNamespace

    from google.genai import types

    chamada = types.FunctionCall(name=nome, args=args, id="1")
    return SimpleNamespace(function_calls=[chamada], text=None, candidates=[SimpleNamespace(
        content=types.Content(role="model", parts=[types.Part(function_call=chamada)]))])


def _motor_com_respostas(respostas):
    """Motor com um Google de mentira que devolve estas respostas, uma por pedido: texto, _chamada() ou uma falha."""
    from types import SimpleNamespace

    from google.genai import types

    pedidos = []

    def gerar(conversa, config):
        pedidos.append(list(conversa))
        resposta = respostas[len(pedidos) - 1]
        if isinstance(resposta, Exception):
            raise resposta
        if not isinstance(resposta, str):
            return resposta
        conteudo = types.Content(role="model", parts=[types.Part(text=resposta)])
        return SimpleNamespace(function_calls=None, text=resposta, candidates=[SimpleNamespace(content=conteudo)])

    motor = MotorGemini.__new__(MotorGemini)
    motor.nome_oficina = "exemplo"
    motor.ferramentas = {t: types.Tool(function_declarations=[]) for t in ("cliente", "equipe")}
    motor._gerar = gerar
    return motor, pedidos


def test_equipe_que_diz_feito_sem_calcular_recebe_aviso():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Feito.", "Qual é o setup?", "Qual é o setup?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="5 pinos 1020")], "equipe")
    assert resposta.texto == "Qual é o setup?"
    assert "não usou a calculadora" in pedidos[1][-1].parts[0].text


def test_equipe_que_pergunta_sem_conferir_recebe_aviso_uma_vez():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Qual é o setup?", "Qual é o setup do torno?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="5 pinos 1020")], "equipe")
    assert resposta.texto == "Qual é o setup do torno?"
    assert "conferir_pedido" in pedidos[1][-1].parts[0].text
    assert len(pedidos) == 2  # avisa uma vez só, depois deixa passar


def test_fazemos_e_perguntas_demais_pedem_para_refazer_uma_vez():
    # Erros reais da prova (13/12/2026): "Fabricamos..." e 4 perguntas de uma vez.
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Fabricamos. Qual o módulo? Quantos dentes? Qual a largura? Tem desenho?",
                                           "É um pedido comum. Tem o desenho?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="Vocês fazem engrenagem em 4140?")], "cliente")
    assert resposta.texto == "É um pedido comum. Tem o desenho?"
    aviso = pedidos[1][-1].parts[0].text
    assert '"Fabricamos"' in aviso and "4 perguntas" in aviso


def test_tolerancia_de_cabeca_pede_a_calculadora():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["É prensado.", "É prensado."])
    motor.responder([Mensagem(papel="usuario", texto="Furo Ø40 H7 com eixo p6: fica com folga ou prensado?")],
                    "equipe")
    assert "tolerancia_iso" in pedidos[1][-1].parts[0].text
    assert len(pedidos) == 2  # avisa uma vez só
    motor, pedidos = _motor_com_respostas(["Use o aço H13."])  # nome de aço não é tolerância
    motor.responder([Mensagem(papel="usuario", texto="Qual aço uso numa matriz, H13 ou P20?")], "cliente")
    assert len(pedidos) == 1


def test_cliente_nao_recebe_o_aviso_de_calculadora():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Oi! Aqui é a Dust."])
    assert motor.responder([Mensagem(papel="usuario", texto="oi")], "cliente").texto == "Oi! Aqui é a Dust."
    assert len(pedidos) == 1


def test_cliente_so_recebe_peso_quando_pergunta():
    from motor_ia.gemini import _pediu_peso

    assert _pediu_peso("Quanto pesa cada peça?")
    assert _pediu_peso("qual o peso em kg")
    assert not _pediu_peso("Oi, preciso de umas peças assim")


def test_arquivo_sem_dizer_o_que_leu_recebe_aviso():
    import base64

    from motor_ia.base import Anexo, Mensagem

    desenho = Anexo(nome="d.png", tipo="image/png", dados=base64.b64encode(b"png").decode())
    pedido = [Mensagem(papel="usuario", texto="Orça essa peça", anexos=[desenho])]
    motor, pedidos = _motor_com_respostas(["Qual o bruto e os tempos?", "Eixo 1045, Ø50 x 300 mm, 20 pç. Confere?"])
    assert motor.responder(pedido, "equipe").texto.startswith("Eixo 1045")
    assert "não disse o que leu" in pedidos[1][-1].parts[0].text


def test_resposta_que_cita_medidas_passa_direto():
    import base64

    from motor_ia.base import Anexo, Mensagem

    desenho = Anexo(nome="d.png", tipo="image/png", dados=base64.b64encode(b"png").decode())
    pedido = [Mensagem(papel="usuario", texto="oi", anexos=[desenho])]
    motor, pedidos = _motor_com_respostas(["Li um eixo Ø50 x 300 mm. Confere?"])
    motor.responder(pedido, "cliente")
    assert len(pedidos) == 1


def test_peso_feito_de_cabeca_recebe_aviso():
    import base64

    from motor_ia.base import Anexo, Mensagem

    motor, pedidos = _motor_com_respostas(["Cada flange pesa 5,90 kg.", "Qual é a espessura da chapa?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="Quanto pesa uma flange de inox 304?")], "cliente")
    assert resposta.texto == "Qual é a espessura da chapa?"
    assert "5,90 kg" in pedidos[1][-1].parts[0].text

    # Na resposta a um arquivo, o peso pode ter sido lido no desenho: a trava do peso não age.
    desenho = Anexo(nome="d.png", tipo="image/png", dados=base64.b64encode(b"png").decode())
    motor, pedidos = _motor_com_respostas(["Li um eixo Ø50 x 300 mm, peso 4,6 kg. Confere?"])
    motor.responder([Mensagem(papel="usuario", texto="oi", anexos=[desenho])], "cliente")
    assert len(pedidos) == 1


def test_depois_de_uma_falha_vai_direto_ao_reserva():
    motor = _motor([503])
    motor._gerar([], None)
    motor._gerar([], None)
    assert motor.cliente.models.modelos == ["principal", "reserva", "reserva"]


def test_reserva_ganha_segunda_chance(monkeypatch):
    monkeypatch.setattr("motor_ia.gemini.time.sleep", lambda _: None)
    motor = _motor([429, 503])
    assert motor._gerar([], None) == "resposta"
    assert motor.cliente.models.modelos == ["principal", "reserva", "reserva"]


def test_aviso_da_lista_nao_age_quando_a_ia_ja_usou_ferramenta():
    """A IA calculou a barra e perguntou algo: não cobra a lista (senão ela comenta o aviso)."""
    from types import SimpleNamespace

    from google.genai import types

    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas([])
    chamada = SimpleNamespace(name="sugerir_barra", id="1",
                              args={"material": "aco_1045", "diametro_pronto_mm": 50, "trefilada": True})
    respostas = [
        SimpleNamespace(function_calls=[chamada], text=None, candidates=[SimpleNamespace(
            content=types.Content(role="model", parts=[types.Part(text="")]))]),
        SimpleNamespace(function_calls=None, text="Quer orçar também?", candidates=[SimpleNamespace(
            content=types.Content(role="model", parts=[types.Part(text="Quer orçar também?")]))]),
    ]
    motor._gerar = lambda conversa, config: (pedidos.append(1), respostas[len(pedidos) - 1])[1]
    resposta = motor.responder([Mensagem(papel="usuario", texto="barra para eixo Ø50 1045 trefilado")], "equipe")
    assert resposta.texto == "Quer orçar também?"
    assert len(pedidos) == 2 and 'barra comercial que serve: 2.1/16"' in resposta.calculos[0]


def test_tempo_inventado_nao_vira_preco_e_a_lista_do_que_falta_fica_na_tela():
    from motor_ia.base import Mensagem

    barra = {"material": "aco_1045", "forma": "barra_redonda", "diametro_mm": 32, "comprimento_mm": 120}
    motor, _ = _motor_com_respostas([
        _chamada("calcular_orcamento", descricao_peca="Pino", quantidade=10, materiais=[barra],
                 operacoes=[{"maquina": "torno_cnc", "setup_horas": 1, "horas_por_peca": 0.05}]),
        _chamada("conferir_pedido", descricao_peca="Pino", quantidade=10, operacoes=[{"maquina": "torno_cnc"}], **barra),
        "Quanto de setup e por peça?",
    ])
    resposta = motor.responder([Mensagem(papel="usuario", texto="10 pinos 1045 Ø32 x 120, torno CNC")], "equipe")
    assert resposta.orcamentos == [] and resposta.calculos == []
    assert resposta.conferencia["falta"] == ["Torno CNC: setup, horas por peça"]


def _orcar_pinos(diametro_usado, *depois):
    """A pessoa pede pinos Ø32 x 120 e a IA calcula com este diâmetro; depois vêm estas respostas do Google."""
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas([
        _chamada("calcular_orcamento", descricao_peca="Pino", quantidade=10,
                 materiais=[{"material": "aco_1045", "forma": "barra_redonda", "diametro_mm": diametro_usado,
                             "comprimento_mm": 120}],
                 operacoes=[{"maquina": "torno_cnc", "setup_horas": 0.5, "horas_por_peca": 1}]), *depois])
    pedido = "10 pinos 1045 Ø32 x 120, torno CNC, 30 min de setup e 1 h por peça"
    return motor.responder([Mensagem(papel="usuario", texto=pedido)], "equipe").texto, pedidos


def test_o_codigo_pergunta_do_bruto_que_a_pessoa_nao_disse():
    # 20/12/2026, modelo reserva: calculava com a barra que ele mesmo tinha sugerido e não contava, nem avisado.
    for depois in ("O torno pesou mais.", errors.APIError(503, {"error": {"message": "teste"}})):
        texto, _ = _orcar_pinos(33.34, depois)  # vale até quando o Google cai depois da conta
        assert "**barra redonda Ø33,34 x 120 mm**" in texto and "É isso mesmo?" in texto
    assert _orcar_pinos(32, "O torno pesou mais.")[0] == "O torno pesou mais."  # medida dita: não pergunta


def test_maquina_fora_da_conta_pede_para_refazer():
    texto, pedidos = _orcar_pinos(32, "O centro de usinagem pesou mais.", "O torno pesou mais.")
    assert texto == "O torno pesou mais."
    assert "Centro de usinagem CNC" in pedidos[2][-1].parts[0].text


def test_resposta_vazia_do_google_pede_de_novo_uma_vez():
    from motor_ia.base import Mensagem

    ola = [Mensagem(papel="usuario", texto="ola")]
    motor, _ = _motor_com_respostas(["", "Olá, tudo bem?"])
    assert motor.responder(ola, "cliente").texto == "Olá, tudo bem?"
    motor, pedidos = _motor_com_respostas(["", ""])
    assert motor.responder(ola, "cliente").texto.startswith("Não recebi resposta")
    assert len(pedidos) == 2


def test_grafia_antiga_sai_atualizada():
    from motor_ia.base import Mensagem

    # 20/12/2026: "a oficina não pára nem no fim de semana?". Nome de gente fica como está.
    motor, _ = _motor_com_respostas(["A oficina não pára? Boa idéia, fica tranqüilo: os vôos vêem a Andréia."])
    resposta = motor.responder([Mensagem(papel="usuario", texto="hoje é domingo")], "cliente")
    assert resposta.texto == "A oficina não para? Boa ideia, fica tranquilo: os voos veem a Andréia."


def test_a_marca_do_arquivo_nao_aparece_na_resposta():
    from motor_ia.base import Mensagem

    motor, _ = _motor_com_respostas(["[Arquivo enviado: desenho]\nMe manda o desenho?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="50 buchas, conforme desenho")], "cliente")
    assert resposta.texto == "Me manda o desenho?"


def test_cliente_que_pergunta_da_barra_sem_ferramenta_recebe_aviso():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Consultei a tabela.", "Qual é o material?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="De que barra sai um pino Ø30?")], "cliente")
    assert resposta.texto == "Qual é o material?"
    assert "sugerir_barra" in pedidos[1][-1].parts[0].text


def test_duvida_e_cumprimento_nao_sao_pedido_de_orcamento():
    from motor_ia.gemini import _so_duvida

    assert _so_duvida("Que barra de aço SAE 1045 eu compro para um eixo Ø48 x 200 mm?")
    assert _so_duvida("oi")
    assert _so_duvida("Por que o inox demora mais para usinar?")
    assert not _so_duvida("5 pinos 1020")
    assert not _so_duvida("Quanto fica 20 eixos 1045 Ø50 x 300?")
    assert not _so_duvida("Orça essa peça para mim")


def test_so_orcamento_aciona_a_trava_do_orcamento():
    # 19/12/2026: "hoje foi um dia puxado" contava como pedido, e a IA respondia com a lista dos serviços.
    from motor_ia.base import Mensagem
    from motor_ia.gemini import MARCA_MEMORIA, _montando_orcamento

    def montando(*falas):  # a pessoa e a IA se alternam, e a última fala é da pessoa
        return _montando_orcamento([Mensagem(papel=("usuario", "assistente")[i % 2], texto=f)
                                    for i, f in enumerate(falas)])

    for papo in ("hoje foi um dia puxado aqui", "me chamo Ana, tenho 16 anos", "o torno parou às 7 da manhã",
                 "ganhamos de 3 a 0", "trabalho aqui desde 2011", "kkk boa"):
        assert not montando(papo), papo
    for pedido in ("5 pinos 1020", "preciso orçar uns eixos", "Bruto: chapa 250 x 250 x 12 mm", "são 20 peças"):
        assert montando(pedido), pedido
    assert montando("preciso orçar uns eixos", "Boa! Qual é o material?", "inox, acho")  # responde ao que a IA pediu
    assert not montando("5 pinos 1020", "Boa! Qual é o setup?", "uma hora e meia",
                        f"O setup pesou.\n\n{MARCA_MEMORIA}\nPREÇO TOTAL: R$ 90,00", "show, ficou bom")


def test_frase_de_atendimento_automatico_pede_para_refazer():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Puxa. Como posso ajudar hoje?", "Puxa, e já passou?"])
    resposta = motor.responder([Mensagem(papel="usuario", texto="hoje foi um dia puxado aqui")], "equipe")
    assert resposta.texto == "Puxa, e já passou?"
    assert '"Como posso ajudar"' in pedidos[1][-1].parts[0].text


def test_equipe_com_duvida_responde_numa_ida_so():
    from motor_ia.base import Mensagem

    motor, pedidos = _motor_com_respostas(["Oi! Tudo certo por aqui, e contigo?"])
    motor.responder([Mensagem(papel="usuario", texto="oi")], "equipe")
    motor2, pedidos2 = _motor_com_respostas(["O inox encrua e pede corte mais lento."])
    motor2.responder([Mensagem(papel="usuario", texto="Por que o inox demora mais para usinar?")], "equipe")
    assert len(pedidos) == 1 and len(pedidos2) == 1  # sem aviso de orçamento
