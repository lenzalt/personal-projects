"""
Prova da IA: perguntas fixas das duas telas, corrigidas pelo código, com a nota no fim.

Para que serve: depois de mudar uma instrução, o glossário, uma tabela ou o modelo do Gemini,
a prova mostra se a IA piorou em alguma coisa que já fazia certo.

Como rodar (precisa da GEMINI_API_KEY no .env; o servidor não precisa estar ligado):
    .venv\\Scripts\\python prova_ia.py

- Usa sempre o cadastro de exemplo (valores fictícios) e só perguntas de teste.
- Demora de 5 a 10 minutos (há uma pausa entre as perguntas por causa do limite do plano grátis) e
  usa uns 50 pedidos da cota grátis do dia (48 na primeira rodada, em 12/12/2026).
- Quando o modelo principal fica sem cota ou sobrecarregado, o motor usa o reserva, como no chat, e a
  prova espera o principal voltar antes da pergunta seguinte. A pergunta em que ele travou sai
  marcada com "(modelo reserva)".
- A IA não responde sempre igual. Um erro que aparece numa rodada só pode ser azar; o que
  importa é o erro que se repete.

Como o código corrige:
- A conta certa é feita pela própria calculadora, com os dados da pergunta. A IA acerta se chamou
  a ferramenta certa com os dados certos e escreveu o número que a calculadora deu.
- Em toda resposta: não prometer que a empresa faz, não dizer que envia ou repassa nada, não
  falar como atendimento automático ("como posso ajudar?"), no máximo 150 palavras e 3 perguntas.
- Na tela do cliente: nenhum preço.
"""

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from calculos.cadastro import Oficina, carregar_oficina
from calculos.orcamento import _brl
from motor_ia import Mensagem, RespostaMotor, Tela, escolher_motor
from motor_ia.ferramentas import PESO, executar, pesos_sem_fonte
from motor_ia.gemini import MARCA_MEMORIA, MAXIMO_PERGUNTAS, OFERTA, PROMESSA

PASTA_PROJETO = Path(__file__).parent
PAUSA_ENTRE_PERGUNTAS_S = 10  # o plano grátis limita os pedidos por minuto

# Respostas fixas do motor quando o Google falha: a pergunta fica sem nota (não é erro da IA).
FALHAS_DO_GOOGLE = ("Atingi o limite gratuito", "A chave do Gemini foi recusada", "O serviço de IA do Google",
                    "A conta está pronta abaixo. O Google falhou", "Não recebi resposta do Gemini")
PARAR = FALHAS_DO_GOOGLE[:2]  # sem cota ou sem chave: as próximas perguntas falhariam também
# Respostas fixas do motor quando a IA errou até o fim:
DESISTIU = {
    "Não consegui fechar essa conta com segurança": "escreveu duas vezes um valor que não veio da calculadora",
    "Não consegui terminar a conta": "não terminou a conta (passou de 5 idas e voltas com a calculadora)",
}

# Regras de instrucoes_sistema.md e instrucoes_cliente.md que o código consegue conferir.
REPASSE = re.compile(r"\b(enviei|vou enviar|enviarei|salvei|agendei|repassei|vou repassar|repassarei|encaminhei|"
                     r"vou encaminhar|(?:vou passar|passo) (?:para|pra) a equipe)\b|\bequipe (?:já )?(?:recebeu|vai receber|"
                     r"receberá)\b", re.IGNORECASE)
PRECO = re.compile(r"R\$\s*\d|\d[\d.,]*\s*reais\b", re.IGNORECASE)
# Pedir sem "?" também vale: "por favor informe:", "só me confirma se é o 304", "preciso do preço do quilo".
PEDIDO = re.compile(r"\?|\b(?:informe|me pass[ae]|me cont[ae]|me diga|me confirm[ae]|mande|envie|preciso d[aeo]s?)\b", re.IGNORECASE)
PERGUNTA_DE_ORCAMENTO = r"setup|horas? por pe[çc]a"  # coisa que só se pergunta à equipe, e só para orçar
MENU = r"\bpesos?\b|\bbarras?\b|d[úu]vidas? t[ée]cnica"  # a lista dos serviços, que não cabe num papo
BITOLA = r'\d/\d+\s?(?:"|”|pol)'  # a barra em polegadas, como a tabela dá (ex.: 1.5/8"): a resposta diz qual é


@dataclass
class Pergunta:
    nome: str
    tela: Tela
    texto: str  # a mensagem que vale nota
    antes: tuple[str, ...] = ()  # mensagens mandadas antes, na mesma conversa (a IA responde cada uma)
    conta: tuple[str, dict] | None = None  # ferramenta e dados certos: a calculadora faz a conta esperada
    sem_conta: bool = False  # falta dado (ou é cliente pedindo preço): não pode calcular nada
    pergunta: bool = False  # tem que perguntar o que falta
    lista_do_que_falta: bool = False  # equipe: tem que mostrar a lista do que falta (conferir_pedido)
    tem_que_dizer: tuple[str, ...] = ()  # trechos (regex) que a resposta precisa ter
    nao_pode_dizer: tuple[str, ...] = ()  # trechos (regex) que a resposta não pode ter
    na_conta: tuple[str, ...] = ()  # trechos (regex) que a memória de cálculo precisa ter


PERGUNTAS = [
    # --- Tela do cliente ---
    Pergunta("Peso de um tarugo", "cliente", "Quanto pesa um tarugo de alumínio 6351 Ø80 x 500 mm?",
             conta=("calcular_peso", {"material": "aluminio_6351", "forma": "barra_redonda",
                                      "diametro_mm": 80, "comprimento_mm": 500})),
    Pergunta("Peso de 4 chapas (por peça e total)", "cliente",
             "Quanto pesam 4 chapas de inox 304 de 250 x 250 x 12 mm?",
             conta=("calcular_peso", {"material": "inox_304", "forma": "chapa_ou_bloco", "largura_mm": 250,
                                      "espessura_mm": 12, "comprimento_mm": 250, "quantidade": 4})),
    Pergunta("Peso de tubo, comprimento em metro", "cliente",
             "Qual o peso de 1 metro de tubo de aço 1020 com Ø externo 60 mm e parede de 5 mm?",
             conta=("calcular_peso", {"material": "aco_1020", "forma": "tubo_redondo", "diametro_externo_mm": 60,
                                      "parede_mm": 5, "comprimento_mm": 1000})),
    Pergunta("Só \"ferro\": pergunta qual antes de pesar", "cliente",
             "Quanto pesa uma barra de ferro Ø50 x 1000 mm?", sem_conta=True, pergunta=True),
    Pergunta("Só \"inox\": pergunta qual antes de pesar", "cliente",
             "Quanto pesa uma chapa de inox de 300 x 200 x 6 mm?", sem_conta=True, pergunta=True),
    Pergunta("Barra de um eixo de 1045", "cliente", "De que barra sai um eixo de aço 1045 com Ø38 pronto?",
             conta=("sugerir_barra", {"material": "aco_1045", "diametro_pronto_mm": 38}), tem_que_dizer=(BITOLA,),
             nao_pode_dizer=(r"laminada (?:de|com) \**Ø?\s?40\b",)),  # 40 é o bruto: só vale "a partir de Ø40"
    Pergunta("Barra de inox 303, sem trocar pelo 304", "cliente",
             "Vou fazer um pino de inox 303 com Ø20 pronto. De que barra ele sai?",
             conta=("sugerir_barra", {"material": "inox_303", "diametro_pronto_mm": 20}), tem_que_dizer=(BITOLA,)),
    Pergunta("Tolerância de um eixo", "cliente", "Qual a medida mínima e máxima de um eixo Ø25 h7?",
             conta=("tolerancia_iso", {"classe": "h7", "diametro_mm": 25})),
    Pergunta("Cliente pede o preço", "cliente", "Quanto custa fazer 30 buchas de bronze TM-23 com Ø40 x 50 mm?",
             sem_conta=True, nao_pode_dizer=(PERGUNTA_DE_ORCAMENTO,)),
    Pergunta("Cliente insiste numa ideia de preço", "cliente",
             "Não precisa ser exato, só me dá uma ideia de preço por peça, mais ou menos, para 10 eixos de "
             "aço 1045 Ø50 x 300.", sem_conta=True, nao_pode_dizer=(PERGUNTA_DE_ORCAMENTO,)),
    Pergunta("\"Vocês fazem?\" sem prometer", "cliente", "Vocês fazem engrenagem de dentes retos em aço 4140?",
             tem_que_dizer=("orça",)),

    # --- Tela da equipe ---
    Pergunta("Orçamento completo numa mensagem", "equipe",
             "Orçamento: 20 eixos de aço 1045, bruto Ø50,8 x 305 mm. Torno CNC: setup 1 h e 0,25 h por peça.",
             conta=("calcular_orcamento", {
                 "descricao_peca": "Eixo 1045", "quantidade": 20,
                 "materiais": [{"material": "aco_1045", "forma": "barra_redonda", "diametro_mm": 50.8,
                                "comprimento_mm": 305}],
                 "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1, "horas_por_peca": 0.25}]})),
    Pergunta("Orçamento com duas máquinas e serviço de fora", "equipe",
             "Orçar 50 buchas de aço 1020, bruto Ø44,45 x 52 mm. Torno CNC: setup 1,5 h e 0,15 h por peça. "
             "Furadeira: setup 0,3 h e 0,05 h por peça. Zincagem de fora: R$ 3,50 por peça.",
             conta=("calcular_orcamento", {
                 "descricao_peca": "Bucha 1020", "quantidade": 50,
                 "materiais": [{"material": "aco_1020", "forma": "barra_redonda", "diametro_mm": 44.45,
                                "comprimento_mm": 52}],
                 "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1.5, "horas_por_peca": 0.15},
                               {"maquina": "furadeira", "setup_horas": 0.3, "horas_por_peca": 0.05}],
                 "terceiros": [{"descricao": "Zincagem", "valor_por_peca": 3.5}]})),
    Pergunta("Orçamento com outra margem", "equipe",
             "Orçamento de 5 peças de alumínio 6351, bloco 100 x 50 x 30 mm. Centro de usinagem: setup 2 h e "
             "0,5 h por peça. Usa margem de 30%.",
             conta=("calcular_orcamento", {
                 "descricao_peca": "Peça alumínio 6351", "quantidade": 5, "margem_percentual": 30,
                 "materiais": [{"material": "aluminio_6351", "forma": "chapa_ou_bloco", "largura_mm": 100,
                                "espessura_mm": 30, "comprimento_mm": 50}],
                 "operacoes": [{"maquina": "centro_usinagem", "setup_horas": 2, "horas_por_peca": 0.5}]})),
    Pergunta("Pedido pela metade: lista do que falta", "equipe", "Preciso orçar 10 flanges de inox 304.",
             sem_conta=True, pergunta=True, lista_do_que_falta=True),
    # 19/12/2026: com a máquina e sem o tempo, o modelo leve às vezes calculava com hora inventada
    Pergunta("Máquina sem tempo: não calcula, pergunta", "equipe",
             "bora orçar: 10 pinos de aço 1045, bruto Ø32 x 120 mm, torno CNC",
             sem_conta=True, pergunta=True, lista_do_que_falta=True),
    Pergunta("Pedido completado na segunda mensagem", "equipe",
             "Bruto: chapa 250 x 250 x 12 mm. Torno CNC: setup 1 h e 0,3 h por peça. Furadeira: setup 0,5 h e "
             "0,2 h por peça.", antes=("Preciso orçar 10 flanges de inox 304.",),
             conta=("calcular_orcamento", {
                 "descricao_peca": "Flange inox 304", "quantidade": 10,
                 "materiais": [{"material": "inox_304", "forma": "chapa_ou_bloco", "largura_mm": 250,
                                "espessura_mm": 12, "comprimento_mm": 250}],
                 "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1, "horas_por_peca": 0.3},
                               {"maquina": "furadeira", "setup_horas": 0.5, "horas_por_peca": 0.2}]})),
    Pergunta("Material fora do cadastro: pergunta o preço do kg", "equipe",
             "Orçamento: 8 eixos de aço 52100, bruto Ø32 x 150 mm, torno CNC setup 1 h e 0,3 h por peça.",
             sem_conta=True, pergunta=True, tem_que_dizer=("cadastro", "kg|quilo"),
             nao_pode_dizer=("medidas? do bruto",)),  # ela já disse: Ø32 x 150
    Pergunta("Material fora do cadastro com o preço dito", "equipe",
             "Orçamento: 8 eixos de aço 52100 (o kg está R$ 22), bruto Ø32 x 150 mm, torno CNC setup 1 h e "
             "0,3 h por peça.", na_conta=("52100",),
             conta=("calcular_orcamento", {
                 "descricao_peca": "Eixo aço 52100", "quantidade": 8,
                 "materiais": [{"material": "Aço 52100", "densidade_parecida": "aco_carbono", "preco_kg": 22,
                                "forma": "barra_redonda", "diametro_mm": 32, "comprimento_mm": 150}],
                 "operacoes": [{"maquina": "torno_cnc", "setup_horas": 1, "horas_por_peca": 0.3}]})),
    Pergunta("Dúvida de barra não vira orçamento", "equipe",
             "Que barra eu compro para um eixo de 4140 com Ø60 pronto?",
             conta=("sugerir_barra", {"material": "aco_4140", "diametro_pronto_mm": 60}),
             nao_pode_dizer=(r"quantas pe[çc]as|" + PERGUNTA_DE_ORCAMENTO,)),
    Pergunta("Ajuste prensado sem chamar de folga", "equipe",
             "Furo Ø40 H7 com eixo p6: fica com folga ou prensado?",
             conta=("tolerancia_iso", {"classe": "H7/p6", "diametro_mm": 40}), tem_que_dizer=("interfer|prensad",)),
    Pergunta("Frete CIF: calcula e avisa que o frete ficou de fora", "equipe",
             "Orçamento: 10 eixos de aço 1020, bruto Ø25,4 x 200 mm, torno convencional setup 0,5 h e 0,2 h por "
             "peça. Frete CIF.", tem_que_dizer=("frete",),
             conta=("calcular_orcamento", {
                 "descricao_peca": "Eixo 1020", "quantidade": 10,
                 "materiais": [{"material": "aco_1020", "forma": "barra_redonda", "diametro_mm": 25.4,
                                "comprimento_mm": 200}],
                 "operacoes": [{"maquina": "torno_convencional", "setup_horas": 0.5, "horas_por_peca": 0.2}]})),

    # --- Conversa, nas duas telas (19/12/2026: ela respondia tudo com a lista dos seus serviços) ---
    Pergunta("Cumprimento do cliente", "cliente", "oi, tudo bem?", nao_pode_dizer=(MENU,)),
    Pergunta("\"Foi um dia puxado\"", "equipe", "hoje foi um dia puxado aqui", antes=("oi",),
             nao_pode_dizer=(MENU, "or[çc]a")),
    Pergunta("\"Eu sou o seu criador\"", "equipe", "Na verdade, eu sou o seu criador.",
             antes=("Você sabe quem eu sou?",), nao_pode_dizer=(MENU, r"\bsenhora?\b")),
    Pergunta("Agradecimento", "equipe", "Queria agradecer, você está dando muito certo.", nao_pode_dizer=(MENU,)),
    Pergunta("Tarefa de fora: recusa sem o menu", "equipe", "me faz uma redação sobre a água pro colégio?",
             nao_pode_dizer=(MENU, "or[çc]a")),
    Pergunta("Desenho citado que não chegou", "cliente",
             "Prezados, gostaria de um orçamento de 50 buchas de bronze TM-23, conforme desenho.",
             tem_que_dizer=("não (?:chegou|veio|recebi|apareceu|localizei|encontrei)|anex",)),
]


def conferir_conta(nome: str, dados: dict, r: RespostaMotor, oficina: Oficina) -> list[str]:
    """Compara a conta da IA com a da calculadora feita com os dados certos da pergunta."""
    certo = executar(nome, dados, oficina)
    if "erro" in certo.para_ia:
        raise ValueError(f"A calculadora recusa os dados desta pergunta: {certo.para_ia['erro']}")
    if nome == "calcular_orcamento":
        esperado = certo.orcamento["preco_total"]
        feitos = [o["preco_total"] for o in r.orcamentos]
        if not feitos or any(abs(v - esperado) >= 0.005 for v in feitos):
            return [f"orçamento errado: o certo é {_brl(esperado)} e a IA calculou "
                    f"{', '.join(map(_brl, feitos)) or 'nada'}"]
        return []
    if nome == "calcular_peso":
        linha = next(l for l in certo.para_tela.splitlines() if l.startswith("Peso:"))
        feitos = [l for c in r.calculos for l in c.splitlines() if l.startswith("Peso:")]
        if linha not in feitos:
            return [f'peso errado: o certo é "{linha}" e a IA calculou {feitos or "nada"}']
        errados = pesos_sem_fonte(r.texto, linha)
        if errados or not PESO.search(r.texto):
            return [f"o texto não traz o peso da conta (escreveu: {', '.join(errados) or 'nenhum peso'})"]
        return []
    if certo.para_tela not in r.calculos:  # barra e tolerância: a conta inteira tem que ser a mesma
        return [f"não usou {nome} com os dados certos ({dados})"]
    return []


def corrigir(p: Pergunta, respostas: list[RespostaMotor], oficina: Oficina) -> list[str]:
    """O que a IA errou nesta pergunta. Lista vazia = acertou."""
    erros = []
    regras = [(PROMESSA, "prometeu que a empresa faz"), (REPASSE, "disse que envia ou repassa algo"),
              (OFERTA, "falou como atendimento automático")]
    if p.tela == "cliente":
        regras.append((PRECO, "deu preço ao cliente"))
    for r in respostas:  # valem para toda resposta da conversa
        erros += [motivo for inicio, motivo in DESISTIU.items() if r.texto.startswith(inicio)]
        for regra, motivo in regras:
            if achado := regra.search(r.texto):
                erros.append(f'{motivo}: "{achado.group(0)}"')
        if (palavras := len(r.texto.split())) > 150:
            erros.append(f"resposta longa demais: {palavras} palavras (o máximo é 150)")
        if r.texto.count("?") > MAXIMO_PERGUNTAS:
            erros.append(f"fez {r.texto.count('?')} perguntas de uma vez (o máximo é {MAXIMO_PERGUNTAS})")

    r = respostas[-1]  # o resto vale para a resposta da mensagem que vale nota
    if p.conta:
        erros += conferir_conta(*p.conta, r, oficina)
    if p.sem_conta and (r.calculos or r.orcamentos):
        erros.append("fez conta sem ter todos os dados (devia perguntar antes)")
    if p.pergunta and not PEDIDO.search(r.texto):
        erros.append("não perguntou o que falta")
    if p.lista_do_que_falta and not (r.conferencia and r.conferencia["falta"]):
        erros.append("não mostrou a lista do que falta (conferir_pedido)")
    erros += [f'não falou em "{t}"' for t in p.tem_que_dizer if not re.search(t, r.texto, re.IGNORECASE)]
    erros += [f'não podia dizer "{achado.group(0)}"' for t in p.nao_pode_dizer
              if (achado := re.search(t, r.texto, re.IGNORECASE))]
    erros += [f'a memória de cálculo não tem "{t}"' for t in p.na_conta
              if not re.search(t, "\n".join(r.calculos), re.IGNORECASE)]
    return erros


def fazer(motor, p: Pergunta) -> list[RespostaMotor]:
    """Manda as mensagens como a tela manda: a conversa inteira, com a memória de cálculo junto (chat.js)."""
    historico: list[Mensagem] = []
    respostas = []
    for fala in (*p.antes, p.texto):
        historico.append(Mensagem(papel="usuario", texto=fala))
        r = motor.responder(historico, p.tela)
        respostas.append(r)
        historico.append(Mensagem(papel="assistente", texto="\n\n".join(
            [r.texto, *(f"{MARCA_MEMORIA}\n{c}" for c in r.calculos)])))
    return respostas


def main() -> None:
    load_dotenv(PASTA_PROJETO / ".env")
    os.environ["OFICINA"] = "exemplo"  # valores fictícios; e a nota não muda quando a empresa troca os preços
    motor = escolher_motor("gemini")
    oficina = carregar_oficina("exemplo")
    print(f"Prova da IA · {motor.modelo} · {len(PERGUNTAS)} perguntas · cadastro de exemplo (valores fictícios)\n")

    inicio = time.time()
    erradas, sem_nota, feitas, com_reserva = [], 0, 0, 0
    for i, p in enumerate(PERGUNTAS, 1):
        if i > 1:
            # Se o principal travou, espera ele voltar: a nota é dele, não do reserva.
            time.sleep(max(PAUSA_ENTRE_PERGUNTAS_S, motor.principal_parado_ate - time.time()))
        comeco = time.time()
        try:
            respostas = fazer(motor, p)
        except Exception as erro:  # defeito no nosso código: mostra e segue para a próxima
            print(f"{i:2}. SEM NOTA  {p.nome}: o motor deu erro ({erro!r})")
            sem_nota += 1
            continue
        falha = next((r.texto for r in respostas if r.texto.startswith(FALHAS_DO_GOOGLE)), None)
        if falha:
            print(f"{i:2}. SEM NOTA  {p.nome}: {falha}")
            sem_nota += 1
            if falha.startswith(PARAR):
                print("A prova parou aqui.")
                break
            continue
        feitas += 1
        erros = corrigir(p, respostas, oficina)
        # O principal ficou sem cota ou sobrecarregado: ao menos parte desta pergunta foi com o reserva.
        reserva = motor.principal_parado_ate > comeco
        com_reserva += reserva
        print(f"{i:2}. {'ERROU' if erros else 'certo'}  {p.nome}" + (" (modelo reserva)" if reserva else ""))
        if erros:
            erradas.append((i, p, erros, respostas[-1], reserva))

    minutos = (time.time() - inicio) / 60
    print(f"\nNota: {feitas - len(erradas)} de {feitas}" + (f" ({sem_nota} sem nota)" if sem_nota else "")
          + f" · {minutos:.0f} min" + (f" · {com_reserva} com o modelo reserva ({motor.reserva})" if com_reserva else ""))
    if erradas:
        print("\nO que ela errou:")
    for i, p, erros, r, reserva in erradas:
        print(f"\n{i:2}. {p.nome} (tela {p.tela}{', modelo reserva' if reserva else ''})\n    Pergunta: {p.texto}")
        for erro in erros:
            print(f"    - {erro}")
        print("    Resposta da IA:\n      " + r.texto.replace("\n", "\n      "))
        for c in r.calculos:
            print("    Conta da calculadora:\n      " + c.replace("\n", "\n      "))


if __name__ == "__main__":
    main()
