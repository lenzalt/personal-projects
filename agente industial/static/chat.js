/*
  Dust AI: comportamento da tela de chat.

  Como funciona:
  - A conversa fica guardada na lista `historico`, aqui no navegador.
  - A cada mensagem, mandamos o histórico INTEIRO para o servidor (/api/chat),
    porque a IA não guarda memória sozinha.
  - A resposta volta e é mostrada na tela. Se houve conta, a memória de cálculo
    (escrita pela calculadora, não pela IA) aparece num bloco separado.
  - Cada conversa fica salva neste navegador e aparece na lista da esquerda (ver "Conversas salvas").
*/

const conversa = document.getElementById("conversa");
const sugestoes = document.getElementById("sugestoes");
const formulario = document.getElementById("formulario");
const campo = document.getElementById("campo-mensagem");
const botaoEnviar = document.getElementById("botao-enviar");
const botaoNova = document.getElementById("nova-conversa");
const seloMotor = document.getElementById("selo-motor");
const botaoAnexar = document.getElementById("botao-anexar");
const campoArquivo = document.getElementById("campo-arquivo");
const areaPendentes = document.getElementById("anexos-pendentes");
const listaPendentes = document.getElementById("anexos-lista");
const botaoFalar = document.getElementById("botao-falar");
const avisoVoz = document.getElementById("voz-aviso");

const MAXIMO_ANEXOS = 3;                 // por conversa (o servidor confere de novo)
const TAMANHO_MAXIMO_PDF = 5 * 1024 * 1024;
const LADO_MAXIMO_FOTO = 2000;           // px: leve para mandar no 4G, legível para ler cotas
let pendentes = [];                      // arquivos escolhidos e ainda não enviados: { nome, tipo, dados }

// Tela da equipe (/equipe) ou do cliente (qualquer outro endereço)
const tela = location.pathname.startsWith("/equipe") ? "equipe" : "cliente";
// Rodada 4 (chaves.js): "chave" ou "coluna" ligam o visual novo; sem chave, fica o de hoje
const visualNovo = document.documentElement.dataset.visual;
// As peças da rodada 4 na resposta (as partes do preço e a memória recolhida): padrão desde 18/12, ?rodada4=antes tira
const rodada4 = document.documentElement.dataset.rodada4;
// Rodada 6 (chaves.js): a coluna da esquerda nova, "claude" (a escolhida, padrão), "chatgpt" ou "bancada";
// com ?lateral=antes fica vazio e volta a coluna de antes. Quando ligada, ela manda na coluna
const lateralNova = document.documentElement.dataset.lateral;
const coluna = visualNovo === "coluna" && !lateralNova;  // ?visual=coluna punha a troca dentro da coluna antiga
const EQUIPE_AQUI = "dust-equipe";  // este navegador já entrou na equipe: a troca aparece sem esperar o servidor
if (tela === "equipe") {
  document.body.classList.add("tela-equipe");
  document.querySelector(".marca-sub").textContent = "Equipe";
  document.title = "Dust AI · Equipe";
  const linkEmpresa = document.createElement("a");
  linkEmpresa.href = "/empresa";
  linkEmpresa.className = "botao-fantasma";
  linkEmpresa.textContent = "Empresa";
  linkEmpresa.title = "Valores da empresa: hora das máquinas, preço do kg, margem";
  const linkSair = document.createElement("a");
  linkSair.href = "/sair";
  linkSair.className = "botao-fantasma";
  linkSair.textContent = "Sair";
  linkSair.title = "Sair da tela da equipe neste navegador";
  if (lateralNova) {  // coluna nova: a empresa e o Sair ficam no menu da conta, no pé da coluna
    linkEmpresa.textContent = "Valores da empresa";
    contaDaEquipe(linkEmpresa, linkSair);
  } else if (visualNovo) {  // no visual novo, a empresa e o Sair ficam no pé da coluna, e o topo fica livre
    linkEmpresa.className = linkSair.className = "lateral-link";
    linkEmpresa.textContent = "Valores da empresa";
    const nome = document.createElement("p");
    nome.className = "lateral-empresa";
    nome.id = "lateral-empresa";
    nome.textContent = "Minha empresa";
    const links = document.createElement("div");
    links.className = "lateral-links";
    links.append(linkEmpresa, linkSair);
    blocoDaEquipe().append(nome, links);
  } else {
    document.querySelector(".topo-acoes").append(linkEmpresa, linkSair);
  }
  document.querySelector(".marca").href = document.querySelector(".lateral-marca").href = "/equipe";
  mostrarTrocaDeTela();  // já aqui, sem esperar o servidor: a tela da equipe só abre com a senha
  try { localStorage.setItem(EQUIPE_AQUI, "1"); } catch { /* sem localStorage: a troca espera o servidor */ }

  // Cadastro ainda com valores de exemplo: os preços sairiam errados. Avisa antes da primeira mensagem.
  fetch("/api/oficina").then((r) => r.ok ? r.json() : null).then((dados) => {
    if (!dados) return;
    const nome = document.getElementById("lateral-empresa");
    if (nome) nome.textContent = dados.oficina.nome;
    const sigla = document.getElementById("conta-sigla");
    if (sigla) sigla.textContent = siglaDe(dados.oficina.nome);
    if (!dados.oficina.ficticio) return;
    const aviso = document.createElement("p");
    aviso.className = "aviso-cadastro";
    aviso.innerHTML = 'Os preços ainda são de exemplo. Antes de orçar, cadastre a hora das máquinas, o preço do material e a margem da sua empresa. <a href="/empresa">Cadastrar minha empresa</a>';
    document.getElementById("titulo-inicio").after(aviso);
  }).catch(() => {});  // sem resposta do servidor: o chat funciona igual, só sem o aviso
} else {
  try { if (localStorage.getItem(EQUIPE_AQUI)) mostrarTrocaDeTela(); } catch { /* espera o servidor */ }
}

// Pé da coluna da esquerda no visual novo: o nome da empresa, os valores e o Sair (só na equipe)
function blocoDaEquipe() {
  let bloco = document.getElementById("lateral-equipe");
  if (!bloco) {
    bloco = document.createElement("div");
    bloco.className = "lateral-equipe";
    bloco.id = "lateral-equipe";
    document.getElementById("lateral").append(bloco);
  }
  return bloco;
}

// Pé da coluna nova (?lateral=): a conta da empresa, como no ChatGPT e no Claude. Tocar abre o menu
// com os valores da empresa e o Sair; fecha tocando fora ou com Esc.
function contaDaEquipe(...links) {
  const conta = document.createElement("details");
  conta.className = "conta";
  const resumo = document.createElement("summary");
  resumo.innerHTML = `<span class="conta-sigla" id="conta-sigla" aria-hidden="true"></span>
    <span class="conta-texto"><span class="conta-nome" id="lateral-empresa">Minha empresa</span><span class="conta-papel">Equipe</span></span>
    <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" focusable="false"><path d="M8 9.5l4-4 4 4M8 14.5l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  resumo.querySelector(".conta-sigla").textContent = siglaDe("Minha empresa");
  const menu = document.createElement("div");
  menu.className = "conta-menu";
  for (const link of links) link.className = "conta-item";
  menu.append(...links);
  conta.append(resumo, menu);
  document.getElementById("lateral").append(conta);
  document.addEventListener("click", (evento) => { if (!conta.contains(evento.target)) conta.open = false; });
  conta.addEventListener("keydown", (evento) => {
    if (evento.key !== "Escape" || !conta.open) return;
    evento.stopPropagation();  // só fecha o menu; a gaveta do celular continua aberta
    conta.open = false;
    resumo.focus();
  });
}

// "Oficina Exemplo" -> "OE": a primeira letra das duas primeiras palavras, sem "de", "da", "e"...
function siglaDe(nome) {
  const palavras = nome.split(/\s+/).filter((p) => p && !/^(d[aeo]s?|e|&)$/i.test(p));
  return palavras.slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

// Troca entre a tela do cliente e a da equipe. Só para quem entrou com a senha da equipe:
// a tela do cliente vai ficar aberta para os clientes da oficina, e eles não veem a troca.
function mostrarTrocaDeTela() {
  if (document.querySelector(".troca-tela, .faixa-cliente")) return;  // já desenhada
  const troca = document.createElement("nav");
  troca.className = "troca-tela";
  troca.setAttribute("aria-label", "Trocar de tela");
  const desenho = document.documentElement.dataset.troca;  // "linha" (o escolhido), "seletor" ou "botao" (chaves.js)
  if (visualNovo && !desenho) {  // ?troca=antes: a peça da chave de ontem, que desliza ao trocar de tela
    const polegar = document.createElement("span");
    polegar.className = "troca-polegar";
    polegar.setAttribute("aria-hidden", "true");
    troca.append(polegar);
  }
  // ?troca=botao: um botão só, que diz para onde leva
  const destinos = desenho === "botao"
    ? [tela === "cliente" ? ["Voltar para a equipe", "/equipe"] : ["Ver como cliente", "/"]]
    : [["Cliente", "/"], ["Equipe", "/equipe"]];
  for (const [nome, endereco] of destinos) {
    const link = document.createElement("a");
    link.href = endereco;
    link.textContent = nome;
    if (nome.toLowerCase() === tela) link.setAttribute("aria-current", "page");
    troca.append(link);
  }
  if (coluna && tela === "cliente") {
    // na tela do cliente, uma faixa avisa que é a visão do cliente e leva de volta para a equipe
    const faixa = document.createElement("p");
    faixa.className = "faixa-cliente";
    faixa.innerHTML = 'Você está vendo a tela do cliente, como os seus clientes veem. <a href="/equipe">Voltar para a equipe</a>';
    document.querySelector(".topo").before(faixa);
  } else if (coluna) {
    document.getElementById("lateral-empresa").after(troca);
  } else {
    // a troca já mostra em qual tela está; o botão único não, então o nome da tela fica
    if (desenho !== "botao") document.querySelector(".marca-sub").hidden = true;
    document.querySelector(".marca").after(troca);
  }
  document.body.classList.add("com-troca");
}

// O servidor disse que a pessoa não está mais na equipe (saiu ou o login venceu): a troca some
function tirarTrocaDeTela() {
  document.querySelectorAll(".troca-tela, .faixa-cliente").forEach((el) => el.remove());
  document.querySelector(".marca-sub").hidden = false;
  document.body.classList.remove("com-troca");
  try { localStorage.removeItem(EQUIPE_AQUI); } catch { /* nada a limpar */ }
}

// Tela vazia (poeira, caixa no meio) ou conversa (caixa embaixo): o CSS e a poeira leem isto
const DICA_INICIO = campo.placeholder;
function mudarEstado(estado) {
  document.documentElement.dataset.estado = estado;
  // na conversa a caixa fica baixa, com uma dica curta que cabe numa linha do celular
  campo.placeholder = estado === "inicio" ? DICA_INICIO : "Escreva sua mensagem…";
  campo.rows = estado === "inicio" ? 2 : 1;
  ajustarAltura();
}

// Sugestões da tela vazia: perguntas completas, com material e medidas, que a Dust responde na
// hora sem pedir mais nada. "O que é a Dust?" fica sempre; as outras 3 são sorteadas do banco a
// cada vez que a página abre. Tocar só escreve a pergunta na caixa (a pessoa ajusta e envia). No cliente, nada de preço (a tela do cliente não orça).
// Pode acrescentar perguntas: [rótulo curto do botão, pergunta completa que vai para a Dust].
const BANCO_SUGESTOES = {
  equipe: [
    ["Que barra eu compro?", "Que barra de aço SAE 1045 eu compro para um eixo Ø48 x 200 mm?"],
    ["Barra para um pino", "Que barra trefilada de aço SAE 1020 eu compro para um pino Ø25 mm?"],
    ["Peso de uma chapa", "Quanto pesa uma chapa de aço SAE 1020 de 1000 x 500 x 10 mm?"],
    ["Peso de um tarugo", "Quanto pesa um tarugo de alumínio 6351 Ø80 x 500 mm?"],
    ["Como baixar o custo?", "Como deixar uma peça usinada mais barata sem perder qualidade?"],
    ["Lote maior, preço menor?", "Por que um lote maior baixa o preço de cada peça?"],
    ["H7 ou h7?", "Qual a diferença entre H7 e h7 num desenho?"],
    ["Trefilada ou laminada?", "Qual a diferença entre barra trefilada e barra laminada?"],
    ["Por que o inox demora?", "Por que o inox demora mais para usinar que o aço carbono?"],
    ["O que é Ra 0,8?", "O que significa Ra 0,8 num desenho e o que muda na usinagem?"],
    ["Orçar um eixo de exemplo", "Orce 20 eixos de aço SAE 1045 Ø50 x 300 mm. Bruto: barra Ø2\" x 305 mm. Serra fita: setup 0,2 h e 0,1 h por peça. Torno CNC: setup 1,5 h e 0,4 h por peça."],
  ],
  cliente: [
    ["O que mandar para orçar?", "O que eu preciso mandar para pedir um orçamento de usinagem?"],
    ["Peso de uma barra", "Quanto pesa uma barra redonda de aço SAE 1045, Ø50 x 1000 mm?"],
    ["Peso de uma chapa", "Quanto pesa uma chapa de aço SAE 1020 de 500 x 500 x 6 mm?"],
    ["1020 ou 1045?", "Qual a diferença entre o aço SAE 1020 e o SAE 1045?"],
    ["Inox 304 ou 316?", "Qual a diferença entre inox 304 e inox 316?"],
    ["O que é tecnil?", "O que é tecnil e para que ele serve?"],
    ["De que barra sai meu eixo?", "De que barra sai um eixo de aço SAE 1045 com Ø48 mm?"],
    ["O que é tolerância?", "O que é tolerância num desenho de peça?"],
    ["Peça pela amostra", "O que é fazer uma peça pela amostra?"],
    ["Alumínio para usinar", "Qual alumínio é bom para peças usinadas de uso geral?"],
  ],
};
const sortear = (lista) => lista.map((item) => [Math.random(), item]).sort((a, b) => a[0] - b[0]).map(([, item]) => item);
const TEXTOS_SUGESTOES = [
  ["O que é a Dust?", tela === "equipe" ? "O que é a Dust AI e como ela ajuda a equipe?" : "O que é a Dust AI e como ela me ajuda?"],
  ...sortear(BANCO_SUGESTOES[tela]).slice(0, 3),
];
TEXTOS_SUGESTOES.forEach(([rotulo, texto]) => {
  const item = document.createElement("li");
  const botao = document.createElement("button");
  botao.type = "button";
  botao.textContent = rotulo;
  botao.addEventListener("click", () => {
    // só escreve na caixa: a pessoa troca as medidas pelas da peça dela e envia quando quiser
    campo.value = texto;
    ajustarAltura();
    campo.focus();
    campo.setSelectionRange(texto.length, texto.length);
  });
  item.append(botao);
  sugestoes.append(item);
});

let historico = [];      // [{ papel: "usuario" | "assistente", texto: "..." }]
let esperando = false;   // true enquanto aguarda a resposta do servidor

// Mostra na tela qual motor está ligado (ex.: "modo simulado")
fetch("/api/status")
  .then((r) => r.json())
  .then((dados) => {
    const selos = {
      simulado: ["modo simulado", "Respostas por regras fixas, sem IA."],
      gemini: ["Gemini (teste)", "Plano grátis do Google: as conversas podem ser usadas pelo Google. Use só dados de teste."],
    };
    const [texto, dica] = selos[dados.motor] || [dados.motor, ""];
    seloMotor.textContent = texto;
    seloMotor.title = dica;
    seloMotor.hidden = false;
    // o navegador só libera o microfone em https ou neste computador (127.0.0.1)
    botaoFalar.hidden = !(dados.voz && navigator.mediaDevices?.getUserMedia && window.MediaRecorder);
    if (tela === "cliente") dados.equipe ? mostrarTrocaDeTela() : tirarTrocaDeTela();
  })
  .catch(() => {});

function adicionarBalao(texto, tipo) {
  mudarEstado("conversa");
  const balao = document.createElement("div");
  balao.className = `mensagem mensagem-${tipo}`;
  balao.textContent = texto; // textContent (e não innerHTML) evita injeção de código
  conversa.appendChild(balao);
  conversa.scrollTop = conversa.scrollHeight;
  return balao;
}

/*
  Formatação simples das respostas da IA (o "markdown" que ela usa):
  **negrito**, ### títulos, listas com * ou -, `código` e linhas ---.
  SEGURANÇA: primeiro "desarmamos" o texto (escapar < > & "), e só depois
  colocamos as nossas próprias marcações. Assim a IA nunca injeta código na página.
*/
function escaparHtml(texto) {
  return texto
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatarResposta(texto) {
  return escaparHtml(texto)
    .split("\n")
    .map((linha) => {
      if (/^\s*-{3,}\s*$/.test(linha)) return "";                          // --- vira linha em branco
      const titulo = linha.match(/^\s*#{1,6}\s+(.*)$/);
      if (titulo) return `<strong class="titulo">${titulo[1].replace(/\*\*/g, "")}</strong>`;
      return linha.replace(/^(\s*)[*-]\s+/, "$1• ");                       // * item  ->  • item
    })
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")                                             // no máximo 1 linha vazia
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/R\$ (?=\d)/g, () => "R$&nbsp;")                              // "R$" nunca separado do número
    .trim();
}

// Espaço que não quebra linha entre "R$" e o número (para texto puro).
// A substituição é uma função de propósito: num texto comum, "$&" teria significado especial.
function juntarReais(texto) {
  return texto.replace(/R\$ (?=\d)/g, () => "R$ ");
}

// Bloco "Memória de cálculo" dentro do balão (textContent: nada de código injetado).
// Recolhida (rodada 4, com as partes do preço já à vista): abre com um toque, como no protótipo G.
function adicionarMemoria(balao, calculo, recolhida = false) {
  const bloco = document.createElement(recolhida ? "details" : "section");
  bloco.className = recolhida ? "memoria-calculo memoria-recolhida" : "memoria-calculo";
  bloco.setAttribute("aria-label", "Memória de cálculo");
  const titulo = document.createElement(recolhida ? "summary" : "p");
  titulo.className = "memoria-titulo";
  titulo.textContent = "Memória de cálculo · feita pela calculadora";
  const conta = document.createElement("pre");
  conta.textContent = juntarReais(calculo);
  bloco.append(titulo, conta);
  balao.appendChild(bloco);
}

// Preço do orçamento em destaque (os números vêm da calculadora, não do texto da IA)
const reais = (valor) => valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
function adicionarPreco(balao, orcamento) {
  const bloco = document.createElement("p");
  bloco.className = "preco-orcamento";
  const peca = document.createElement("span");
  peca.className = "preco-peca";
  peca.textContent = `${orcamento.descricao_peca} · ${orcamento.quantidade} pç`;
  const total = document.createElement("span");
  total.className = "preco-valor";
  total.textContent = reais(orcamento.preco_total);
  const unitario = document.createElement("span");
  unitario.className = "preco-unitario";
  unitario.textContent = `${reais(orcamento.preco_unitario)} por peça`;
  bloco.append(peca, total, unitario);
  balao.append(bloco);
  // As partes que somam o preço, alinhadas como no protótipo G (conversas salvas antes não têm)
  if (!rodada4 || !orcamento.partes) return;
  const partes = document.createElement("dl");
  partes.className = "partes";
  for (const [nome, valor] of orcamento.partes) {
    const linha = document.createElement("div");
    const rotulo = document.createElement("dt");
    rotulo.textContent = nome;
    const numero = document.createElement("dd");
    numero.textContent = reais(valor);
    linha.append(rotulo, numero);
    partes.append(linha);
  }
  balao.append(partes);
  for (const parecido of orcamento.parecidos || []) {
    const linha = document.createElement("p");
    linha.className = "parecido";
    const rotulo = document.createElement("span");
    rotulo.textContent = "Parecido já aprovado";
    linha.append(rotulo, ` ${juntarReais(parecido)}`);
    balao.append(linha);
  }
  if (orcamento.ficticio) {
    const aviso = document.createElement("p");
    aviso.className = "ficticio";
    aviso.textContent = orcamento.ficticio;
    balao.append(aviso);
  }
}

// Bloco "Para orçar": o que o pedido já tem e o que falta (a lista vem do código, não da IA)
function adicionarConferencia(balao, conferencia) {
  const bloco = document.createElement("section");
  bloco.className = "memoria-calculo conferencia";
  bloco.setAttribute("aria-label", "O que falta para orçar");
  const titulo = document.createElement("p");
  titulo.className = "memoria-titulo";
  titulo.textContent = "Para orçar · conferido pelo sistema";
  bloco.append(titulo);
  [["Falta", conferencia.falta, "falta"], ["Já tenho", conferencia.tenho, "tenho"]].forEach(([rotulo, itens, classe]) => {
    if (!itens || !itens.length) return;
    const subtitulo = document.createElement("p");
    subtitulo.className = `conferencia-rotulo ${classe}`;
    subtitulo.textContent = rotulo;
    const lista = document.createElement("ul");
    lista.className = classe;
    itens.forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      lista.append(li);
    });
    bloco.append(subtitulo, lista);
  });
  balao.appendChild(bloco);
}

// --- Proposta: a equipe confere a conta, aprova e sai a página da proposta (PDF) ---

function criarCampo(rotulo, nome, exemplo = "", multilinha = false) {
  const label = document.createElement("label");
  label.className = "campo-proposta";
  const texto = document.createElement("span");
  texto.textContent = rotulo;
  const entrada = document.createElement(multilinha ? "textarea" : "input");
  entrada.name = nome;
  entrada.maxLength = multilinha ? 1000 : 200;
  if (multilinha) entrada.rows = 2;
  else entrada.dataset.obrigatorio = rotulo;  // cliente, prazo e pagamento; o servidor confere de novo
  entrada.placeholder = exemplo;
  label.append(texto, entrada);
  return label;
}

// "Proposta aprovada" com o link para abrir (também numa conversa salva que é reaberta)
function propostaPronta(proposta) {
  const pronto = document.createElement("p");
  pronto.className = "proposta-pronta";
  const link = document.createElement("a");
  link.href = proposta.endereco;
  link.target = "_blank";
  link.rel = "noopener";
  link.textContent = `Abrir proposta nº ${String(proposta.numero).padStart(4, "0")} (salvar em PDF)`;
  pronto.append("Proposta aprovada. ", link);
  return pronto;
}

function adicionarAprovacao(balao, orcamento) {
  const area = document.createElement("div");
  area.className = "aprovar";
  balao.append(area);
  if (orcamento.proposta) {  // já aprovado: mostra a proposta em vez do botão (não gera duas vezes)
    area.append(propostaPronta(orcamento.proposta));
    return;
  }
  const abrir = document.createElement("button");
  abrir.type = "button";
  abrir.className = "botao-secundario";
  abrir.textContent = "Aprovar e gerar proposta";
  area.append(abrir);

  abrir.addEventListener("click", () => {
    const form = document.createElement("form");
    form.className = "form-proposta";
    form.noValidate = true;  // a própria tela explica o que falta, em vez do balão do navegador
    const dica = document.createElement("p");
    dica.className = "dica-proposta";
    dica.setAttribute("aria-live", "polite");
    dica.textContent = "Preço e quantidade vêm da calculadora. Só as observações são opcionais.";
    const botoes = document.createElement("div");
    botoes.className = "botoes-proposta";
    const gerar = document.createElement("button");
    gerar.type = "submit";
    gerar.className = "botao-enviar";
    gerar.textContent = "Gerar proposta";
    const cancelar = document.createElement("button");
    cancelar.type = "button";
    cancelar.className = "botao-secundario";
    cancelar.textContent = "Cancelar";
    botoes.append(gerar, cancelar);
    form.append(dica, criarCampo("Cliente", "cliente", "Ex.: Metalúrgica Silva Ltda."),
      criarCampo("Prazo de entrega", "prazo", "Ex.: 15 dias úteis após o pedido"),
      criarCampo("Pagamento", "pagamento", "Ex.: 28 dias, boleto"),
      criarCampo("Observações", "observacoes", "", true), botoes);
    area.replaceChildren(form);
    form.querySelector("input").focus();

    cancelar.addEventListener("click", () => area.replaceChildren(abrir));
    form.addEventListener("submit", async (evento) => {
      evento.preventDefault();
      const vazios = [...form.querySelectorAll("[data-obrigatorio]")].filter((c) => !c.value.trim());
      form.querySelectorAll("[data-obrigatorio]").forEach((c) => c.setAttribute("aria-invalid", vazios.includes(c)));
      if (vazios.length) {
        const nomes = vazios.map((c) => c.dataset.obrigatorio);
        const lista = nomes.length > 1 ? `${nomes.slice(0, -1).join(", ")} e ${nomes.at(-1)}` : nomes[0];
        dica.textContent = `Falta preencher: ${lista}. Escreva no campo marcado em vermelho e clique em "Gerar proposta" de novo.`;
        dica.classList.add("erro-proposta");
        vazios[0].focus();
        return;
      }
      gerar.disabled = true;
      const campos = Object.fromEntries(new FormData(form));
      try {
        const resposta = await fetch("/api/propostas", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ item: orcamento, ...campos }),
        });
        if (resposta.status === 401) return entrarDeNovo();
        if (resposta.status === 422 || resposta.status === 409) {
          gerar.disabled = false;
          // 409: o preço não tem o carimbo da calculadora (mudou no caminho, ou a conta é de antes do carimbo)
          dica.textContent = resposta.status === 409 ? (await resposta.json()).detail
            : "Algum campo está vazio ou grande demais. Confira cliente, prazo e pagamento e clique em \"Gerar proposta\" de novo.";
          dica.classList.add("erro-proposta");
          return;
        }
        if (!resposta.ok) throw new Error(`Servidor respondeu ${resposta.status}`);
        const dados = await resposta.json();
        marcarAprovado(orcamento, { numero: dados.numero, endereco: dados.endereco });
        area.replaceChildren(propostaPronta(orcamento.proposta));
        area.querySelector("a").focus();
      } catch (erro) {
        console.error(erro);
        gerar.disabled = false;
        dica.textContent = "Não consegui falar com o servidor da Dust. Confira se ele está ligado e clique em \"Gerar proposta\" de novo.";
        dica.classList.add("erro-proposta");
      }
    });
  });
}

// --- Anexos (foto e PDF) -----------------------------------------------------

function paraBase64(blob) {
  return new Promise((resolve, reject) => {
    const leitor = new FileReader();
    leitor.onload = () => resolve(leitor.result.split(",")[1]); // tira o "data:...;base64,"
    leitor.onerror = () => reject(new Error("Não consegui ler o arquivo."));
    leitor.readAsDataURL(blob);
  });
}

// Foto: reduz para no máximo 2000 px e converte para JPEG (de ~4 MB para algumas centenas de KB).
async function prepararArquivo(arquivo) {
  if (arquivo.type === "application/pdf") {
    if (arquivo.size > TAMANHO_MAXIMO_PDF) throw new Error(`${arquivo.name}: o PDF passa de 5 MB.`);
    return { nome: arquivo.name, tipo: arquivo.type, dados: await paraBase64(arquivo) };
  }
  if (!arquivo.type.startsWith("image/")) throw new Error(`${arquivo.name}: mande foto (JPG, PNG) ou PDF.`);
  const imagem = await createImageBitmap(arquivo);
  const escala = Math.min(1, LADO_MAXIMO_FOTO / Math.max(imagem.width, imagem.height));
  const tela = document.createElement("canvas");
  tela.width = Math.round(imagem.width * escala);
  tela.height = Math.round(imagem.height * escala);
  const pincel = tela.getContext("2d");
  pincel.fillStyle = "#fff"; // PNG com fundo transparente ficaria preto no JPEG
  pincel.fillRect(0, 0, tela.width, tela.height);
  pincel.drawImage(imagem, 0, 0, tela.width, tela.height);
  const jpeg = await new Promise((resolve) => tela.toBlob(resolve, "image/jpeg", 0.88));
  return { nome: arquivo.name.replace(/\.[^.]+$/, "") + ".jpg", tipo: "image/jpeg", dados: await paraBase64(jpeg) };
}

function anexosNaConversa() {
  return historico.reduce((total, m) => total + (m.anexos ? m.anexos.length : 0), 0) + pendentes.length;
}

function mostrarPendentes() {
  listaPendentes.replaceChildren();
  pendentes.forEach((anexo, indice) => {
    const item = document.createElement("div");
    item.className = "anexo-pendente";
    if (anexo.tipo.startsWith("image/")) {
      const miniatura = document.createElement("img");
      miniatura.src = `data:${anexo.tipo};base64,${anexo.dados}`;
      miniatura.alt = "";
      item.append(miniatura);
    }
    const nome = document.createElement("span");
    nome.textContent = anexo.nome;
    const remover = document.createElement("button");
    remover.type = "button";
    remover.textContent = "×";
    remover.setAttribute("aria-label", `Remover ${anexo.nome}`);
    remover.addEventListener("click", () => {
      pendentes.splice(indice, 1);
      mostrarPendentes();
    });
    item.append(nome, remover);
    listaPendentes.append(item);
  });
  areaPendentes.hidden = pendentes.length === 0;
  botaoAnexar.disabled = anexosNaConversa() >= MAXIMO_ANEXOS;
}

// Arquivos dentro do balão da pessoa: a foto aparece, o PDF vira uma etiqueta com o nome.
// Numa conversa salva não há o arquivo (só o nome): a foto também vira etiqueta.
function mostrarAnexosNoBalao(balao, anexos) {
  const area = document.createElement("div");
  area.className = "anexos-balao";
  anexos.forEach((anexo) => {
    if (anexo.tipo.startsWith("image/") && anexo.dados) {
      const imagem = document.createElement("img");
      imagem.src = `data:${anexo.tipo};base64,${anexo.dados}`;
      imagem.alt = `Arquivo enviado: ${anexo.nome}`;
      area.append(imagem);
    } else {
      const etiqueta = document.createElement("span");
      etiqueta.className = "anexo-pdf";
      etiqueta.textContent = `${anexo.tipo === "application/pdf" ? "PDF" : "Foto"} · ${anexo.nome}`;
      area.append(etiqueta);
    }
  });
  balao.append(area);
}

botaoAnexar.addEventListener("click", () => campoArquivo.click());

async function adicionarArquivos(arquivos) {
  const problemas = [];
  for (const arquivo of arquivos) {
    if (anexosNaConversa() >= MAXIMO_ANEXOS) {
      problemas.push(`No máximo ${MAXIMO_ANEXOS} arquivos por conversa.`);
      break;
    }
    try {
      pendentes.push(await prepararArquivo(arquivo));
    } catch (erro) {
      problemas.push(erro.message || `${arquivo.name}: não consegui abrir este arquivo.`);
    }
  }
  mostrarPendentes();
  if (problemas.length) adicionarBalao(problemas.join(" "), "erro");
}

campoArquivo.addEventListener("change", async () => {
  const arquivos = Array.from(campoArquivo.files);
  campoArquivo.value = ""; // permite escolher o mesmo arquivo de novo
  await adicionarArquivos(arquivos);
});

// Ctrl+V de uma imagem (print, imagem copiada) vira anexo; texto colado continua normal.
document.addEventListener("paste", (evento) => {
  const arquivos = Array.from(evento.clipboardData?.files || []);
  if (!arquivos.length) return;
  evento.preventDefault();
  adicionarArquivos(arquivos);
});

// --- Falar em vez de digitar (19/12/2026) --------------------------------------
// O navegador grava, o servidor passa para texto (/api/voz) e o texto cai na caixa. Quem envia é a pessoa,
// depois de conferir: com barulho, a IA já ouviu "120 eixos" no lugar de "20 eixos". A gravação não é guardada.
const MAXIMO_VOZ_S = 120;
const MUDO_DB = -66;  // microfone mudo nem vai para a IA; um microfone fraco, com a pessoa falando, dá uns -40
// Som cru: com a pessoa longe do microfone, o tratamento do navegador (tirar ruído, mexer no volume) fez errar mais palavras
const SOM_CRU = { echoCancellation: false, noiseSuppression: false, autoGainControl: false };
const ERROS_MICROFONE = {
  NotAllowedError: "O navegador bloqueou o microfone. Libere nas permissões do site, ao lado do endereço, e toque no microfone de novo.",
  NotFoundError: "Não achei nenhum microfone neste aparelho.",
};
let cancelarVoz = () => {};  // o que o × e o Esc fazem agora: apagar a gravação ou parar de esperar o texto

const nivelVoz = document.getElementById("voz-nivel");
for (let i = 0; i < 120; i++) nivelVoz.append(document.createElement("i"));

function avisarVoz(texto, erro = false) {
  avisoVoz.textContent = texto;
  avisoVoz.classList.toggle("erro", erro);
}

function estadoDaVoz(estado) {  // "gravando", "escrevendo" ou nada: o CSS troca os botões pela linha da voz
  if (estado) formulario.dataset.voz = estado;
  else delete formulario.dataset.voz;
}

async function comecarAFalar() {
  botaoFalar.disabled = true;
  avisarVoz("");
  const som = new AudioContext();  // antes de pedir o microfone: o iPhone só liga o som dentro do toque
  let microfone, gravador;
  try {
    microfone = await navigator.mediaDevices.getUserMedia({ audio: SOM_CRU });
    gravador = new MediaRecorder(microfone, { audioBitsPerSecond: 128000 });  // com 32 mil, a voz de longe errava mais; 2 minutos dão uns 2 MB
  } catch (erro) {
    console.error(erro);
    microfone?.getTracks().forEach((faixa) => faixa.stop());
    som.close();
    avisarVoz(ERROS_MICROFONE[erro.name] || "Não consegui ligar o microfone. Veja se outro programa está usando e tente de novo.", true);
    return;
  } finally {
    botaoFalar.disabled = false;
  }

  const medidor = som.createAnalyser();
  som.createMediaStreamSource(microfone).connect(medidor);
  const onda = new Float32Array(medidor.fftSize);
  const tempo = document.getElementById("voz-tempo");
  const pedacos = [];
  const inicio = Date.now();
  let maiorDb = -Infinity, cancelou = false;
  for (const grao of nivelVoz.children) grao.style.height = "";
  tempo.textContent = "0:00";
  const relogio = setInterval(() => {
    medidor.getFloatTimeDomainData(onda);
    const db = 20 * Math.log10(Math.hypot(...onda) / Math.sqrt(onda.length));
    maiorDb = Math.max(maiorDb, db);
    const grao = nivelVoz.firstElementChild;  // o mais antigo volta para o fim com o volume de agora
    grao.style.height = `${3 + 25 * Math.min(1, Math.max(0, (db + 60) / 45))}px`;  // -60 dB: quarto quieto; -15: voz forte
    nivelVoz.append(grao);
    const s = Math.floor((Date.now() - inicio) / 1000);
    tempo.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    if (s >= MAXIMO_VOZ_S && gravador.state === "recording") gravador.stop();
  }, 100);

  gravador.addEventListener("dataavailable", (evento) => pedacos.push(evento.data));
  gravador.addEventListener("stop", () => {  // ✓, ×, tempo máximo ou microfone desligado no meio
    clearInterval(relogio);
    microfone.getTracks().forEach((faixa) => faixa.stop());  // apaga a luz do microfone
    const mudo = som.state === "running" && maiorDb < MUDO_DB;
    som.close();
    if (!cancelou && !mudo) return passarParaTexto(new Blob(pedacos, { type: gravador.mimeType }));
    estadoDaVoz(null);
    avisarVoz(mudo && !cancelou ? "Não ouvi nada. Confira se o microfone está ligado e fale mais perto dele." : "", true);
    botaoFalar.focus();
  });
  cancelarVoz = () => { cancelou = true; gravador.stop(); };
  const pronto = document.getElementById("voz-pronto");
  pronto.onclick = () => gravador.stop();
  gravador.start();
  estadoDaVoz("gravando");
  avisarVoz("Ouvindo. Toque no ✓ quando terminar. Use só dados de teste: no plano grátis, o Google pode usar a gravação.");
  pronto.focus();
}

async function passarParaTexto(gravacao) {
  const espera = new AbortController();
  cancelarVoz = () => espera.abort();
  estadoDaVoz("escrevendo");
  avisarVoz("Escrevendo o que você falou…");
  document.getElementById("voz-cancelar").focus();
  try {
    const resposta = await fetch("/api/voz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tipo: gravacao.type.split(";")[0], dados: await paraBase64(gravacao) }),
      signal: espera.signal,
    });
    if (!resposta.ok) throw new Error(`Servidor respondeu ${resposta.status}`);
    const { texto } = await resposta.json();
    if (texto) {  // entra onde está o cursor, sem apagar o que a pessoa já tinha escrito
      const colado = /\S$/.test(campo.value.slice(0, campo.selectionStart));
      campo.setRangeText((colado ? " " : "") + texto, campo.selectionStart, campo.selectionEnd, "end");
    }
    estadoDaVoz(null);
    ajustarAltura();
    avisarVoz(texto ? "Confira os números antes de enviar." : "Não entendi nenhuma fala. Tente de novo, mais perto do microfone.", !texto);
    campo.focus();
  } catch (erro) {
    estadoDaVoz(null);
    if (espera.signal.aborted) { avisarVoz(""); botaoFalar.focus(); return; }
    console.error(erro);
    avisarVoz("Não consegui passar a fala para texto. ", true);
    const denovo = document.createElement("button");  // a gravação continua aqui: não precisa falar tudo outra vez
    denovo.type = "button";
    denovo.textContent = "Tentar de novo";
    denovo.addEventListener("click", () => passarParaTexto(gravacao));
    avisoVoz.append(denovo);
    denovo.focus();
  }
}

botaoFalar.addEventListener("click", comecarAFalar);
document.getElementById("voz-cancelar").addEventListener("click", () => cancelarVoz());
formulario.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape" && formulario.dataset.voz) cancelarVoz();
});

function ajustarAltura() {
  campo.style.height = "auto";
  const borda = campo.offsetHeight - campo.clientHeight; // a borda também conta na altura
  campo.style.height = `${campo.scrollHeight + borda}px`;
  // Passou da altura máxima (40% da tela)? Aí sim mostra a barra de rolagem.
  campo.style.overflowY = campo.scrollHeight > campo.clientHeight + 1 ? "auto" : "hidden";
}

// "Dust está pensando": três grãos de poeira subindo (o texto fica para leitores de tela).
// Guardados para comparar: ?pensando=pontos (bolinhas) e ?pensando=texto (o texto piscando, o de antes).
const PENSANDO = '<span class="pensando" aria-hidden="true"><i></i><i></i><i></i></span>' +
  '<span class="pensando-texto so-leitor">Dust está pensando…</span>';

// A IA precisa "lembrar" da conta na próxima mensagem: a memória vai junto no histórico.
function textoParaHistorico(dados) {
  return [dados.resposta, ...(dados.calculos || []).map((c) => `Memória de cálculo (calculadora):\n${c}`)].join("\n\n");
}

// Resposta da Dust no balão: texto, preço, memória de cálculo, aprovar proposta e o que falta
function mostrarResposta(balao, dados) {
  balao.classList.remove("digitando");
  balao.innerHTML = formatarResposta(dados.resposta); // seguro: o texto foi escapado antes
  const orcamentos = dados.orcamentos || [];
  orcamentos.forEach((orcamento) => adicionarPreco(balao, orcamento));
  const recolher = Boolean(rodada4 && orcamentos.some((o) => o.partes));
  (dados.calculos || []).forEach((calculo) => adicionarMemoria(balao, calculo, recolher));
  orcamentos.forEach((orcamento) => adicionarAprovacao(balao, orcamento));
  if (dados.conferencia) adicionarConferencia(balao, dados.conferencia);
}

// A sessão da equipe vale 7 dias; se acabou no meio do uso, volta para a senha e depois para cá
function entrarDeNovo() {
  location.href = "/entrar?volta=/equipe";
}

async function enviar(texto, anexos) {
  esperando = true;
  botaoEnviar.disabled = true;

  historico.push({ papel: "usuario", texto, anexos });
  const balao = adicionarBalao(texto, "usuario");
  if (anexos.length) mostrarAnexosNoBalao(balao, anexos);
  const aguarde = adicionarBalao("", "assistente");
  aguarde.classList.add("digitando");
  aguarde.innerHTML = PENSANDO;

  try {
    const resposta = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ historico, tela }),
    });
    if (resposta.status === 401) return entrarDeNovo();
    if (resposta.status === 422 && anexos.length) {
      throw new Error("Não consegui aceitar o arquivo. Mande foto (JPG, PNG) ou PDF de até 5 MB, no máximo 3 por conversa.");
    }
    if (!resposta.ok) throw new Error(`Servidor respondeu ${resposta.status}`);

    const dados = await resposta.json();
    historico.push({ papel: "assistente", texto: textoParaHistorico(dados) });
    mostrarResposta(aguarde, dados);
    guardarTroca(texto, anexos, dados);
  } catch (erro) {
    console.error(erro);
    // Tira a pergunta que falhou do histórico e devolve os arquivos, para poder tentar de novo
    historico.pop();
    pendentes = anexos.concat(pendentes);
    mostrarPendentes();
    aguarde.className = "mensagem mensagem-erro";
    aguarde.textContent = erro.message.startsWith("Não consegui aceitar")
      ? erro.message
      : "Não consegui falar com o servidor da Dust AI. Confira se ele está rodando e tente de novo.";
  } finally {
    esperando = false;
    botaoEnviar.disabled = false;
    conversa.scrollTop = conversa.scrollHeight;
    campo.focus();
  }
}

formulario.addEventListener("submit", (evento) => {
  evento.preventDefault();
  const texto = campo.value.trim();
  if ((!texto && !pendentes.length) || esperando || formulario.dataset.voz) return;  // gravando: o Enter não envia
  const anexos = pendentes;
  pendentes = [];
  mostrarPendentes();
  avisarVoz("");
  campo.value = "";
  ajustarAltura();
  enviar(texto, anexos);
});

// Enter envia; Shift+Enter pula linha
campo.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
    evento.preventDefault();
    formulario.requestSubmit();
  }
});
campo.addEventListener("input", ajustarAltura);

function limparConversa() {
  historico = [];
  pendentes = [];
  mostrarPendentes();
  if (!formulario.dataset.voz) avisarVoz("");
  conversa.querySelectorAll(".mensagem").forEach((el) => el.remove());
}

function novaConversa() {
  if (esperando) return;
  limparConversa();
  atual = null;
  mostrarSalvas();
  mudarEstado("inicio");
  campo.value = "";
  ajustarAltura();
  campo.focus();
}
botaoNova.addEventListener("click", () => { novaConversa(); abrirLateral(false); });

// --- Conversas salvas (lateral esquerda; no celular abre pelo botão do topo) ---
// shortcut: ficam só neste navegador (localStorage, uns 5 MB), sem as fotos e PDFs (só o nome);
// com login, passar para o servidor para a equipe ver de qualquer computador.
const CHAVE_SALVAS = `dust-conversas-${tela}`;  // cliente e equipe não se misturam
const MAXIMO_SALVAS = 50;
const lateral = document.getElementById("lateral");
const listaSalvas = document.getElementById("lista-conversas");
const avisoVazia = document.getElementById("lateral-vazia");
const botaoConversas = document.getElementById("botao-conversas");
const busca = document.getElementById("busca-conversas");  // só aparece na coluna nova (?lateral=)
const AVISO_VAZIA = avisoVazia.textContent;
let atual = null;  // a conversa aberta: { id, titulo, atualizada, mensagens }

function lerSalvas() {
  try {
    return JSON.parse(localStorage.getItem(CHAVE_SALVAS)) || [];
  } catch {
    return [];  // navegador sem localStorage ou dado estragado: começa vazio
  }
}

function gravarSalvas(lista) {
  // navegador cheio: tenta de novo guardando só as mais novas (as mais antigas saem)
  for (let n = Math.min(lista.length, MAXIMO_SALVAS); n >= 0; n = n ? Math.floor(n / 2) : -1) {
    try {
      localStorage.setItem(CHAVE_SALVAS, JSON.stringify(lista.slice(0, n)));
      break;
    } catch { /* tenta com menos */ }
  }
  mostrarSalvas();
}

// Cada pergunta respondida entra na conversa aberta, que sobe para o topo da lista
function guardarTroca(texto, anexos, dados) {
  if (!atual) {
    const titulo = texto || anexos.map((a) => a.nome).join(", ");
    atual = { id: `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
              titulo: titulo.slice(0, 80), mensagens: [] };
  }
  atual.mensagens.push(
    { papel: "usuario", texto, arquivos: anexos.map(({ nome, tipo }) => ({ nome, tipo })) },
    { papel: "assistente", resposta: dados.resposta, calculos: dados.calculos || [],
      orcamentos: dados.orcamentos || [], conferencia: dados.conferencia || null },
  );
  atual.atualizada = new Date().toISOString();
  gravarSalvas([atual, ...lerSalvas().filter((c) => c.id !== atual.id)]);
}

// O orçamento aprovado guarda o número da proposta na conversa salva: ao reabrir, não aparece o botão de novo.
// (Se a pessoa trocou de conversa antes de a aprovação voltar, essa outra não é regravada.)
function marcarAprovado(orcamento, proposta) {
  orcamento.proposta = proposta;
  if (atual && atual.mensagens.some((m) => (m.orcamentos || []).includes(orcamento))) {
    gravarSalvas([atual, ...lerSalvas().filter((c) => c.id !== atual.id)]);
  }
}

function abrirSalva(id, focar = true) {
  const salva = lerSalvas().find((c) => c.id === id);
  if (esperando || !salva) return;
  limparConversa();
  atual = salva;
  for (const m of salva.mensagens) {
    if (m.papel === "usuario") {
      const balao = adicionarBalao(m.texto, "usuario");
      if (m.arquivos.length) mostrarAnexosNoBalao(balao, m.arquivos);
      // o arquivo não foi guardado: a Dust fica sabendo que ele existiu (e já escreveu o que leu nele)
      const nota = m.arquivos.map((a) => `[Arquivo enviado antes: ${a.nome}]`).join("\n");
      historico.push({ papel: "usuario", texto: [m.texto, nota].filter(Boolean).join("\n") });
    } else {
      mostrarResposta(adicionarBalao("", "assistente"), m);
      historico.push({ papel: "assistente", texto: textoParaHistorico(m) });
    }
  }
  mostrarSalvas();
  abrirLateral(false);
  if (focar) campo.focus();
}

// Grupos da lista, como em outros chats: Hoje, Ontem, Últimos 7 dias, Mais antigas
function grupoDe(iso) {
  const dia = (data) => new Date(data.getFullYear(), data.getMonth(), data.getDate());
  const dias = Math.round((dia(new Date()) - dia(new Date(iso))) / 864e5);
  return dias <= 0 ? "Hoje" : dias === 1 ? "Ontem" : dias < 7 ? "Últimos 7 dias" : "Mais antigas";
}

const quando = (iso) => new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

// Busca da coluna nova: sem acento e sem maiúscula, no título, nas perguntas e nas respostas.
// Cada palavra digitada precisa aparecer, em qualquer ordem ("bronze tm 23" acha "Bucha de bronze TM-23").
const semAcento = (texto) => texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
const textoDaConversa = (c) => [c.titulo, ...c.mensagens.map((m) => m.texto || m.resposta || "")].join(" ");
const combina = (c, palavras) => { const texto = semAcento(textoDaConversa(c)); return palavras.every((p) => texto.includes(p)); };

// ?lateral=bancada: as conversas separadas pelo que falta fazer, nesta ordem (a de cima pede ação primeiro)
const BANCADA = { falta: "Faltam dados", orcado: "Prontas para aprovar", proposta: "Viraram proposta", outra: "Outras conversas" };
function grupoDaLista(c) {
  if (lateralNova === "bancada") return resumoDaConversa(c).situacao?.[1] || "outra";
  return lateralNova === "claude" ? "Recentes" : grupoDe(c.atualizada);  // o Claude mostra uma lista só
}

busca.addEventListener("input", () => mostrarSalvas());

function mostrarSalvas() {
  const palavras = semAcento(busca.value).split(/\s+/).filter(Boolean);
  const salvas = lerSalvas().filter((c) => combina(c, palavras));
  avisoVazia.hidden = salvas.length > 0;
  avisoVazia.textContent = palavras.length ? "Nenhuma conversa salva com essas palavras." : AVISO_VAZIA;
  // na ordem da lista (as mais novas primeiro); na bancada, os grupos vêm na ordem fixa
  // as fixadas (menu "⋯") vêm sempre primeiro
  const grupos = new Map([["Fixadas", []], ...(lateralNova === "bancada" ? Object.keys(BANCADA).map((tipo) => [tipo, []]) : [])]);
  for (const c of salvas) {
    const nome = c.fixada ? "Fixadas" : grupoDaLista(c);
    if (!grupos.has(nome)) grupos.set(nome, []);
    grupos.get(nome).push(c);
  }
  listaSalvas.replaceChildren(...[...grupos].filter(([, conversas]) => conversas.length).flatMap(([nome, conversas]) => {
    const titulo = document.createElement("h2");
    titulo.className = "lateral-grupo";
    titulo.textContent = nome;
    if (lateralNova === "bancada" && BANCADA[nome]) {
      titulo.dataset.situacao = nome;
      titulo.textContent = `${BANCADA[nome]} · ${conversas.length}`;
    }
    const lista = document.createElement("ul");
    lista.append(...conversas.map(itemSalvo));
    return [titulo, lista];
  }));
}

// O que a lista mostra de cada conversa (visual novo): a peça, a hora e, embaixo, quanto deu
// ou se virou proposta. Tudo vem do que a conversa guardou; sem conta, fica só o título.
function resumoDaConversa(c) {
  const respostas = c.mensagens.filter((m) => m.papel === "assistente");
  const orcamento = respostas.flatMap((m) => m.orcamentos || []).at(-1);
  const falta = (respostas.at(-1)?.conferencia?.falta || []).length;
  const data = new Date(c.atualizada);
  const hora = ["Hoje", "Ontem"].includes(grupoDe(c.atualizada))
    ? data.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })
    : data.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }).replace(".", "");
  let situacao = null;  // [texto, tipo]: o tipo muda a cor (proposta: âmbar; falta: vermelho; orçado: neutro)
  let curto = hora;     // o mesmo, curtinho, no fim da linha da bancada (?lateral=bancada)
  if (orcamento?.proposta) {
    const numero = String(orcamento.proposta.numero).padStart(4, "0");
    situacao = [`Proposta nº ${numero} · ${reais(orcamento.preco_total)}`, "proposta"];
    curto = `nº ${numero}`;
  } else if (orcamento) {
    situacao = [`${reais(orcamento.preco_total)} · ${orcamento.quantidade} pç`, "orcado"];
    curto = reais(orcamento.preco_total);
  } else if (falta) {
    situacao = [falta > 1 ? `Faltam ${falta} dados para orçar` : "Falta 1 dado para orçar", "falta"];
    curto = falta > 1 ? `${falta} dados` : "1 dado";
  }
  return { titulo: orcamento && !c.renomeada ? orcamento.descricao_peca : c.titulo, hora, situacao, curto };
}

function itemSalvo(c) {
  const item = document.createElement("li");
  const abrir = document.createElement("button");
  abrir.type = "button";
  abrir.className = "salva-abrir";
  abrir.textContent = c.titulo;
  if (lateralNova === "bancada") {  // a peça e, no fim da linha, o que falta, quanto deu ou o nº da proposta
    const resumo = resumoDaConversa(c);
    const titulo = document.createElement("span");
    titulo.className = "salva-titulo";
    titulo.textContent = resumo.titulo;
    const meta = document.createElement("span");
    meta.className = "salva-meta";
    meta.textContent = resumo.curto;
    abrir.replaceChildren(titulo, meta);
  } else if (visualNovo && !lateralNova) {
    const resumo = resumoDaConversa(c);
    const titulo = document.createElement("span");
    titulo.className = "salva-titulo";
    titulo.textContent = resumo.titulo;
    const hora = document.createElement("span");
    hora.className = "salva-hora";
    hora.textContent = resumo.hora;
    abrir.replaceChildren(titulo, hora);
    if (resumo.situacao) {
      const situacao = document.createElement("span");
      situacao.className = `salva-situacao ${resumo.situacao[1]}`;
      situacao.textContent = resumo.situacao[0];
      abrir.append(situacao);
    }
  }
  abrir.title = `${c.titulo} · ${quando(c.atualizada)}`;
  abrir.dataset.id = c.id;
  if (atual && atual.id === c.id) abrir.setAttribute("aria-current", "true");
  abrir.addEventListener("click", () => abrirSalva(c.id));
  const mais = document.createElement("button");
  mais.type = "button";
  mais.className = "salva-mais";
  mais.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false"><circle cx="6" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="18" cy="12" r="1.6"/></svg>';
  mais.setAttribute("aria-label", `Opções da conversa: ${c.titulo}`);
  mais.popoverTargetElement = menuConversa;
  mais.addEventListener("click", () => prepararMenu(c, mais));
  item.append(abrir, mais);
  return item;
}

// Menu "⋯" de uma conversa: Fixar (ela sobe para o grupo Fixadas), Renomear e Apagar
const menuConversa = document.getElementById("menu-conversa");
const LARGURA_MENU = 184, ALTURA_MENU = 156;  // as mesmas do CSS: o menu é posto antes de aparecer
let alvoDoMenu = null, botaoDoMenu = null;
// o navegador não escreve o aria-expanded no botão: escrevo eu, e o CSS deixa o ⋯ aceso com o menu aberto
menuConversa.addEventListener("toggle", (evento) => botaoDoMenu?.setAttribute("aria-expanded", String(evento.newState === "open")));
function prepararMenu(c, botao) {
  alvoDoMenu = c.id;
  botaoDoMenu = botao;
  menuConversa.querySelector('[data-acao="fixar"]').textContent = c.fixada ? "Desafixar" : "Fixar";
  const r = botao.getBoundingClientRect();
  const embaixo = r.bottom + 4 + ALTURA_MENU < innerHeight;  // perto do pé da tela, abre para cima
  menuConversa.style.left = `${Math.max(8, r.right - LARGURA_MENU)}px`;
  menuConversa.style.top = `${embaixo ? r.bottom + 4 : r.top - 4 - ALTURA_MENU}px`;
}

// Muda uma conversa salva; se for a aberta, muda a cópia em uso também (senão a próxima pergunta desfaz)
function mudarSalva(id, mudar) {
  const lista = lerSalvas();
  const salva = lista.find((s) => s.id === id);
  if (!salva) return;
  mudar(salva);
  if (atual && atual.id === id) mudar(atual);
  gravarSalvas(lista);
}

menuConversa.addEventListener("click", (evento) => {
  const acao = evento.target.closest("[data-acao]")?.dataset.acao;
  const c = lerSalvas().find((s) => s.id === alvoDoMenu);
  if (!acao || !c) return;
  menuConversa.hidePopover();
  if (acao === "fixar") {
    mudarSalva(c.id, (s) => { s.fixada = !s.fixada; });
    listaSalvas.querySelector(`[data-id="${c.id}"]`)?.focus();
  } else if (acao === "renomear") {
    renomear(c);
  } else if (confirm(`Apagar a conversa "${c.titulo}"? Não dá para desfazer.`)) {
    const apagouAberta = atual && atual.id === c.id;
    gravarSalvas(lerSalvas().filter((s) => s.id !== c.id));
    if (apagouAberta) novaConversa();
  }
});

// Renomear na própria linha: Enter (ou tocar fora) guarda, Esc desiste
function renomear(c) {
  const botao = listaSalvas.querySelector(`[data-id="${c.id}"]`);
  if (!botao) return;
  const nome = document.createElement("input");
  nome.className = "salva-renomear";
  nome.value = c.titulo;
  nome.maxLength = 80;
  nome.enterKeyHint = "done";
  nome.setAttribute("aria-label", "Novo nome da conversa");
  botao.replaceWith(nome);
  nome.focus();
  nome.select();
  let terminou = false;
  const terminar = (guardar, voltarFoco) => {
    if (terminou) return;
    terminou = true;
    const novo = nome.value.trim();
    if (guardar && novo && novo !== c.titulo) mudarSalva(c.id, (s) => { s.titulo = novo; s.renomeada = true; });
    else mostrarSalvas();
    if (voltarFoco) listaSalvas.querySelector(`[data-id="${c.id}"]`)?.focus();
  };
  nome.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter") terminar(true, true);
    if (evento.key === "Escape") { evento.stopPropagation(); terminar(false, true); }  // não fecha a gaveta
  });
  nome.addEventListener("blur", () => terminar(true, false));
}

// No celular a lista é uma gaveta: abre pelo botão do topo, fecha no fundo escuro, no × ou com Esc
function abrirLateral(abrir) {
  const estava = document.documentElement.classList.contains("lateral-aberta");
  document.documentElement.classList.toggle("lateral-aberta", abrir);
  botaoConversas.setAttribute("aria-expanded", String(abrir));
  if (abrir) (lateral.querySelector("[aria-current]") || lateral.querySelector("button")).focus();
  else if (estava && lateral.contains(document.activeElement)) botaoConversas.focus();
}
// No computador a lista fica aberta ao lado; o × a recolhe e o botão do topo a traz de volta
const telaLarga = matchMedia("(min-width: 960px)");
function recolherLateral(recolher) {
  document.documentElement.classList.toggle("lateral-recolhida", recolher);
  botaoConversas.setAttribute("aria-expanded", String(!recolher));
  (recolher ? botaoConversas : botaoNova).focus();
}
botaoConversas.addEventListener("click", () => telaLarga.matches ? recolherLateral(false) : abrirLateral(true));
document.getElementById("fechar-lateral").addEventListener("click",
  () => telaLarga.matches ? recolherLateral(true) : abrirLateral(false));
document.getElementById("fundo-lateral").addEventListener("click", () => abrirLateral(false));
document.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape" && document.documentElement.classList.contains("lateral-aberta")
      && !menuConversa.matches(":popover-open")) abrirLateral(false);  // com o menu "⋯" aberto, o Esc fecha só o menu
});
mostrarSalvas();

// Aparência, no pé da coluna: Claro ou Escuro, como no celular (18/12/2026). A escolha fica lembrada neste
// navegador e vale em todas as páginas (o chaves.js lê antes de desenhar cada uma). Cores: tema.css
for (const opcao of document.querySelectorAll('.tema input[name="tema"]')) {
  opcao.checked = (opcao.value === "claro") === (document.documentElement.dataset.tema === "claro");
  opcao.addEventListener("change", () => {
    // só a janela principal grava: as comparações lado a lado (iframes) não mudam a escolha
    try { if (window.top === window) localStorage.setItem("dust-tema", opcao.value); } catch { /* vale até fechar */ }
    const trocar = () => {
      if (opcao.value === "claro") document.documentElement.dataset.tema = "claro";
      else delete document.documentElement.dataset.tema;
      const barra = document.querySelector('meta[name="theme-color"]');
      if (barra) barra.content = getComputedStyle(document.documentElement).getPropertyValue("--fundo").trim();
    };
    // a tela inteira passa de um tema para o outro em 0,6 s; quem desliga as animações vê a troca na hora
    if (document.startViewTransition && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
      document.startViewTransition(trocar);
    } else trocar();
  });
}

// ?lateral=claude, na equipe: as 5 propostas aprovadas mais novas no alto da coluna; cada uma abre a sua página
if (lateralNova === "claude" && tela === "equipe") {
  fetch("/api/propostas").then((r) => r.ok ? r.json() : null).then((lista) => {
    if (!lista) return;  // sem login ou arquivo estragado: a coluna fica só com as conversas
    const secao = document.getElementById("lateral-propostas");
    const titulo = document.createElement("h2");
    titulo.className = "lateral-grupo";
    titulo.id = "titulo-propostas";
    titulo.textContent = "Propostas";
    const itens = document.createElement("ul");
    for (const p of lista) {
      const numero = `nº ${String(p.numero).padStart(4, "0")}`;
      const link = document.createElement("a");
      link.className = "proposta-link";
      link.href = `/proposta/${p.numero}`;
      link.title = `Proposta ${numero} · ${p.peca}`;
      for (const [classe, texto] of [["proposta-numero", numero], ["proposta-cliente", p.cliente || p.peca],
                                     ["proposta-valor", reais(p.total)]]) {
        const parte = document.createElement("span");
        parte.className = classe;
        parte.textContent = texto;  // o nome do cliente foi digitado por alguém: entra como texto, nunca como HTML
        link.append(parte);
      }
      const item = document.createElement("li");
      item.append(link);
      itens.append(item);
    }
    const todas = document.createElement("a");  // a coluna mostra 5; o arquivo inteiro fica em /propostas
    todas.className = "proposta-todas";
    todas.href = "/propostas";
    todas.textContent = "Ver todas";
    const ultima = document.createElement("li");
    ultima.append(todas);
    itens.append(ultima);
    const vazia = document.createElement("p");
    vazia.className = "lateral-vazia";
    vazia.textContent = "Quando a equipe aprova um orçamento, a proposta aparece aqui.";
    secao.replaceChildren(titulo, lista.length ? itens : vazia);
    secao.hidden = false;
  }).catch(() => {});
}

// Comparação da coluna (static/direcoes/lateral.html, ?abrir=lateral): a gaveta do celular já aberta, sem puxar o foco
if (new URLSearchParams(location.search).get("abrir") === "lateral") document.documentElement.classList.add("lateral-aberta");

// Comparação de letras (static/direcoes/letras.html, ?abrir=orcamento): abre a conversa mais nova
// que tem orçamento, do começo, sem puxar o foco para a caixa de escrever
if (new URLSearchParams(location.search).get("abrir") === "orcamento") {
  const salvas = lerSalvas();
  const alvo = salvas.find((c) => c.mensagens.some((m) => (m.orcamentos || []).length)) || salvas[0];
  if (alvo) {
    abrirSalva(alvo.id, false);
    conversa.scrollTop = 0;
  }
}
