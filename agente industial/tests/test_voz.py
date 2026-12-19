"""Falar em vez de digitar: o que o servidor aceita e o que volta para a caixa de escrever."""

import base64
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import app
from motor_ia.base import Gravacao
from motor_ia.gemini import MODELO_VOZ, MotorGemini
from motor_ia.simulado import MotorSimulado

FALA = Gravacao(tipo="audio/webm", dados=base64.b64encode(b"som de teste").decode())


def _motor(resposta):
    """Google de mentira: devolve as partes da resposta (ou levanta o erro) e anota o pedido."""
    pedidos = []

    def gerar(model, contents, config):
        pedidos.append((model, contents, config))
        if isinstance(resposta, Exception):
            raise resposta
        return SimpleNamespace(parts=resposta)

    motor = MotorGemini.__new__(MotorGemini)
    motor.cliente = SimpleNamespace(models=SimpleNamespace(generate_content=gerar))
    return motor, pedidos


def test_a_fala_vira_texto():
    # o Google manda o texto numa parte e os detalhes da transcrição em outra, sem texto
    motor, pedidos = _motor([SimpleNamespace(text=" 20 eixos de aço SAE 1045 \n"), SimpleNamespace(text=None)])
    assert motor.transcrever(FALA) == "20 eixos de aço SAE 1045"
    modelo, partes, config = pedidos[0]
    assert modelo == MODELO_VOZ
    assert partes[0].inline_data.data == b"som de teste"
    voz = config.audio_transcription_config
    assert voz.language_codes == ["pt-BR"] and voz.mode is None  # o modo SMART inventou um pedido a partir de chiado
    assert "SAE 1045" in voz.custom_vocabulary and all(voz.custom_vocabulary)  # palavras_voz.md, sem linha vazia


def test_silencio_volta_vazio():
    assert _motor(None)[0].transcrever(FALA) == ""


def test_so_aceita_gravacao():
    for tipo in ("audio/mp4", "audio/ogg"):  # iPhone e Firefox
        assert Gravacao(tipo=tipo, dados=FALA.dados)
    with pytest.raises(ValidationError):
        Gravacao(tipo="image/png", dados=FALA.dados)


def test_falha_do_google_avisa_a_tela(monkeypatch):
    monkeypatch.setattr(app, "motor", _motor(TimeoutError())[0])
    with pytest.raises(HTTPException) as erro:
        app.ouvir(FALA)
    assert erro.value.status_code == 502  # a tela guarda a gravação e oferece tentar de novo


def test_sem_gemini_o_microfone_nao_aparece():
    assert MotorGemini.ouve_voz and not MotorSimulado.ouve_voz
