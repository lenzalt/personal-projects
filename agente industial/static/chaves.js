/*
  Rodada 4 (14/12/2026): opções para escolher, guardadas atrás de uma chave no endereço.
  ?visual=chave   coluna com mais informação, botões novos e a troca Cliente/Equipe como uma chave no topo
  ?visual=coluna  o mesmo, com a troca dentro da coluna da esquerda
  ?letra=placa | documento | ajuste   letras das respostas (comparação lado a lado: /static/direcoes/letras.html)
  ?troca=seletor | botao | antes   o botão Cliente | Equipe (rodada 5, 15/12). Sem chave fica o escolhido,
                                   o "linha"; "antes" volta ao de antes. Comparação: /static/direcoes/troca.html
  ?lateral=chatgpt | bancada | antes   a coluna da esquerda (rodada 6, 15/12). Sem chave fica a escolhida,
                                       a "claude"; "antes" volta à de antes. Comparação: /static/direcoes/lateral.html
  ?mais=cheio   o + da conversa nova com o âmbar cheio do começo (16/12 ficou o âmbar fraquinho)
  ?preco=nota | cinza | hoje   o preço final do orçamento (rodada 7, 17/12). Sem chave fica o escolhido,
                               o "menor"; "hoje" volta ao número grande de antes. Comparação: /static/direcoes/precos.html
  ?rodada4=antes   as peças da rodada 4 que ele escolheu em 18/12 (as partes do preço, a memória recolhida,
                   o Aprovar cheio e o Voltar redondo) ficam ligadas sem chave; "antes" volta ao de antes.
                   Comparação: /static/direcoes/rodada4.html
  ?visual=hoje e ?letra=hoje voltam ao de hoje. A escolha fica lembrada neste navegador.
  Carrega no <head>, antes de desenhar a página: o chat, a página da empresa e a de entrar usam.
*/
(function () {
  // O botão Cliente | Equipe e a coluna da esquerda escolhidos em 15/12/2026: valem mesmo se o resto falhar
  document.documentElement.dataset.troca = "linha";
  document.documentElement.dataset.lateral = "claude";
  document.documentElement.dataset.preco = "menor";  // o preço menor, sem serifa, escolhido em 17/12/2026
  document.documentElement.dataset.rodada4 = "sim";  // as peças da rodada 4, escolhidas em 18/12/2026
  try {
    const p = new URLSearchParams(location.search), raiz = document.documentElement;
    const escolha = (chave, opcoes) => {
      // só a janela principal grava: as comparações lado a lado (iframes) não mudam a escolha
      if (p.has(chave) && window.top === window) localStorage.setItem(`dust-${chave}`, p.get(chave));
      const valor = p.get(chave) || localStorage.getItem(`dust-${chave}`);
      if (opcoes.includes(valor)) raiz.dataset[chave] = valor;
    };
    escolha("visual", ["chave", "coluna"]);
    escolha("letra", ["placa", "documento", "ajuste"]);
    escolha("troca", ["linha", "seletor", "botao", "antes"]);
    escolha("lateral", ["chatgpt", "claude", "bancada", "antes"]);
    escolha("mais", ["cheio"]);  // o + da conversa nova: sem chave, o âmbar fraquinho (16/12)
    escolha("preco", ["menor", "nota", "cinza", "hoje"]);  // o preço final do orçamento (rodada 7, 17/12)
    escolha("rodada4", ["sim", "antes"]);
    // "antes": sem desenho novo, ficam as abas (ou a chave de ontem, com ?visual=) e a coluna de antes
    if (raiz.dataset.troca === "antes") delete raiz.dataset.troca;
    if (raiz.dataset.lateral === "antes") delete raiz.dataset.lateral;
    if (raiz.dataset.preco === "hoje") delete raiz.dataset.preco;
    if (raiz.dataset.rodada4 === "antes") delete raiz.dataset.rodada4;

    const fontes = {
      placa: "family=Overpass:wght@400;500;600&family=Overpass+Mono:wght@400;500",
      documento: "family=Courier+Prime:wght@400;700",
      ajuste: "family=Chivo+Mono:wght@400;500",
    };
    if (raiz.dataset.letra) {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = `https://fonts.googleapis.com/css2?${fontes[raiz.dataset.letra]}&display=swap`;
      document.head.append(link);
    }
    // Troca de página sem piscar: a tela nova aparece por cima da antiga e a chave desliza
    // (navegadores com View Transitions; nos outros, a página troca como antes).
    if (raiz.dataset.visual && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
      const estilo = document.createElement("style");
      estilo.textContent = "@view-transition { navigation: auto; }";
      document.head.append(estilo);
    }
  } catch (erro) { /* navegador sem localStorage: fica o visual de hoje */ }
})();
