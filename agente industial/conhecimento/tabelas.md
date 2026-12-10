<!--
  Tabelas de norma que vão junto com as instruções em toda conversa.
  Cada tabela foi copiada da cópia oficial indiana da norma ISO (idêntica à ISO), publicada de graça
  por Public.Resource.Org, lida em 10/12/2026:
  - ISO 2768-1:1989 = IS 2102 (Part 1):1993  https://law.resource.org/pub/in/bis/S01/is.2102.1.1993.pdf
  - ISO 262:1998    = IS 4218 (Part 4):2001  https://law.resource.org/pub/in/bis/S01/is.4218.4.2001.pdf
  - ISO 1302:1978   = IS 10719:1983          https://law.resource.org/pub/in/bis/S01/is.10719.1983.pdf
  - IS 3073:1967, tabela 5 (rugosidade por processo)  https://law.resource.org/pub/in/bis/S01/is.3073.1967.pdf
  A tolerância ISO de furo e eixo (H7, h7...) NÃO está aqui: é a ferramenta tolerancia_iso
  (calculos/tolerancias.py), porque a tabela é grande demais para a IA consultar de olho.
  Não acrescente valor sem fonte.
-->

## Tabelas de norma (consulta)

Use estes valores como estão; diga de qual norma vem. Para tolerância H7, h7, g6 etc. use a
ferramenta tolerancia_iso.

**Medida sem tolerância: tolerância geral ISO 2768-1** (vale quando o desenho diz "ISO 2768-m",
"tolerância geral classe m" etc.). Desvio permitido em mm, por faixa da medida:

| Classe | 0,5 a 3 | 3 a 6 | 6 a 30 | 30 a 120 | 120 a 400 | 400 a 1000 | 1000 a 2000 | 2000 a 4000 |
|---|---|---|---|---|---|---|---|---|
| f (fina) | ±0,05 | ±0,05 | ±0,1 | ±0,15 | ±0,2 | ±0,3 | ±0,5 | — |
| m (média) | ±0,1 | ±0,1 | ±0,2 | ±0,3 | ±0,5 | ±0,8 | ±1,2 | ±2 |
| c (grossa) | ±0,2 | ±0,3 | ±0,5 | ±0,8 | ±1,2 | ±2 | ±3 | ±4 |
| v (muito grossa) | — | ±0,5 | ±1 | ±1,5 | ±2,5 | ±4 | ±6 | ±8 |

Cada faixa é "acima de" até "inclusive" (Ø30 fica em 6 a 30). Raio externo e chanfro (quina
quebrada): classes f e m: ±0,2 (0,5 a 3), ±0,5 (acima de 3 a 6), ±1 (acima de 6); classes c e v:
±0,4, ±1 e ±2. Se o desenho não diz a classe, não chute: pergunte.

**Rosca métrica ISO: passo normal (grosso) e passos finos** (ISO 262), em mm:

| Rosca | M3 | M4 | M5 | M6 | M8 | M10 | M12 | M14 | M16 | M18 | M20 | M22 | M24 | M27 | M30 | M33 | M36 | M39 | M42 | M45 | M48 | M52 | M56 | M60 | M64 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Passo normal | 0,5 | 0,7 | 0,8 | 1 | 1,25 | 1,5 | 1,75 | 2 | 2 | 2,5 | 2,5 | 2,5 | 3 | 3 | 3,5 | 3,5 | 4 | 4 | 4,5 | 4,5 | 5 | 5 | 5,5 | 5,5 | 6 |
| Passo fino | — | — | — | — | 1 | 1,25 ou 1 | 1,5 ou 1,25 | 1,5 | 1,5 | 2 ou 1,5 | 2 ou 1,5 | 2 ou 1,5 | 2 | 2 | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 4 | 4 | 4 | 4 |

"M10" sem passo = passo normal (1,5). "M10 x 1,25" = passo fino. M14, M18, M22, M27, M33, M39,
M45, M52 e M60 são segunda escolha (menos comuns). Diâmetro de broca para rosca: não está nesta
tabela; não informe de cabeça.

**Rugosidade Ra e classe N** (ISO 1302; o desenho pode trazer o número N no lugar do Ra):
N12 = Ra 50 · N11 = 25 · N10 = 12,5 · N9 = 6,3 · N8 = 3,2 · N7 = 1,6 · N6 = 0,8 · N5 = 0,4 ·
N4 = 0,2 · N3 = 0,1 · N2 = 0,05 · N1 = 0,025 (Ra em µm).

**Rugosidade Ra que cada processo consegue** (IS 3073, tabela 5; faixa possível em µm, do
acabamento mais fino ao mais grosso que o processo dá):

| Processo | Ra (µm) |
|---|---|
| Oxicorte e serra | 6,3 a 100 |
| Corte com disco (cut-off) | 1 a 6,3 |
| Esmerilhamento manual | 6,3 a 25 |
| Furação | 1,6 a 20 |
| Torneamento e fresamento | 0,32 a 25 |
| Plaina | 1,6 a 50 |
| Mandrilhamento | 0,4 a 6,3 |
| Alargamento | 0,4 a 3,2 |
| Brochamento | 0,4 a 3,2 |
| Geração de engrenagem (caracol) | 0,4 a 3,2 |
| Retífica plana e cilíndrica | 0,063 a 5 |
| Brunimento | 0,025 a 0,4 |
| Superacabamento | 0,016 a 0,32 |
| Polimento | 0,04 a 0,16 |
| Lapidação | 0,012 a 0,16 |
| Fundição em areia | 5 a 50 |
| Forjamento | 1,6 a 25 |
| Laminação a quente | 2,5 a 50 |

Ra 0,8 (N6) está dentro do torneamento e da retífica: é acabamento fino, não é espelhado.
Superfície polida ou espelhada é coisa de polimento e lapidação (Ra 0,16 ou menos, pela tabela acima).
