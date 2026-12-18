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


def arredondar_peso(kg: float) -> float:
    """Gramas (3 casas) e, abaixo de 1 kg, 4 algarismos: 4,85274 -> 4,853; 0,0036 kg -> 0,003605.
    O peso mostrado é o mesmo usado na conta (dá para refazer na calculadora de mão). Antes era
    sempre em gramas, e um pino de latão de 3,6 g virava 4 g: 11% a mais de material."""
    if kg <= 0:
        return kg
    return round(kg, max(3, 3 - math.floor(math.log10(kg))))


def _kg(volume_mm3: float, material: str) -> float:
    return arredondar_peso(volume_mm3 * densidade(material) / 1_000_000)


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
