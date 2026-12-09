"""
Densidade dos materiais, em g/cm³.

São valores TÍPICOS de tabela de engenharia (propriedades físicas, não preços).
A densidade exata varia um pouco conforme a liga e o fabricante: se o seu
fornecedor informar outro valor, troque aqui.
"""

DENSIDADES_G_CM3: dict[str, float] = {
    "aco_carbono": 7.85,   # aços SAE 1020, 1045, ASTM A36 etc.
    "inox_304": 7.93,
    "inox_316": 7.98,
    "aluminio": 2.70,
    "latao": 8.50,
    "bronze": 8.80,
    "cobre": 8.96,
    "poliamida": 1.15,     # tecnil / nylon fundido
    "inox_420": 7.74,
    "aluminio_7075": 2.81,  # o 7075 é um pouco mais denso que os outros alumínios
    "ferro_fundido_cinzento": 7.20,
    "ferro_fundido_nodular": 7.10,
    "poliacetal": 1.41,    # POM, "delrin"
    "ptfe": 2.17,          # teflon
    "uhmw": 0.94,          # polietileno de ultra-alto peso molecular
    "celeron": 1.35,       # fenolite com tecido (varia de 1,30 a 1,40)
}

# Nomes "bonitos" para mostrar na tela e nas respostas
NOMES: dict[str, str] = {
    "aco_carbono": "Aço carbono",
    "inox_304": "Inox 304",
    "inox_316": "Inox 316",
    "aluminio": "Alumínio",
    "latao": "Latão",
    "bronze": "Bronze",
    "cobre": "Cobre",
    "poliamida": "Poliamida (tecnil, nylon)",
    "inox_420": "Inox 420",
    "aluminio_7075": "Alumínio 7075",
    "ferro_fundido_cinzento": "Ferro fundido cinzento",
    "ferro_fundido_nodular": "Ferro fundido nodular",
    "poliacetal": "Poliacetal (POM)",
    "ptfe": "PTFE (teflon)",
    "uhmw": "UHMW (polietileno)",
    "celeron": "Celeron",
}


def densidade(material: str) -> float:
    """Devolve a densidade do material ou explica quais existem."""
    try:
        return DENSIDADES_G_CM3[material]
    except KeyError:
        opcoes = ", ".join(DENSIDADES_G_CM3)
        raise ValueError(f"Material desconhecido: {material!r}. Opções: {opcoes}") from None
