# Dust AI

Assistente de orçamento para usinagem e caldeiraria. **MVP:** chat funcionando com um motor
**simulado** (grátis, sem internet) ou com o **Gemini** (grátis com limite), que já recebe as
instruções da Dust AI e um glossário do ramo, e usa a **calculadora** para peso e preço
(a IA preenche os dados, o código faz a conta com o cadastro da oficina).

## Como rodar (Windows, PowerShell, dentro desta pasta)

Só na primeira vez:

```powershell
python -m venv .venv                                   # cria o ambiente do projeto
.venv\Scripts\python -m pip install -r requirements.txt  # instala as bibliotecas
copy .env.exemplo .env                                 # cria a configuração local
```

Toda vez:

```powershell
.venv\Scripts\python app.py
```

Abra **http://127.0.0.1:8000** no navegador. Para desligar, `Ctrl + C` no terminal.

## Escolher o motor de IA (arquivo `.env`)

| `MOTOR_IA=` | O que é | Custo |
|---|---|---|
| `simulado` | Regras fixas, sem internet. Só entende palavras de uma lista. | Grátis |
| `gemini` | Google Gemini (`gemini-3.5-flash`, com `gemini-3.5-flash-lite` de reserva se o primeiro falhar ou passar de 25 s). Precisa de `GEMINI_API_KEY` (aistudio.google.com). | Grátis com limite |

**Atenção:** no plano grátis do Gemini, o Google usa as conversas para melhorar os produtos
dele. Use só dados de teste, nunca orçamento de cliente real.

Depois de mudar o `.env`, desligue e ligue o servidor de novo.

## Ver as conversas de teste

Com `REGISTRAR_CONVERSAS=sim` no `.env`, cada pergunta e resposta é gravada em
`registros/conversas.txt` (só neste computador; a pasta não vai para o GitHub).
Serve para revisar por que a Dust AI respondeu de um jeito. Com clientes reais, pense na
privacidade (LGPD) antes de deixar ligado.

## Cadastro da oficina e calculadora

Os valores de cada oficina (hora de cada máquina, preço do kg de cada material, impostos,
margem e perda) ficam em `oficinas/<nome>.toml`. O `.env` escolhe qual usar (`OFICINA=exemplo`).
O `oficinas/exemplo.toml` tem **valores fictícios**, só para testar e demonstrar; toda conta
feita com ele avisa isso.

A IA nunca vê os valores em R$: ela escolhe a máquina e o material pela chave
(ex.: `torno_cnc`, `aco_1045`) e preenche medidas, quantidade e tempos. O código busca os
valores no cadastro e faz a conta. A memória de cálculo (e a conta do peso) aparece num bloco
separado na tela, escrita pela calculadora, sem a IA redigitar números.

**Trava contra valor inventado:** se a IA trocar um valor do cadastro (hora da máquina, preço
do kg, perda, impostos ou margem), o número precisa aparecer no que a pessoa escreveu.
Se não aparecer, a calculadora recusa e a IA tem que perguntar. Do mesmo jeito, todo valor em R$
da resposta precisa ter vindo da calculadora ou da pessoa; se não veio, a IA refaz uma vez e,
se errar de novo, a resposta é trocada por um pedido para mandar de novo.

## Duas telas: cliente e equipe

- http://127.0.0.1:8000 : **cliente**. A IA atende e calcula peso, mas não tem a ferramenta de
  orçamento: não dá preço nem pede tempo de máquina, nem se a pessoa disser que é da oficina.
- http://127.0.0.1:8000/equipe : **equipe da oficina**. Calculadora completa. Ainda sem senha:
  antes de pôr no ar para clientes reais, precisa de login.

Se o Google falhar ou demorar mais de 25 s, a Dust AI passa sozinha para o modelo reserva (e tenta o reserva de novo uma vez).

Ferramentas (em `motor_ia/ferramentas.py`):
- `calcular_peso`: peso do material bruto (pode usar com qualquer pessoa).
- `calcular_orcamento`: custo e preço de venda (só com a equipe da oficina).

Na tela do cliente, o peso só é calculado se o cliente perguntar o peso (trava no código).

## Foto e desenho

O botão de clipe (📎) anexa foto (JPG, PNG, WebP) ou PDF. Limites: 5 MB por arquivo e
3 arquivos por conversa. Fotos grandes são reduzidas no próprio celular antes de enviar.
A IA começa a resposta dizendo o que leu no desenho e pede confirmação antes de usar as medidas.

- **Só desenhos de teste** no plano grátis do Gemini: o Google pode usar os arquivos.
- DWG e STEP não são lidos (exporte em PDF).
- Os arquivos não ficam guardados: no registro da conversa vai só o nome e o tamanho.

## Como está organizado

| Arquivo / pasta | Para que serve |
|---|---|
| `app.py` | Servidor: entrega a tela e recebe as mensagens em `/api/chat`. |
| `motor_ia/base.py` | A "tomada": a regra que todo motor de IA segue. |
| `motor_ia/simulado.py` | Motor de regras simples, nunca dá preço. |
| `motor_ia/gemini.py` | Motor Google Gemini (plano grátis). |
| `motor_ia/instrucoes.py` | Junta o `instrucoes_sistema.md`, o arquivo da tela (`instrucoes_cliente.md` ou `instrucoes_equipe.md`), a lista de máquinas e materiais do cadastro (sem valores) e tudo o que está em `conhecimento/`, e entrega à IA. |
| `motor_ia/ferramentas.py` | As ferramentas que a IA pode chamar (peso e orçamento): o formulário que ela preenche e o código que calcula. |
| `motor_ia/__init__.py` | Escolhe o motor pelo valor de `MOTOR_IA` no `.env`. |
| `calculos/` | Calculadora: peso de material (`peso.py`, `materiais.py`), orçamento com memória de cálculo (`orcamento.py`) e leitura do cadastro da oficina (`cadastro.py`). |
| `oficinas/` | Cadastro de cada oficina (`exemplo.toml`: valores fictícios). |
| `tests/` | Testes automáticos (calculadora, ferramentas e instruções): `.venv\Scripts\python -m pytest` |
| `static/` | A tela: `index.html`, `estilo.css`, `chat.js`. |
| `instrucoes_sistema.md` | Regras das duas telas: o que nunca inventar, jeito de falar, tamanho e formato das respostas. |
| `instrucoes_cliente.md` / `instrucoes_equipe.md` | Regras só da tela do cliente / só da tela da equipe. |
| `conhecimento/glossario.md` | Termos de usinagem e caldeiraria, apelidos do chão de fábrica e o que cada um muda no orçamento. Todo `.md` desta pasta vai junto para a IA. Editou, vale na próxima mensagem. |
| `.env` | Configuração local (não vai para o GitHub). |

## Próximas etapas

1. ~~Esqueleto: servidor, motor simulado e tela simples~~
2. ~~Motor Gemini grátis + jeito de responder ajustado~~
3. ~~Calculadora de orçamento (ainda não ligada ao chat)~~
4. ~~Glossário do ramo + atendimento separado para cliente e equipe da oficina~~ (rascunho: revisar com alguém do ramo)
5. ~~Ligar a calculadora ao chat (a IA preenche, o código calcula)~~ com a oficina exemplo (valores fictícios)
6. ~~Ler foto e desenho (imagem e PDF)~~
7. Consultor técnico para o cliente + sugestões para baratear a peça
8. Identidade visual da Dust AI
9. Proposta em PDF pronta para enviar
10. Histórico de conversas salvo no computador
11. Biblioteca de conhecimento maior / RAG (orçamentos antigos, trabalhos parecidos)
12. WhatsApp
13. IA paga para uso com dados reais (`MOTOR_IA=claude`)
