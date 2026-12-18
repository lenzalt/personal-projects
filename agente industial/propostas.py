"""
Propostas: o orçamento que a equipe aprovou, pronto para mandar ao cliente.

Fluxo: a calculadora faz a conta -> a equipe confere e clica em "Aprovar e gerar proposta"
-> o servidor confere o carimbo (o preço é o que a calculadora fez) -> a proposta ganha um
número, fica guardada em registros/propostas.jsonl (só neste computador, fora do GitHub) e abre
numa página própria, que o navegador salva em PDF.

A proposta mostra só o preço de venda: custo, margem e hora-máquina são da oficina.
"""

import hmac
import json
import secrets
from datetime import date
from html import escape
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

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
    # o carimbo do servidor (carimbo(), abaixo): volta do navegador ao aprovar e não vai para o arquivo
    assinatura: str = Field(default="", max_length=64, exclude=True)


def _chave_do_carimbo() -> bytes:
    """Sorteada no primeiro orçamento e guardada ao lado das propostas (registros/, fora do GitHub).
    Só este computador sabe a chave: nem quem tem a senha da equipe consegue fazer um carimbo."""
    arquivo = ARQUIVO_PROPOSTAS.with_name("chave_do_carimbo")  # nos testes, vai junto para a pasta temporária
    # shortcut: duas respostas no mesmíssimo instante do primeiro orçamento sorteariam duas chaves;
    # com uma oficina não acontece. Com várias, sortear a chave uma vez só, na instalação.
    if not arquivo.exists():
        arquivo.parent.mkdir(exist_ok=True)
        arquivo.write_bytes(secrets.token_bytes(32))
    return arquivo.read_bytes()


def carimbo(item: dict | ItemProposta) -> str:
    """Carimbo (HMAC) nos números da calculadora: peça, quantidade, preços e bruto. O servidor carimba cada
    orçamento que manda para a tela; ao aprovar, a tela devolve o carimbo, que só bate se nada mudou no caminho."""
    try:
        conteudo = json.dumps(ItemProposta.model_validate(item).model_dump(), sort_keys=True)
        return hmac.new(_chave_do_carimbo(), conteudo.encode(), "sha256").hexdigest()
    except (ValidationError, OSError) as erro:  # descrição grande demais, pasta sem permissão: sai sem carimbo
        print(f"[Dust AI] Orçamento sem carimbo, não vai poder virar proposta: {erro!r}")
        return ""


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


# Sem arquivo, vale o ARQUIVO_PROPOSTAS de agora (não o de quando o Python leu este código):
# assim os testes, que trocam o arquivo, nunca gravam nas propostas de verdade.
def salvar(pedido: PedidoProposta, oficina: Oficina, arquivo: Path | None = None) -> Proposta:
    arquivo = arquivo or ARQUIVO_PROPOSTAS
    # shortcut: o número é "última + 1" sem trava de arquivo; com várias pessoas aprovando
    # ao mesmo tempo, passar para um banco de dados (SQLite).
    numero = max((p.numero for p in listar(arquivo)), default=0) + 1  # maior + 1: apagar uma linha não repete número
    proposta = Proposta(**pedido.model_dump(), numero=numero, data=date.today(), oficina=oficina.nome,
                        ficticio=oficina.ficticio, validade_dias=oficina.validade_proposta_dias)
    arquivo.parent.mkdir(exist_ok=True)
    with arquivo.open("a", encoding="utf-8") as f:
        f.write(proposta.model_dump_json() + "\n")
    return proposta


def listar(arquivo: Path | None = None) -> list[Proposta]:
    arquivo = arquivo or ARQUIVO_PROPOSTAS
    if not arquivo.exists():
        return []
    with arquivo.open(encoding="utf-8") as f:
        return [Proposta.model_validate(json.loads(linha)) for linha in f if linha.strip()]


def buscar(numero: int, arquivo: Path | None = None) -> Proposta | None:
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


def _e(texto: str) -> str:
    return escape(texto).replace("\n", "<br>")  # tudo que veio de pessoas é escapado


# As páginas com a folha: as cores do tema da Dust na tela (tema.css e chaves.js, que lê a escolha
# Claro | Escuro); proposta.css deixa a folha sempre branca na impressão e no PDF
_CABECA_FOLHA = """<meta name="theme-color" content="#17191c">
<link rel="stylesheet" href="/static/tema.css">
<link rel="stylesheet" href="/static/proposta.css">
<script src="/static/chaves.js"></script>"""


# No alto da folha, só na tela (some ao imprimir): volta para a Dust e para o arquivo de propostas
_NAVEGACAO = """<nav class="navegacao" aria-label="Voltar">
  <a href="/equipe"><span aria-hidden="true">←</span> Voltar para a Dust</a>
  {extra}
</nav>"""


def pagina_lista(todas: list[Proposta], oficina: str, papel: bool = False) -> str:
    """Todas as propostas aprovadas, da mais nova para a mais velha; cada uma abre a sua página.
    Com a cara das telas da equipe (Minha empresa). papel=True (?estilo=papel): a 1ª versão, com
    a cara da folha da proposta, que o Fernando achou que não combinava com a Dust (18/12/2026)."""
    ordem = sorted(todas, key=lambda p: p.numero, reverse=True)
    contagem = f"{len(todas)} proposta" + ("s" if len(todas) != 1 else "")
    if papel:
        return _lista_papel(ordem, oficina, contagem)
    itens = "".join(
        f'<li><a href="/proposta/{p.numero}">'
        f'<span class="proposta-numero">nº {p.numero:04d}</span>'
        f'<span class="proposta-cliente">{_e(p.cliente) or "Sem cliente"}</span>'
        f'<span class="proposta-total">{_brl(p.item.preco_total)}</span>'
        f'<span class="proposta-peca">{_e(p.item.descricao_peca)} · {p.item.quantidade}&nbsp;pç</span>'
        f'<span class="proposta-data">{p.data:%d/%m/%Y}</span></a></li>'
        for p in ordem)
    lista = (f'<ul class="propostas">{itens}</ul>' if todas else
             '<p class="intro">Quando a equipe aprova um orçamento no chat, a proposta aparece aqui.</p>')
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Dust AI · Propostas</title>
  <link rel="icon" href="data:,">
  <meta name="theme-color" content="#17191c">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,400;6..72,500&family=Figtree:wght@400;500;600&display=swap">
  <link rel="stylesheet" href="/static/tema.css">
  <link rel="stylesheet" href="/static/oficina.css">
  <script src="/static/chaves.js"></script>
  <script src="/static/marca.js" defer></script>
</head>
<body>
  <header class="topo">
    <a class="voltar" href="/equipe" aria-label="Voltar ao chat" title="Voltar ao chat">
      <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
        <path d="M19 12H5m6-6-6 6 6 6" fill="none" stroke="currentColor" stroke-width="2"
              stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
    </a>
    <a class="marca" href="/equipe">
      <span class="marca-nome">Dust</span>
      <span class="marca-sub">Propostas</span>
    </a>
    <nav class="topo-links">
      <a class="botao-secundario" href="/equipe">Voltar ao chat</a>
    </nav>
  </header>
  <main>
    <h1>Propostas aprovadas</h1>
    <p class="intro">{contagem} de {_e(oficina)}, da mais nova para a mais velha.</p>
    {lista}
  </main>
</body>
</html>
"""


def _lista_papel(ordem: list[Proposta], oficina: str, contagem: str) -> str:
    linhas = "".join(
        f'<tr><td class="numero-proposta"><a href="/proposta/{p.numero}">nº {p.numero:04d}</a></td>'
        f'<td class="num quando" data-rotulo="Data">{p.data:%d/%m/%Y}</td>'
        f'<td>{_e(p.cliente) or "—"}</td><td class="peca">{_e(p.item.descricao_peca)}</td>'
        f'<td class="num" data-rotulo="Total">{_brl(p.item.preco_total)}</td></tr>'
        for p in ordem)
    tabela = (f"""<table class="arquivo">
      <thead><tr><th>Nº</th><th class="num quando">Data</th><th>Cliente</th><th>Peça</th><th class="num">Total</th></tr></thead>
      <tbody>{linhas}</tbody>
    </table>""" if ordem else
              '<p class="vazio">Nenhuma proposta ainda. Quando a equipe aprova um orçamento no chat, ela aparece aqui.</p>')
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Propostas · {_e(oficina)}</title>
<link rel="icon" href="data:,">
{_CABECA_FOLHA}
</head>
<body>
{_NAVEGACAO.format(extra='')}
<main class="folha">
  <header>
    <p class="oficina">{_e(oficina)}</p>
    <h1>Propostas aprovadas</h1>
    <p class="data">{contagem}, da mais nova para a mais velha</p>
  </header>
  <section>
    {tabela}
  </section>
</main>
</body>
</html>
"""


def pagina(p: Proposta) -> str:
    """A proposta em HTML, pensada para imprimir em A4 (Salvar em PDF) e para ler no celular."""
    e = _e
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
{_CABECA_FOLHA}
</head>
<body>
{_NAVEGACAO.format(extra='<a href="/propostas">Todas as propostas</a>')}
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
