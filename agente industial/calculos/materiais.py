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
}


def densidade(material: str) -> float:
    """Devolve a densidade do material ou explica quais existem."""
    try:
        return DENSIDADES_G_CM3[material]
    except KeyError:
        opcoes = ", ".join(DENSIDADES_G_CM3)
        raise ValueError(f"Material desconhecido: {material!r}. Opções: {opcoes}") from None
