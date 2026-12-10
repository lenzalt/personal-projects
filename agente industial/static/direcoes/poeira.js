/*
  Poeira da tela vazia (direções G e H).
  G: partículas flutuando, mais visíveis dentro de um raio de luz na diagonal.
  H: partículas flutuando que assentam quando a pessoa toca na caixa de escrever.
  Quem desliga as animações vê a poeira parada. Fica de fora na conversa: não atrapalha o trabalho.
*/
(function () {
  const raiz = document.documentElement;
  const modo = raiz.dataset.direcao;
  const canvas = document.getElementById("poeira");
  if (!canvas || !["g", "h"].includes(modo) || raiz.dataset.tela !== "inicio") return;

  const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ctx = canvas.getContext("2d");
  const cor = getComputedStyle(raiz).getPropertyValue("--poeira").trim() || "200, 214, 230";
  const RAIO = { dx: 1, dy: 1.5, inicioX: 0.12 }; // direção do raio de luz (de cima à esquerda para baixo)
  let largura, altura, particulas = [];

  function medir() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    largura = innerWidth;
    altura = innerHeight;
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
    if (modo !== "g") return 0.55;
    const n = Math.hypot(RAIO.dx, RAIO.dy);
    const distancia = Math.abs((x - largura * RAIO.inicioX) * RAIO.dy - y * RAIO.dx) / n;
    const meio = Math.min(largura, altura) * 0.32;
    return 0.1 + 0.9 * Math.max(0, 1 - distancia / meio) ** 1.5;
  }

  function desenharRaio() {
    const angulo = Math.atan2(RAIO.dy, RAIO.dx);
    const meio = Math.min(largura, altura) * 0.32;
    ctx.save();
    ctx.translate(largura * RAIO.inicioX, 0);
    ctx.rotate(angulo);
    const grad = ctx.createLinearGradient(0, -meio, 0, meio);
    grad.addColorStop(0, `rgba(${cor}, 0)`);
    grad.addColorStop(0.5, `rgba(${cor}, 0.075)`);
    grad.addColorStop(1, `rgba(${cor}, 0)`);
    ctx.fillStyle = grad;
    ctx.fillRect(-100, -meio, Math.hypot(largura, altura) * 1.5, meio * 2);
    ctx.restore();
  }

  let assentado = 0;  // 0 = no ar, 1 = assentou
  let alvo = 0;
  const campo = document.getElementById("campo");
  if (modo === "h" && campo) {
    campo.addEventListener("focus", () => { alvo = 1; });
    campo.addEventListener("blur", () => { if (!campo.value.trim()) alvo = 0; });
  }

  let antes = performance.now();
  function quadro(agora) {
    const passo = Math.min(50, agora - antes) / 16.7;  // 1 = um quadro a 60 por segundo
    antes = agora;
    assentado += (alvo - assentado) * 0.012 * passo;  // assenta devagar (uns 3 segundos)

    ctx.clearRect(0, 0, largura, altura);
    if (modo === "g") desenharRaio();
    for (const p of particulas) {
      if (!parado) {
        p.fase += 0.008 * passo;
        const solto = 1 - assentado;
        p.x += (p.vx + Math.sin(p.fase) * 0.05) * passo * solto;
        p.y += (p.vy * solto + assentado * 0.5 * p.r) * passo;
        if (p.x < -4) p.x = largura + 4;
        if (p.x > largura + 4) p.x = -4;
        if (p.y < -4) p.y = altura + 4;
        if (p.y > altura + 4) p.y = assentado > 0.5 ? altura + 5 : -4;  // assentada, fica embaixo
      }
      const alfa = p.a * luz(p.x, p.y) * (1 - assentado * 0.85);
      if (alfa < 0.01) continue;
      ctx.fillStyle = `rgba(${cor}, ${alfa.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }
    if (!parado) requestAnimationFrame(quadro);
  }

  medir();
  addEventListener("resize", () => { medir(); if (parado) quadro(performance.now()); });
  requestAnimationFrame(quadro);
})();
