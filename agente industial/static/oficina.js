/*
  Dust AI: tela Minha empresa.
  Lê o cadastro em /api/oficina, mostra num formulário e grava com PUT /api/oficina.
  Quem confere os números de verdade é o servidor; aqui o navegador só ajuda a não errar.
*/

const formulario = document.getElementById("formulario");
const listaMaquinas = document.getElementById("lista-maquinas");
const listaMateriais = document.getElementById("lista-materiais");
const situacao = document.getElementById("situacao");
const CAMPOS_GERAIS = ["nome", "regime_tributario", "impostos_percentual", "margem_percentual",
                       "perda_percentual", "validade_proposta_dias"];
let alterado = false;

function criarLinha(lista, chave, item, rotuloValor, campoValor, extra = {}) {
  const li = document.createElement("li");
  li.dataset.chave = chave;
  Object.assign(li.dataset, extra);  // ex.: a densidade do material, que a tela não mostra

  const nome = document.createElement("input");
  nome.name = "item_nome";  // "nome" sozinho é o nome da empresa
  nome.required = true;
  nome.maxLength = 100;
  nome.value = item.nome;
  nome.placeholder = "Ex.: Retífica cilíndrica";
  nome.setAttribute("aria-label", "Nome");

  const valor = document.createElement("input");
  valor.name = "item_valor";
  valor.type = "number";
  valor.inputMode = "decimal";
  valor.min = "0";
  valor.step = "0.01";
  valor.required = true;
  valor.value = item[campoValor] ?? "";

  const rotulo = document.createElement("label");
  rotulo.className = "valor";
  rotulo.append(rotuloValor, valor);

  const tirar = document.createElement("button");
  tirar.type = "button";
  tirar.className = "botao-tirar";
  tirar.textContent = "×";
  tirar.addEventListener("click", () => {
    li.remove();
    marcarAlterado();
  });

  const atualizarNomes = () => {
    valor.setAttribute("aria-label", `${rotuloValor} de ${nome.value || "item novo"}`);
    tirar.setAttribute("aria-label", `Tirar ${nome.value || "item novo"}`);
  };
  nome.addEventListener("input", atualizarNomes);
  atualizarNomes();

  li.append(nome, rotulo, tirar);
  lista.append(li);
  return nome;
}

// "Retífica cilíndrica" -> "retifica_cilindrica": é o nome que a IA usa para a máquina
function chaveDe(nome, usadas) {
  const base = nome.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 36) || "maquina";
  let chave = base;
  for (let n = 2; usadas.has(chave); n++) chave = `${base}_${n}`;
  usadas.add(chave);
  return chave;
}

function lerLista(lista, campoValor, montar) {
  const usadas = new Set([...lista.children].map((li) => li.dataset.chave).filter(Boolean));
  const resultado = {};
  for (const li of lista.children) {
    const nome = li.querySelector("[name=item_nome]").value.trim();
    const valor = Number(li.querySelector("[name=item_valor]").value);
    const chave = li.dataset.chave || chaveDe(nome, usadas);
    resultado[chave] = montar({ nome, [campoValor]: valor }, li);
  }
  return resultado;
}

function marcarAlterado() {
  alterado = true;
  situacao.textContent = "Alterações não salvas.";
  situacao.className = "";
}

function mostrar(oficina) {
  formulario.elements.ficticio.checked = oficina.ficticio;
  document.getElementById("caixa-ficticio").hidden = !oficina.ficticio;
  for (const campo of CAMPOS_GERAIS) formulario.elements[campo].value = oficina[campo];
  listaMaquinas.replaceChildren();
  listaMateriais.replaceChildren();
  for (const [chave, m] of Object.entries(oficina.maquinas)) {
    criarLinha(listaMaquinas, chave, m, "R$/h", "valor_hora");
  }
  for (const [chave, m] of Object.entries(oficina.materiais)) {
    criarLinha(listaMateriais, chave, m, "R$/kg", "preco_kg", { densidade: m.densidade });
  }
}

// O servidor responde 422 com a lista do que está errado; mostra a explicação dele em português
function mensagemDeErro(dados) {
  if (typeof dados?.detail === "string") return dados.detail;  // explicação pronta do servidor
  const erros = Array.isArray(dados?.detail) ? dados.detail : [];
  const nossas = erros.map((e) => e.msg || "").filter((m) => m.startsWith("Value error, "))
    .map((m) => m.replace("Value error, ", ""));
  return nossas[0] || "Algum valor está fora do permitido. Confira os campos e salve de novo.";
}

fetch("/api/oficina")
  .then((r) => (r.ok ? r.json() : Promise.reject(r)))
  .then((dados) => {
    mostrar(dados.oficina);
    formulario.hidden = false;
  })
  .catch(() => {
    const erro = document.getElementById("erro-carregar");
    erro.textContent = "Não consegui ler os valores da empresa. Confira se o servidor da Dust está ligado e recarregue a página.";
    erro.hidden = false;
  });

document.getElementById("adicionar-maquina").addEventListener("click", () => {
  criarLinha(listaMaquinas, "", { nome: "" }, "R$/h", "valor_hora").focus();
  marcarAlterado();
});

formulario.addEventListener("input", marcarAlterado);
window.addEventListener("beforeunload", (evento) => {
  if (alterado) evento.preventDefault();  // pergunta antes de sair sem salvar
});

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();  // o navegador já conferiu os campos obrigatórios e os limites
  const f = formulario.elements;
  const oficina = {
    ficticio: f.ficticio.checked,
    nome: f.nome.value.trim(),
    regime_tributario: f.regime_tributario.value.trim(),
    impostos_percentual: Number(f.impostos_percentual.value),
    margem_percentual: Number(f.margem_percentual.value),
    perda_percentual: Number(f.perda_percentual.value),
    validade_proposta_dias: Number(f.validade_proposta_dias.value),
    maquinas: lerLista(listaMaquinas, "valor_hora", (m) => m),
    materiais: lerLista(listaMateriais, "preco_kg", (m, li) => ({ ...m, densidade: li.dataset.densidade })),
  };
  situacao.textContent = "Salvando…";
  situacao.className = "";
  try {
    const resposta = await fetch("/api/oficina", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(oficina),
    });
    const dados = await resposta.json().catch(() => null);
    if (resposta.status === 401) {  // não recarrega a página: os valores digitados ficam na tela
      situacao.innerHTML = 'A sessão da equipe acabou. <a href="/entrar?volta=/empresa" target="_blank">Entre de novo</a> (abre outra aba) e clique em "Salvar".';
      situacao.className = "erro";
      return;
    }
    if (!resposta.ok) {
      situacao.textContent = mensagemDeErro(dados);
      situacao.className = "erro";
      return;
    }
    // recarrega do servidor: as máquinas novas ganham a chave que ficou gravada
    const atual = await (await fetch("/api/oficina")).json();
    mostrar(atual.oficina);
    alterado = false;
    situacao.textContent = "Salvo. Os próximos orçamentos já usam estes valores.";
    situacao.className = "ok";
  } catch {
    situacao.textContent = "Não consegui falar com o servidor da Dust. Confira se ele está ligado e clique em \"Salvar\" de novo.";
    situacao.className = "erro";
  }
});
