"""
Monta o texto que a IA recebe antes de cada conversa:
    1. instrucoes_sistema.md  (quem a Dust AI é e as regras das duas telas)
    2. instrucoes_cliente.md ou instrucoes_equipe.md  (conforme a tela)
    3. o cadastro da oficina  (máquinas e materiais, SEM os valores em R$)
    4. todos os arquivos .md da pasta conhecimento/  (glossário e, no futuro, outros)

Serve para qualquer motor de IA de verdade (gemini hoje, claude no futuro).
Os arquivos são lidos a cada mensagem: editou, vale na próxima pergunta, sem reiniciar.
"""

import re
from pathlib import Path

from calculos.cadastro import Oficina

from .ferramentas import descrever_cadastro

PASTA_PROJETO = Path(__file__).parent.parent
ARQUIVO_INSTRUCOES = PASTA_PROJETO / "instrucoes_sistema.md"
PASTA_CONHECIMENTO = PASTA_PROJETO / "conhecimento"


def _ler_sem_comentarios(arquivo: Path) -> str:
    """Lê o arquivo e tira os comentários <!-- ... -->, que são só para quem edita."""
    texto = arquivo.read_text(encoding="utf-8")
    return re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL).strip()


def montar_instrucoes(oficina: Oficina | None = None, tela: str = "cliente") -> str:
    partes = [
        _ler_sem_comentarios(ARQUIVO_INSTRUCOES),
        _ler_sem_comentarios(PASTA_PROJETO / f"instrucoes_{tela}.md"),
    ]
    if oficina is not None:
        partes.append(descrever_cadastro(oficina))
    for arquivo in sorted(PASTA_CONHECIMENTO.glob("*.md")):  # ordem alfabética
        partes.append(_ler_sem_comentarios(arquivo))
    return "\n\n".join(parte for parte in partes if parte)
