"""
Fotos e PDFs mandados pela pessoa: o que o servidor aceita e o que chega ao Gemini.
Rodar: .venv\\Scripts\\python -m pytest
"""

import base64
import os

import pytest
from pydantic import ValidationError

os.environ["MOTOR_IA"] = "simulado"  # importar o app não pode depender da chave do Gemini

from app import PedidoChat  # noqa: E402
from motor_ia.base import Mensagem  # noqa: E402
from motor_ia.gemini import _partes  # noqa: E402

FOTO = {"nome": "eixo.jpg", "tipo": "image/jpeg", "dados": base64.b64encode(b"\xff\xd8 foto de teste").decode()}


def test_aceita_foto_e_pdf_mesmo_sem_texto():
    pdf = {**FOTO, "nome": "eixo.pdf", "tipo": "application/pdf"}
    mensagem = Mensagem(papel="usuario", anexos=[FOTO, pdf])
    assert [a.tipo for a in mensagem.anexos] == ["image/jpeg", "application/pdf"]


def test_recusa_tipo_de_arquivo_que_nao_e_foto_nem_pdf():
    with pytest.raises(ValidationError):
        Mensagem(papel="usuario", anexos=[{**FOTO, "nome": "virus.exe", "tipo": "application/x-msdownload"}])


def test_recusa_arquivo_corrompido_e_arquivo_grande():
    with pytest.raises(ValidationError, match="corrompido"):
        Mensagem(papel="usuario", anexos=[{**FOTO, "dados": "isto não é base64!"}])
    grande = base64.b64encode(b"0" * (5 * 1024 * 1024 + 1)).decode()
    with pytest.raises(ValidationError, match="5 MB"):
        Mensagem(papel="usuario", anexos=[{**FOTO, "dados": grande}])


def test_mensagem_vazia_e_arquivo_da_ia_nao_valem():
    with pytest.raises(ValidationError):
        Mensagem(papel="usuario", texto="  ")
    with pytest.raises(ValidationError):
        Mensagem(papel="assistente", texto="oi", anexos=[FOTO])


def test_no_maximo_3_arquivos_na_conversa_inteira():
    historico = [{"papel": "usuario", "anexos": [FOTO, FOTO]}, {"papel": "assistente", "texto": "Li."},
                 {"papel": "usuario", "texto": "mais um", "anexos": [FOTO]}]
    assert PedidoChat(historico=historico)
    historico.append({"papel": "assistente", "texto": "Ok."})
    historico.append({"papel": "usuario", "anexos": [FOTO]})
    with pytest.raises(ValidationError, match="3 arquivos"):
        PedidoChat(historico=historico)


def test_arquivo_chega_ao_gemini_junto_com_o_texto():
    partes = _partes(Mensagem(papel="usuario", texto="Segue o desenho", anexos=[FOTO]))
    assert partes[0].text == "Segue o desenho"
    assert "eixo.jpg" in partes[1].text
    assert partes[2].inline_data.mime_type == "image/jpeg"
    assert partes[2].inline_data.data == base64.b64decode(FOTO["dados"])
