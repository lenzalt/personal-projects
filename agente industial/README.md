# Dust AI

My AI quoting assistant for machining and metal fabrication shops. The story behind it is in [Dust AI - 2026](../Dust%20AI%20-%202026.md).

**MVP:** a working chat that runs with a **simulated** engine (free, offline) or with **Gemini** (free, with limits). Gemini gets the Dust AI instructions and a glossary of shop terms, and uses the **calculator** for weight and price (the AI fills in the data, the code does the math with the shop's settings).

The chat itself talks to users in Portuguese.

## How to run it (Windows, PowerShell, inside this folder)

Only the first time:

```powershell
python -m venv .venv                                     # creates the project environment
.venv\Scripts\python -m pip install -r requirements.txt  # installs the libraries
copy .env.exemplo .env                                   # creates the local settings
```

Every time:

```powershell
.venv\Scripts\python app.py
```

Open **http://127.0.0.1:8000** in the browser. To stop it, press `Ctrl + C` in the terminal.

**Shortcut:** double-click `abrir_dust.bat` (my desktop has a "Dust AI" shortcut to it, with the "D" icon from `static/dust.ico`). It starts the server and opens the team screen in the browser (asking for the password when the 7-day login is over); if Dust is already running, it only opens the browser. Closing its black window stops the server.

## Choosing the AI engine (`.env` file)

| `MOTOR_IA=` | What it is | Cost |
|---|---|---|
| `simulado` | Fixed rules, offline. It only understands words from a list. | Free |
| `gemini` | Google Gemini (`gemini-3.5-flash`, with `gemini-3.5-flash-lite` as a backup if the first one fails or takes more than 25 s). Needs a `GEMINI_API_KEY` (aistudio.google.com). | Free, with limits |

**Warning:** on Gemini's free plan, Google uses the conversations to improve its products. I only use test data, never a real customer's quote.

**Free limits I ran into (19/12/2026):** 20 requests a day on the main model and 500 on the backup one, counted separately. One chat answer uses 1 to 4 requests, so for most of the day it's the backup model that answers. They start over around 5 am in Brasília.

After changing `.env` or a `.py` file, stop the server (`Ctrl + C`, or close the shortcut's window) and start it again: it doesn't restart on its own. Changes to the instructions, the glossary and the shop settings apply on the next message.

## Checking test conversations

With `REGISTRAR_CONVERSAS=sim` in `.env`, every question and answer is saved in `registros/conversas.txt` (only on my computer; this folder doesn't go to GitHub). I use it to check why Dust AI answered something in a certain way. With real customers, privacy (Brazil's LGPD law) has to come first before turning it on.

**AI exam (`prova_ia.py`):** 28 fixed test questions from both screens, graded by the code, with a score at the end (how many out of 28) and the list of what the AI got wrong, with its answer. I run it after changing an instruction, the glossary, a table or the Gemini model, to see if the AI got worse at something it used to do right: `.venv\Scripts\python prova_ia.py` (the server doesn't need to be running).

- The right answer comes from the calculator itself, with the question's data: the AI passes if it called the right tool with the right data and wrote the number the calculator gave.
- In every answer: no promising that the shop makes something ("fazemos"), no saying it sends or forwards anything, no "how can I help you?", at most 150 words and 3 questions. On the customer screen, no price at all.
- It always uses the example shop (fictitious values), saves nothing, and stops if Gemini's free quota runs out.
- A run takes 5 to 10 minutes and uses about 50 requests from Gemini's free daily quota. When the main model is out of quota or overloaded, the backup one answers (as in the chat), that question is marked "(modelo reserva)", and the exam waits for the main model to come back before the next one.
- The AI doesn't answer the same way every time: a mistake that shows up only once may be bad luck; the ones that repeat are what matter.

**Saved conversations:** every conversation is saved in the browser (list on the left; on the phone, the menu button at the top), so you can open an old quote again, with the price and the calculation, and keep going. They stay only in that browser (client and team lists are separate) and photos and PDFs are not saved, only their names.

## Shop settings and calculator

Each shop's values (hourly rate of each machine, price per kg of each material, taxes, margin and material loss) are in `oficinas/<name>.toml`. By default Dust AI uses the one saved on the Empresa screen, or the example if nothing was saved; `OFICINA=<name>` in `.env` forces another file (with `OFICINA=exemplo` the Empresa screen can't save, and says so). The file `oficinas/exemplo.toml` has **fictitious values**, only for testing and demos, and every calculation made with it says so.

**"Empresa" screen** (http://127.0.0.1:8000/empresa, "Valores da empresa" in the account menu at the bottom of the team's left column; the old /oficina address still works): the shop owner changes the hourly rates, prices per kg, taxes, margin, loss and proposal validity, adds or removes machines, and clicks "Salvar". The next quote already uses the new values. It saves to `oficinas/minha_oficina.toml`, which doesn't go to GitHub (real prices), and the example file stays the same. Without `OFICINA` in `.env`, Dust AI uses `minha_oficina` if it exists, otherwise the example. Delete `minha_oficina.toml` to go back to the example. It asks for the team password (see below).

The AI never sees the prices: it chooses the machine and the material by name (e.g. `torno_cnc`, `aco_1045`) and fills in dimensions, quantity and times. The code looks up the values and does the math. The calculation (and the weight) appears in a separate block on the screen, written by the calculator, without the AI retyping any number.

**Check against made-up values:** if the AI changes a value from the shop settings (machine hourly rate, price per kg, loss, taxes or margin), the number has to appear in what the person wrote. If it doesn't, the calculator refuses and the AI has to ask. The machine times follow the same rule: the setup and the hours per part have to come from what the person wrote ("1 h", "40 min", "1h30"...). I added that one after the backup model, in a test, made up a time for a part when I had only said "torno CNC". The raw stock size is softer: if the quote uses a size the person never wrote (usually the bar Dust AI itself suggested), the price still comes out, but the code ends the answer saying which bar was used and asking if it's the right one (I used to leave that to the AI, and the backup model often skipped it). In the same way, every price and every weight in an answer has to come from the calculator or from the person (a weight may be rounded: 5,947 kg can be written as 5,95 or 6 kg, but not as 5,90). If it doesn't, the AI rewrites the answer once, and if it gets it wrong again, the answer is replaced by a request to send the message again. In the answer to a new photo or drawing, weights aren't checked, because a weight read from the drawing isn't in the calculator.

## Two screens: customer and shop team

- http://127.0.0.1:8000 : **customer**. The AI answers and calculates weight, but doesn't have the quote tool: it never gives a price or asks for machine times, even if the person says they work at the shop.
- http://127.0.0.1:8000/equipe : **shop team**. Full calculator. Asks for the team password, `SENHA_EQUIPE` in `.env` (without it the team screens stay closed). The login lasts 7 days in that browser, counted from when the password was typed (not from the last use), so even daily users type it once a week; "Sair" logs out, and changing the password logs everyone out. The proposal pages also need it.

Whoever is logged in as the team sees a **"Cliente | Equipe"** switch at the top of both screens, to jump between them. Customers never see it (`/api/status` tells the page whether the browser has the team login).

If Google fails or takes more than 25 s, Dust AI switches to the backup model on its own (and gives the backup a second try).

## How it talks

Dust AI used to answer "hi, how are you?" with a list of its services. Now it talks like a person on both screens: it reacts to what you just said, remembers it later in the same conversation, and can chat about a long day or soccer without dragging everything back to quotes. When the work starts, it goes along.

- The rules and the tone examples are in `instrucoes_sistema.md` ("Jeito de conversar"). Changes apply on the next message.
- It's warm, but it doesn't pretend: it says it's an AI when asked, doesn't make up a personal life and doesn't claim to know the shop's routine.
- It knows the day and the time (Brasília). It used to guess, and it told me "sextou" (TGIF) on a Sunday.
- Accents that Portuguese dropped in 2009 ("pára", "idéia") are fixed by the code before the answer shows up.
- If it still writes something like "how can I help you today?", the code sends the answer back once to be rewritten.
- After a price, it comments on what cost the most, like a coworker looking at the quote with you. The code finds out which item it was, so the AI doesn't guess, and if it mentions a machine that isn't in the quote, it has to rewrite the answer once. It also can't say the price is cheap or expensive, because it doesn't know the market.
- The quote check (see "What is still missing in a request") only runs when the message is really about a quote. It used to run on things like "it was a long day" and push the AI back to work.
- On a sad subject it slows down, and it knows the number of CVV, Brazil's free 24-hour emotional support line ([188](https://cvv.org.br/)).

## Light and dark

The **"Claro | Escuro"** switch at the bottom of the left column changes the whole Dust AI, like the one on a phone. Dark is the default. The light one is cream, like the proposal sheet. The choice is saved in that browser and works on every page. The proposal page follows it on the screen, but the PDF and the print always come out white with black text, since that's what the client gets. The colors of both themes are in `static/tema.css`.

## Tools the AI can use

They are in `motor_ia/ferramentas.py`:
- `calcular_peso`: weight of the raw material (can be used with anyone).
- `calcular_orcamento`: cost and selling price (only with the shop team).
- `conferir_pedido`: what a quote request already has and what is missing (only with the shop team).
- `sugerir_barra`: which bar a turned part comes from (see below).
- `tolerancia_iso`: exact ISO 286 values for a hole or shaft tolerance (H7, h7, g6...) or a fit (H7/g6), up to Ø500 mm, and whether the fit is clearance, transition or press fit. The table is in `calculos/tolerancias.py`, copied from the official free copy of the standard (IS 919, identical to ISO 286), and the tests check it against the standard's ready-made tables.

On the customer screen, the weight is only calculated if the customer asks for it (checked in the code).

## Photos and drawings

The clip button (📎) attaches a photo (JPG, PNG, WebP) or a PDF. Images can also be pasted into the chat. Limits: 5 MB per file and 3 files per conversation. Big photos are made smaller on the phone before sending. The AI starts its answer by saying what it read in the drawing and asks for confirmation before using the dimensions.

- **Test drawings only** on Gemini's free plan: Google may use the files.
- DWG and STEP files can't be read (export them as PDF).
- Files are not saved: the conversation log only keeps the name and the size.

## Talking instead of typing

The microphone button records what the person says (up to 2 minutes) and Google's transcription model (`gemini-transcribe-1`) turns it into text in the message box. It never sends the message by itself: the person checks it first, because a wrong number becomes a wrong price.

- **The microphone matters most.** With public recordings of real people talking, 1 or 2 words in 10 came out wrong close to the microphone. Far from it, with echo and noise, it was about half.
- It only shows up with the Gemini engine, and only in `https` or on this computer (browsers block the microphone on other addresses).
- If the microphone is muted, nothing is sent. The chat models I tried first made up a whole order out of silence and noise, so the voice uses a model that only transcribes.
- If Google fails, the recording stays on the screen with a "Tentar de novo" button.
- The recording isn't saved anywhere. On Gemini's free plan, Google may use it: **test data only**.
- The shop words it should recognize are in `palavras_voz.md`, one per line.

## What is still missing in a request

On the shop team screen, when a quote request is incomplete, Dust AI shows a **"Para orçar"** block with what it already has and what is missing (raw stock sizes, setup and hours per part for each machine, price per kg of a material outside the list...). The AI only writes down what the person said; the code decides what is missing. If the AI tries to ask questions without checking the request first, the code sends it back once to check.

## Which bar a turned part comes from

On both screens (customer and shop team), when someone gives the finished diameter of a turned part, Dust AI can show the reference stock allowance for that material (e.g. 1 to 2 mm on the diameter for drawn 1045), the raw diameter and, for drawn carbon steel, the smallest standard bar that fits and the largest part that would fit in the bar below. The table and the math are in `calculos/barras.py`, with sources. The allowances are a reference; the shop confirms. If the type of bar (hot rolled or cold drawn) isn't known, it shows both. On the customer screen it never talks about price.

## Approving a quote and making the proposal

On the shop team screen, every quote from the calculator gets an **"Aprovar e gerar proposta"** button. The team fills in the customer, delivery time and payment terms (required) and notes (optional) and the proposal opens in its own page, with a button to save it as a PDF (the browser's print).

- Price and quantity come from the calculator and can't be edited in the form: to change them, redo the calculation in the chat.
- The proposal only shows the selling price. Costs, margin and machine rates stay inside the shop.
- Each approved proposal gets a number and is saved in `registros/propostas.jsonl` (only on this computer, not on GitHub).
- How long the price is valid comes from the shop settings (`validade_proposta_dias`).
- **Similar past jobs:** when a new quote has the same material and shape as an approved proposal, with sizes up to 25% different, the calculation shows up to 3 of them ("Trabalhos parecidos já aprovados"), so the team can compare prices. The code finds them, not the AI, and the new price doesn't change.

## How it is organized

| File / folder | What it does |
|---|---|
| `app.py` | Server: sends the screen and receives messages at `/api/chat`. |
| `abrir_dust.bat` | Double-click: starts the server and opens the team screen in the browser. |
| `motor_ia/base.py` | The "plug": the rules every AI engine follows. |
| `motor_ia/simulado.py` | Simple rules engine; never gives a price. |
| `motor_ia/gemini.py` | Google Gemini engine (free plan). |
| `motor_ia/instrucoes.py` | Joins `instrucoes_sistema.md`, the screen file (`instrucoes_cliente.md` or `instrucoes_equipe.md`), the list of machines and materials from the shop settings (without prices), everything in `conhecimento/` and the current day and time, and gives it to the AI. |
| `motor_ia/ferramentas.py` | The tools the AI can call (weight and quote): the form it fills in and the code that calculates. |
| `motor_ia/__init__.py` | Chooses the engine from the `MOTOR_IA` value in `.env`. |
| `calculos/` | Calculator: material weight (`peso.py`, `materiais.py`), quote with step-by-step calculation (`orcamento.py`) and reading the shop settings (`cadastro.py`). |
| `propostas.py` | Approved proposals: saves them with a number and builds the proposal page (`static/proposta.css`). |
| `oficinas/` | Settings for each shop (`exemplo.toml`: fictitious values; `minha_oficina.toml`: saved by the Empresa screen, not on GitHub). |
| `prova_ia.py` | AI exam: fixed test questions graded by the code (see "Checking test conversations"). |
| `tests/` | Automated tests (calculator, tools, instructions and screens): `.venv\Scripts\python -m pytest` |
| `static/` | The screens: chat (`index.html`, `estilo.css`, `chat.js`) and shop settings (`oficina.html`, `oficina.css`, `oficina.js`). Visual identity: `tema.css` (the colors of the light and dark themes), `poeira.js` (dust in a light beam on the empty screen) and `marca.js` (the tab icon; the logo itself is plain text, and the old logo ideas are kept behind `?logo=desfazendo`, `graos`, `simbolo` and `grande`). Design explorations and rejected directions are kept in `static/direcoes/`. |
| `instrucoes_sistema.md` | Rules for both screens: what never to invent, how to talk, size and format of the answers. |
| `instrucoes_cliente.md` / `instrucoes_equipe.md` | Rules only for the customer screen / only for the shop team screen. |
| `palavras_voz.md` | Shop words the microphone should recognize, one per line. Changes apply on the next recording. |
| `conhecimento/glossario.md` | Machining and metal fabrication terms, shop-floor slang and what each one changes in a quote. Every `.md` in this folder goes to the AI. Changes apply on the next message. |
| `conhecimento/tabelas.md` | Small standard tables the AI reads directly: general tolerances (ISO 2768-1), metric thread pitches (ISO 262), roughness N grades (ISO 1302) and the roughness each process can reach. Each one has its source at the top of the file. |
| `.env` | Local settings (doesn't go to GitHub). |

## Next steps

1. ~~Skeleton: server, simulated engine and simple screen~~
2. ~~Free Gemini engine + answer style adjusted~~
3. ~~Quote calculator (not connected to the chat yet)~~
4. ~~Shop glossary + separate service for customers and the shop team~~ (draft: to be reviewed with someone from the field)
5. ~~Connect the calculator to the chat (the AI fills in, the code calculates)~~ with the example shop (fictitious values)
6. ~~Read photos and drawings (images and PDF)~~
7. ~~Technical advisor for customers + ideas to make a part cheaper~~ (bar suggestion + cost tips)
8. ~~Dust AI visual identity~~ (a dark and a light theme, warm tones and a discreet amber; dust in a light beam)
9. ~~Quote as a PDF, ready to send~~ (approve + proposal page)
10. Saved conversation history
11. Bigger knowledge base / RAG (old quotes, similar jobs)
12. WhatsApp
13. Paid AI for use with real data (`MOTOR_IA=claude`)
14. ~~Shop settings screen~~ (with the team password)
