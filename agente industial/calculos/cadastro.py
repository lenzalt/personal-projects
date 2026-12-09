"""
Cadastro da oficina: os valores que são de cada oficina (hora das máquinas,
preço do kg dos materiais, impostos, margem e perda).

Cada oficina tem um arquivo .toml na pasta oficinas/ (ex.: oficinas/exemplo.toml).
O arquivo é lido a cada mensagem: editou, vale na próxima pergunta.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator

from .materiais import DENSIDADES_G_CM3

PASTA_OFICINAS = Path(__file__).parent.parent / "oficinas"


class Maquina(BaseModel):
    nome: str
    valor_hora: float = Field(ge=0)


class MaterialCadastro(BaseModel):
    nome: str
    densidade: str  # chave de calculos/materiais.py (ex.: "aco_carbono")
    preco_kg: float = Field(ge=0)

    @field_validator("densidade")
    @classmethod
    def _densidade_conhecida(cls, valor: str) -> str:
        if valor not in DENSIDADES_G_CM3:
            opcoes = ", ".join(DENSIDADES_G_CM3)
            raise ValueError(f"densidade {valor!r} não existe em calculos/materiais.py. Opções: {opcoes}")
        return valor


class Oficina(BaseModel):
    nome: str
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
        return self


def carregar_oficina(nome: str = "exemplo") -> Oficina:
    """Lê oficinas/<nome>.toml e confere se está tudo preenchido certo."""
    arquivo = PASTA_OFICINAS / f"{nome}.toml"
    if not arquivo.exists():
        existentes = ", ".join(sorted(a.stem for a in PASTA_OFICINAS.glob("*.toml")))
        raise ValueError(f"Não achei {arquivo.name} na pasta oficinas/. Existem: {existentes}")
    with arquivo.open("rb") as f:
        return Oficina.model_validate(tomllib.load(f))
