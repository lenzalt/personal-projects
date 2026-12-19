"""
Dust AI: servidor.

O que este arquivo faz:
1. Lê a configuração do arquivo .env (qual motor de IA usar).
2. Entrega a tela do chat (pasta static/) para o navegador.
3. Recebe as mensagens da tela em /api/chat, passa para o motor de IA e
   devolve a resposta (e, se houve conta, a memória de cálculo da calculadora).
4. Pede a senha da equipe (SENHA_EQUIPE no .env) para as telas Equipe e Empresa e as propostas.
   A tela do cliente continua aberta.

Como rodar:  .venv\\Scripts\\python app.py   e abrir http://127.0.0.1:8000
"""

import asyncio
import hashlib
import hmac
import os
import re
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import parse_qs

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

import propostas
from calculos.cadastro import Oficina, carregar_oficina, nome_oficina_ativa, salvar_oficina
from motor_ia import Mensagem, RespostaMotor, Tela, escolher_motor
from motor_ia.base import MAXIMO_ANEXOS_POR_CONVERSA, Gravacao

PASTA_PROJETO = Path(__file__).parent
PASTA_TELA = PASTA_PROJETO / "static"

# Lê o .env (se existir). Sem .env, o padrão é o motor simulado.
load_dotenv(PASTA_PROJETO / ".env")
motor = escolher_motor(os.getenv("MOTOR_IA", "simulado"))

# Registro das conversas de teste (REGISTRAR_CONVERSAS=sim no .env).
# Fica só neste computador, em registros/conversas.txt, e não vai para o GitHub.
REGISTRAR = os.getenv("REGISTRAR_CONVERSAS", "nao").strip().lower() == "sim"
ARQUIVO_REGISTRO = PASTA_PROJETO / "registros" / "conversas.txt"

# Login da equipe: uma senha só, no .env. Quem acerta ganha um cookie com uma "ficha" tirada
# da senha (não a senha em si). Trocar a senha no .env e reiniciar tira todo mundo.
# Sem SENHA_EQUIPE, as telas da equipe ficam fechadas (é mais seguro do que abertas).
SENHA_EQUIPE = os.getenv("SENHA_EQUIPE", "")
FICHA_EQUIPE = (hashlib.pbkdf2_hmac("sha256", SENHA_EQUIPE.encode(), b"dust-equipe", 200_000).hex()
                if SENHA_EQUIPE else "")
COOKIE_EQUIPE = "dust_equipe"

app = FastAPI(title="Dust AI")


@app.middleware("http")
async def sem_copia_velha_da_tela(request, call_next):
    """Faz o navegador sempre conferir se a tela (HTML, CSS, JS) mudou, em vez de usar
    uma cópia antiga guardada. Se não mudou, ele recebe um "304" rápido e usa a cópia."""
    resposta = await call_next(request)
    if request.url.path in ("/", "/equipe", "/empresa", "/oficina", "/entrar") or request.url.path.startswith("/static/"):
        resposta.headers["Cache-Control"] = "no-cache"
    return resposta


def logado(request: Request) -> bool:
    ficha = request.cookies.get(COOKIE_EQUIPE, "")
    return bool(FICHA_EQUIPE) and hmac.compare_digest(ficha.encode(), FICHA_EQUIPE.encode())


def exigir_login(request: Request) -> None:
    """Para os endereços de dados da equipe: sem login, erro 401 (a tela manda para /entrar)."""
    if not logado(request):
        raise HTTPException(status_code=401, detail="A sessão da equipe acabou. Entre de novo com a senha.")


def para_onde_voltar(caminho: str) -> str:
    """Depois do login, só volta para uma tela da equipe (nunca para outro site)."""
    return caminho if re.fullmatch(r"/(equipe|empresa|oficina|propostas|proposta/\d{1,9})", caminho) else "/equipe"


def so_equipe(request: Request, arquivo: str) -> FileResponse | RedirectResponse:
    if not logado(request):
        return RedirectResponse(f"/entrar?volta={request.url.path}", status_code=303)
    return FileResponse(PASTA_TELA / arquivo)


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
def conversar(pedido: PedidoChat, request: Request) -> RespostaChat:
    if pedido.tela == "equipe":  # a equipe recebe custos e preços: só com login
        exigir_login(request)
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
                        # cada orçamento vai com o carimbo do servidor: sem ele, não vira proposta
                        orcamentos=[o | {"assinatura": propostas.carimbo(o)} for o in resposta.orcamentos]
                        if pedido.tela == "equipe" else [],
                        conferencia=resposta.conferencia if pedido.tela == "equipe" else None,
                        motor=motor.nome)


@app.post("/api/voz")
def ouvir(gravacao: Gravacao) -> dict:
    """A fala do microfone vira texto para a caixa de escrever. A gravação não é guardada."""
    try:
        return {"texto": motor.transcrever(gravacao)}
    except Exception as erro:
        print(f"[Dust AI] Erro na voz do motor '{motor.nome}': {erro!r}")
        raise HTTPException(status_code=502, detail="Não consegui passar a fala para texto.") from erro


@app.post("/api/propostas", dependencies=[Depends(exigir_login)])
def aprovar_proposta(pedido: propostas.PedidoProposta) -> dict:
    # o preço vem do navegador: só vira proposta se o carimbo do servidor bate (ninguém mudou os números)
    carimbo = propostas.carimbo(pedido.item).encode()
    if not (pedido.item.assinatura and hmac.compare_digest(pedido.item.assinatura.encode(), carimbo)):
        raise HTTPException(status_code=409, detail="Não consegui conferir este preço com a calculadora. "
                            "Peça a conta de novo no chat e aprove a resposta nova.")
    oficina = carregar_oficina(nome_oficina_ativa())
    proposta = propostas.salvar(pedido, oficina)
    return {"numero": proposta.numero, "endereco": f"/proposta/{proposta.numero}"}


def ler_propostas() -> list[propostas.Proposta]:
    try:
        return propostas.listar()
    except (OSError, ValueError) as erro:  # arquivo estragado: a coluna fica sem a lista e o chat segue
        print(f"[Dust AI] Não consegui ler registros/propostas.jsonl: {erro!r}")
        raise HTTPException(status_code=503, detail="Não consegui ler as propostas.") from erro


@app.get("/api/propostas", dependencies=[Depends(exigir_login)])
def ultimas_propostas() -> list[dict]:
    """As 5 propostas mais novas, para a coluna da esquerda da equipe (?lateral=claude)."""
    todas = ler_propostas()
    return [{"numero": p.numero, "cliente": p.cliente, "peca": p.item.descricao_peca,
             "total": p.item.preco_total, "data": p.data.isoformat()}
            for p in sorted(todas, key=lambda p: p.numero, reverse=True)[:5]]


@app.get("/propostas", response_class=HTMLResponse)
def todas_as_propostas(request: Request):
    if not logado(request):
        return RedirectResponse("/entrar?volta=/propostas", status_code=303)
    return propostas.pagina_lista(ler_propostas(), carregar_oficina(nome_oficina_ativa()).nome,
                                  papel=request.query_params.get("estilo") == "papel")  # 1ª versão, guardada


@app.get("/proposta/{numero}", response_class=HTMLResponse)
def ver_proposta(numero: int, request: Request):
    if not logado(request):  # o número é sequencial: sem login, daria para ver as propostas de todos
        return RedirectResponse(f"/entrar?volta=/proposta/{numero}", status_code=303)
    proposta = propostas.buscar(numero)
    if proposta is None:
        raise HTTPException(status_code=404, detail="Proposta não encontrada.")
    return propostas.pagina(proposta)


@app.get("/api/oficina", dependencies=[Depends(exigir_login)])
def ver_oficina() -> dict:
    """O cadastro que está valendo, para a tela Minha empresa."""
    return {"oficina": carregar_oficina(nome_oficina_ativa()).model_dump(), "arquivo": nome_oficina_ativa()}


@app.put("/api/oficina", dependencies=[Depends(exigir_login)])
def salvar_cadastro(oficina: Oficina) -> dict:
    """Grava o cadastro editado na tela (o Pydantic já conferiu os números)."""
    try:
        return {"arquivo": salvar_oficina(oficina)}
    except ValueError as erro:  # o .env manda usar outro cadastro: a tela mostra o motivo
        raise HTTPException(status_code=409, detail=str(erro)) from erro


@app.get("/api/status")
def status(request: Request) -> dict:
    """A tela usa isto para mostrar qual motor está ligado, o microfone e, só para a equipe, a troca de tela."""
    return {"motor": motor.nome, "voz": motor.ouve_voz, "equipe": logado(request)}


# Arquivos da tela (CSS, JavaScript) e a página inicial
app.mount("/static", StaticFiles(directory=PASTA_TELA), name="static")


@app.get("/")
def pagina_inicial() -> FileResponse:
    return FileResponse(PASTA_TELA / "index.html")


@app.get("/equipe")  # mesma página do cliente; o chat.js vê o endereço e avisa o servidor qual é a tela
def pagina_equipe(request: Request):
    return so_equipe(request, "index.html")


@app.get("/empresa")
@app.get("/oficina")  # endereço antigo, para links já salvos
def pagina_oficina(request: Request):
    return so_equipe(request, "oficina.html")


def pagina_entrar(volta: str, erro: str = "", status: int = 200) -> HTMLResponse:
    if not SENHA_EQUIPE:
        erro = ("A senha da equipe ainda não foi criada. Coloque uma linha SENHA_EQUIPE=sua-senha "
                "no arquivo .env e reinicie a Dust.")
    html = (PASTA_TELA / "entrar.html").read_text(encoding="utf-8")
    aviso = f'<p class="aviso" role="alert">{escape(erro)}</p>' if erro else ""
    return HTMLResponse(html.replace("{{VOLTA}}", escape(volta)).replace("{{ERRO}}", aviso), status_code=status)


@app.get("/entrar")
def ver_entrar(request: Request, volta: str = "/equipe"):
    volta = para_onde_voltar(volta)
    return RedirectResponse(volta, status_code=303) if logado(request) else pagina_entrar(volta)


@app.post("/entrar")
async def entrar(request: Request):
    """Formulário comum (funciona sem JavaScript): confere a senha e grava o cookie."""
    corpo = await request.body()
    if len(corpo) > 2000:
        raise HTTPException(status_code=413, detail="Pedido grande demais.")
    campos = parse_qs(corpo.decode("utf-8", "replace"))
    senha = campos.get("senha", [""])[0]
    volta = para_onde_voltar(campos.get("volta", [""])[0])
    if SENHA_EQUIPE and hmac.compare_digest(senha.encode(), SENHA_EQUIPE.encode()):
        resposta = RedirectResponse(volta, status_code=303)
        # 7 dias contados da senha, não do último uso: quem usa todo dia digita a senha uma vez por semana.
        # shortcut: quem apaga o login é o navegador (a ficha é sempre a mesma); antes de pôr na internet,
        # guardar a data do login na ficha e conferir no servidor.
        resposta.set_cookie(COOKIE_EQUIPE, FICHA_EQUIPE, max_age=7 * 24 * 3600, httponly=True,
                            samesite="lax", secure=request.url.scheme == "https")
        return resposta
    # shortcut: errar custa 1 s por tentativa; antes de pôr na internet, limitar tentativas por IP
    await asyncio.sleep(1)
    return pagina_entrar(volta, "Senha errada. Confira e tente de novo.", status=401)


@app.get("/sair")
def sair() -> RedirectResponse:
    resposta = RedirectResponse("/entrar", status_code=303)
    resposta.delete_cookie(COOKIE_EQUIPE)
    return resposta


if __name__ == "__main__":
    import uvicorn

    # Sem reload: ele travava e gastava processador vigiando a .venv. Mudou um .py: reinicie (Ctrl + C).
    uvicorn.run(app, host="127.0.0.1", port=8000)
