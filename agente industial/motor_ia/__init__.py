"""
Escolhe qual motor de IA a Dust AI vai usar, pelo nome que está no arquivo .env
(MOTOR_IA=simulado). Para ligar uma IA de verdade no futuro, basta criar o
arquivo do novo motor e acrescentar uma linha aqui.
"""

from .base import Mensagem, MotorIA, RespostaMotor, Tela

MOTORES_DISPONIVEIS = ["simulado", "gemini"]


def escolher_motor(nome: str) -> MotorIA:
    nome = nome.strip().lower()

    if nome == "simulado":
        from .simulado import MotorSimulado

        return MotorSimulado()

    if nome == "gemini":
        from .gemini import MotorGemini

        return MotorGemini()

    # Etapa futura (quando houver conta no Anthropic Console):
    # if nome == "claude":
    #     from .claude import MotorClaude
    #     return MotorClaude()

    raise ValueError(
        f"Motor de IA desconhecido: {nome!r}. "
        f"Opções disponíveis: {', '.join(MOTORES_DISPONIVEIS)}"
    )


__all__ = ["Mensagem", "MotorIA", "RespostaMotor", "Tela", "escolher_motor"]
