<!--
  Glossário da Dust AI. Vai junto com as instruções em TODA conversa (motores gemini e, no futuro, claude).
  RASCUNHO escrito com conhecimento técnico geral: revisar com um profissional de usinagem e
  caldeiraria antes de usar com clientes de verdade.
  Formato de cada linha: **termo** (outros nomes): o que é. Orçamento: o que muda no custo.
  Pode editar à vontade: vale a partir da próxima mensagem, sem reiniciar o servidor.
  NÃO coloque preços aqui: preço, hora-máquina e impostos são de cada empresa.
-->

## Glossário de usinagem e caldeiraria

Como ler: **termo** (outros nomes): o que é. Orçamento: o que muda no custo.

**Desenho, medidas e tolerâncias**
- **Desenho técnico** (desenho, projeto, prancha): documento com as medidas e exigências da peça. Arquivos comuns: PDF; DWG ou DXF (2D); STEP ou IGES (modelo 3D). Confirme a revisão do desenho (Rev. A, B...). Orçamento: sem desenho, o orçamento é só estimativa.
- **Peça pela amostra** (fazer igual à velha, engenharia reversa): o cliente traz a peça gasta ou quebrada e a empresa mede para copiar. Orçamento: soma o tempo de medir e desenhar, e a amostra gasta traz risco de erro.
- **Cota**: cada medida escrita no desenho.
- **Ø** (diâmetro, diam.): numa peça redonda, Ø80 x 100 = diâmetro 80 mm e comprimento 100 mm. "Furo de 40" = furo com diâmetro de 40 mm.
- **Décimo, centésimo, milésimo**: no chão de fábrica, um décimo = 0,1 mm; um centésimo = 0,01 mm; um milésimo = 0,001 mm (um mícron, µm). "±0,02" = mais ou menos dois centésimos.
- **Polegada** (pol, "): 25,4 mm. Comum em roscas, tubos e chapas grossas (chapa de 1/4" ≈ 6,35 mm).
- **Tolerância**: quanto a medida pode variar e a peça ainda ser aprovada. ±0,02 dá uma faixa total de 0,04 mm. Orçamento: quanto mais apertada, mais tempo de máquina, mais medição e mais risco de perder peça; tolerâncias muito finas podem exigir retífica.
- **Medida livre** (sem tolerância indicada): vale a tolerância geral do desenho ou da norma (ex.: ISO 2768-m; tabela em "Tabelas de norma").
- **Ajuste ISO** (H7, h7, g6, k6, p6...): código de tolerância. Letra maiúscula = furo; minúscula = eixo. Respeite a letra que a pessoa escreveu: "h7" é tolerância de EIXO, "H7" é de FURO; nunca troque uma pela outra. O número é o grau de precisão: quanto menor, mais preciso. Eixo "h" fica na medida nominal ou um pouco abaixo; furo "H" fica na medida nominal ou um pouco acima. Os valores em mm dependem do diâmetro e saem da tabela da norma ISO 286: use a ferramenta tolerancia_iso, nunca diga de cabeça.
- **Folga e interferência**: com folga, o eixo entra solto no furo; com interferência (ajuste prensado), entra à força ou aquecendo a peça.
- **Rugosidade** (Ra, acabamento superficial): o quanto a superfície é lisa, em mícrons; menor = mais liso. Ra 3,2 é um acabamento usinado comum; Ra 0,8 ou menos é acabamento fino e muitas vezes pede retífica. O desenho pode trazer a classe N no lugar do Ra (N6 = Ra 0,8); veja "Tabelas de norma". Orçamento: acabamento fino = passes mais lentos ou uma operação a mais.
- **Tolerância geométrica** (batimento, concentricidade, planicidade, paralelismo, perpendicularidade ou esquadro, cilindricidade): exigências de forma e posição, além da medida. Orçamento: pode exigir fazer tudo numa fixação só, retífica ou medição mais demorada.
- **Chanfro e raio** (quebrar cantos): cortar ou arredondar a quina da peça. **Rebarba**: sobra de material que fica depois de cortar ou usinar; rebarbar = tirar a rebarba.

**Materiais e como se compram**
- **Tarugo**: barra maciça, geralmente redonda, de onde se tira a peça ("tarugo de tecnil", "tarugo de alumínio").
- **Barra trefilada e barra laminada**: a trefilada tem medida mais precisa e superfície lisa; a laminada ("barra preta") é mais bruta e pede mais sobremetal.
- **Bruto** (blank): o pedaço de material cortado antes de usinar.
- **Sobremetal**: material a mais deixado no bruto para ser removido na usinagem. Orçamento: o material é cobrado pelo tamanho do bruto, não da peça pronta.
- **Chapa por número** (chapa 18, 16, 14, 12, 10...): número da bitola da chapa fina; quanto maior o número, mais fina a chapa. As tabelas variam (MSG, USG, chapa galvanizada): confirme a espessura em mm. Chapa grossa costuma ser pedida em mm ou em polegada (3/16", 1/4", 3/8").
- **Metalon** (nome popular): tubo de aço de seção quadrada ou retangular e parede fina. "Metalon 30x30" = 30 x 30 mm; ainda falta a parede (ex.: "chapa 18" ou "1,2 mm").
- **Perfis**: cantoneira (perfil em L), perfil U, perfil I ou W (viga), barra chata, tubo redondo (com ou sem costura). Tubo de condução é pedido pelo diâmetro nominal e pelo schedule (SCH 40, SCH 80), que define a parede.
- **Chapa xadrez** (antiderrapante), **chapa perfurada**, **chapa expandida** (malha em losango).
- **Aço SAE 1020**: baixo carbono, fácil de soldar e usinar; não endurece bem com têmpera direta (pode ser cementado). Uso geral.
- **Aço SAE 1045**: médio carbono, aceita têmpera; muito usado em eixos e pinos.
- **Aço SAE 4140** (cromo-molibdênio) e **SAE 4340** (mais tenaz): peças de esforço; muitas vezes comprados já beneficiados.
- **Aço SAE 8620**: aço para cementar (engrenagens e pinos com superfície dura).
- **ASTM A36**: aço estrutural de chapas e perfis, comum em caldeiraria.
- **Aço ferramenta** (D2, D6 ou VC131, H13, O1): matrizes, facas e moldes; caro e difícil de usinar depois de temperado.
- **Inox 304**: o mais comum, uso geral e alimentício. **Inox 316**: tem molibdênio e resiste melhor à corrosão (química, ambiente marinho). **Inox 420**: inox que aceita têmpera (facas, eixos).
- **Encruamento** (o inox "encrua"): o inox endurece quando a ferramenta esfrega em vez de cortar. Orçamento: inox usina mais devagar e gasta mais ferramenta que o aço carbono.
- **Alumínio 6061 e 6351**: uso geral, usinam bem. **7075**: alta resistência (moldes, aeronáutica). **5052**: chapa que dobra bem. Orçamento: usina rápido, mas o quilo custa mais que o do aço.
- **Latão**: usina muito fácil; conexões, buchas, peças decorativas.
- **Bronze** (ex.: TM-23 ou SAE 660): buchas e mancais de deslizamento.
- **Ferro fundido** (cinzento FC, nodular FE): polias, carcaças, bases de máquina; usina bem, mas o cinzento é quebradiço.
- **Tecnil** (nylon, náilon, poliamida, PA; nome popular): plástico de engenharia para buchas, roletes, guias e engrenagens leves. Usina fácil, mas dilata com o calor e absorve umidade: cuidado com tolerâncias apertadas.
- **Poliacetal** (POM, "delrin"): plástico com medidas mais estáveis que o nylon; peças leves de precisão.
- **UHMW** (polietileno de ultra-alto peso molecular): guias e chapas de desgaste, baixo atrito.
- **PTFE** (teflon): resiste a químicos e calor, baixo atrito; é mole e deforma sob carga.
- **Celeron** (fenolite com tecido): isolante; buchas e engrenagens silenciosas.
- **Apelidos de material**: "ferro" (barra de ferro, ferro redondo) quase sempre é aço carbono comum, como o 1020, mas pode ser ferro fundido: confirme. "Acetal" ou "delrin" = poliacetal. "Náilon" ou "nylon" = tecnil. "Teflon" = PTFE. "Inox alimentício" = 304. "Inox naval" = 316. "Alumínio naval" = 5052. Se a pessoa disser só "aço", "inox" ou "alumínio", pergunte qual.

**Usinagem**
- **Torneamento** (torno mecânico ou convencional, torno CNC): a peça gira; faz peças redondas como eixos, buchas, flanges e pinos.
- **Fresamento** (fresadora, fresa): faces planas, rasgos, cavidades e furos em posições exatas. **Centro de usinagem**: fresadora CNC com troca automática de ferramentas.
- **Furação, alargamento e mandrilhamento**: furar; alargar dá ao furo medida e acabamento precisos (com alargador); mandrilhar faz furos grandes e precisos.
- **Rosca**: interna com macho, externa com cossinete ou no torno. Tipos: métrica (M10 x 1,5), polegada (UNC, UNF), de tubo (BSP, NPT), trapezoidal (fusos).
- **Rasgo de chaveta**: canal para a chaveta que trava a polia ou engrenagem no eixo. No eixo, faz-se na fresa; no furo, com brocha ou entalhadeira. Orçamento: o rasgo no furo costuma ser mais caro ou terceirizado.
- **Retífica** (retificar; plana, cilíndrica, centerless): acabamento com rebolo para tolerâncias e rugosidades finas e para peças temperadas. Orçamento: operação a mais, muitas vezes terceirizada.
- **Eletroerosão** (a fio ou por penetração): corta material duro e faz cantos internos vivos que a fresa não faz; comum em matrizes. Orçamento: processo lento, geralmente terceirizado.
- **Brunimento**: acabamento fino de furos (ex.: cilindros hidráulicos).
- **Desbaste e acabamento**: o desbaste tira muito material rápido; o acabamento dá a medida e a rugosidade finais.
- **Cavaco**: o material removido na usinagem.
- **Setup** (preparação de máquina): preparar a máquina para a peça (fixação, ferramentas, programa, primeira peça medida). Orçamento: é cobrado uma vez por lote; por isso uma peça sozinha sai bem mais cara por unidade.
- **Programação CNC** (CAM): tempo de criar o programa da máquina; pode entrar no setup ou ser cobrado à parte.
- **Fixação** (pegar a peça, virar a peça): cada vez que a peça é presa de um jeito novo. Orçamento: mais fixações = mais tempo e mais chance de erro.
- **Dispositivo e gabarito**: ferramenta feita só para fixar ou posicionar a peça. Orçamento: custo único, dividido pelo lote.

**Caldeiraria e solda**
- **Caldeiraria**: fabricação com chapas, tubos e perfis: cortar, dobrar, calandrar, montar e soldar (tanques, coifas, dutos, silos, estruturas, carenagens).
- **Corte a laser**: preciso, bom para chapa fina e média. **Plasma**: corta chapa mais grossa, com menos precisão e acabamento que o laser. **Oxicorte** (maçarico): aço carbono grosso; não corta inox nem alumínio. **Guilhotina**: corte reto em chapa. **Serra fita**: barras, tubos e perfis. **Jato d'água**: corta quase tudo sem aquecer.
- **Nesting** (encaixe, plano de corte): arranjo das peças na chapa para aproveitar ao máximo. **Aproveitamento de chapa**: quanto da chapa vira peça. **Retalho**: sobra que ainda dá para usar; o resto é sucata. Orçamento: a perda de chapa entra no custo do material.
- **Dobra** (dobradeira, prensa dobradeira): dobrar chapa em ângulo. Cada máquina tem limite de comprimento e espessura, e há um raio mínimo de dobra.
- **Calandragem** (calandra): curvar chapa ou perfil em arco ou cilindro.
- **Solda MIG/MAG** (solda de arame): arame contínuo com gás; MAG em aço carbono, MIG com gás inerte (ex.: alumínio). Rápida, a mais comum em produção.
- **Solda TIG** (argônio): eletrodo de tungstênio e vareta; acabamento bonito, ideal para inox e alumínio fino, mas mais lenta. Orçamento: mais hora-homem por metro de solda.
- **Eletrodo revestido** (solda elétrica, solda de eletrodo): simples, usada em manutenção e no campo.
- **Arco submerso**: solda automática para chapas grossas e cordões longos.
- **Metal de adição**: o material que entra na solda (arame, vareta, eletrodo). **Consumíveis**: arame, gás, eletrodo, discos de corte e de desbaste.
- **Chanfro de solda** (preparação de junta): corte inclinado na borda da chapa para a solda penetrar (em V, X, K...). **Ponteamento** (pontear): pontos de solda para fixar as partes antes da solda final. **Cordão**: a linha de solda.
- **Empenamento**: deformação causada pelo calor da solda. **Desempeno**: correção dessa deformação.
- **EPS, RQPS e soldador qualificado**: alguns clientes exigem procedimento de solda documentado (EPS), procedimento qualificado (RQPS) e soldador certificado. Orçamento: aumenta custo e prazo.
- **END** (ensaio não destrutivo): procura defeitos sem estragar a peça. Líquido penetrante (trincas na superfície), partícula magnética (trincas em aço carbono), ultrassom e radiografia (defeitos internos). Orçamento: normalmente terceirizado e cobrado à parte.
- **Teste hidrostático**: encher com água sob pressão para conferir resistência e vazamento de tanques e tubulações.

**Tratamentos e acabamentos** (quase sempre terceirizados: entram como serviço de terceiro, cobrado por kg, por peça ou por lote, muitas vezes com valor mínimo)
- **Têmpera**: aquecer e resfriar rápido para endurecer o aço. Depois dela, só retífica, eletroerosão ou ferramenta especial usinam a peça.
- **Revenimento**: feito logo depois da têmpera, para tirar a fragilidade.
- **Beneficiamento**: têmpera + revenimento para dar resistência e tenacidade, sem deixar tão duro.
- **Cementação**: endurece só a superfície de aços de baixo carbono (ex.: 8620, 1020); o miolo continua tenaz.
- **Nitretação**: endurece a superfície em temperatura mais baixa, deformando pouco a peça.
- **Recozimento** (amolece o material), **normalização** (uniformiza a estrutura do aço), **alívio de tensões** (depois de solda ou desbaste pesado, para a peça não empenar).
- **Dureza** (HRC, HB): medida de dureza; HRC (Rockwell C) para aço temperado.
- **Jateamento** (granalha, areia): limpa e prepara a superfície para a pintura.
- **Pintura**: líquida (fundo ou primer + acabamento), epóxi, eletrostática a pó.
- **Galvanização a fogo**: mergulho em zinco derretido; camada grossa, para estruturas que ficam ao tempo. **Zincagem eletrolítica** (branca, amarela): camada fina, para peças pequenas e parafusos.
- **Oxidação negra** (brunido, "oxidado"): camada preta fina no aço. **Anodização**: proteção e cor no alumínio. **Cromo duro**: camada dura contra desgaste (hastes, eixos). **Niquelação**.
- **Decapagem e passivação** (inox): a decapagem remove as manchas e os óxidos da solda; a passivação recompõe a proteção natural do inox.

**Custo, preço e proposta**
- **Hora-máquina**: valor por hora de uso de cada máquina. Cada empresa tem o seu, e cada máquina tem um valor diferente. Nunca chute.
- **Hora-homem**: valor da hora de trabalho manual (solda, montagem, ajustagem, pintura).
- **Lote**: quantidade de peças iguais feitas de uma vez. Quanto maior o lote, menor o preço por peça (o setup se divide).
- **Pedido mínimo** (valor mínimo, lote mínimo): abaixo disso, não compensa para a empresa produzir.
- **Material do cliente** (só mão de obra, industrialização): o cliente fornece o material e paga só o serviço. Muda a nota fiscal (remessa para industrialização).
- **Terceiro** (terceirização, serviço de fora): etapa feita por outra empresa (tratamento térmico, pintura, galvanização, END, retífica). Entra no custo, com frete e prazo próprios.
- **Refugo** (peça perdida) e **retrabalho** (refazer): tolerâncias apertadas e material caro aumentam o risco.
- **Markup**: fator que transforma o custo em preço, cobrindo impostos e margem.
- **Regime tributário** (Simples Nacional, Lucro Presumido, Lucro Real): define os impostos sobre a venda; cada empresa informa o seu. Nunca chute alíquotas.
- **Proposta comercial**: além do preço, traz prazo de entrega, validade, condição de pagamento e frete (CIF: a empresa entrega e paga o frete; FOB: o cliente retira ou paga o frete). Orçamento: no CIF, o frete é custo da empresa e precisa entrar no preço.
- **Condição de pagamento**: como e quando o cliente paga (à vista, antecipado, 30 dd, 30/60/90 dd, 50% no pedido e 50% na entrega). Orçamento: prazo longo é a empresa financiando o cliente; muitas dão desconto à vista ou cobram acréscimo no prazo.
- **Certificado de material e relatório dimensional**: documentos que alguns clientes exigem (origem e composição do material; medidas conferidas). Orçamento: custam tempo.
- **Urgência**: prazo menor que o normal; pode mexer na fila da empresa e no preço.

**Peças comuns**
- Usinagem: **eixo** (peça longa e redonda que gira ou transmite força), **bucha** (cilindro com furo que guia ou apoia um eixo), **flange** (disco com furos para unir tubos ou peças), **mancal** (suporte onde o eixo gira, com bucha ou rolamento), **polia**, **engrenagem**, **pino**, **luva** (tubo curto que une duas peças), **espaçador** (mantém uma distância), **chaveta** (trava uma peça no eixo).
- Caldeiraria: **tanque**, **coifa**, **duto**, **silo**, **tremonha** (funil do silo), **carenagem** (cobertura de proteção), **guarda-corpo**, **estrutura** (base, suporte, mesa).
