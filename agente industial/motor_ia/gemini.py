"""
Motor GEMINI da Dust AI (Google AI Studio, plano grátis).

ATENÇÃO, PRIVACIDADE: no plano grátis, o Google usa o conteúdo das conversas
para melhorar os produtos dele. Use só dados de TESTE, nunca orçamento de
cliente real.

Configuração (no arquivo .env):
    MOTOR_IA=gemini
    GEMINI_API_KEY=sua-chave-do-ai-studio
    GEMINI_MODELO=gemini-3.5-flash        (opcional; este é o padrão)
    GEMINI_RESERVA=gemini-3.5-flash-lite  (opcional; usado quando o principal falha ou demora)
    OFICINA=exemplo                       (opcional; qual arquivo da pasta oficinas/ usar)

Como funcionam as ferramentas (calculadora):
    1. Mandamos a conversa + a lista de ferramentas para o Gemini.
    2. Se ele precisa de uma conta, em vez de texto ele devolve um "pedido de
       chamada" (ex.: calcular_orcamento com os dados preenchidos).
    3. O nosso código faz a conta e devolve o resultado para ele.
    4. Ele escreve a resposta final. (Pode repetir os passos 2 e 3 algumas vezes.)
"""

import os
import re
import time

from google import genai
from google.genai import errors, types

from calculos.cadastro import Oficina, carregar_oficina, nome_oficina_ativa

from .base import Gravacao, Mensagem, MotorIA, RespostaMotor, Tela
from .ferramentas import (FERRAMENTAS_POR_TELA, ResultadoFerramenta, esquema_simples, executar, pesos_sem_fonte,
                          reais_sem_fonte)
from .instrucoes import PASTA_PROJETO, _ler_sem_comentarios, montar_instrucoes

MODELO_PADRAO = "gemini-3.5-flash"  # acerta mais que o lite e, com "pensar pouco", costuma responder mais rápido
MODELO_RESERVA = "gemini-3.5-flash-lite"  # outra fila e outra cota no Google
# Feito só para passar fala para texto (300 por dia grátis, fora da cota do chat). Os modelos de conversa, com barulho,
# inventavam um pedido inteiro ("500 peças de flange"), e o modo SMART deste também: não usar.
MODELO_VOZ = "gemini-transcribe-1"
LIMITE_ESPERA_MS = 25_000  # passou disso, desiste e tenta o modelo reserva
PAUSA_DO_PRINCIPAL_S = 60  # depois de uma falha, usa direto o reserva por este tempo
MAXIMO_RODADAS = 5  # trava de segurança: no máximo 5 idas e voltas com a calculadora
FALHAS_PASSAGEIRAS = (500, 502, 503, 504)  # Google fora do ar ou sobrecarregado por um instante
TROCA_DE_MODELO = (429, *FALHAS_PASSAGEIRAS)  # cota esgotada ou fila cheia: o reserva tem as dele
MARCA_MEMORIA = "Memória de cálculo (calculadora):"  # o chat.js guarda as contas no histórico com esta marca
# Regras de instrucoes_sistema.md que a IA às vezes quebra (a prova_ia.py confere as mesmas):
PROMESSA = re.compile(r"\b(fazemos|a gente faz|fabricamos|conseguimos fazer|d[áa] para fabricar|comu(?:m|ns) por aqui|"
                      r"pão nosso)\b", re.IGNORECASE)
MAXIMO_PERGUNTAS = 3
# O fecho de atendimento automático: "Como posso ajudar hoje?", "O que temos para hoje?", "é só chamar".
OFERTA = re.compile(r"\b(?:como|no que|em que) (?:eu )?posso (?:te |lhe )?ajudar|posso (?:te |lhe )?ajudar (?:em|com) (?:mais|alg)|"
                    r"mais alguma coisa\?|mais algum(?: pedido| or[çc]amento|a conta)\b|(?:sigo|fico|estou) (?:\w+ )?à (?:sua |tua )?disposição|"
                    r"é só (?:me )?(?:falar|chamar|pedir)\b|"
                    r"o que (?:te traz|manda)\b|o que (?:(?:você|tu) )?(?:temos|tem|vamos ver)\b[^.!?\n]*\b(?:hoje|agora)\?",
                    re.IGNORECASE)


# Acentos que caíram em 2009 e o modelo às vezes ainda põe ("a oficina não pára", 20/12/2026). Fora "Pára" e "Idéia",
# só em palavra minúscula, para não mexer em nome: Andréia, Agüero.
GRAFIA_ANTIGA = ((r"\b([Pp])ára\b", r"\1ara"), (r"\b([Ii]d|[a-zà-ú]+)éia(s?)\b", r"\1eia\2"),
                 (r"\b([a-zà-ú]*[gq])ü", r"\1u"), (r"êem\b", "eem"), (r"ôo(s?)\b", r"oo\1"))


def _grafia_atual(texto: str) -> str:
    for antiga, nova in GRAFIA_ANTIGA:
        texto = re.sub(antiga, nova, texto)
    return texto


def _pediu_peso(falas_da_pessoa: str) -> bool:
    """Na tela do cliente, a calculadora de peso só roda se ele falou em peso."""
    return bool(re.search(r"\bpes[oa]|\bkg\b|quilo", falas_da_pessoa, re.IGNORECASE))


def _pediu_barra(texto: str) -> bool:
    """O cliente perguntou de que barra sai a peça (ou do sobremetal)."""
    return bool(re.search(r"\bbarra|sobremetal|bitola", texto, re.IGNORECASE))


def _pediu_tolerancia(texto: str) -> bool:
    """Pergunta de tolerância ou ajuste com um código ISO ("Furo Ø40 H7 com eixo p6: folga ou prensado?")."""
    return bool(re.search(r"toler[âa]ncia|ajuste|folga|prensad|interfer", texto, re.IGNORECASE)
                and re.search(r"\b[A-Za-z]{1,2}\d{1,2}\b", texto))


PEDE_PRECO = re.compile(r"\bor[cç][ae]|pre[cç]o|cota[cç]|quanto (fica|custa|sai|cobra|daria)|\bvalor", re.IGNORECASE)
# "Ø50", "250 x 250", "20 pç", "pinos 1020" são dados de peça; "15 anos", "3 a 0" e "em 2026" são conversa.
DADO_DE_PECA = re.compile(r"ø|\d\s*x\s*\d|\d\s*(mm|kg|p[çc]s?|pe[çc]as?)\b|\bsetup\b|\b(?!(19|20)\d\d\b)\d{3,5}\b",
                          re.IGNORECASE)
# A IA pedindo dado de orçamento ("Qual é o setup?"); "como foi teu dia?" não é.
PEDE_DADO = re.compile(r"\bsetup\b|\bbruto|por pe[çc]a|quantidade|quantas pe[çc]as|\bmaterial|\bmedidas", re.IGNORECASE)


def _so_duvida(texto: str) -> bool:
    """Cumprimento ou pergunta de dúvida, sem pedir orçamento ("Que barra eu compro?", "oi")."""
    if PEDE_PRECO.search(texto):
        return False
    return "?" in texto or bool(re.match(
        r"(oi|ol[aá]|bom dia|boa tarde|boa noite|e a[ií]|tudo bem|obrigad|valeu|que |qual|quais|como|"
        r"por ?qu|o que|quando|onde|quanto pesa|explica|me explica)\b", texto.strip().lower()))


def _montando_orcamento(historico: list[Mensagem]) -> bool:
    """A mensagem é de um orçamento: pede preço, traz dado da peça ou responde a um dado que a IA pediu. Só aí a
    trava do orçamento age. Em conversa ("foi um dia puxado"), ela empurrava a IA de volta para o trabalho."""
    ultima = historico[-1]
    if _so_duvida(ultima.texto):
        return False
    if ultima.anexos or PEDE_PRECO.search(ultima.texto) or DADO_DE_PECA.search(ultima.texto):
        return True
    anterior = historico[-2].texto if len(historico) > 1 else ""
    # com o preço já na tela, "ficou bom" é conversa, mesmo que o comentário da IA fale em setup
    return "PREÇO TOTAL" not in anterior and bool(PEDE_DADO.search(anterior.split(MARCA_MEMORIA)[0]))


def _folga_num_prensado(texto: str, calculos: list[str]) -> bool:
    """A calculadora disse ajuste prensado e a IA chamou a interferência de folga ("folga mínima de 0,001")."""
    prensado = any("Ajuste com interferência" in c for c in calculos)
    return prensado and bool(re.search(r"\bfolgas?\s+(m[ií]nima|m[aá]xima|de\s+\d|at[eé]|entre|fica|vai)",
                                       texto, re.IGNORECASE))


def _maquina_fora_da_conta(texto: str, fontes: str, oficina: Oficina) -> str | None:
    """A máquina que a IA citou e que não está na conta nem na conversa. Em 20/12/2026, num orçamento só de torno, o
    modelo leve comentou que "o centro de usinagem" foi o que mais pesou."""
    for maquina in oficina.maquinas.values():
        nome = re.split(r" (?:CNC|convencional|radial)\b| ?[(/]", maquina.nome)[0]  # como se fala: "Centro de usinagem"
        citada = re.compile(rf"\b{re.escape(nome)}\b", re.IGNORECASE)
        if citada.search(texto) and not citada.search(fontes):
            return maquina.nome
    return None


def _demorou(erro: Exception) -> bool:
    """O Google não respondeu dentro do LIMITE_ESPERA_MS. A biblioteca do Google usa um httpx
    próprio (httpx2), por isso a conferência é pelo nome do erro."""
    return isinstance(erro, TimeoutError) or "Timeout" in type(erro).__name__


def _cita_medidas(texto: str) -> bool:
    """Quem leu um desenho cita números dele (Ø50, 300 mm, 20 peças). Menos de dois = não leu."""
    return len(re.findall(r"\d+(?:[.,]\d+)?", texto)) >= 2


def _partes(mensagem: Mensagem) -> list[types.Part]:
    """Texto e arquivos (foto, PDF) de uma mensagem, no formato do Gemini."""
    partes = [types.Part(text=mensagem.texto)] if mensagem.texto.strip() else []
    for anexo in mensagem.anexos:
        partes.append(types.Part(text=f"[Arquivo enviado: {anexo.nome}]"))
        partes.append(types.Part.from_bytes(data=anexo.conteudo, mime_type=anexo.tipo))
    return partes


class MotorGemini(MotorIA):
    nome = "gemini"
    ouve_voz = True

    def __init__(self) -> None:
        chave = os.getenv("GEMINI_API_KEY", "").strip()
        if not chave:
            raise ValueError("Falta a GEMINI_API_KEY no arquivo .env.")
        self.cliente = genai.Client(api_key=chave, http_options=types.HttpOptions(timeout=LIMITE_ESPERA_MS))
        self.modelo = os.getenv("GEMINI_MODELO", MODELO_PADRAO).strip()
        self.reserva = os.getenv("GEMINI_RESERVA", MODELO_RESERVA).strip()
        self.principal_parado_ate = 0.0  # shortcut: vale só para este processo, basta com um servidor
        carregar_oficina(nome_oficina_ativa())  # confere o cadastro já ao ligar o servidor
        # Cada tela tem as suas ferramentas (o cliente não tem a de orçamento).
        self.ferramentas = {
            tela: types.Tool(function_declarations=[
                types.FunctionDeclaration(
                    name=f.nome,
                    description=f.descricao,
                    parameters_json_schema=esquema_simples(f.entrada),
                )
                for f in lista
            ])
            for tela, lista in FERRAMENTAS_POR_TELA.items()
        }

    def _gerar(self, conversa: list, config: types.GenerateContentConfig):
        """Pede a resposta ao Gemini: o modelo principal; se ele falhar, demorar ou estiver sem
        cota, o reserva; e o reserva mais uma vez depois de 2 s. Depois de uma falha do principal,
        pula ele por PAUSA_DO_PRINCIPAL_S (cada tentativa perdida custa segundos de espera)."""
        if time.time() < getattr(self, "principal_parado_ate", 0):
            modelos = [self.reserva, self.reserva]
        else:
            modelos = [self.modelo, self.reserva, self.reserva]
        for i, modelo in enumerate(modelos):
            try:
                return self.cliente.models.generate_content(model=modelo, contents=conversa, config=config)
            except Exception as erro:
                passageira = _demorou(erro) or isinstance(erro, errors.APIError) and erro.code in TROCA_DE_MODELO
                if not passageira or i == len(modelos) - 1:
                    raise
                print(f"[Dust AI] {modelo} falhou ({'demorou demais' if _demorou(erro) else erro.code}); "
                      f"tentando {modelos[i + 1]}.")
                if modelo == self.modelo != self.reserva:
                    self.principal_parado_ate = time.time() + PAUSA_DO_PRINCIPAL_S
                if modelos[i + 1] == modelo:
                    time.sleep(2)

    def transcrever(self, gravacao: Gravacao) -> str:
        palavras = _ler_sem_comentarios(PASTA_PROJETO / "palavras_voz.md").splitlines()
        resposta = self.cliente.models.generate_content(
            model=MODELO_VOZ,
            contents=[types.Part.from_bytes(data=gravacao.conteudo, mime_type=gravacao.tipo)],
            config=types.GenerateContentConfig(
                http_options=types.HttpOptions(api_version="v1beta"),  # a v1 ainda não conhece a transcrição
                audio_transcription_config=types.AudioTranscriptionConfig(
                    language_codes=["pt-BR"], custom_vocabulary=[p.strip() for p in palavras if p.strip()])))
        return "".join(parte.text or "" for parte in resposta.parts or []).strip()  # sem fala, não vem parte nenhuma

    def responder(self, historico: list[Mensagem], tela: Tela = "cliente") -> RespostaMotor:
        resposta = self._responder(historico, tela)
        # Quem pergunta do bruto é o código: mesmo avisado, o modelo leve não contava que barra usou (2 de 3 contas em
        # 20/12/2026). Assim vale também para a conta que já tinha saído quando o Google falhou.
        brutos = dict.fromkeys(o["bruto_sem_confirmar"] for o in resposta.orcamentos if "bruto_sem_confirmar" in o)
        if brutos:
            resposta.texto += (f"\n\nNo bruto eu usei **{' e '.join(brutos)}**, e nem todas essas medidas foram "
                               "confirmadas. É isso mesmo? O preço depende delas.")
        return resposta

    def _responder(self, historico: list[Mensagem], tela: Tela) -> RespostaMotor:
        # Cadastro, instruções e glossário são lidos na hora: edições valem sem reiniciar.
        oficina = carregar_oficina(nome_oficina_ativa())  # a tela /oficina pode ter salvo outra
        config = types.GenerateContentConfig(
            system_instruction=montar_instrucoes(oficina, tela),
            tools=[self.ferramentas[tela]],
            # Nós mesmos executamos as ferramentas (para guardar a memória de cálculo).
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level="low"),  # pensar pouco: bem mais rápido
        )

        # O Gemini chama o assistente de "model"; nós chamamos de "assistente".
        conversa = [types.Content(role="user" if m.papel == "usuario" else "model", parts=_partes(m))
                    for m in historico]

        # Para a calculadora conferir que nenhum valor foi inventado pela IA.
        falas_da_pessoa = "\n".join(m.texto for m in historico if m.papel == "usuario")
        com_arquivo = any(m.anexos for m in historico)  # o tipo do material pode estar no desenho

        # Valores em R$ e pesos que a resposta pode ter: os ditos pela pessoa e os das contas da
        # calculadora (as de mensagens anteriores vêm no histórico, depois da MARCA_MEMORIA).
        memorias_anteriores = "\n".join(
            "\n".join(m.texto.split(MARCA_MEMORIA)[1:]) for m in historico if m.papel == "assistente")
        ja_avisou = False
        ja_veio_vazia = False
        ja_cobrou = False  # trava do orçamento respondido sem a calculadora (só na equipe)
        ja_pediu_leitura = False  # trava do arquivo recebido sem dizer o que leu
        conferencia = None  # a última lista do que falta, feita pelo código
        usou_ferramenta = False  # qualquer ferramenta nesta resposta (aí a trava do orçamento não age)
        ja_pediu_barra = False  # trava do "consultei a tabela" sem consultar (só no cliente)
        ja_corrigiu_ajuste = False  # trava da interferência chamada de folga
        ja_pediu_tolerancia = False  # trava da tolerância respondida de cabeça
        ja_reescreveu = False  # trava do "fazemos", do "como posso ajudar" e de perguntas demais

        orcando = tela == "equipe" and _montando_orcamento(historico)  # travas de orçamento
        permitidas = {f.nome for f in FERRAMENTAS_POR_TELA[tela]}
        calculos: list[str] = []
        orcamentos: list[dict] = []
        try:
            for _ in range(MAXIMO_RODADAS):
                resposta = self._gerar(conversa, config)

                chamadas = resposta.function_calls or []
                if not chamadas:  # resposta final, em texto
                    # A marca do arquivo é nossa (_partes): o modelo leve já a copiou na resposta.
                    texto = _grafia_atual(re.sub(r"\[Arquivo enviado:[^\]]*\]", "", resposta.text or "")).strip()
                    if not texto and not ja_veio_vazia:  # aconteceu até num "ola": pede de novo uma vez
                        ja_veio_vazia = True
                        continue
                    if not texto:
                        texto = "Não recebi resposta do Gemini. Tente reformular a pergunta."
                    # Trava: nenhum valor em R$ nem peso pode sair sem ter vindo da calculadora ou da pessoa.
                    fontes = "\n".join([falas_da_pessoa, memorias_anteriores, *calculos])
                    inventados = [f"R$ {v}" for v in reais_sem_fonte(texto, fontes)]
                    if not historico[-1].anexos:  # na resposta a um arquivo, o peso pode ter sido lido no desenho
                        inventados += [f"{p} kg" for p in pesos_sem_fonte(texto, fontes)]
                    if inventados and not ja_avisou:  # uma chance de refazer usando a calculadora
                        ja_avisou = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] Sua resposta tem valores que não vieram "
                            f"da calculadora: {', '.join(inventados)}. Refaça a resposta: use a ferramenta "
                            "para calcular ou não escreva esses valores."))]))
                        continue
                    if inventados:
                        print(f"[Dust AI] Valores inventados bloqueados: {inventados}")
                        texto = "Não consegui fechar essa conta com segurança. Pode mandar os dados de novo?"
                    # Trava: na equipe, o "vou calcular" que para ali, ou a pergunta sem a lista do que falta na
                    # tela. (Com arquivo novo, a IA primeiro confirma o que leu: aí não cobra a lista.)
                    if (orcando and not usou_ferramenta and not ja_cobrou and
                            ("?" not in texto or PEDE_DADO.search(texto) and not historico[-1].anexos)):
                        ja_cobrou = True
                        conversa.append(resposta.candidates[0].content)
                        # se ela já está perguntando, falta dado: falar em calcular fazia o modelo leve chutar o tempo
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] Você não usou a calculadora. "
                            + ("" if "?" in texto else "Se já tem todos os dados, chame calcular_orcamento agora. ")
                            + "Se falta algo, chame conferir_pedido só com o que a pessoa já disse, para a lista do que "
                            "falta aparecer na tela, e depois pergunte. Se a conversa não é um pedido de orçamento, "
                            "mande a mesma resposta de antes, sem comentar este aviso."))]))
                        continue
                    # Trava: o cliente perguntou da barra e a IA respondeu de cabeça.
                    if (tela == "cliente" and not usou_ferramenta and _pediu_barra(historico[-1].texto)
                            and not ja_pediu_barra):
                        ja_pediu_barra = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] A pessoa perguntou da barra ou do sobremetal e "
                            "você não usou sugerir_barra. Chame sugerir_barra com o material e o diâmetro da peça "
                            "pronta. Se faltar um dos dois, pergunte só isso, sem comentar este aviso."))]))
                        continue
                    # Trava: pergunta de tolerância ou ajuste respondida de cabeça (sem os valores em mm).
                    if ("tolerancia_iso" in permitidas and not usou_ferramenta
                            and _pediu_tolerancia(historico[-1].texto) and not ja_pediu_tolerancia):
                        ja_pediu_tolerancia = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] A pessoa perguntou de tolerância ou ajuste e você "
                            "não usou tolerancia_iso. Chame tolerancia_iso com o código e o diâmetro. Se faltar o "
                            "diâmetro, pergunte só isso. Se não é uma tolerância ISO, mande a mesma resposta de "
                            "antes, sem comentar este aviso."))]))
                        continue
                    # Trava: ajuste prensado descrito como folga (o número certo com a palavra errada).
                    if _folga_num_prensado(texto, calculos) and not ja_corrigiu_ajuste:
                        ja_corrigiu_ajuste = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] O ajuste é prensado: não existe folga. Refaça a "
                            "resposta chamando esses valores de interferência, sem a palavra folga."))]))
                        continue
                    # Trava: chegou arquivo e a resposta não cita nenhuma medida = pulou a leitura.
                    if historico[-1].anexos and not _cita_medidas(texto) and not ja_pediu_leitura:
                        ja_pediu_leitura = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] A pessoa mandou um arquivo e você não disse o "
                            "que leu nele. Refaça: comece pelo que leu (peça, material, medidas com os números, "
                            "quantidade, tolerâncias, acabamento), peça confirmação e só depois pergunte o que "
                            "falta. Se o arquivo não for foto nem desenho de peça, diga isso."))]))
                        continue
                    # Trava: prometeu que a empresa faz, falou como robô de atendimento ou perguntou demais.
                    problemas = []
                    if promessa := PROMESSA.search(texto):
                        problemas.append(f'você escreveu "{promessa.group()}", mas você não conhece a rotina da '
                                         "empresa e quem confirma se ela faz é a equipe: diga que dá para orçar")
                    if oferta := OFERTA.search(texto):
                        problemas.append(f'você escreveu "{oferta.group()}", que é frase de atendimento automático: '
                                         "troque essa parte por um comentário ou uma pergunta sobre a pessoa (como ela "
                                         "está, o que ela contou), sem oferecer nada")
                    if texto.count("?") > MAXIMO_PERGUNTAS:
                        problemas.append(f"você fez {texto.count('?')} perguntas: faça no máximo "
                                         f"{MAXIMO_PERGUNTAS}, as mais importantes primeiro")
                    if orcamentos and (maquina := _maquina_fora_da_conta(texto, fontes, oficina)):
                        problemas.append(f"você citou {maquina}, que não entrou nesta conta: só fale dela para avisar que "
                                         "ficou de fora, e confira em o_que_mais_custou o que pesou mais")
                    if problemas and not ja_reescreveu:
                        ja_reescreveu = True
                        conversa.append(resposta.candidates[0].content)
                        conversa.append(types.Content(role="user", parts=[types.Part(text=(
                            "[Aviso do sistema, não da pessoa] Refaça a resposta sem comentar este aviso: "
                            + "; ".join(problemas) + "."))]))
                        continue
                    return RespostaMotor(texto=texto, calculos=calculos, orcamentos=orcamentos,
                                         conferencia=None if orcamentos else conferencia)

                # Guarda o pedido do Gemini na conversa (inteiro, como ele mandou)...
                conversa.append(resposta.candidates[0].content)
                # ...executa cada ferramenta e devolve os resultados para ele.
                partes = []
                for chamada in chamadas:
                    if tela == "cliente" and chamada.name == "calcular_peso" and not _pediu_peso(falas_da_pessoa):
                        # o cliente não pediu peso: a IA escolheria barra e sobremetal por conta própria
                        resultado = ResultadoFerramenta(para_ia={"erro": (
                            "O cliente não perguntou o peso. Não calcule. Responda com o que você leu "
                            "e peça confirmação.")})
                    elif chamada.name in permitidas:
                        resultado = executar(chamada.name, dict(chamada.args or {}), oficina, falas_da_pessoa,
                                             com_arquivo)
                    else:  # a IA tentou uma ferramenta que esta tela não tem
                        resultado = ResultadoFerramenta(para_ia={"erro": f"A ferramenta {chamada.name} não existe nesta tela."})
                    if resultado.para_tela:
                        calculos.append(resultado.para_tela)
                    if resultado.orcamento:
                        orcamentos.append(resultado.orcamento)
                    if resultado.conferencia:
                        conferencia = resultado.conferencia
                    usou_ferramenta = True
                    partes.append(types.Part.from_function_response(
                        name=chamada.name, response=resultado.para_ia, id=chamada.id))
                conversa.append(types.Content(role="user", parts=partes))

        except errors.APIError as erro:
            if erro.code in TROCA_DE_MODELO and calculos:  # a conta saiu; só o comentário falhou
                return RespostaMotor(calculos=calculos, orcamentos=orcamentos, texto=(
                    "A conta está pronta abaixo. O Google falhou na hora de eu escrever o comentário, "
                    "mas os valores da calculadora estão completos."))
            if erro.code == 429:
                return RespostaMotor(calculos=calculos, orcamentos=orcamentos, texto=(
                    "Atingi o limite gratuito de perguntas do Gemini por agora. "
                    "Espere um minuto e tente de novo (o limite diário zera à meia-noite "
                    "do horário do Pacífico, por volta das 5h em Brasília)."))
            if erro.code in FALHAS_PASSAGEIRAS:  # já tentou de novo e o Google segue sobrecarregado
                return RespostaMotor(calculos=calculos, orcamentos=orcamentos, texto=(
                    "O serviço de IA do Google está sobrecarregado neste momento. "
                    "Tente mandar a mensagem de novo em alguns segundos."))
            if erro.code in (401, 403):
                return RespostaMotor(texto="A chave do Gemini foi recusada. Confira a GEMINI_API_KEY no arquivo .env.")
            raise  # outros erros: o servidor mostra a mensagem de falha padrão
        except Exception as erro:
            if not _demorou(erro):
                raise
            return RespostaMotor(calculos=calculos, orcamentos=orcamentos, texto=(
                "O serviço de IA do Google está demorando demais agora. "
                "Tente mandar a mensagem de novo em alguns segundos."))

        return RespostaMotor(calculos=calculos, orcamentos=orcamentos, texto=(
            "Não consegui terminar a conta. Confira os dados e tente de novo."))
