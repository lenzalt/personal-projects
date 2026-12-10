"""
Cadastro da oficina: os valores que são de cada oficina (hora das máquinas,
preço do kg dos materiais, impostos, margem e perda).

Cada oficina tem um arquivo .toml na pasta oficinas/ (ex.: oficinas/exemplo.toml).
O arquivo é lido a cada mensagem: editou, vale na próxima pergunta.

A tela /oficina grava em oficinas/minha_oficina.toml (fora do GitHub: são preços reais),
e o exemplo fica intacto.
"""

import json
import os
import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

from .materiais import DENSIDADES_G_CM3

PASTA_OFICINAS = Path(__file__).parent.parent / "oficinas"


class Maquina(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    valor_hora: float = Field(ge=0)


class MaterialCadastro(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    densidade: str  # chave de calculos/materiais.py (ex.: "aco_carbono")
    preco_kg: float = Field(ge=0)

    @field_validator("densidade")
    @classmethod
    def _densidade_conhecida(cls, valor: str) -> str:
        if valor not in DENSIDADES_G_CM3:
            opcoes = ", ".join(DENSIDADES_G_CM3)
            raise ValueError(f"densidade {valor!r} não existe em calculos/materiais.py. Opções: {opcoes}")
        return valor


CHAVE_VALIDA = re.compile(r"[a-z0-9_]{1,40}")  # vira [maquinas.<chave>] no arquivo: nada além disso


class Oficina(BaseModel):
    nome: str = Field(min_length=1, max_length=100)
    ficticio: bool = False
    regime_tributario: str = ""
    impostos_percentual: float = Field(ge=0, lt=100)
    margem_percentual: float = Field(ge=0, lt=100)
    perda_percentual: float = Field(default=0, ge=0, lt=100)
    validade_proposta_dias: int = Field(default=15, gt=0)  # quanto tempo o preço da proposta vale
    maquinas: dict[str, Maquina]
    materiais: dict[str, MaterialCadastro]

    @model_validator(mode="after")
    def _conferir_percentuais(self) -> "Oficina":
        if self.impostos_percentual + self.margem_percentual >= 100:
            raise ValueError("No cadastro, impostos + margem precisam somar menos de 100%.")
        for chave in [*self.maquinas, *self.materiais]:
            if not CHAVE_VALIDA.fullmatch(chave):
                raise ValueError(f"Chave inválida no cadastro: {chave!r} (só letras minúsculas, números e _).")
        if not self.maquinas:
            raise ValueError("Cadastre pelo menos uma máquina.")
        return self


def nome_oficina_ativa() -> str:
    """OFICINA do .env, se tiver; senão a oficina salva pela tela; senão o exemplo."""
    escolhida = os.getenv("OFICINA", "").strip()
    if escolhida:
        return escolhida
    return "minha_oficina" if (PASTA_OFICINAS / "minha_oficina.toml").exists() else "exemplo"


def carregar_oficina(nome: str = "exemplo") -> Oficina:
    """Lê oficinas/<nome>.toml e confere se está tudo preenchido certo."""
    arquivo = PASTA_OFICINAS / f"{nome}.toml"
    if not arquivo.exists():
        existentes = ", ".join(sorted(a.stem for a in PASTA_OFICINAS.glob("*.toml")))
        raise ValueError(f"Não achei {arquivo.name} na pasta oficinas/. Existem: {existentes}")
    with arquivo.open("rb") as f:
        return Oficina.model_validate(tomllib.load(f))


def _toml(oficina: Oficina) -> str:
    texto = lambda valor: json.dumps(valor, ensure_ascii=False)  # string JSON também é string TOML válida
    linhas = ["# Salvo pela tela Minha oficina da Dust AI. Pode editar aqui também.", ""]
    for campo in ("nome", "ficticio", "regime_tributario", "impostos_percentual",
                  "margem_percentual", "perda_percentual", "validade_proposta_dias"):
        linhas.append(f"{campo} = {texto(getattr(oficina, campo))}")
    for chave, m in oficina.maquinas.items():
        linhas += ["", f"[maquinas.{chave}]", f"nome = {texto(m.nome)}", f"valor_hora = {texto(m.valor_hora)}"]
    for chave, m in oficina.materiais.items():
        linhas += ["", f"[materiais.{chave}]", f"nome = {texto(m.nome)}",
                   f"densidade = {texto(m.densidade)}", f"preco_kg = {texto(m.preco_kg)}"]
    return "\n".join(linhas) + "\n"


def salvar_oficina(oficina: Oficina) -> str:
    """Grava o cadastro e devolve o nome do arquivo. O exemplo nunca é sobrescrito."""
    ativa = nome_oficina_ativa()
    destino = PASTA_OFICINAS / f"{'minha_oficina' if ativa == 'exemplo' else ativa}.toml"
    if os.getenv("OFICINA", "").strip() not in ("", destino.stem):
        # senão grava em minha_oficina, mas o .env continua mandando usar o exemplo e nada muda
        raise ValueError(f"O arquivo .env manda usar o cadastro \"{ativa}\" (linha OFICINA={ativa}). "
                         "Apague essa linha do .env e reinicie a Dust para salvar os seus valores.")
    conteudo = _toml(oficina)
    Oficina.model_validate(tomllib.loads(conteudo))  # confere antes de gravar: nada de arquivo quebrado
    temporario = destino.with_suffix(".tmp")
    temporario.write_text(conteudo, encoding="utf-8")
    temporario.replace(destino)  # troca de uma vez: se falhar no meio, o arquivo antigo fica
    return destino.stem
