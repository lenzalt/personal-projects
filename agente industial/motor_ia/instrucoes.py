"""
Monta o texto que a IA recebe antes de cada conversa:
    1. instrucoes_sistema.md  (quem a Dust AI é e as regras das duas telas)
    2. instrucoes_cliente.md ou instrucoes_equipe.md  (conforme a tela)
    3. o dia e a hora de agora
    4. o cadastro da oficina  (máquinas e materiais, SEM os valores em R$)
    5. todos os arquivos .md da pasta conhecimento/  (glossário e, no futuro, outros)

Serve para qualquer motor de IA de verdade (gemini hoje, claude no futuro).
Os arquivos são lidos a cada mensagem: editou, vale na próxima pergunta, sem reiniciar.
"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from calculos.cadastro import Oficina

from .ferramentas import descrever_cadastro

PASTA_PROJETO = Path(__file__).parent.parent
ARQUIVO_INSTRUCOES = PASTA_PROJETO / "instrucoes_sistema.md"
PASTA_CONHECIMENTO = PASTA_PROJETO / "conhecimento"
BRASILIA = timezone(timedelta(hours=-3))  # fuso fixo: não há horário de verão desde 2019
DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")


def _ler_sem_comentarios(arquivo: Path) -> str:
    """Lê o arquivo e tira os comentários <!-- ... -->, que são só para quem edita."""
    texto = arquivo.read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL).strip()


def _agora(agora: datetime) -> str:
    """O dia e a hora, que a IA não tem como saber: em 20/12/2026, domingo de manhã, ela disse "sextou" e "boa tarde"."""
    cumprimento = "bom dia" if 5 <= agora.hour < 12 else "boa tarde" if 12 <= agora.hour < 18 else "boa noite"
    return (f"## Agora\nHoje é {DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, e são {agora:%H:%M} em Brasília. A pessoa já sabe "
            f'disso: serve para você não errar (o cumprimento desta hora é "{cumprimento}", e "sextou" é só na sexta) e '
            "para responder quando ela falar de dia, data ou prazo. Não puxe o dia da semana como assunto.")


def montar_instrucoes(oficina: Oficina | None = None, tela: str = "cliente") -> str:
    partes = [
        _ler_sem_comentarios(ARQUIVO_INSTRUCOES),
        _ler_sem_comentarios(PASTA_PROJETO / f"instrucoes_{tela}.md"),
        # shortcut: muda a cada minuto e corta o cache do Google no meio; se a IA virar paga, mover para o fim e testar.
        _agora(datetime.now(BRASILIA)),
    ]
    if oficina is not None:
        partes.append(descrever_cadastro(oficina))
    for arquivo in sorted(PASTA_CONHECIMENTO.glob("*.md")):  # ordem alfabética
        partes.append(_ler_sem_comentarios(arquivo))
    return "\n\n".join(parte for parte in partes if parte)
