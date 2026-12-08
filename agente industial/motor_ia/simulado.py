"""
Motor SIMULADO da Dust AI (custo zero, sem internet).

Não é inteligência artificial: são regras simples. Ele procura palavras-chave
na conversa (peça, material, medidas, quantidade...) e responde dizendo o que
já entendeu e o que ainda falta para montar um orçamento.

Serve para construir e testar a tela e a estrutura do chatbot antes de ligar
uma IA de verdade. Regra fixa: ele NUNCA inventa preço.
"""

import re
import unicodedata

from .base import Mensagem, MotorIA, RespostaMotor

# --- Vocabulário que o simulador reconhece ----------------------------------
# Cada lista tem as palavras SEM acento e em minúsculas, porque o texto do
# usuário é "normalizado" do mesmo jeito antes da comparação.

PECAS = {
    # usinagem
    "eixo": "eixo", "bucha": "bucha", "flange": "flange", "engrenagem": "engrenagem",
    "polia": "polia", "pino": "pino", "luva": "luva", "mancal": "mancal",
    "acoplamento": "acoplamento", "rosca": "peça roscada",
    # caldeiraria
    "tanque": "tanque", "reservatorio": "reservatório", "silo": "silo",
    "estrutura": "estrutura metálica", "suporte": "suporte",
    "chapa": "peça em chapa", "tubulacao": "tubulação", "coifa": "coifa",
    "duto": "duto", "tampa": "tampa", "plataforma": "plataforma",
    "escada": "escada", "guarda-corpo": "guarda-corpo", "caixa": "caixa",
}

PROCESSOS = {
    "torneamento": "torneamento", "torno": "torneamento", "tornear": "torneamento",
    "fresamento": "fresamento", "fresa": "fresamento", "fresar": "fresamento",
    "cnc": "usinagem CNC", "usinagem": "usinagem", "usinar": "usinagem",
    "furacao": "furação", "furar": "furação", "retifica": "retífica",
    "solda": "solda", "soldagem": "solda", "soldar": "solda", "mig": "solda MIG",
    "tig": "solda TIG", "laser": "corte a laser", "plasma": "corte a plasma",
    "oxicorte": "oxicorte", "dobra": "dobra", "dobrar": "dobra",
    "calandragem": "calandragem", "calandrar": "calandragem",
    "pintura": "pintura", "galvanizacao": "galvanização", "jateamento": "jateamento",
    "caldeiraria": "caldeiraria", "tratamento termico": "tratamento térmico",
    "tempera": "têmpera",
}

MATERIAIS = [
    # a ordem importa: os mais específicos primeiro
    ("inox 316", "inox 316"), ("inox 304", "inox 304"), ("inox", "aço inox"),
    ("1045", "aço SAE 1045"), ("1020", "aço SAE 1020"), ("4140", "aço SAE 4140"),
    ("4340", "aço SAE 4340"), ("a36", "aço ASTM A36"), ("sae", "aço SAE"),
    ("aco carbono", "aço carbono"), ("aluminio", "alumínio"), ("latao", "latão"),
    ("bronze", "bronze"), ("cobre", "cobre"), ("ferro fundido", "ferro fundido"),
    ("nylon", "nylon"), ("poliacetal", "poliacetal"), ("uhmw", "UHMW"),
    ("teflon", "teflon (PTFE)"), ("aco", "aço (tipo a definir)"),
]

SAUDACOES = ["oi", "ola", "bom dia", "boa tarde", "boa noite", "e ai", "hello", "opa"]

PERGUNTAS_DE_PRECO = ["quanto custa", "quanto sai", "preco", "valor", "orcamento", "orcar", "custo"]

# Padrões de texto (expressões regulares) para medidas, quantidade etc.
_NUM = r"\d+(?:[.,]\d+)?"                 # 50   1,5   2.75
_UNIDADE = r"(?:\s*(?:mm|cm|m|pol|\")(?![a-z]))?"
RE_MEDIDA = re.compile(
    # Ø50 x 300 mm  |  diâmetro 50  |  50 x 300 x 6 mm  |  300 mm  |  2"
    rf"(?:(?:ø|diametro|diam\.?)\s*)?{_NUM}(?:\s*x\s*{_NUM})+{_UNIDADE}"
    rf"|(?:ø|diametro|diam\.?)\s*{_NUM}{_UNIDADE}"
    rf"|{_NUM}\s*(?:mm|cm|m|pol|\")(?![a-z])"
)
RE_QUANTIDADE = re.compile(
    r"\d+\s*(?:pecas|peca|unidades|unidade|un|pcs|pc|conjuntos|conjunto|lotes?)(?![a-z])"
    r"|(?:quantidade|qtd|lote de)\s*:?\s*\d+"
)
RE_TOLERANCIA = re.compile(r"toleranc|\b[hgfjk]\d{1,2}\b|rugosidade|\bra\s*\d|ajuste|acabamento")
RE_DESENHO = re.compile(r"desenho|croqui|\bpdf\b|\bdwg\b|\bdxf\b|\bstep\b|\bstp\b|projeto")
RE_PRAZO = re.compile(r"prazo|urgente|entrega|\d+\s*dias|semana")


def normalizar(texto: str) -> str:
    """Deixa o texto em minúsculas e sem acentos: 'Peças' vira 'pecas'."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return sem_acento.lower()


def contem_palavra(texto: str, palavra: str) -> bool:
    """True se a palavra aparece inteira (evita achar 'aco' dentro de 'acoplamento')."""
    return re.search(rf"(?<![a-z0-9]){re.escape(palavra)}(?![a-z0-9])", texto) is not None


class MotorSimulado(MotorIA):
    nome = "simulado"

    def responder(self, historico: list[Mensagem], tela: str = "cliente") -> RespostaMotor:
        # O simulado não usa a calculadora nem diferencia as telas: devolve só o texto.
        if historico[-1].anexos:
            return RespostaMotor(texto=(
                "Recebi o arquivo, mas o modo simulado não lê fotos nem desenhos. "
                "Ligue o motor gemini no .env, ou escreva as medidas aqui."))
        return RespostaMotor(texto=self._responder_texto(historico))

    def _responder_texto(self, historico: list[Mensagem]) -> str:
        ultima = normalizar(historico[-1].texto)
        # Junta tudo o que o usuário já disse: é assim que o simulador "lembra"
        # da conversa (ex.: material dito numa mensagem, medidas na seguinte).
        tudo = " \n ".join(normalizar(m.texto) for m in historico if m.papel == "usuario")

        pecas = self._encontrar(tudo, PECAS)
        processos = self._encontrar(tudo, PROCESSOS)
        material = next((nome for chave, nome in MATERIAIS if contem_palavra(tudo, chave)), None)
        medidas = [
            m.group(0).strip().replace("ø", "Ø").replace("diametro", "diâmetro")
            for m in RE_MEDIDA.finditer(tudo)
        ]
        quantidade = RE_QUANTIDADE.search(tudo)
        tem_desenho = RE_DESENHO.search(tudo) is not None
        tem_tolerancia = RE_TOLERANCIA.search(tudo) is not None
        tem_prazo = RE_PRAZO.search(tudo) is not None

        assunto_tecnico = bool(pecas or processos or material or medidas or quantidade)

        # 1) Só um cumprimento
        if not assunto_tecnico and any(contem_palavra(ultima, s) for s in SAUDACOES):
            return (
                "Olá! Eu sou a Dust AI, assistente de orçamento para usinagem e caldeiraria.\n\n"
                "Me conte o que você precisa orçar: a peça ou o serviço, o material, "
                "as medidas e a quantidade. Se tiver desenho, me diga também."
            )

        # 2) Fora do assunto
        if not assunto_tecnico and not any(p in ultima for p in PERGUNTAS_DE_PRECO):
            return (
                "Eu sou especializada em orçamentos de usinagem e caldeiraria, então não "
                "consigo ajudar com esse assunto.\n\n"
                "Se quiser, me descreva uma peça ou um serviço (ex.: \"eixo de aço 1045, "
                "Ø50 x 300 mm, 20 peças\") e eu organizo o que falta para orçar."
            )

        # 3) Assunto técnico: dizer o que entendeu e o que falta
        e_usinagem = any(p in ("torneamento", "fresamento", "usinagem CNC", "usinagem", "furação", "retífica")
                         for p in processos) or any(p in ("eixo", "bucha", "flange", "engrenagem", "polia", "pino",
                                                          "luva", "mancal", "acoplamento", "peça roscada")
                                                    for p in pecas)

        entendi = []
        if pecas:
            entendi.append(f"peça/serviço: {', '.join(pecas)}")
        if processos:
            entendi.append(f"processos citados: {', '.join(processos)}")
        if material:
            entendi.append(f"material: {material}")
        if medidas:
            entendi.append(f"medidas: {', '.join(dict.fromkeys(medidas))}")
        if quantidade:
            # o texto foi lido sem acento; devolve o acento para mostrar na tela
            qtd = re.sub(r"pecas\b", "peças", quantidade.group(0))
            entendi.append(f"quantidade: {re.sub(r'peca\b', 'peça', qtd)}")
        if tem_tolerancia:
            entendi.append("tolerância ou acabamento informado")
        if tem_desenho:
            entendi.append("há desenho ou projeto")

        falta = []
        if not pecas and not processos:
            falta.append("qual é a peça ou o serviço")
        if not material:
            falta.append("o material (ex.: aço 1045, inox 304, alumínio)")
        if not medidas:
            falta.append("as medidas principais (ou o desenho técnico)")
        if not quantidade:
            falta.append("a quantidade de peças")
        if e_usinagem and not tem_tolerancia:
            falta.append("tolerâncias e acabamento exigidos (ex.: h7, Ra 1,6)")
        if not tem_prazo:
            falta.append("o prazo de entrega desejado")

        partes = []
        if entendi:
            partes.append("Até agora entendi:\n" + "\n".join(f"• {item}" for item in entendi))
        if falta:
            partes.append("Para montar o orçamento, ainda preciso de:\n" + "\n".join(f"• {item}" for item in falta))
        else:
            partes.append(
                "Com essas informações já dá para estruturar o orçamento: material, "
                "processos, tempo de máquina, mão de obra e acabamento."
            )

        if any(p in ultima for p in PERGUNTAS_DE_PRECO) or not falta:
            partes.append(
                "Observação: estou no modo simulado, então ainda não faço cálculos nem "
                "informo valores. Isso entra quando a IA e as ferramentas de cálculo forem ligadas."
            )

        return "\n\n".join(partes)

    @staticmethod
    def _encontrar(texto: str, vocabulario: dict[str, str]) -> list[str]:
        """Lista (sem repetir) os nomes do vocabulário que aparecem no texto."""
        achados = [nome for chave, nome in vocabulario.items() if contem_palavra(texto, chave)]
        return list(dict.fromkeys(achados))
