import pytest

import propostas


@pytest.fixture(autouse=True)
def propostas_de_teste(tmp_path, monkeypatch):
    """Os testes nunca leem nem gravam as propostas de verdade (registros/)."""
    arquivo = tmp_path / "propostas.jsonl"
    monkeypatch.setattr(propostas, "ARQUIVO_PROPOSTAS", arquivo)
    return arquivo
