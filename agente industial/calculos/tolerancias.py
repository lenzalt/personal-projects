"""
Tolerância ISO de furos e eixos (H7, h7, g6, k6, p6...) e ajustes (H7/g6), até Ø500 mm.

Fonte: ISO 286-1:1988, na cópia oficial indiana IS 919 (Part 1):1993 (idêntica à ISO),
publicada por Public.Resource.Org: https://law.resource.org/pub/in/bis/S01/is.919.1.1993.pdf
(lida em 10/12/2026). Tabela 1 = graus IT; tabela 2 = desvios dos eixos; tabela 3 = desvios
dos furos e valores de Δ. Os limites saem como manda a norma: desvio fundamental + grau IT.
Valores em micrômetros (µm). Medida X fica na faixa "acima de A até B inclusive".
"""

from bisect import bisect_left
import re

# Faixas de medida (mm): "acima do anterior até este, inclusive".
FAIXAS = (3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500)
# Faixas mais finas, usadas só pelos desvios r e s (a norma divide acima de 50 mm).
FAIXAS_FINAS = (3, 6, 10, 18, 30, 50, 65, 80, 100, 120, 140, 160, 180, 200, 225, 250, 280,
                315, 355, 400, 450, 500)

# Tabela 1: grau IT (µm) por faixa.
IT = {
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27),
    6: (6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63),
    8: (14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155),
    10: (40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400),
    12: (100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630),
    13: (140, 180, 220, 270, 330, 390, 460, 540, 630, 720, 810, 890, 970),
    14: (250, 300, 360, 430, 520, 620, 740, 870, 1000, 1150, 1300, 1400, 1550),
}

# Tabela 2: desvio SUPERIOR (es) dos eixos d a h. O furo D a H é o espelho: EI = -es.
SUPERIOR_EIXO = {
    "d": (-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230),
    "e": (-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135),
    "f": (-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68),
    "g": (-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20),
    "h": (0,) * 13,
}
# Tabela 2: desvio INFERIOR (ei) dos eixos k a p. k só vale de IT4 a IT7 (fora disso, 0).
INFERIOR_EIXO = {
    "k": (0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5),
    "m": (2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    "n": (4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40),
    "p": (6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68),
}
# Tabela 2: desvio INFERIOR (ei) dos eixos r e s, nas faixas finas.
INFERIOR_EIXO_FINO = {
    "r": (10, 15, 19, 23, 28, 34, 41, 43, 51, 54, 63, 65, 68, 77, 80, 84, 94, 98, 108, 114, 126, 132),
    "s": (14, 19, 23, 28, 35, 43, 53, 59, 71, 79, 92, 100, 108, 122, 130, 140, 158, 170, 190, 208,
          232, 252),
}
# Tabela 3: Δ (µm) que se soma ao furo K, M, N (até IT8) e P, R, S (até IT7).
DELTA = {
    5: (0, 1, 2, 3, 3, 4, 5, 5, 6, 6, 7, 7, 7),
    6: (0, 3, 3, 3, 4, 5, 6, 7, 7, 9, 9, 11, 13),
    7: (0, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    8: (0, 6, 7, 9, 12, 14, 16, 19, 23, 26, 29, 32, 34),
}

LETRAS_EIXO = sorted([*SUPERIOR_EIXO, *INFERIOR_EIXO, *INFERIOR_EIXO_FINO, "js"])
LETRAS = ", ".join(LETRAS_EIXO) + " (eixo) e as mesmas em maiúscula (furo)"


def _faixa(diametro_mm: float, faixas: tuple[int, ...] = FAIXAS) -> int:
    if not 0 < diametro_mm <= faixas[-1]:
        raise ValueError(f"A tabela da norma aqui vai até Ø{faixas[-1]} mm; Ø{diametro_mm:g} está fora.")
    return bisect_left(faixas, diametro_mm)


def desvios(classe: str, diametro_mm: float) -> tuple[float, float]:
    """(desvio superior, desvio inferior) em µm. Ex.: desvios("h7", 50) -> (0, -25)."""
    achou = re.fullmatch(r"\s*([A-Za-z]{1,2})\s*(\d{1,2})\s*", classe)
    if not achou:
        raise ValueError(f"Não entendi a classe {classe!r}. Escreva como no desenho: H7, h7, g6...")
    letra, grau = achou[1], int(achou[2])
    if grau not in IT:
        raise ValueError(f"Grau IT{grau} não está na tabela (só IT5 a IT14).")
    i = _faixa(diametro_mm)
    it = IT[grau][i]
    if letra.lower() == "js":
        return it / 2, -it / 2
    eixo = letra.lower()
    if letra.islower():
        if eixo in SUPERIOR_EIXO:
            return SUPERIOR_EIXO[eixo][i], SUPERIOR_EIXO[eixo][i] - it
        if eixo == "k":
            inferior = INFERIOR_EIXO["k"][i] if 4 <= grau <= 7 else 0
        elif eixo in INFERIOR_EIXO:
            inferior = INFERIOR_EIXO[eixo][i]
        elif eixo in INFERIOR_EIXO_FINO:
            inferior = INFERIOR_EIXO_FINO[eixo][_faixa(diametro_mm, FAIXAS_FINAS)]
        else:
            raise ValueError(f"A letra {letra!r} ainda não está na tabela. Tem: {LETRAS}.")
        return inferior + it, inferior
    # Furo (maiúscula)
    if eixo in SUPERIOR_EIXO:
        return -SUPERIOR_EIXO[eixo][i] + it, -SUPERIOR_EIXO[eixo][i]
    delta = DELTA.get(grau, (0,) * 13)[i]
    if letra == "K":
        if grau > 8 and i > 0:  # ISO 286-2, tabela 8, nota 2
            raise ValueError("A norma não define furo K acima de IT8 para medidas acima de 3 mm.")
        superior = -INFERIOR_EIXO["k"][i] + delta if grau <= 8 else 0
    elif letra == "M":
        superior = -INFERIOR_EIXO["m"][i] + (delta if grau <= 8 else 0)
        if grau == 6 and i == FAIXAS.index(315):  # nota 4 da tabela 3: M6 de 250 a 315 mm
            superior = -9
    elif letra == "N":
        superior = -INFERIOR_EIXO["n"][i] + delta if grau <= 8 else (-4 if i == 0 else 0)
    elif letra == "P":
        superior = -INFERIOR_EIXO["p"][i] + (delta if grau <= 7 else 0)
    elif eixo in INFERIOR_EIXO_FINO:
        superior = -INFERIOR_EIXO_FINO[eixo][_faixa(diametro_mm, FAIXAS_FINAS)] + (delta if grau <= 7 else 0)
    else:
        raise ValueError(f"A letra {letra!r} ainda não está na tabela. Tem: {LETRAS}.")
    return superior, superior - it
