/*
  Poeira da tela vazia da Dust (identidade "Raio de luz"): a poeira no raio de sol que entra
  pela janela do galpão. Só aparece com a tela vazia (data-estado="inicio"); na conversa para
  de desenhar, para não atrapalhar o trabalho nem gastar bateria.
  Quem desliga as animações no aparelho vê a poeira parada.
*/
(function () {
  const raiz = document.documentElement;
  const canvas = document.getElementById("poeira");
  if (!canvas || !canvas.getContext) return;

  const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ctx = canvas.getContext("2d");
  // as cores vêm do tema (tema.css): no claro, o pó é dourado e mais fraco e a luz vira uma faixa dourada
  let COR, LUZ, FORCA_LUZ, FORCA;
  function lerCores() {
    const ler = (nome) => getComputedStyle(raiz).getPropertyValue(nome).trim();
    COR = ler("--poeira") || "200, 214, 230";
    LUZ = ler("--luz") || COR;
    FORCA_LUZ = parseFloat(ler("--luz-forca")) || 0.075;
    FORCA = parseFloat(ler("--poeira-forca")) || 1;
  }
  lerCores();
  const RAIO = { dx: 1, dy: 1.5, inicioX: 0.12 }; // direção do raio (de cima à esquerda para baixo)
  let largura, altura, meio, particulas = [];
  let rodando = false;

  function medir() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    largura = innerWidth;
    altura = innerHeight;
    meio = Math.min(largura, altura) * 0.32;  // meia largura do raio
    canvas.width = largura * dpr;
    canvas.height = altura * dpr;
    canvas.style.width = `${largura}px`;
    canvas.style.height = `${altura}px`;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const quantidade = Math.round(Math.min(130, Math.max(70, (largura * altura) / 8000)));
    particulas = Array.from({ length: quantidade }, () => ({
      x: Math.random() * largura,
      y: Math.random() * altura,
      r: 0.5 + Math.random() * Math.random() * 1.8,  // a maioria bem pequena
      a: 0.35 + Math.random() * 0.6,
      vx: (Math.random() - 0.5) * 0.12,
      vy: (Math.random() - 0.45) * 0.08,
      fase: Math.random() * Math.PI * 2,
    }));
  }

  // quanto de luz há num ponto: 1 no meio do raio, quase nada fora dele
  function luz(x, y) {
    const distancia = Math.abs((x - largura * RAIO.inicioX) * RAIO.dy - y * RAIO.dx) / Math.hypot(RAIO.dx, RAIO.dy);
    return 0.1 + 0.9 * Math.max(0, 1 - distancia / meio) ** 1.5;
  }

  function desenharRaio() {
    ctx.save();
    ctx.translate(largura * RAIO.inicioX, 0);
    ctx.rotate(Math.atan2(RAIO.dy, RAIO.dx));
    const grad = ctx.createLinearGradient(0, -meio, 0, meio);
    grad.addColorStop(0, `rgba(${LUZ}, 0)`);
    grad.addColorStop(0.5, `rgba(${LUZ}, ${FORCA_LUZ})`);
    grad.addColorStop(1, `rgba(${LUZ}, 0)`);
    ctx.fillStyle = grad;
    ctx.fillRect(-100, -meio, Math.hypot(largura, altura) * 1.5, meio * 2);
    ctx.restore();
  }

  let antes = 0;
  function quadro(agora) {
    if (raiz.dataset.estado !== "inicio") { rodando = false; return; }  // conversa: para
    const passo = antes ? Math.min(50, agora - antes) / 16.7 : 1;  // 1 = um quadro a 60 por segundo
    antes = agora;
    ctx.clearRect(0, 0, largura, altura);
    desenharRaio();
    for (const p of particulas) {
      if (!parado) {
        p.fase += 0.008 * passo;
        p.x += (p.vx + Math.sin(p.fase) * 0.05) * passo;
        p.y += p.vy * passo;
        if (p.x < -4) p.x = largura + 4;
        if (p.x > largura + 4) p.x = -4;
        if (p.y < -4) p.y = altura + 4;
        if (p.y > altura + 4) p.y = -4;
      }
      const alfa = p.a * luz(p.x, p.y) * FORCA;
      if (alfa < 0.01) continue;
      ctx.fillStyle = `rgba(${COR}, ${alfa.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }
    if (parado) { rodando = false; return; }
    requestAnimationFrame(quadro);
  }

  function ligar() {
    if (rodando || raiz.dataset.estado !== "inicio") return;
    rodando = true;
    antes = 0;
    requestAnimationFrame(quadro);
  }

  medir();
  // girou o celular: mede de novo; parada, desenha uma vez (andando, o próximo quadro já usa a medida nova)
  addEventListener("resize", () => { medir(); if (parado) ligar(); });
  // "Nova conversa" volta para a tela vazia: a poeira volta junto
  new MutationObserver(ligar).observe(raiz, { attributes: true, attributeFilter: ["data-estado"] });
  // trocou o tema (Claro | Escuro): o próximo quadro já sai na cor nova; parada, desenha de novo
  new MutationObserver(() => { lerCores(); if (parado) ligar(); })
    .observe(raiz, { attributes: true, attributeFilter: ["data-tema", "data-claro"] });
  ligar();
})();
