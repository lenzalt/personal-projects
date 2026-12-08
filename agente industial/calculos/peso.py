"""
Cálculo de peso de material (todas as medidas em milímetros, resultado em kg).

A conta é sempre: peso = volume × densidade.
Com volume em mm³ e densidade em g/cm³:  kg = mm³ × g/cm³ ÷ 1.000.000
(porque 1 cm³ = 1.000 mm³ e 1 kg = 1.000 g)
"""

import math

from .materiais import densidade


def _conferir_positivos(**medidas: float) -> None:
    for nome, valor in medidas.items():
        if valor <= 0:
            raise ValueError(f"A medida '{nome}' precisa ser maior que zero (recebi {valor}).")


def _kg(volume_mm3: float, material: str) -> float:
    # Arredonda em gramas (3 casas): assim o peso mostrado é o mesmo usado na conta,
    # e o orçamentista consegue refazer tudo na calculadora de mão.
    return round(volume_mm3 * densidade(material) / 1_000_000, 3)


def peso_barra_redonda(material: str, diametro_mm: float, comprimento_mm: float) -> float:
    """Barra redonda maciça (eixos, pinos, buchas antes de furar)."""
    _conferir_positivos(diametro_mm=diametro_mm, comprimento_mm=comprimento_mm)
    area = math.pi * (diametro_mm / 2) ** 2
    return _kg(area * comprimento_mm, material)


def peso_bloco(material: str, largura_mm: float, espessura_mm: float, comprimento_mm: float) -> float:
    """Chapa, barra chata ou bloco retangular."""
    _conferir_positivos(largura_mm=largura_mm, espessura_mm=espessura_mm, comprimento_mm=comprimento_mm)
    return _kg(largura_mm * espessura_mm * comprimento_mm, material)


def peso_tubo_redondo(material: str, diametro_externo_mm: float, parede_mm: float, comprimento_mm: float) -> float:
    """Tubo redondo: área do círculo de fora menos a do furo de dentro."""
    _conferir_positivos(diametro_externo_mm=diametro_externo_mm, parede_mm=parede_mm, comprimento_mm=comprimento_mm)
    if parede_mm * 2 >= diametro_externo_mm:
        raise ValueError("A parede do tubo é grossa demais para esse diâmetro externo.")
    diametro_interno = diametro_externo_mm - 2 * parede_mm
    area = math.pi / 4 * (diametro_externo_mm**2 - diametro_interno**2)
    return _kg(area * comprimento_mm, material)
