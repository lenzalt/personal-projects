"""
Calculadora da Dust AI: contas exatas feitas por código, nunca "de cabeça" pela IA.
"""

from .orcamento import (
    Material,
    Operacao,
    PedidoOrcamento,
    ResultadoOrcamento,
    Terceiro,
    calcular_orcamento,
    resumo_em_texto,
)
from .peso import peso_barra_redonda, peso_bloco, peso_tubo_redondo

__all__ = [
    "Material", "Operacao", "Terceiro", "PedidoOrcamento", "ResultadoOrcamento",
    "calcular_orcamento", "resumo_em_texto",
    "peso_barra_redonda", "peso_bloco", "peso_tubo_redondo",
]
