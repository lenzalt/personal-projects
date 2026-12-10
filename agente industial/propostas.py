"""
Propostas: o orçamento que a equipe aprovou, pronto para mandar ao cliente.

Fluxo: a calculadora faz a conta -> a equipe confere e clica em "Aprovar e gerar proposta"
-> a proposta ganha um número, fica guardada em registros/propostas.jsonl (só neste
computador, fora do GitHub) e abre numa página própria, que o navegador salva em PDF.

A proposta mostra só o preço de venda: custo, margem e hora-máquina são da oficina.
"""

import json
from datetime import date
from html import escape
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from calculos.cadastro import Oficina
from calculos.orcamento import _brl

ARQUIVO_PROPOSTAS = Path(__file__).parent / "registros" / "propostas.jsonl"


class BrutoProposta(BaseModel):
    """Material e medidas do bruto: servem para achar trabalhos parecidos depois."""

    material: str = Field(min_length=1, max_length=100)
    forma: str = Field(min_length=1, max_length=30)
    medidas: dict[str, float] = Field(default_factory=dict, max_length=7)


class ItemProposta(BaseModel):
    """Os números que a calculadora devolveu (a equipe não edita aqui: refaz a conta no chat)."""

    descricao_peca: str = Field(min_length=1, max_length=300)
    quantidade: int = Field(gt=0, le=1_000_000)
    preco_unitario: float = Field(ge=0)
    preco_total: float = Field(ge=0)
    bruto: BrutoProposta | None = None  # propostas antigas não têm


class PedidoProposta(BaseModel):
    """O que a tela da equipe manda ao aprovar. Só as observações são opcionais."""

    model_config = ConfigDict(str_strip_whitespace=True)  # só espaços conta como vazio

    item: ItemProposta
    cliente: str = Field(min_length=1, max_length=200)
    prazo: str = Field(min_length=1, max_length=200)
    pagamento: str = Field(min_length=1, max_length=200)
    observacoes: str = Field(default="", max_length=1000)


class Proposta(PedidoProposta):
    # propostas antigas foram salvas sem esses campos e continuam abrindo
    cliente: str = ""
    prazo: str = ""
    pagamento: str = ""
    numero: int
    data: date
    oficina: str
    ficticio: bool
    validade_dias: int


def salvar(pedido: PedidoProposta, oficina: Oficina, arquivo: Path = ARQUIVO_PROPOSTAS) -> Proposta:
    # shortcut: o número é "última + 1" sem trava de arquivo; com várias pessoas aprovando
    # ao mesmo tempo, passar para um banco de dados (SQLite).
    numero = max((p.numero for p in listar(arquivo)), default=0) + 1  # maior + 1: apagar uma linha não repete número
    proposta = Proposta(**pedido.model_dump(), numero=numero, data=date.today(), oficina=oficina.nome,
                        ficticio=oficina.ficticio, validade_dias=oficina.validade_proposta_dias)
    arquivo.parent.mkdir(exist_ok=True)
    with arquivo.open("a", encoding="utf-8") as f:
        f.write(proposta.model_dump_json() + "\n")
    return proposta


def listar(arquivo: Path = ARQUIVO_PROPOSTAS) -> list[Proposta]:
    if not arquivo.exists():
        return []
    with arquivo.open(encoding="utf-8") as f:
        return [Proposta.model_validate(json.loads(linha)) for linha in f if linha.strip()]


def buscar(numero: int, arquivo: Path = ARQUIVO_PROPOSTAS) -> Proposta | None:
    return next((p for p in listar(arquivo) if p.numero == numero), None)


def parecidos(bruto: dict, arquivo: Path | None = None, limite: int = 3,
              folga: float = 0.25) -> list[Proposta]:
    """Propostas aprovadas com o mesmo material e forma e medidas até 25% diferentes,
    da mais parecida para a menos parecida."""
    alvo = BrutoProposta.model_validate(bruto)
    achados = []
    for p in listar(arquivo or ARQUIVO_PROPOSTAS):
        b = p.item.bruto
        if (b is None or not alvo.medidas or b.forma != alvo.forma or b.medidas.keys() != alvo.medidas.keys()
                or b.material.strip().lower() != alvo.material.strip().lower()):
            continue
        diferenca = max(abs(b.medidas[k] - v) / v for k, v in alvo.medidas.items())
        if diferenca <= folga:
            achados.append((diferenca, -p.numero, p))  # empate: a mais nova primeiro
    return [p for *_, p in sorted(achados, key=lambda a: a[:2])[:limite]]


def pagina(p: Proposta) -> str:
    """A proposta em HTML, pensada para imprimir em A4 (Salvar em PDF) e para ler no celular."""
    e = lambda texto: escape(texto).replace("\n", "<br>")  # tudo que veio de pessoas é escapado
    linhas_condicoes = [
        ("Prazo de entrega", p.prazo or "A combinar"),
        ("Pagamento", p.pagamento or "A combinar"),
        ("Validade da proposta", f"{p.validade_dias} dias a partir de {p.data:%d/%m/%Y}"),
    ]
    condicoes = "".join(f"<div><dt>{rotulo}</dt><dd>{e(valor)}</dd></div>" for rotulo, valor in linhas_condicoes)
    aviso = ('<p class="aviso-ficticio">Exemplo com valores fictícios: não é uma proposta real.</p>'
             if p.ficticio else "")
    cliente = f'<p class="cliente"><span>Para</span> {e(p.cliente)}</p>' if p.cliente else ""
    observacoes = (f'<section><h2>Observações</h2><p>{e(p.observacoes)}</p></section>'
                   if p.observacoes else "")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Proposta nº {p.numero:04d} · {e(p.oficina)}</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="/static/proposta.css">
</head>
<body>
<div class="acoes">
  <button type="button" onclick="window.print()" aria-describedby="dica-pdf">Salvar em PDF ou imprimir</button>
  <p id="dica-pdf">Para salvar em PDF: na janela que abrir, troque o <strong>Destino</strong> (ou Impressora) para <strong>Salvar como PDF</strong>. No celular, use <strong>Compartilhar › Imprimir</strong> ou <strong>Salvar como PDF</strong>.</p>
</div>
<main class="folha">
  {aviso}
  <header>
    <p class="oficina">{e(p.oficina)}</p>
    <h1>Proposta comercial <span class="numero">nº {p.numero:04d}</span></h1>
    <p class="data">{p.data:%d/%m/%Y}</p>
    {cliente}
  </header>
  <section>
    <h2>Item</h2>
    <table>
      <thead><tr><th>Descrição</th><th>Qtd.</th><th>Preço unitário</th><th>Total</th></tr></thead>
      <tbody><tr>
        <td>{e(p.item.descricao_peca)}</td>
        <td class="num" data-rotulo="Qtd.">{p.item.quantidade} pç</td>
        <td class="num" data-rotulo="Preço unitário">{_brl(p.item.preco_unitario)}</td>
        <td class="num" data-rotulo="Total">{_brl(p.item.preco_total)}</td>
      </tr></tbody>
    </table>
    <p class="total">Total da proposta <strong>{_brl(p.item.preco_total)}</strong></p>
    <p class="nota">Impostos incluídos no preço.</p>
  </section>
  <section>
    <h2>Condições</h2>
    <dl>{condicoes}</dl>
  </section>
  {observacoes}
</main>
</body>
</html>
"""
