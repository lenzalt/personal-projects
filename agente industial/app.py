"""
Dust AI: servidor.

O que este arquivo faz:
1. Lê a configuração do arquivo .env (qual motor de IA usar).
2. Entrega a tela do chat (pasta static/) para o navegador.
3. Recebe as mensagens da tela em /api/chat, passa para o motor de IA e
   devolve a resposta (e, se houve conta, a memória de cálculo da calculadora).

Como rodar:  .venv\\Scripts\\python app.py   e abrir http://127.0.0.1:8000
"""

import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

import propostas
from calculos.cadastro import Oficina, carregar_oficina, nome_oficina_ativa, salvar_oficina
from motor_ia import Mensagem, RespostaMotor, Tela, escolher_motor
from motor_ia.base import MAXIMO_ANEXOS_POR_CONVERSA

PASTA_PROJETO = Path(__file__).parent
PASTA_TELA = PASTA_PROJETO / "static"

# Lê o .env (se existir). Sem .env, o padrão é o motor simulado.
load_dotenv(PASTA_PROJETO / ".env")
motor = escolher_motor(os.getenv("MOTOR_IA", "simulado"))

# Registro das conversas de teste (REGISTRAR_CONVERSAS=sim no .env).
# Fica só neste computador, em registros/conversas.txt, e não vai para o GitHub.
REGISTRAR = os.getenv("REGISTRAR_CONVERSAS", "nao").strip().lower() == "sim"
ARQUIVO_REGISTRO = PASTA_PROJETO / "registros" / "conversas.txt"

app = FastAPI(title="Dust AI")


@app.middleware("http")
async def sem_copia_velha_da_tela(request, call_next):
    """Faz o navegador sempre conferir se a tela (HTML, CSS, JS) mudou, em vez de usar
    uma cópia antiga guardada. Se não mudou, ele recebe um "304" rápido e usa a cópia."""
    resposta = await call_next(request)
    if request.url.path in ("/", "/equipe", "/empresa", "/oficina") or request.url.path.startswith("/static/"):
        resposta.headers["Cache-Control"] = "no-cache"
    return resposta


def registrar(historico: list[Mensagem], resposta: RespostaMotor, tela: str) -> None:
    """Acrescenta a pergunta e a resposta no fim do arquivo de registro."""
    numero = len(historico) // 2 + 1  # 1 = primeira mensagem da conversa
    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    linhas = []
    if numero == 1:
        linhas.append(f"\n{'=' * 70}\nNOVA CONVERSA · {agora} · tela {tela} · motor {motor.nome}\n{'=' * 70}")
    linhas.append(f"\n[{agora}] mensagem {numero}")
    linhas.append(f"VOCÊ:\n{historico[-1].texto}")
    for anexo in historico[-1].anexos:  # só o nome e o tamanho: o arquivo em si não é gravado
        linhas.append(f"[arquivo: {anexo.nome} · {anexo.tipo} · {len(anexo.conteudo) // 1024} KB]")
    linhas.append(f"DUST AI:\n{resposta.texto}\n")
    for calculo in resposta.calculos:
        linhas.append(f"MEMÓRIA DE CÁLCULO (calculadora):\n{calculo}\n")
    try:
        ARQUIVO_REGISTRO.parent.mkdir(exist_ok=True)
        with ARQUIVO_REGISTRO.open("a", encoding="utf-8") as arquivo:
            arquivo.write("\n".join(linhas))
    except OSError as erro:  # o registro nunca pode derrubar o chat
        print(f"[Dust AI] Não consegui gravar o registro: {erro!r}")


# --- Formato dos dados que vão e voltam entre a tela e o servidor -----------
# O Pydantic confere automaticamente se a tela mandou o formato certo;
# se não mandou, o FastAPI responde com erro 422 sem chegar ao motor.

class PedidoChat(BaseModel):
    historico: list[Mensagem] = Field(min_length=1, max_length=200)
    tela: Tela = "cliente"  # "equipe" quando vem de /equipe

    @model_validator(mode="after")
    def _poucos_arquivos(self) -> "PedidoChat":
        if sum(len(m.anexos) for m in self.historico) > MAXIMO_ANEXOS_POR_CONVERSA:
            raise ValueError(f"no máximo {MAXIMO_ANEXOS_POR_CONVERSA} arquivos por conversa")
        return self


class RespostaChat(BaseModel):
    resposta: str
    calculos: list[str]  # memórias de cálculo, escritas pela calculadora (não pela IA)
    orcamentos: list[dict]  # peça, quantidade e preços: viram proposta quando a equipe aprova
    conferencia: dict | None = None  # o que o pedido já tem e o que falta (só na equipe)
    motor: str


# --- Endereços (rotas) do servidor -------------------------------------------

@app.post("/api/chat")
def conversar(pedido: PedidoChat) -> RespostaChat:
    if pedido.historico[-1].papel != "usuario":
        raise HTTPException(status_code=400, detail="A última mensagem precisa ser do usuário.")

    try:
        resposta = motor.responder(pedido.historico, pedido.tela)
    except Exception as erro:  # qualquer falha do motor vira uma mensagem clara
        print(f"[Dust AI] Erro no motor '{motor.nome}': {erro!r}")
        raise HTTPException(status_code=502, detail="O motor de IA falhou ao responder.") from erro

    if REGISTRAR:
        registrar(pedido.historico, resposta, pedido.tela)
    return RespostaChat(resposta=resposta.texto, calculos=resposta.calculos,
                        orcamentos=resposta.orcamentos if pedido.tela == "equipe" else [],
                        conferencia=resposta.conferencia if pedido.tela == "equipe" else None,
                        motor=motor.nome)


# shortcut: a tela da equipe ainda não tem senha, então qualquer um que abrir /equipe pode
# aprovar propostas e o preço vem do navegador; com login, aprovar pelo número da conta guardada.
@app.post("/api/propostas")
def aprovar_proposta(pedido: propostas.PedidoProposta) -> dict:
    oficina = carregar_oficina(nome_oficina_ativa())
    proposta = propostas.salvar(pedido, oficina)
    return {"numero": proposta.numero, "endereco": f"/proposta/{proposta.numero}"}


@app.get("/proposta/{numero}", response_class=HTMLResponse)
def ver_proposta(numero: int) -> str:
    proposta = propostas.buscar(numero)
    if proposta is None:
        raise HTTPException(status_code=404, detail="Proposta não encontrada.")
    return propostas.pagina(proposta)


# shortcut: sem senha, qualquer um que abrir /empresa muda os preços; com login, só o dono.
@app.get("/api/oficina")
def ver_oficina() -> dict:
    """O cadastro que está valendo, para a tela Minha empresa."""
    return {"oficina": carregar_oficina(nome_oficina_ativa()).model_dump(), "arquivo": nome_oficina_ativa()}


@app.put("/api/oficina")
def salvar_cadastro(oficina: Oficina) -> dict:
    """Grava o cadastro editado na tela (o Pydantic já conferiu os números)."""
    try:
        return {"arquivo": salvar_oficina(oficina)}
    except ValueError as erro:  # o .env manda usar outro cadastro: a tela mostra o motivo
        raise HTTPException(status_code=409, detail=str(erro)) from erro


@app.get("/api/status")
def status() -> dict:
    """A tela usa isto para mostrar qual motor está ligado."""
    return {"motor": motor.nome}


# Arquivos da tela (CSS, JavaScript) e a página inicial
app.mount("/static", StaticFiles(directory=PASTA_TELA), name="static")


@app.get("/")
@app.get("/equipe")  # mesma página; o chat.js vê o endereço e avisa o servidor qual é a tela
def pagina_inicial() -> FileResponse:
    return FileResponse(PASTA_TELA / "index.html")


@app.get("/empresa")
@app.get("/oficina")  # endereço antigo, para links já salvos
def pagina_oficina() -> FileResponse:
    return FileResponse(PASTA_TELA / "oficina.html")


if __name__ == "__main__":
    import uvicorn

    # reload=True: ao salvar um arquivo .py, o servidor reinicia sozinho.
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
