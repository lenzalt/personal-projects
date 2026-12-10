"""
Barra comercial e sobremetal: de que barra sai uma peça torneada.

Fontes:
- Sobremetal no diâmetro, peça torneada: Fernando (09/12/2026; alumínio 6351 e inox 420 em 10/12/2026;
  8620, A36, H13, P20, VC131, alumínio 5052, plásticos e o valor único de 1020/1045 em 10/12/2026).
  Antes, 1020/1045 eram faixas: laminado 2 a 3 mm; trefilado 0,5 a 1 (1020) e 0,5 a 1,5 (1045).
  É referência; a empresa confirma.
  Para orçamento de torno ele usaria (10/12/2026, ainda não usado pela ferramenta): alumínio 6351
  laminado +2 mm, trefilado +0,5 mm; inox 420 laminado +3 mm, trefilado +0,5 mm.
- Bitolas de barra redonda trefilada SAE 1020/1045 (H11): Aços Granjo,
  https://acosgranjo.com.br/produto-barras-redonda-trefilada.html (lida em 09/12/2026).
"""

# (mínimo, máximo) de sobremetal no diâmetro, em mm, por chave de material do cadastro.
# Barra laminada (ou fundida, no caso de ferro fundido e bronze):
SOBREMETAL_DIAMETRO_MM: dict[str, tuple[float, float]] = {
    "aco_1020": (2, 2),
    "aco_1045": (2, 2),
    "aco_8620": (2, 2),
    "aco_a36": (2, 2),
    "aco_h13": (2, 2),
    "aco_p20": (2, 2),
    "aco_vc131": (2, 2),
    "aco_4140": (2, 3),
    "aco_4340": (2, 4),
    "inox_304": (2, 3),
    "inox_316": (2, 3),
    "inox_420": (2, 4),
    "ferro_fundido_cinzento": (2, 4),
    "ferro_fundido_nodular": (2, 4),
    "aluminio_6061": (1, 2),
    "aluminio_5052": (1.5, 1.5),
    "aluminio_6351": (1, 3),
    "aluminio_7075": (1, 2),
    "bronze_tm23": (1, 2),
    "latao": (1, 2),
    "cobre": (1, 2),
    "titanio": (2, 3),
    "tecnil": (2, 2),
    "poliacetal": (2, 2),
    "ptfe": (3, 3),
    "uhmw": (3, 3),
    "celeron": (2, 2),
}
# No comprimento total, para facear as duas pontas no torno (eixo comum, sem precisão especial).
# Fonte: Fernando (09/12/2026).
SOBREMETAL_COMPRIMENTO_MM = (3, 5)

# Barra trefilada (já vem com medida mais justa):
SOBREMETAL_TREFILADO_MM: dict[str, tuple[float, float]] = {
    "aco_1010": (0.5, 1),
    "aco_1020": (1, 1),
    "aco_1035": (0.5, 1),
    "aco_1045": (1, 1),
    "aco_8620": (1, 1),
    "aco_h13": (1, 1),
    "aco_p20": (1, 1),
    "aco_vc131": (1, 1),
    "aco_4140": (1, 2),
    "aco_4340": (1, 2),
    "inox_303": (0.5, 1),
    "inox_304": (0.5, 1),
    "inox_316": (0.5, 1),
    "inox_420": (0.2, 0.5),
    "aluminio_6061": (0.5, 1),
    "aluminio_5052": (0.5, 0.5),
    "aluminio_6351": (0.2, 0.5),
    "aluminio_7075": (0.5, 1),
    "latao": (0.3, 0.8),
    "cobre": (0.3, 0.8),
    "bronze_tm23": (0.5, 1),
    "tecnil": (1, 1),
    "poliacetal": (1, 1),
    "ptfe": (2, 2),
    "uhmw": (2, 2),
    "celeron": (1, 1),
}

# Faixa de diâmetros que se compra (mm), por (material, trefilada). Fonte: Fernando (09/12/2026).
# Bronze SAE 40 e 65 ainda não estão no cadastro da oficina: as faixas ficam prontas para quando entrarem.
FAIXAS_DE_COMPRA_MM: dict[tuple[str, bool], tuple[float, float]] = {
    ("aco_1010", False): (12.7, 200), ("aco_1020", False): (12.7, 300), ("aco_1035", False): (12.7, 200),
    ("aco_1045", False): (12.7, 300), ("aco_4140", False): (16, 300), ("aco_4340", False): (20, 200),
    ("aco_1010", True): (6, 100), ("aco_1020", True): (6, 100), ("aco_1035", True): (6, 80), ("aco_1045", True): (6, 80),
    ("inox_303", False): (6, 200), ("inox_304", False): (6, 250), ("inox_316", False): (6, 250),
    ("inox_420", False): (10, 200), ("inox_430", False): (6, 150),
    ("aluminio_6061", False): (6, 300), ("aluminio_6063", False): (6, 200),
    ("aluminio_6351", False): (6, 200), ("aluminio_7075", False): (6, 200),
    ("cobre", False): (6, 150), ("latao", False): (3, 150),
    ("bronze_sae40", False): (10, 200), ("bronze_sae65", False): (10, 200),
}

# A tabela de bitolas abaixo é de aço trefilado SAE 1020 e 1045 (é o que diz a fonte).
MATERIAIS_COM_BITOLAS = ("aco_1020", "aco_1045")

# Bitolas de barra redonda trefilada (rótulo, diâmetro em mm), da menor para a maior.
BITOLAS_TREFILADAS = (
    ('1/4"', 6.35), ('5/16"', 7.94), ('3/8"', 9.53), ('1/2"', 12.70), ('9/16"', 14.29),
    ('5/8"', 15.88), ('11/16"', 17.46), ('3/4"', 19.05), ('7/8"', 22.23), ('1"', 25.40),
    ('1.1/8"', 28.58), ('1.1/4"', 31.75), ('1.5/16"', 33.34), ('1.3/8"', 34.93), ('1.7/16"', 36.51),
    ('1.1/2"', 38.10), ('1.9/16"', 39.69), ('1.5/8"', 41.28), ('1.3/4"', 44.45), ('1.13/16"', 46.04),
    ('1.7/8"', 47.63), ('2"', 50.80), ('2.1/16"', 52.39), ('2.1/8"', 53.98), ('2.1/4"', 57.15),
    ('2.5/16"', 58.74), ('2.3/8"', 60.33), ('2.7/16"', 61.91), ('2.1/2"', 63.50), ('2.9/16"', 65.09),
    ('2.5/8"', 66.68), ('2.3/4"', 69.85), ('2.7/8"', 73.03), ('3"', 76.20), ('3.1/8"', 79.38),
    ('3.1/4"', 82.55), ('3.1/2"', 88.90), ('3.3/4"', 95.25), ('4"', 101.60), ('4.1/4"', 107.95),
    ('4.1/2"', 114.30), ('4.3/4"', 120.65), ('5"', 127.00), ("130 mm", 130.00), ('5.1/4"', 133.35),
    ('5.1/2"', 139.70), ('5.3/4"', 146.05), ('6"', 152.40), ('6.1/4"', 158.75), ('6.1/2"', 165.10),
    ('6.3/4"', 171.45), ('7"', 177.80), ('7.1/2"', 190.50), ('8"', 203.20), ('8.1/2"', 215.90),
    ('9"', 228.60), ('9.1/2"', 241.30), ('10"', 254.00),
)


def sobremetal(material: str, trefilada: bool) -> tuple[float, float] | None:
    """Faixa de sobremetal no diâmetro, ou None se não há referência para esse material."""
    return (SOBREMETAL_TREFILADO_MM if trefilada else SOBREMETAL_DIAMETRO_MM).get(material)


def faixa_de_compra(material: str, trefilada: bool) -> tuple[float, float] | None:
    return FAIXAS_DE_COMPRA_MM.get((material, trefilada))


def barra_trefilada(diametro_minimo_mm: float) -> tuple[str, float] | None:
    """Menor bitola trefilada com diâmetro >= o mínimo; None se passa da tabela."""
    return next((b for b in BITOLAS_TREFILADAS if b[1] >= diametro_minimo_mm - 1e-9), None)


def bitola_abaixo(bitola: tuple[str, float]) -> tuple[str, float] | None:
    i = BITOLAS_TREFILADAS.index(bitola)
    return BITOLAS_TREFILADAS[i - 1] if i > 0 else None
