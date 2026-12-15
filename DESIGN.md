# DESIGN — PRISMA dash (v6)

Vale pro `dash5.html` (`/v5`). Ordem quando algo conflita: `CLAUDE.md` / `PLANO_CONVERSA.md` §8 > minimalismo (o átomo
mostra o principal; ≤ 3 knobs) > este arquivo > skills. APROVADO em 2026-11-11 (fase 0 do `PROMPT_REDESIGN.md`): card do nó = **Plano**, TOCAR = **Três faixas**.

## Princípios
1. **Cor = sentido, nunca enfeite.** 4 cores + vermelho só pra perigo. Nenhum gradiente decorativo (marca e faders inclusos).
2. **Duas densidades.** MONTAR = denso, preciso, px fixo. TOCAR = esparso, alvos ≥ 56 px, escala com a tela (rem).
3. **Nada cobre um knob.** Cabo por baixo; controlador, rótulo, aviso e popover nunca em cima de um knob.
4. **Atualiza no lugar.** SSE e arrasto mudam texto/atributo/`transform`; não recriam o elemento nem forçam layout.
5. **Toda ação tem tecla** e a tecla aparece (`kbd`) onde a ação mora.

## Cor (OKLCH; fundo `--bg`)
| token | valor | uso | texto em cima / fundo escuro |
|---|---|---|---|
| `--live` | `oklch(.82 .15 162)` | no ar: LED, moldura do PROGRAMA, GO armado | `--live-tx .90 .08 162` · `--live-d .30 .06 162` |
| `--sel` | `oklch(.76 .16 58)` | escolhido / a mão: seleção, PRÓXIMA, arrasto | `--sel-tx .88 .07 58` · `--sel-d .30 .06 58` |
| `--midi` | `oklch(.82 .10 240)` | anda sozinho (movimento; o nome vem da v3): arco do knob com movimento, controlador | `--midi-tx .90 .05 240` · `--midi-d .30 .05 240` |
| `--subj` | `oklch(.66 .17 318)` | onde: máscara, faixa "só onde", jack de máscara | `--subj-tx .86 .08 318` · `--subj-d .28 .07 318` |
| `--bad` | `oklch(.63 .21 24)` | perigo: BLACKOUT ligado, erro, fps crítico | `--bad-tx .86 .07 24` · `--bad-d .28 .08 24` |
| `--warn` | `oklch(.82 .14 90)` | atenção (SAÚDE amarela) — não é uma das 4 | `--warn-tx .90 .08 90` · `--warn-d .32 .06 90` |

Cada cor tem ainda `-b` (borda apagada, L .40–.50). Texto em cima de cor CHEIA = `--on-color` (= `--bg`).

Neutros: `--bg .155 .009 260` · `--s1 .195` · `--s2 .225` · `--s3 .263` · `--s4 .307` · `--line .258` · `--line2 .334` (mesmo matiz
257–260, croma ≤ .02) · `--tx .93` · `--tx2 .78` · `--tx3 .68` · `--off .45 .02 255` · `--fill .40` (enchimento de fader) ·
`--well .12` (fundo de monitor) · `--void #000` (vídeo) · `--dot` (grade do canvas) · `--scrim` (véu) · `--sh-pop/-drag/-modal`.
- **Desligado** (de qualquer cor) = `--off`: LED cinza, arco cinza, chip só com contorno `--line`. Nunca a cor "apagada".
- Contraste: `--tx`/`--tx2` passam APCA 60 nos fundos `bg..s2`; `--tx3` (APCA ~46, WCAG 5,9) só em legenda ≥ 11 px.
  Texto colorido usa a variante `-tx` (APCA ≥ 73). Cor pura só em LED, arco, borda, faixa.
- Daltonismo (Machado 2009): menor ΔE-ok entre as 5 = 0,116 (deuteranopia, verde × laranja); hoje azul × roxo some
  (0,004). Verde × azul em tritanopia (rara) = 0,038 → sempre com FORMA diferente (verde = LED/moldura cheia; azul = arco/tracejado).

## Tipo
Uma família (`system-ui`), números em mono tabular.
- **MONTAR (px fixo):** `--t1 13/600` título, verbo do nó · `--t2 12` corpo · `--t3 11` legenda, valor, rótulo de knob.
  Nada abaixo de 11 (`small` inclusive). Caixa alta + espaçamento só no título de painel (11/700, .1em). Destaque no
  MONTAR: `--d1 15` (nome no inspetor, gaveta, PRÓXIMA) e `--d2 28` (número grande da SAÚDE).
- **TOCAR (rem, `html` = `clamp(13px, .68vw, 17px)`):** os mesmos 3 + 2 de palco: `--d1 1.15rem` (nome da cena, knob),
  `--d2 2.15rem` (GO). 1280 → 13 px; 2560 → 17 px.

## Espaço, raio, sombra, alvo
- Espaço: 4 · 8 · 12 · 16 · 24 · 32 (`--sp1..6`). Painel: padding 12, vão 8 (MONTAR) / 12 (TOCAR).
- Raio: `--r0 3` (barra, medidor) · `--r1 6` (controle) · `--r2 10` (painel, card) · `--rp` (pílula) · círculo. Sem outros.
- Sombra: só popover/menu (`0 12px 40px oklch(0 0 0/.5)`). Card do nó = superfície `--s2`, sem sombra nem moldura.
- Alvo: ≥ 32 × 32 MONTAR (jack: 16 visível, 32 de toque) · ≥ 56 × 56 TOCAR (`--hit 4.3rem`), inclusive topo.

## Zoom semântico (canvas)
| zoom | aparece |
|---|---|
| sempre | fios, jacks, ícone + verbo, principal, borda verde "no ar", seleção |
| < 75 % | só isso (↳ vira contador "↳2"; detalhes somem) |
| ≥ 75 % | os outros knobs + rótulo, linhas ↳, faixa "só onde" |
| ≥ 100 % | valores dos knobs, LED de estado/laço |
| ≥ 125 % | número do nó, nome dos jacks |
Knob sob o mouse ou sendo girado mostra o valor em qualquer zoom. Troca seca (sem fade).

## Movimento — lista fechada
**Anima** (é informação): batida (4 quadrados), arco azul do knob com movimento (valor vivo), PROGRAMA/PRÓXIMA (conteúdo),
knob/fader seguindo a mão 1:1, fio grudado seguindo o cursor, GO apertado (anel 150 ms), "esperando a grade" (contorno
tracejado parado + barra de tempo), BLACKOUT ligado (só o botão, fundo cheio, sem piscar).
**Não anima:** troca TOCAR/MONTAR, abrir painel/gaveta, zoom, hover além de cor, moldura da SAÚDE (pisca 3× ao aparecer,
depois fixa), fluxo no cabo (`wflow`), selo pulsando (`bpulse`/`pendb`), SSE (número muda seco).
Só `transform`/`opacity`; ≤ 200 ms; `ease-out` (`cubic-bezier(.23,1,.32,1)`); `prefers-reduced-motion` mantém cor/opacidade.

## Teclado (camadas; `?` abre a referência)
- **Sempre:** F1 TOCAR · F2 MONTAR · Espaço GO · letra = cena já · Shift+letra = marcar PRÓXIMA · `.` BLACKOUT ·
  F5 TAP · F12 SOCORRO · `?` atalhos.
- **MONTAR:** setas = grafo · Enter liga/desliga · Delete tira · Ctrl+Z · Ctrl+X/C/V · 1–9 nó (segurar = liga/desliga) ·
  `/` busca na biblioteca · `+`/`−` zoom · Shift+arrastar cópia · Alt+arrastar espelho.
- **Esc em cadeia:** fio grudado/arrasto → menu/popover/MIDI learn → gaveta → fio escolhido → variações (a seleção NÃO:
  o motor guarda a fonte escolhida e a devolvia). Só com nada pra fechar conta pro
  "3× Esc fecha o PRISMA" — e em TOCAR pede confirmação.
