/*
  Dust AI: comportamento da tela de chat.

  Como funciona:
  - A conversa fica guardada na lista `historico`, aqui no navegador.
  - A cada mensagem, mandamos o histórico INTEIRO para o servidor (/api/chat),
    porque a IA não guarda memória sozinha.
  - A resposta volta e é mostrada na tela. Se houve conta, a memória de cálculo
    (escrita pela calculadora, não pela IA) aparece num bloco separado.
  (Salvar conversas para abrir depois é uma etapa futura.)
*/

const conversa = document.getElementById("conversa");
const boasVindas = document.getElementById("boas-vindas");
const formulario = document.getElementById("formulario");
const campo = document.getElementById("campo-mensagem");
const botaoEnviar = document.getElementById("botao-enviar");
const botaoNova = document.getElementById("nova-conversa");
const seloMotor = document.getElementById("selo-motor");
const botaoAnexar = document.getElementById("botao-anexar");
const campoArquivo = document.getElementById("campo-arquivo");
const areaPendentes = document.getElementById("anexos-pendentes");
const listaPendentes = document.getElementById("anexos-lista");

const MAXIMO_ANEXOS = 3;                 // por conversa (o servidor confere de novo)
const TAMANHO_MAXIMO_PDF = 5 * 1024 * 1024;
const LADO_MAXIMO_FOTO = 2000;           // px: leve para mandar no 4G, legível para ler cotas
let pendentes = [];                      // arquivos escolhidos e ainda não enviados: { nome, tipo, dados }

// Tela da equipe (/equipe) ou do cliente (qualquer outro endereço)
const tela = location.pathname.startsWith("/equipe") ? "equipe" : "cliente";
if (tela === "equipe") {
  document.body.classList.add("tela-equipe");
  document.querySelector(".marca-sub").textContent = "Equipe da oficina";
  document.title = "Dust AI · Equipe";
}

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
  })
  .catch(() => {});

function adicionarBalao(texto, tipo) {
  boasVindas.hidden = true;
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

// Bloco "Memória de cálculo" dentro do balão (textContent: nada de código injetado)
function adicionarMemoria(balao, calculo) {
  const bloco = document.createElement("section");
  bloco.className = "memoria-calculo";
  bloco.setAttribute("aria-label", "Memória de cálculo");
  const titulo = document.createElement("p");
  titulo.className = "memoria-titulo";
  titulo.textContent = "Memória de cálculo · feita pela calculadora";
  const conta = document.createElement("pre");
  conta.textContent = juntarReais(calculo);
  bloco.append(titulo, conta);
  balao.appendChild(bloco);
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

// Arquivos dentro do balão da pessoa: a foto aparece, o PDF vira uma etiqueta com o nome
function mostrarAnexosNoBalao(balao, anexos) {
  const area = document.createElement("div");
  area.className = "anexos-balao";
  anexos.forEach((anexo) => {
    if (anexo.tipo.startsWith("image/")) {
      const imagem = document.createElement("img");
      imagem.src = `data:${anexo.tipo};base64,${anexo.dados}`;
      imagem.alt = `Arquivo enviado: ${anexo.nome}`;
      area.append(imagem);
    } else {
      const etiqueta = document.createElement("span");
      etiqueta.className = "anexo-pdf";
      etiqueta.textContent = `PDF · ${anexo.nome}`;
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

function ajustarAltura() {
  campo.style.height = "auto";
  const borda = campo.offsetHeight - campo.clientHeight; // a borda também conta na altura
  campo.style.height = `${campo.scrollHeight + borda}px`;
  // Passou da altura máxima (40% da tela)? Aí sim mostra a barra de rolagem.
  campo.style.overflowY = campo.scrollHeight > campo.clientHeight + 1 ? "auto" : "hidden";
}

async function enviar(texto, anexos) {
  esperando = true;
  botaoEnviar.disabled = true;

  historico.push({ papel: "usuario", texto, anexos });
  const balao = adicionarBalao(texto, "usuario");
  if (anexos.length) mostrarAnexosNoBalao(balao, anexos);
  const aguarde = adicionarBalao("Dust AI está escrevendo…", "assistente");
  aguarde.classList.add("digitando");

  try {
    const resposta = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ historico, tela }),
    });
    if (resposta.status === 422 && anexos.length) {
      throw new Error("Não consegui aceitar o arquivo. Mande foto (JPG, PNG) ou PDF de até 5 MB, no máximo 3 por conversa.");
    }
    if (!resposta.ok) throw new Error(`Servidor respondeu ${resposta.status}`);

    const dados = await resposta.json();
    const calculos = dados.calculos || [];
    // A IA precisa "lembrar" da conta na próxima mensagem: a memória vai junto no histórico.
    const textoHistorico = [dados.resposta, ...calculos.map((c) => `Memória de cálculo (calculadora):\n${c}`)]
      .join("\n\n");
    historico.push({ papel: "assistente", texto: textoHistorico });
    aguarde.classList.remove("digitando");
    aguarde.innerHTML = formatarResposta(dados.resposta); // seguro: o texto foi escapado antes
    calculos.forEach((calculo) => adicionarMemoria(aguarde, calculo));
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
  if ((!texto && !pendentes.length) || esperando) return;
  const anexos = pendentes;
  pendentes = [];
  mostrarPendentes();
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

botaoNova.addEventListener("click", () => {
  if (esperando) return;
  historico = [];
  pendentes = [];
  mostrarPendentes();
  conversa.querySelectorAll(".mensagem").forEach((el) => el.remove());
  boasVindas.hidden = false;
  campo.value = "";
  ajustarAltura();
  campo.focus();
});
