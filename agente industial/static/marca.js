/*
  Logo da Dust: desde 09/12/2026 o "Dust" do topo é a palavra limpa, só texto (escolha do Fernando:
  o t esfarelando, com 21 px de altura, parecia defeito na tela). Este arquivo desenha:
  - o ícone da aba: o D limpo num quadrado grafite;
  - ideias guardadas, só com a chave no endereço:
    ?logo=desfazendo  o t do topo esfarelando em poeira (e o D da aba também);
    ?logo=grande      o "Dust" grande que vira poeira e volta na tela vazia (<canvas class="marca-dust">),
                      parado para quem desliga animações.
    (?logo=graos e ?logo=simbolo são só CSS, em estilo.css.)
  Tudo feito no código, sem imagem gerada por IA. A poeira é sempre a mesma (sorteio com semente fixa).
  Pequeno, só a pontinha do t esfarela: mais que isso, pareceria "Dus".
*/
(function () {
  const raiz = document.documentElement;
  const cor = (nome, reserva) => getComputedStyle(raiz).getPropertyValue(nome).trim() || reserva;

  // números "aleatórios" sempre iguais: o logo não muda cada vez que a página abre
  function sorteio(semente) {
    return () => ((semente = (semente * 16807) % 2147483647) - 1) / 2147483646;
  }

  // Desenha `texto` no canvas com o fim esfarelando. Devolve o canvas.
  function desenhar(canvas, texto, tamanho, { inicio = 0.84, fundo = null, margem = 0, espacoPoeira = 0.45, esfarelar = tamanho >= 30 || texto.length === 1 } = {}) {
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    const ctx = canvas.getContext("2d");
    const fonte = `500 ${tamanho}px Newsreader, Georgia, serif`;
    ctx.font = fonte;
    const larguraTexto = ctx.measureText(texto).width;
    const folga = tamanho * espacoPoeira;  // espaço para a poeira subir
    let w = Math.ceil(larguraTexto + folga + margem * 2);
    let h = Math.ceil(tamanho * 1.25 + folga * 0.6 + margem * 2);
    if (fundo) w = h = Math.max(w, h);  // ícone da aba: quadrado, senão a aba o mostra fino
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    if (!fundo) {
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      canvas.style.setProperty("--folga", `${folga}px`);  // o CSS usa para centralizar a palavra, não a poeira
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (fundo) {
      ctx.fillStyle = fundo;
      ctx.beginPath(); ctx.roundRect(0, 0, w, h, Math.min(w, h) * 0.22); ctx.fill();
    }
    const x0Texto = fundo ? (w - larguraTexto - folga) / 2 : margem, base = margem + folga * 0.6 + tamanho * 0.95;

    // rascunho só com a palavra, para saber onde há tinta
    const rascunho = document.createElement("canvas");
    rascunho.width = canvas.width;
    rascunho.height = canvas.height;
    const r = rascunho.getContext("2d");
    r.setTransform(dpr, 0, 0, dpr, 0, 0);
    r.font = fonte;
    r.fillText(texto, x0Texto, base);
    const tinta = r.getImageData(0, 0, rascunho.width, rascunho.height).data;

    // a palavra; depois o fim perde pedacinhos e alguns viram grãos soltos
    const camada = document.createElement("canvas");
    camada.width = canvas.width;
    camada.height = canvas.height;
    const c = camada.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.font = fonte;
    c.fillStyle = fundo ? "#ede6db" : cor("--texto", "#ede6db");  // o ícone da aba é sempre creme no grafite, nos dois temas
    c.fillText(texto, x0Texto, base);
    const graos = [];
    if (esfarelar) {
      const x0 = x0Texto + larguraTexto * inicio;
      const fim = x0Texto + larguraTexto;
      const aleatorio = sorteio(7 + Math.round(tamanho));
      const passo = Math.max(0.8, tamanho / 70);
      const comGraos = texto.length > 1;  // no ícone, grão solto viraria borrão
      c.globalCompositeOperation = "destination-out";
      for (let y = 0; y < h; y += passo) {
        for (let x = x0; x < w; x += passo) {
          const i = (Math.round(y * dpr) * rascunho.width + Math.round(x * dpr)) * 4 + 3;
          if (tinta[i] < 128) continue;
          const t = Math.min(1, (x - x0) / (fim - x0));         // 0 no começo do t, 1 na ponta
          if (aleatorio() > Math.pow(t, 1.8) * 0.9) continue;  // o t fica legível: só a ponta esfarela
          c.beginPath(); c.arc(x, y, passo * 0.75, 0, Math.PI * 2); c.fill();
          if (comGraos && aleatorio() < 0.45) graos.push([x, y, t, aleatorio(), aleatorio(), aleatorio(), aleatorio()]);
        }
      }
      c.globalCompositeOperation = "source-over";
      const rgb = cor("--poeira", "236, 214, 178");
      for (const [x, y, t, a1, a2, a3, a4] of graos) {
        const voo = t * t * (0.3 + a1 * 0.7);
        const gx = x + voo * folga * 0.9;
        const gy = y - voo * folga * 1.2 - a2 * 4 * t;
        const raio = Math.max(0.6, (tamanho / 120) * (1.3 - voo * 0.8) * (0.5 + a3));
        c.fillStyle = `rgba(${rgb}, ${(0.95 - voo * 0.55 - a4 * 0.1).toFixed(2)})`;
        c.beginPath(); c.arc(gx, gy, raio, 0, Math.PI * 2); c.fill();
      }
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.drawImage(camada, 0, 0);
    return canvas;
  }

  // Logo grande animado, em ciclo: a palavra aparece inteira, se desfaz da direita para a esquerda
  // (t, s, u, D) e cada pedacinho vira um grão que voa para cima e some; a tela fica um instante
  // sem a palavra, ela volta devagar e o ciclo recomeça. Para quando a tela vazia some.
  function animar(canvas, texto, tamanho) {
    const dpr = Math.min(window.devicePixelRatio || 1, 3);
    const ctx = canvas.getContext("2d");
    const fonte = `500 ${tamanho}px Newsreader, Georgia, serif`;
    ctx.font = fonte;
    const larguraTexto = ctx.measureText(texto).width;
    const folga = tamanho * 1.1;  // espaço para os grãos voarem
    const w = Math.ceil(larguraTexto + folga), h = Math.ceil(tamanho * 1.25 + folga * 0.6);
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;
    canvas.style.setProperty("--folga", `${folga}px`);
    const base = folga * 0.6 + tamanho * 0.95;
    const escala = tamanho / 56;

    // a palavra numa camada própria: os pedacinhos são apagados dela aos poucos
    const palavra = document.createElement("canvas");
    palavra.width = canvas.width;
    palavra.height = canvas.height;
    const p = palavra.getContext("2d");
    p.setTransform(dpr, 0, 0, dpr, 0, 0);
    p.font = fonte;
    const corTexto = cor("--texto", "#ede6db");
    const escrever = () => {
      p.clearRect(0, 0, w, h);
      p.fillStyle = corTexto;
      p.fillText(texto, 0, base);
    };
    escrever();
    const tinta = p.getImageData(0, 0, palavra.width, palavra.height).data;

    // cada pedacinho da palavra, na ordem em que cai: da direita para a esquerda, com um pouco de acaso
    const aleatorio = sorteio(7 + Math.round(tamanho));
    const passo = Math.max(0.8, tamanho / 70);
    const pedacos = [];
    for (let y = 0; y < h; y += passo) {
      for (let x = 0; x < w; x += passo) {
        const i = (Math.round(y * dpr) * palavra.width + Math.round(x * dpr)) * 4 + 3;
        if (tinta[i] < 20) continue;
        const t = Math.min(1, x / larguraTexto);  // 0 no D, 1 na ponta do t
        pedacos.push({ x, y, ordem: (1 - t) * 0.8 + aleatorio() * 0.2, solta: aleatorio() < 0.3 });
      }
    }
    pedacos.sort((a, b) => a.ordem - b.ordem);

    const rgb = cor("--poeira", "236, 214, 178");
    const graos = [];
    const soltar = (x, y) => graos.push({
      x, y,
      vx: (0.18 + Math.random() * 0.5) * escala,
      vy: -(0.15 + Math.random() * 0.45) * escala,
      r: Math.max(0.45, escala * (0.5 + Math.random() * 0.75)),
      a: 0.7 + Math.random() * 0.3,
      fase: Math.random() * Math.PI * 2,
      idade: 0,
      vida: 110 + Math.random() * 130,  // em quadros (60 por segundo): 1,8 a 4 s
    });

    // ms: inteira (a primeira vez é curta), se desfazendo, vazio, voltando
    const PRIMEIRA = 900, INTEIRA = 4500, DESFAZ = 2800, VAZIO = 1400, VOLTA = 1200;
    const suave = (x) => 1 - Math.pow(1 - x, 3);  // power3
    let comeco = null, espera = PRIMEIRA, aplicados = 0, antes = 0, rodando = false;

    function recomecar(agora, pausa) {
      comeco = agora; espera = pausa; aplicados = 0;
      escrever();
    }

    function quadro(agora) {
      if (raiz.dataset.estado === "conversa") { rodando = false; return; }  // logo escondido: para
      if (comeco === null) recomecar(agora, PRIMEIRA);
      const dt = antes ? Math.min(50, agora - antes) / 16.7 : 1;
      antes = agora;
      const tempo = agora - comeco;

      // 1) se desfaz: apaga os pedacinhos que já caíram e solta alguns como grãos
      const progresso = suave(Math.min(1, Math.max(0, (tempo - espera) / DESFAZ)));
      p.save();
      p.globalCompositeOperation = "destination-out";
      while (aplicados < pedacos.length && pedacos[aplicados].ordem <= progresso) {
        const b = pedacos[aplicados++];
        p.fillRect(b.x - passo, b.y - passo, passo * 2, passo * 2);  // o dobro do passo: os pedaços se sobrepõem e nada fica meio apagado
        if (b.solta) soltar(b.x, b.y);
      }
      p.restore();
      if (progresso >= 1) p.clearRect(0, 0, w, h);  // tira o contorno fino que sobra

      // 2) depois do vazio a palavra volta devagar; quando volta inteira, o ciclo recomeça
      const voltaInicio = espera + DESFAZ + VAZIO;
      let alfaPalavra = 1;
      if (tempo >= voltaInicio) {
        if (tempo >= voltaInicio + VOLTA) recomecar(agora, INTEIRA);
        else { escrever(); alfaPalavra = suave((tempo - voltaInicio) / VOLTA); }
      }

      // 3) desenha a palavra e os grãos voando
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.globalAlpha = alfaPalavra;
      ctx.drawImage(palavra, 0, 0);
      ctx.globalAlpha = 1;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      for (let n = graos.length - 1; n >= 0; n--) {
        const g = graos[n];
        g.idade += dt;
        if (g.idade >= g.vida) { graos.splice(n, 1); continue; }
        g.fase += 0.05 * dt;
        g.x += (g.vx + Math.sin(g.fase) * 0.06 * escala) * dt;
        g.y += g.vy * dt;
        g.vy -= 0.002 * escala * dt;  // sobe um pouco mais rápido com o tempo, como pó no ar quente
        const vida = g.idade / g.vida;
        const alfa = g.a * Math.min(1, g.idade / 12) * Math.pow(1 - vida, 1.3);
        ctx.fillStyle = `rgba(${rgb}, ${alfa.toFixed(3)})`;
        ctx.beginPath(); ctx.arc(g.x, g.y, g.r * (1 - vida * 0.4), 0, Math.PI * 2); ctx.fill();
      }
      requestAnimationFrame(quadro);
    }

    function ligar() {
      if (rodando || raiz.dataset.estado === "conversa") return;
      rodando = true;
      antes = 0;
      comeco = null;  // volta da conversa com a palavra inteira
      graos.length = 0;
      requestAnimationFrame(quadro);
    }
    // "Nova conversa" volta para a tela vazia: o ciclo recomeça
    new MutationObserver(ligar).observe(raiz, { attributes: true, attributeFilter: ["data-estado"] });
    ligar();
  }

  const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;

  function desenharTudo() {
    // emblema do topo: o texto continua para leitores de tela; o desenho entra no lugar dele
    document.querySelectorAll(".marca-nome").forEach((nome) => {
      if (raiz.dataset.logo !== "desfazendo") return;  // padrão: a palavra limpa, só texto
      const tamanho = parseFloat(getComputedStyle(nome).fontSize);
      const desenho = desenhar(document.createElement("canvas"), nome.textContent.trim(), tamanho,
        { inicio: 0.8, espacoPoeira: 0.5, esfarelar: true });
      desenho.setAttribute("role", "img");
      desenho.setAttribute("aria-label", nome.textContent.trim());
      nome.replaceChildren(desenho);
    });
    document.querySelectorAll("canvas.marca-dust").forEach((canvas) => {
      if (getComputedStyle(canvas).display === "none") return;  // ideia guardada: só desenha com ?logo=grande
      const texto = canvas.dataset.texto || "Dust", tamanho = Number(canvas.dataset.tamanho || 64);
      if (parado) desenhar(canvas, texto, tamanho);  // quem desliga as animações vê o logo parado
      else animar(canvas, texto, tamanho);
    });
    // ícone da aba: o D num quadrado grafite (esfarelando só com ?logo=desfazendo)
    const esfarelar = raiz.dataset.logo === "desfazendo";
    const icone = desenhar(document.createElement("canvas"), "D", 40,
      { inicio: 0.45, fundo: "#17191c", margem: 5, espacoPoeira: esfarelar ? 0.1 : 0, esfarelar });
    let link = document.querySelector('link[rel="icon"]');
    if (!link) { link = document.createElement("link"); link.rel = "icon"; document.head.append(link); }
    link.href = icone.toDataURL("image/png");
  }

  // espera a letra chegar; se ela não vier, desenha com a letra de reserva
  const pronta = document.fonts && document.fonts.load ? document.fonts.load("500 64px Newsreader") : Promise.resolve();
  pronta.then(desenharTudo, desenharTudo);
})();
