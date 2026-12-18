r"""
Testes da proposta (orçamento aprovado pela equipe).
Rodar: .venv\Scripts\python -m pytest
"""

from calculos.cadastro import carregar_oficina
from motor_ia.ferramentas import executar
from propostas import PedidoProposta, buscar, pagina, salvar
from tests.test_ferramentas import EIXO

OFICINA = carregar_oficina("exemplo")


def _pedido(**extras):
    r = executar("calcular_orcamento", EIXO, OFICINA)  # os números vêm da calculadora
    campos = {"cliente": "Cliente Teste", "prazo": "15 dias úteis", "pagamento": "28 dias"} | extras
    return PedidoProposta(item=r.orcamento, **campos)


def test_orcamento_traz_os_numeros_para_a_proposta():
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert r.orcamento["quantidade"] == 20
    assert r.orcamento["preco_total"] == 4507.40
    # a tela mostra as partes alinhadas: os mesmos valores da memória, e somam o preço
    nomes = [nome for nome, _ in r.orcamento["partes"]]
    assert nomes == ["Material", "Processos", "Impostos 12%", "Margem 20%"]  # sem terceiros, a linha não aparece
    assert abs(sum(valor for _, valor in r.orcamento["partes"]) - 4507.40) < 0.015
    assert r.orcamento["ficticio"] == "Oficina Exemplo · valores fictícios"


def test_propostas_ganham_numeros_em_sequencia(tmp_path):
    arquivo = tmp_path / "propostas.jsonl"
    assert salvar(_pedido(), OFICINA, arquivo).numero == 1
    assert salvar(_pedido(cliente="Metalúrgica Teste"), OFICINA, arquivo).numero == 2
    assert buscar(2, arquivo).cliente == "Metalúrgica Teste"
    assert buscar(3, arquivo) is None


def test_pagina_mostra_preco_de_venda_e_nao_mostra_custo(tmp_path):
    html = pagina(salvar(_pedido(), OFICINA, tmp_path / "p.jsonl"))
    assert "R$ 4.507,40" in html and "R$ 225,37" in html
    assert "Custo" not in html and "Margem" not in html and "R$ 140" not in html
    assert "15 dias úteis" in html and "28 dias" in html
    assert "valores fictícios" in html          # oficina exemplo sempre avisa
    assert "15 dias" in html


def test_pagina_nao_deixa_injetar_codigo(tmp_path):
    html = pagina(salvar(_pedido(cliente="<script>alert(1)</script>"), OFICINA, tmp_path / "p.jsonl"))
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_proposta_exige_cliente_prazo_e_pagamento():
    import pytest
    from pydantic import ValidationError
    for campo in ("cliente", "prazo", "pagamento"):
        with pytest.raises(ValidationError):
            _pedido(**{campo: "   "})
    _pedido(observacoes="")  # observações continuam opcionais


def test_calculo_mostra_trabalho_parecido_ja_aprovado(propostas_de_teste):
    salvar(_pedido(), OFICINA, propostas_de_teste)  # eixo 1045, barra Ø50,8 x 505
    outro = {**EIXO, "materiais": [{**EIXO["materiais"][0], "material": "aco_4140"}]}
    salvar(PedidoProposta(item=executar("calcular_orcamento", outro, OFICINA).orcamento,
                          cliente="C", prazo="P", pagamento="P"), OFICINA, propostas_de_teste)
    longe = {**EIXO, "materiais": [{**EIXO["materiais"][0], "comprimento_mm": 1000}]}
    salvar(PedidoProposta(item=executar("calcular_orcamento", longe, OFICINA).orcamento,
                          cliente="C", prazo="P", pagamento="P"), OFICINA, propostas_de_teste)

    parecido = {**EIXO, "materiais": [{**EIXO["materiais"][0], "diametro_mm": 55, "comprimento_mm": 480}]}
    r = executar("calcular_orcamento", parecido, OFICINA)
    memoria = r.para_tela
    assert "TRABALHOS PARECIDOS" in memoria
    assert "nº 0001" in memoria and "R$ 225,37/pç" in memoria
    assert len(r.orcamento["parecidos"]) == 1 and r.orcamento["parecidos"][0].startswith("nº 0001")
    assert "nº 0002" not in memoria  # outro material
    assert "nº 0003" not in memoria  # comprimento quase o dobro


def test_sem_proposta_parecida_nao_mostra_nada():
    assert "PARECIDOS" not in executar("calcular_orcamento", EIXO, OFICINA).para_tela


def test_apagar_uma_proposta_nao_repete_numero(tmp_path):
    # Caso da auditoria: com 3 propostas e a nº 0002 apagada, a próxima virava nº 0003 de novo.
    arquivo = tmp_path / "propostas.jsonl"
    for _ in range(3):
        salvar(_pedido(), OFICINA, arquivo)
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    arquivo.write_text(linhas[0] + "\n" + linhas[2] + "\n", encoding="utf-8")
    assert salvar(_pedido(), OFICINA, arquivo).numero == 4


def test_coluna_da_equipe_mostra_as_5_propostas_mais_novas(propostas_de_teste):
    import app
    for n in range(7):
        salvar(_pedido(cliente=f"Cliente {n + 1}"), OFICINA, propostas_de_teste)
    lista = app.ultimas_propostas()
    assert [p["numero"] for p in lista] == [7, 6, 5, 4, 3]
    assert lista[0]["cliente"] == "Cliente 7" and lista[0]["total"] == 4507.40


def test_pagina_com_todas_as_propostas(propostas_de_teste):
    from propostas import listar, pagina_lista
    for nome in ("Cliente A", "<b>Cliente B</b>", "Cliente C"):
        salvar(_pedido(cliente=nome), OFICINA, propostas_de_teste)
    for papel in (False, True):  # a de hoje e a 1ª versão, guardada em ?estilo=papel
        html = pagina_lista(listar(propostas_de_teste), OFICINA.nome, papel=papel)
        assert html.index("nº 0003") < html.index("nº 0002") < html.index("nº 0001")  # a mais nova primeiro
        assert '/proposta/2"' in html and "3 propostas" in html and "R$ 4.507,40" in html
        assert "<b>" not in html and "&lt;b&gt;Cliente B" in html
        assert "aprova um orçamento no chat" in pagina_lista([], OFICINA.nome, papel=papel)


def test_pagina_de_propostas_pede_login():
    from fastapi.testclient import TestClient
    import app
    resposta = TestClient(app.app).get("/propostas", follow_redirects=False)
    assert resposta.status_code == 303 and resposta.headers["location"] == "/entrar?volta=/propostas"
    assert app.para_onde_voltar("/propostas") == "/propostas"


def test_so_aprova_o_preco_que_a_calculadora_carimbou(monkeypatch, propostas_de_teste):
    # Caso: alguém muda o preço no navegador antes de aprovar, ou a conversa é de antes do carimbo
    from types import SimpleNamespace
    from fastapi.testclient import TestClient
    import app
    from motor_ia import RespostaMotor
    orcamento = executar("calcular_orcamento", EIXO, OFICINA).orcamento
    monkeypatch.setattr(app, "motor", SimpleNamespace(nome="teste", responder=lambda historico, tela:
                                                      RespostaMotor(texto="Conta pronta.", orcamentos=[orcamento])))
    monkeypatch.setattr(app, "REGISTRAR", False)
    monkeypatch.setattr(app, "FICHA_EQUIPE", "ficha-de-teste")
    equipe = TestClient(app.app, cookies={app.COOKIE_EQUIPE: "ficha-de-teste"})
    resposta = equipe.post("/api/chat", json={"historico": [{"papel": "usuario", "texto": "Orça o eixo"}],
                                              "tela": "equipe"})
    item = resposta.json()["orcamentos"][0]  # o que a tela guarda e devolve ao aprovar
    campos = {"cliente": "Cliente Teste", "prazo": "15 dias", "pagamento": "28 dias"}

    def aprovar(item):
        return equipe.post("/api/propostas", json={"item": item, **campos})
    assert aprovar(item | {"preco_total": 100.0}).status_code == 409  # mudou no caminho
    assert aprovar(item | {"quantidade": 40}).status_code == 409
    assert aprovar({k: v for k, v in item.items() if k != "assinatura"}).status_code == 409  # conversa antiga
    # o JavaScript devolve 505.0 como 505: o carimbo tem que bater mesmo assim
    assert item["bruto"]["medidas"] == {"diametro_mm": 50.8, "comprimento_mm": 505.0}
    navegador = item | {"bruto": item["bruto"] | {"medidas": {"diametro_mm": 50.8, "comprimento_mm": 505}}}
    assert aprovar(navegador).json()["numero"] == 1
    assert buscar(1, propostas_de_teste).item.preco_total == 4507.40
    assert "assinatura" not in propostas_de_teste.read_text(encoding="utf-8")


def test_arquivo_de_propostas_estragado_nao_derruba_o_orcamento(propostas_de_teste):
    # Caso da auditoria: uma linha cortada fazia todo orçamento virar "Erro interno na calculadora".
    salvar(_pedido(), OFICINA, propostas_de_teste)
    with propostas_de_teste.open("a", encoding="utf-8") as f:
        f.write('{"item": {"descricao_peca": "Eixo cort')
    r = executar("calcular_orcamento", EIXO, OFICINA)
    assert "erro" not in r.para_ia and r.orcamento["preco_total"] == 4507.40
