"""
A "tomada" da Dust AI.

Aqui fica a regra que TODO motor de IA precisa seguir. A tela e o servidor só
conhecem esta regra, nunca o motor em si. Assim, trocar o motor simulado pelo
Claude (ou outro) não exige mexer no resto do projeto.
"""

import base64
import binascii
from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# De qual tela veio a conversa: cliente (/) ou equipe da oficina (/equipe).
Tela = Literal["cliente", "equipe"]

TAMANHO_MAXIMO_ANEXO = 5 * 1024 * 1024  # 5 MB por arquivo (fotos já chegam reduzidas pela tela)
MAXIMO_ANEXOS_POR_CONVERSA = 3


class Anexo(BaseModel):
    """Foto ou PDF enviado pela pessoa (desenho, foto da peça)."""

    nome: str = Field(min_length=1, max_length=200)
    tipo: Literal["image/jpeg", "image/png", "image/webp", "application/pdf"]
    dados: str = Field(repr=False)  # o arquivo em base64 (texto), como o navegador manda

    @field_validator("dados")
    @classmethod
    def _base64_valido_e_pequeno(cls, valor: str) -> str:
        try:
            tamanho = len(base64.b64decode(valor, validate=True))
        except (binascii.Error, ValueError):
            raise ValueError("arquivo corrompido (base64 inválido)") from None
        if tamanho > TAMANHO_MAXIMO_ANEXO:
            raise ValueError("arquivo maior que 5 MB")
        return valor

    @property
    def conteudo(self) -> bytes:
        return base64.b64decode(self.dados)


class Gravacao(Anexo):
    """O que a pessoa falou no microfone: vira texto na caixa de escrever e não é guardado."""

    nome: str = "voz"
    tipo: Literal["audio/webm", "audio/mp4", "audio/ogg"]  # como cada navegador grava (Chrome, iPhone, Firefox)


class Mensagem(BaseModel):
    """Uma fala da conversa: quem falou, o que disse e os arquivos que mandou."""

    papel: Literal["usuario", "assistente"]
    texto: str = Field(default="", max_length=8000)
    anexos: list[Anexo] = Field(default_factory=list, max_length=MAXIMO_ANEXOS_POR_CONVERSA)

    @model_validator(mode="after")
    def _tem_conteudo(self) -> "Mensagem":
        if not self.texto.strip() and not self.anexos:
            raise ValueError("a mensagem precisa ter texto ou um arquivo")
        if self.anexos and self.papel != "usuario":
            raise ValueError("só a pessoa manda arquivos")
        return self


class RespostaMotor(BaseModel):
    """O que um motor devolve: o texto da IA e, se houve conta, as memórias de cálculo."""

    texto: str
    # Memórias de cálculo exatamente como a calculadora escreveu (a IA não redigita números).
    calculos: list[str] = Field(default_factory=list)
    # Orçamentos calculados (peça, quantidade, preços): viram proposta quando a equipe aprova.
    orcamentos: list[dict] = Field(default_factory=list)
    # O que o pedido já tem e o que falta (só na equipe, quando ainda não deu para calcular).
    conferencia: dict | None = None


class MotorIA(ABC):
    """Todo motor de IA é uma classe filha desta e implementa `responder`."""

    # Nome curto mostrado na tela (ex.: "simulado", "claude").
    nome: str = "base"
    # Se o motor passa fala para texto: a tela só mostra o microfone quando é True.
    ouve_voz: bool = False

    def transcrever(self, gravacao: Gravacao) -> str:
        """Passa para texto o que a pessoa falou no microfone (vazio se ninguém falou)."""
        raise NotImplementedError(f"O motor {self.nome} não ouve voz.")

    @abstractmethod
    def responder(self, historico: list[Mensagem], tela: Tela = "cliente") -> RespostaMotor:
        """Recebe a conversa inteira (da mais antiga para a mais nova) e
        devolve a próxima resposta da Dust AI.

        A conversa vai inteira a cada pergunta porque as IAs (o Claude, por
        exemplo) não guardam memória entre um pedido e outro: quem lembra
        da conversa somos nós.
        """
