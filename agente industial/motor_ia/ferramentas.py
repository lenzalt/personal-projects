"""
Ferramentas que a IA pode usar (o Gemini hoje, o Claude no futuro).

A IA NÃO faz conta. Ela preenche um "formulário" (os modelos abaixo) e o nosso
código calcula. Os valores em R$ (hora das máquinas, preço do kg, impostos e
margem) vêm do cadastro da oficina (oficinas/*.toml), nunca da IA.

Cada ferramenta tem:
- nome e descrição: a IA lê para saber quando usar;
- formulário (modelo Pydantic): vira o "esquema" que a IA preenche;
- função: faz o trabalho e devolve um resultado para a IA e, se for o caso,
  a memória de cálculo que vai direto para a tela (sem a IA redigitar números).

Trava contra invenção: se a IA trocar um valor do cadastro (hora, preço do kg,
margem...), esse número precisa estar no que a pessoa escreveu; senão, a conta é recusada.
"""

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from calculos import Material, Operacao, PedidoOrcamento, Terceiro, calcular_orcamento, resumo_em_texto
from calculos.cadastro import MaterialCadastro, Oficina
from calculos.materiais import DENSIDADES_G_CM3
from calculos.orcamento import _brl
from calculos.peso import peso_barra_redonda, peso_bloco, peso_tubo_redondo


@dataclass
class ResultadoFerramenta:
    para_ia: dict[str, Any]          # o que a IA recebe de volta
    para_tela: str | None = None     # memória de cálculo mostrada à pessoa, exatamente como saiu do código


# --- Formulários que a IA preenche -------------------------------------------

class Bruto(BaseModel):
    """O pedaço de material de onde sai a peça, já com o sobremetal."""

    material: str = Field(description="Chave do material no cadastro da oficina (ex.: aco_1045).")
    forma: Literal["barra_redonda", "chapa_ou_bloco", "tubo_redondo", "peso_informado"] = Field(
        description=(
            "barra_redonda: preencha diametro_mm e comprimento_mm. "
            "chapa_ou_bloco: largura_mm, espessura_mm e comprimento_mm. "
            "tubo_redondo: diametro_externo_mm, parede_mm e comprimento_mm. "
            "peso_informado: peso_kg_por_peca, quando a pessoa disse o peso."
        )
    )
    diametro_mm: float | None = Field(default=None, description=(
        "Diâmetro da BARRA comprada (o bruto), não da peça pronta. "
        "Ex.: eixo Ø50 x 500 cortado de barra Ø2\" (50,8 mm) x 505 -> 50.8."))
    comprimento_mm: float | None = Field(default=None, description=(
        "Comprimento do bruto (o pedaço cortado, com sobremetal). Se a pessoa escreveu "
        "\"bruto Ø30 x 100\", use 100 e não pergunte de novo."))
    largura_mm: float | None = None
    espessura_mm: float | None = None
    diametro_externo_mm: float | None = None
    parede_mm: float | None = None
    peso_kg_por_peca: float | None = None


class EntradaPeso(Bruto):
    quantidade: int = Field(default=1, gt=0, description="Quantidade de peças (para o peso total).")


class MaterialPedido(Bruto):
    preco_kg: float | None = Field(
        default=None, description="Só se a pessoa informou um preço do kg diferente do cadastro.")
    perda_percentual: float | None = Field(
        default=None, description="Só se a pessoa informou uma perda diferente do cadastro.")


class OperacaoPedido(BaseModel):
    maquina: str = Field(description=(
        "Chave da máquina no cadastro (ex.: torno_cnc). Se a máquina não estiver no cadastro, "
        "escreva o nome como a pessoa disse (ex.: Retífica cilíndrica) e preencha valor_hora "
        "com o valor dito pela pessoa."))
    descricao: str | None = Field(
        default=None, description="O que é feito, sem repetir o nome da máquina (ex.: desbaste e acabamento).")
    setup_horas: float = Field(ge=0, description="Horas de preparação da máquina, ditas pela pessoa. Uma vez por lote.")
    horas_por_peca: float = Field(ge=0, description="Horas por peça, ditas pela pessoa. Nunca estime.")
    valor_hora: float | None = Field(
        default=None, description="Só se a pessoa informou um valor da hora diferente do cadastro.")


class TerceiroPedido(BaseModel):
    descricao: str = Field(description="Serviço de fora ou custo extra: tratamento térmico, pintura, frete CIF, embalagem...")
    valor_por_peca: float = Field(default=0, ge=0, description="R$ por peça, dito pela pessoa.")
    valor_lote: float = Field(default=0, ge=0, description="R$ fixo para o lote todo, dito pela pessoa.")


class EntradaOrcamento(BaseModel):
    descricao_peca: str = Field(description=(
        "Resumo da peça, sem a quantidade (ex.: Eixo 1045 Ø50 x 500, pontas Ø40 h7)."))
    quantidade: int = Field(gt=0)
    materiais: list[MaterialPedido] = Field(default_factory=list, description=(
        "Material bruto da peça. Sempre inclua quando a pessoa disse o material e as medidas do "
        "bruto (ou o peso), mesmo que só haja uma operação. Só fica vazio se o material é do cliente."))
    operacoes: list[OperacaoPedido] = Field(default_factory=list)
    terceiros: list[TerceiroPedido] = Field(default_factory=list)
    impostos_percentual: float | None = Field(
        default=None, description="Só se a pessoa informou impostos diferentes do cadastro.")
    margem_percentual: float | None = Field(
        default=None, description="Só se a pessoa informou uma margem diferente do cadastro.")


# --- Funções auxiliares ------------------------------------------------------

def _n(valor: float) -> str:
    """50.8 -> '50,8'; 505.0 -> '505'."""
    return f"{valor:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def _material(oficina: Oficina, chave: str) -> MaterialCadastro:
    try:
        return oficina.materiais[chave]
    except KeyError:
        opcoes = ", ".join(oficina.materiais)
        raise ValueError(
            f"O material {chave!r} não está no cadastro. Opções: {opcoes}. "
            "Se for outro material, pergunte à pessoa.") from None


def _exigir(bruto: Bruto, *campos: str) -> None:
    faltando = [c for c in campos if getattr(bruto, c) is None]
    if faltando:
        raise ValueError(f"Para a forma {bruto.forma!r} faltou: {', '.join(faltando)}. Pergunte à pessoa.")


def _peso_por_peca(bruto: Bruto, material: MaterialCadastro) -> float:
    d = material.densidade
    if bruto.forma == "barra_redonda":
        _exigir(bruto, "diametro_mm", "comprimento_mm")
        return peso_barra_redonda(d, bruto.diametro_mm, bruto.comprimento_mm)
    if bruto.forma == "chapa_ou_bloco":
        _exigir(bruto, "largura_mm", "espessura_mm", "comprimento_mm")
        return peso_bloco(d, bruto.largura_mm, bruto.espessura_mm, bruto.comprimento_mm)
    if bruto.forma == "tubo_redondo":
        _exigir(bruto, "diametro_externo_mm", "parede_mm", "comprimento_mm")
        return peso_tubo_redondo(d, bruto.diametro_externo_mm, bruto.parede_mm, bruto.comprimento_mm)
    _exigir(bruto, "peso_kg_por_peca")
    if bruto.peso_kg_por_peca <= 0:
        raise ValueError("O peso por peça precisa ser maior que zero.")
    return bruto.peso_kg_por_peca


def _numeros_no_texto(texto: str) -> set[float]:
    """Todos os números escritos no texto: "R$ 150" -> 150; "0,3 h" -> 0.3; "1.500,50" -> 1500.5."""
    numeros: set[float] = set()
    for escrito in re.findall(r"\d+(?:[.,]\d+)*", texto):
        if "," in escrito:                      # jeito brasileiro: 1.500,50
            candidatos = [escrito.replace(".", "").replace(",", ".")]
        else:
            candidatos = [escrito.replace(".", "")]  # 1.500 = mil e quinhentos
            if escrito.count(".") == 1:
                candidatos.append(escrito)       # ou 0.3 escrito com ponto
        for candidato in candidatos:
            try:
                numeros.add(float(candidato))
            except ValueError:
                pass
    return numeros


def reais_sem_fonte(texto_da_ia: str, fontes: str) -> list[str]:
    """Valores em R$ que a IA escreveu e que não aparecem nas fontes (contas da calculadora e
    falas da pessoa). Se a lista não vier vazia, a IA inventou um valor."""
    permitidos = _numeros_no_texto(fontes)
    return [escrito for escrito in re.findall(r"R\$\s*(\d[\d.,]*\d|\d)", texto_da_ia)
            if not any(abs(v - n) < 0.005 for v in _numeros_no_texto(escrito) for n in permitidos)]


def _conferir_valores_ditos(entrada: EntradaOrcamento, falas_da_pessoa: str) -> None:
    """Trava contra valor inventado: todo valor que substitui o cadastro (hora da máquina, preço
    do kg, perda, impostos, margem) precisa aparecer no que a pessoa escreveu."""
    numeros = _numeros_no_texto(falas_da_pessoa)
    conferir: list[tuple[str, float | None]] = [
        ("impostos_percentual", entrada.impostos_percentual),
        ("margem_percentual", entrada.margem_percentual),
    ]
    for m in entrada.materiais:
        conferir += [(f"preco_kg de {m.material}", m.preco_kg),
                     (f"perda_percentual de {m.material}", m.perda_percentual)]
    for o in entrada.operacoes:
        conferir.append((f"valor_hora de {o.maquina}", o.valor_hora))

    inventados = [f"{campo} = {_n(valor)}" for campo, valor in conferir
                  if valor is not None and not any(abs(valor - n) < 0.005 for n in numeros)]
    if inventados:
        raise ValueError(
            f"Estes valores não aparecem no que a pessoa escreveu: {'; '.join(inventados)}. "
            "Nunca invente valores. Deixe o campo vazio para usar o cadastro ou, se a máquina ou "
            "o material não estiver no cadastro, pergunte o valor à pessoa.")


def _descrever_bruto(bruto: Bruto, material: MaterialCadastro) -> str:
    if bruto.forma == "barra_redonda":
        medidas = f"barra redonda Ø{_n(bruto.diametro_mm)} x {_n(bruto.comprimento_mm)} mm"
    elif bruto.forma == "chapa_ou_bloco":
        medidas = (f"chapa/bloco {_n(bruto.comprimento_mm)} x {_n(bruto.largura_mm)} mm, "
                   f"{_n(bruto.espessura_mm)} mm de espessura")
    elif bruto.forma == "tubo_redondo":
        medidas = (f"tubo Ø{_n(bruto.diametro_externo_mm)} x {_n(bruto.parede_mm)} mm de parede "
                   f"x {_n(bruto.comprimento_mm)} mm")
    else:
        medidas = "peso informado"
    return f"{material.nome}, {medidas}"


# --- O que cada ferramenta faz -----------------------------------------------

def _calcular_peso(entrada: EntradaPeso, oficina: Oficina) -> ResultadoFerramenta:
    material = _material(oficina, entrada.material)
    peso = _peso_por_peca(entrada, material)
    bruto = _descrever_bruto(entrada, material)
    total = round(peso * entrada.quantidade, 3)

    # A conta vai para a tela escrita pelo código: a IA não precisa redigitar os números.
    linhas = ["Peso do material bruto", bruto]
    if entrada.forma != "peso_informado":
        linhas.append(f"Densidade: {_n(DENSIDADES_G_CM3[material.densidade])} g/cm³")
    if entrada.quantidade == 1:
        linhas.append(f"Peso: {_n(peso)} kg")
    else:
        linhas.append(f"Peso: {_n(peso)} kg por peça × {entrada.quantidade} pç = {_n(total)} kg")

    return ResultadoFerramenta(
        para_ia={
            "bruto": bruto,
            "peso_kg_por_peca": _n(peso),
            "quantidade": entrada.quantidade,
            "peso_total_kg": _n(total),
            # Lido logo antes de a IA escrever: é aqui que o modelo leve mais obedece.
            "aviso": ("A conta do peso já aparece para a pessoa abaixo da sua resposta. "
                      "Se a pessoa for cliente: o preço é feito pela equipe da oficina; peça só dados "
                      "da peça (desenho ou foto, medidas, acabamento, prazo), nunca máquinas nem tempos, "
                      "e não diga que vai enviar ou repassar nada."),
        },
        para_tela="\n".join(linhas),
    )


def _calcular_orcamento(entrada: EntradaOrcamento, oficina: Oficina) -> ResultadoFerramenta:
    materiais = []
    for m in entrada.materiais:
        cadastro = _material(oficina, m.material)
        peso = _peso_por_peca(m, cadastro)  # primeiro: confere se as medidas estão completas
        materiais.append(Material(
            descricao=_descrever_bruto(m, cadastro),
            peso_kg_por_peca=peso,
            preco_kg=m.preco_kg if m.preco_kg is not None else cadastro.preco_kg,
            perda_percentual=m.perda_percentual if m.perda_percentual is not None else oficina.perda_percentual,
        ))

    operacoes = []
    for o in entrada.operacoes:
        maquina = oficina.maquinas.get(o.maquina)
        if maquina is None and o.valor_hora is None:
            opcoes = ", ".join(oficina.maquinas)
            raise ValueError(
                f"A máquina {o.maquina!r} não está no cadastro. Opções: {opcoes}. "
                "Se for outra máquina, pergunte à pessoa o valor da hora.")
        # Máquina fora do cadastro: "retifica_cilindrica" vira "Retifica cilindrica".
        if maquina:
            nome = maquina.nome
        else:
            nome = o.maquina.replace("_", " ").strip()
            nome = nome[:1].upper() + nome[1:]
        if not o.descricao:
            descricao = nome
        elif nome.lower() in o.descricao.lower():  # evita "Torno CNC: Torno CNC..."
            descricao = o.descricao
        else:
            descricao = f"{nome}: {o.descricao}"
        operacoes.append(Operacao(
            descricao=descricao,
            setup_horas=o.setup_horas,
            horas_por_peca=o.horas_por_peca,
            valor_hora=o.valor_hora if o.valor_hora is not None else maquina.valor_hora,
        ))

    terceiros = [Terceiro(**t.model_dump()) for t in entrada.terceiros]
    if not (materiais or operacoes or terceiros):
        raise ValueError("Informe pelo menos um material, uma operação ou um serviço de terceiro.")

    resultado = calcular_orcamento(PedidoOrcamento(
        descricao_peca=entrada.descricao_peca,
        quantidade=entrada.quantidade,
        materiais=materiais,
        operacoes=operacoes,
        terceiros=terceiros,
        impostos_percentual=(entrada.impostos_percentual if entrada.impostos_percentual is not None
                             else oficina.impostos_percentual),
        margem_percentual=(entrada.margem_percentual if entrada.margem_percentual is not None
                           else oficina.margem_percentual),
    ))

    memoria = resumo_em_texto(resultado)
    if oficina.ficticio:
        memoria = f"{oficina.nome} · valores fictícios, não é preço real\n\n{memoria}"

    return ResultadoFerramenta(
        para_ia={
            "preco_total": _brl(resultado.preco_total),
            "preco_por_peca": _brl(resultado.preco_unitario),
            "custo_total": _brl(resultado.custo_total),
            "memoria_de_calculo": memoria,
            "aviso": "A memória de cálculo já aparece para a pessoa logo abaixo da sua resposta. Não a repita.",
        },
        para_tela=memoria,
    )


# --- Lista de ferramentas e quem executa -------------------------------------

@dataclass(frozen=True)
class Ferramenta:
    nome: str
    descricao: str
    entrada: type[BaseModel]
    funcao: Callable[[Any, Oficina], ResultadoFerramenta] = field(repr=False)


FERRAMENTAS = [
    Ferramenta(
        nome="calcular_peso",
        descricao=("Calcula o peso do material bruto de uma peça (por peça e total). "
                   "Pode usar com qualquer pessoa, cliente ou equipe da oficina."),
        entrada=EntradaPeso,
        funcao=_calcular_peso,
    ),
    Ferramenta(
        nome="calcular_orcamento",
        descricao=("Calcula custo e preço de venda com os valores do cadastro da oficina e devolve a "
                   "memória de cálculo. Use só com a equipe da oficina, nunca com cliente. "
                   "Chame só quando a pessoa tiver informado material e medidas do bruto (ou o peso), "
                   "a quantidade e, para cada operação, a máquina, o setup e as horas por peça."),
        entrada=EntradaOrcamento,
        funcao=_calcular_orcamento,
    ),
]


# Quais ferramentas cada tela tem. O cliente não tem a de orçamento: não há como a IA
# dar preço ou pedir tempo de máquina a um cliente, mesmo que ela queira.
FERRAMENTAS_POR_TELA = {
    "cliente": [f for f in FERRAMENTAS if f.nome == "calcular_peso"],
    "equipe": FERRAMENTAS,
}


def executar(nome: str, argumentos: dict[str, Any], oficina: Oficina,
             falas_da_pessoa: str | None = None) -> ResultadoFerramenta:
    """Roda a ferramenta pedida pela IA. Erro vira mensagem para a IA corrigir ou perguntar.

    falas_da_pessoa: tudo o que a pessoa escreveu na conversa. Quando vem, a calculadora
    recusa valores (hora, preço do kg, margem...) que a pessoa não disse."""
    ferramenta = next((f for f in FERRAMENTAS if f.nome == nome), None)
    if ferramenta is None:
        return ResultadoFerramenta(para_ia={"erro": f"Ferramenta desconhecida: {nome}"})
    try:
        entrada = ferramenta.entrada.model_validate(argumentos)
        if falas_da_pessoa is not None and isinstance(entrada, EntradaOrcamento):
            _conferir_valores_ditos(entrada, falas_da_pessoa)
        return ferramenta.funcao(entrada, oficina)
    except ValidationError as erro:  # dado no formato errado (vem antes: também é um ValueError)
        problemas = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in erro.errors())
        return ResultadoFerramenta(para_ia={"erro": f"Dados inválidos: {problemas}"})
    except ValueError as erro:       # dado que não faz sentido (material fora do cadastro etc.)
        return ResultadoFerramenta(para_ia={"erro": str(erro)})
    except Exception as erro:        # defeito nosso: avisa no terminal e não derruba a conversa
        print(f"[Dust AI] Erro inesperado na ferramenta {nome}: {erro!r}")
        return ResultadoFerramenta(para_ia={"erro": "Erro interno na calculadora. Peça para a pessoa "
                                                     "conferir os dados ou tentar de novo."})


def esquema_simples(modelo: type[BaseModel]) -> dict[str, Any]:
    """Esquema do formulário no formato JSON Schema, sem as partes que confundem a IA:
    junta as referências internas ($ref) e troca "número ou vazio" por só "número"."""
    bruto = modelo.model_json_schema()
    definicoes = bruto.pop("$defs", {})

    def limpar(no: Any) -> Any:
        if isinstance(no, list):
            return [limpar(item) for item in no]
        if not isinstance(no, dict):
            return no
        if "$ref" in no:
            alvo = definicoes[no["$ref"].rsplit("/", 1)[-1]]
            extras = {k: v for k, v in no.items() if k != "$ref"}
            return limpar({**alvo, **extras})
        opcoes = no.get("anyOf")
        if opcoes and len(opcoes) == 2 and {"type": "null"} in opcoes:
            outro = next(o for o in opcoes if o != {"type": "null"})
            resto = {k: v for k, v in no.items() if k not in ("anyOf", "default")}
            return limpar({**outro, **resto})
        return {k: limpar(v) for k, v in no.items() if k != "title"}

    return limpar(bruto)


def descrever_cadastro(oficina: Oficina) -> str:
    """Texto que vai para a IA: o que a oficina tem, SEM os valores em R$."""
    maquinas = "; ".join(f"{m.nome} ({chave})" for chave, m in oficina.maquinas.items())
    materiais = "; ".join(f"{m.nome} ({chave})" for chave, m in oficina.materiais.items())
    linhas = [
        f"## Cadastro da oficina: {oficina.nome}",
        f"Máquinas e mão de obra (chave entre parênteses): {maquinas}.",
        f"Materiais (chave entre parênteses): {materiais}.",
        "Os valores em R$ (hora, preço do kg, impostos, margem) ficam com a calculadora: "
        "você não os vê e nunca deve citá-los de cabeça.",
    ]
    if oficina.ficticio:
        linhas.append("Este cadastro é de DEMONSTRAÇÃO, com valores fictícios. "
                      "Sempre que der um preço, diga que é um exemplo com valores fictícios.")
    return "\n".join(linhas)
