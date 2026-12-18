"""
Calculadora de orçamento da Dust AI.

Estrutura da conta (todos os valores em R$ vêm do usuário, nada é inventado):

    MATERIAL    = peso por peça (kg) × (1 + perda%) × preço do kg × quantidade
    PROCESSOS   = para cada operação: (setup h + horas por peça × quantidade) × valor da hora
    TERCEIROS   = valor por peça × quantidade + valor fixo do lote
    CUSTO TOTAL = material + processos + terceiros
    PREÇO       = custo total ÷ (1 − (impostos% + margem%))   (o "markup divisor" do Sebrae)

Por que DIVIDIR no preço: impostos e margem incidem sobre o preço de venda.
Ex.: custo 1.000, impostos 10%, margem 15% -> 1.000 ÷ 0,75 = 1.333,33
     (impostos 133,33 + margem 200,00 = 25% de 1.333,33, como queríamos).

Centavos (auditoria de 18/12/2026):
- O preço POR PEÇA é arredondado primeiro e o total é preço por peça × quantidade. Assim a
  proposta fecha na multiplicação (a nota fiscal recusa diferença maior que R$ 0,01).
- Impostos = % do total; a margem é o que sobra (total − custo − impostos). Assim as partes
  sempre somam o preço, e um centavo de arredondamento fica com a empresa, nunca com o imposto.
"""

from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, Field, model_validator


# --- O que entra na calculadora ----------------------------------------------

class Material(BaseModel):
    descricao: str
    peso_kg_por_peca: float = Field(gt=0, description="Peso bruto de material por peça (use calculos.peso)")
    preco_kg: float = Field(ge=0, description="Preço do kg do material, informado pelo usuário")
    perda_percentual: float = Field(default=0, ge=0, lt=100, description=(
        "Sobra de barra, retalho, corte de serra. O cavaco não: ele já está no peso do bruto"))


class Operacao(BaseModel):
    descricao: str  # ex.: "Torneamento CNC", "Solda TIG", "Corte a laser"
    setup_horas: float = Field(default=0, ge=0, description="Preparação da máquina, uma vez por lote")
    horas_por_peca: float = Field(ge=0)
    valor_hora: float = Field(ge=0, description="Hora-máquina ou hora-homem, informado pelo usuário")


class Terceiro(BaseModel):
    descricao: str  # ex.: "Tratamento térmico", "Frete", "Consumíveis"
    valor_por_peca: float = Field(default=0, ge=0)
    valor_lote: float = Field(default=0, ge=0, description="Valor fixo, cobrado uma vez para o lote todo")


class PedidoOrcamento(BaseModel):
    descricao_peca: str
    quantidade: int = Field(gt=0)
    materiais: list[Material] = Field(default_factory=list)
    operacoes: list[Operacao] = Field(default_factory=list)
    terceiros: list[Terceiro] = Field(default_factory=list)
    impostos_percentual: float = Field(default=0, ge=0, lt=100)
    margem_percentual: float = Field(default=0, ge=0, lt=100)

    @model_validator(mode="after")
    def _conferir_percentuais(self) -> "PedidoOrcamento":
        if self.impostos_percentual + self.margem_percentual >= 100:
            raise ValueError("Impostos + margem precisam somar menos de 100%.")
        return self


# --- O que sai da calculadora ------------------------------------------------

class LinhaCalculo(BaseModel):
    grupo: str        # "Material", "Processo" ou "Terceiro"
    descricao: str
    conta: str        # a conta por extenso, para o orçamentista conferir
    valor: float


class ResultadoOrcamento(BaseModel):
    descricao_peca: str
    quantidade: int
    linhas: list[LinhaCalculo]
    custo_material: float
    custo_processos: float
    custo_terceiros: float
    custo_total: float
    impostos_percentual: float
    valor_impostos: float
    margem_percentual: float
    valor_margem: float
    preco_total: float
    preco_unitario: float


def _r(valor: float) -> float:
    """Arredonda para centavos do jeito comercial (meio centavo sobe: 2,675 -> 2,68).
    O round() comum do Python erraria aqui (daria 2,67) por causa de como o
    computador guarda números com vírgula; o Decimal faz a conta em base 10."""
    return float(Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _brl(valor: float) -> str:
    """Formata no padrão brasileiro: 1234.5 -> 'R$ 1.234,50'."""
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def _num(valor: float) -> str:
    """Número com vírgula decimal e sem zeros sobrando: 4.853 -> '4,853'; 0.0833 -> '0,0833'.
    Até 6 casas: o número mostrado é o mesmo usado na conta (peso de peça pequena, 5 minutos em horas)."""
    return f"{valor:.6f}".rstrip("0").rstrip(".").replace(".", ",")


def calcular_orcamento(pedido: PedidoOrcamento) -> ResultadoOrcamento:
    qtd = pedido.quantidade
    linhas: list[LinhaCalculo] = []

    for m in pedido.materiais:
        peso_com_perda = m.peso_kg_por_peca * (1 + m.perda_percentual / 100)
        valor = peso_com_perda * m.preco_kg * qtd
        linhas.append(LinhaCalculo(
            grupo="Material",
            descricao=m.descricao,
            conta=(f"{_num(m.peso_kg_por_peca)} kg × (1 + {_num(m.perda_percentual)}% perda) "
                   f"× {_brl(m.preco_kg)}/kg × {qtd} pç"),
            valor=_r(valor),
        ))

    for o in pedido.operacoes:
        horas = o.setup_horas + o.horas_por_peca * qtd
        valor = horas * o.valor_hora
        linhas.append(LinhaCalculo(
            grupo="Processo",
            descricao=o.descricao,
            conta=(f"({_num(o.setup_horas)} h setup + {_num(o.horas_por_peca)} h × {qtd} pç) "
                   f"= {_num(horas)} h × {_brl(o.valor_hora)}/h"),
            valor=_r(valor),
        ))

    for t in pedido.terceiros:
        valor = t.valor_por_peca * qtd + t.valor_lote
        partes_conta = []
        if t.valor_por_peca:
            partes_conta.append(f"{_brl(t.valor_por_peca)} × {qtd} pç")
        if t.valor_lote or not partes_conta:
            partes_conta.append(f"{_brl(t.valor_lote)} fixo do lote")
        linhas.append(LinhaCalculo(
            grupo="Terceiro",
            descricao=t.descricao,
            conta=" + ".join(partes_conta),
            valor=_r(valor),
        ))

    def soma(grupo: str) -> float:
        return _r(sum(linha.valor for linha in linhas if linha.grupo == grupo))

    custo_material = soma("Material")
    custo_processos = soma("Processo")
    custo_terceiros = soma("Terceiro")
    custo_total = _r(custo_material + custo_processos + custo_terceiros)

    divisor = 1 - (pedido.impostos_percentual + pedido.margem_percentual) / 100
    preco_unitario = _r(custo_total / divisor / qtd)
    preco_total = _r(preco_unitario * qtd)
    valor_impostos = _r(preco_total * pedido.impostos_percentual / 100)

    return ResultadoOrcamento(
        descricao_peca=pedido.descricao_peca,
        quantidade=qtd,
        linhas=linhas,
        custo_material=custo_material,
        custo_processos=custo_processos,
        custo_terceiros=custo_terceiros,
        custo_total=custo_total,
        impostos_percentual=pedido.impostos_percentual,
        valor_impostos=valor_impostos,
        margem_percentual=pedido.margem_percentual,
        valor_margem=_r(preco_total - custo_total - valor_impostos),
        preco_total=preco_total,
        preco_unitario=preco_unitario,
    )


def resumo_em_texto(r: ResultadoOrcamento) -> str:
    """Memória de cálculo legível, para mostrar ao orçamentista."""
    partes = [f"Orçamento: {r.descricao_peca} ({r.quantidade} pç)", ""]
    for linha in r.linhas:
        partes.append(f"[{linha.grupo}] {linha.descricao}: {linha.conta} = {_brl(linha.valor)}")
    partes += [
        "",
        f"Material: {_brl(r.custo_material)}",
        f"Processos: {_brl(r.custo_processos)}",
        f"Terceiros: {_brl(r.custo_terceiros)}",
        f"Custo total: {_brl(r.custo_total)}",
        f"Impostos ({_num(r.impostos_percentual)}% do preço): {_brl(r.valor_impostos)}",
        f"Margem ({_num(r.margem_percentual)}% do preço): {_brl(r.valor_margem)}",
        f"PREÇO TOTAL: {_brl(r.preco_total)} ({_brl(r.preco_unitario)} por peça)",
    ]
    return "\n".join(partes)
