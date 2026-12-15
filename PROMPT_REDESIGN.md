# Prompt — PRISMA: redesign do dash com as skills de design — cole num chat novo, na pasta do repo

Você vai redesenhar o **dash do PRISMA** (`dash5.html`, servido em `/v5`, o que o app abre) pra fechar a v6:
**minimalismo e performance ao vivo**. O motor (`native_synth.py`) NÃO muda, salvo bug encontrado no caminho.
O trabalho é aplicar, com método, as skills de design instaladas — cada uma tem um papel definido abaixo.

As decisões da v6 (`PLANO_CONVERSA.md` §8) já foram APROVADAS pelo Paulo; os pontos **[aberto]** são seus pra decidir
com as skills e trazer na fase 0.

Antes de tudo leia: `CLAUDE.md`; o comentário de decisões no topo do `dash5.html`; `PLANO_CONVERSA.md` §8 (a v6:
sete palavras, dois modos, linguagem visual, inventário de controles, fases) e §10 (o que já foi testado);
`docs/mock_v6.html`; `BACKLOG.md`.
- No `dash5.html`: `setMode`, `renderBoxes`, `renderCtl`, `dragCtl`/`knobHeld`, `nodeKnobs`/`nodeKnobH`, `boxH`,
  `stackRow`, `applyLayout`/`v5layout`/`cvZoom`, `PAL_TABS`/`palCat`, `EQ_GROUP`, os painéis `#pgm-p`/`#next-p`/`#cv-p`.
- Pendente da v6 (§8.5 item 5): zoom semântico completo (número do nó e LEDs só de perto), tipografia em 3 tamanhos,
  TOCAR com cenas maiores e GO no MIDI destacado, inspetor com "mais…" recolhendo espelho / B crua / modo.

## As skills e o papel de cada uma
Carregue cada skill (ferramenta Skill) NA FASE em que ela entra, não todas de uma vez. Elas foram checadas em
2026-11-11; se o hook `skills-check.sh` avisar mudança numa delas, faça a checagem antes de usar (regra do
`~/.claude/CLAUDE.md`).

| Skill | Papel aqui | O que IGNORAR nela |
|---|---|---|
| `impeccable` | auditoria/crítica do dash inteiro na fase 0; polimento final; gera o `DESIGN.md` (tokens + regras) | qualquer coisa de site/landing |
| `emil-design-eng` | o nível de acabamento: detalhes invisíveis, estados, foco, feedback | — |
| `ui-density` | dois modos = duas densidades: MONTAR denso (perito), TOCAR esparso (palco, toque, olhos no telão) | "adaptar pra mobile" |
| `power-ui` | teclado primeiro: mapa de atalhos em camadas, Esc em cadeia, dicas de tecla visíveis, ≤ 4 matizes com sentido | React/Tailwind (o dash é HTML puro), tudo de "AI-present"/"Ask AI", linhas de tabela |
| `macos-app-design` | só a disciplina: "mapa de comandos" (toda ação com atalho), desfazer confiável, redimensionar sem quebrar | SwiftUI, Liquid Glass, menu bar |
| `apple-design` | sensação física: knob/fader seguindo a mão 1:1, interrompível, sem salto ao soltar | vidro/translucidez sobre conteúdo |
| `gestures` | arrastos do canvas e dos controles (fio grudado, mover nó, knob) | sheets/swipe de celular |
| `color-expert` | as 4 cores com sentido (verde no ar · laranja escolhido · azul movimento · roxo onde; vermelho = perigo) em OKLCH, legíveis no fundo `#0b0d10`, sem colidir em daltonismo; contraste APCA/WCAG | paleta "de marca" |
| `animate` / `choreograph` | só onde há informação: batida, movimento vivo, troca de cena (GO), fio que acende | animar por enfeite |
| `remove-animations` | tirar movimento de superfícies de alta frequência (knob girando, medidores, SSE) | — |
| `animation-performance` | o dash não pode roubar quadro: só `transform`/`opacity`, nada que force layout no SSE | — |
| `review-animations` | revisão de todo movimento que sobrou, antes de entregar | — |
| `break-ui` | pior caso: nome de átomo enorme, 40 nós, 0 cenas, 12 saídas, BPM 300, cena sem publicados | — |
| `prototype` | 2–4 versões REALMENTE diferentes das peças-chave (card do nó, tela TOCAR, inspetor) pra o Paulo escolher | — |
| `shader-dev` / `genart-ops` | só fase 6 (opcional): átomos de vitrine; sempre no PADRÃO ÁTOMO (`shaders/ATOMO.md`) | WebGL standalone/HTML, ShaderToy cru, three.js/p5 |
| `taste-skill`, `pick-ui-library`, `mobile-native`, `animate-expo`, `write-swift` | NÃO usar: são pra sites, libs React, celular e Swift | — |

Conflitos entre skills: vale a ordem **CLAUDE.md / §8 da v6 > minimalismo (o átomo mostra o principal; ≤ 3 knobs) >
skills**. Alvos: ≥ 32 px montando, ≥ 56 px tocando (a `ui-density` diz 44; o §8.3 manda). Nenhuma lib nova: o dash
é um arquivo HTML sem build.

## Decisões já aprovadas (não reabrir)
- Sete palavras (fonte, átomo, fio, em cima, mistura, movimento, cena); o resto é detalhe interno.
- TOCAR | MONTAR = duas telas (F1/F2); TOCAR sem canvas; PROGRAMA no centro; PRÓXIMA + GO.
- Cabos por BAIXO dos nós; nada cobre um knob (ELIMINATÓRIO, `PROMPT_CABOS.md` §8).
- Knob/fader = `dragCtl` relativo + arrasto infinito (`/warp`); segurando knob, nada re-renderiza por baixo.
- Elemento recriado a cada SSE perde clique → atualizar no lugar (CLAUDE.md, armadilhas).

## [aberto] — decidir com as skills, trazer na fase 0
- Escala de espaçamento e de tipo exatas (3 tamanhos: 13/12/11 é o ponto de partida do §8.3).
- Os valores OKLCH das 4 cores + neutros, e o estado "desligado" de cada uma.
- O mapa completo de atalhos (o que já existe: F1/F2, Ctrl+Z, Ctrl+X/C/V, Esc, setas do grafo, letras das cenas).
- Zoom semântico: em que zoom cada detalhe aparece (número do nó, LED, nome do jack, linha ↳).
- O que anima e o que não anima (lista fechada, com o motivo de cada um).

## Fases
0. **Auditoria → aprovação.** `impeccable` (crítica + auditoria) e `emil-design-eng` no dash como está, nos DOIS
   modos, com prints headless em 1280×720, 1920×1080 e 2560×1440. Entregue: os 10 problemas mais graves (print +
   motivo + skill que acusou), as respostas dos [aberto] e um `DESIGN.md` curto na raiz (tokens + regras). Depois
   `prototype` com 2–4 versões do card do nó e da tela TOCAR. PARE e espere o ok. NÃO codar antes.
1. **Fundação**: tokens no `:root` do `dash5.html` (cor OKLCH, espaço, tipo, raio, sombra) e troca de todo valor solto
   por token. Visual idêntico ou melhor; nenhum comportamento muda.
2. **TOCAR**: cenas maiores (≥ 56 px), GO destacado e mapeável no MIDI, knobs publicados + M1–M4 grandes, PROGRAMA
   dominante. `ui-density` (esparso) + `apple-design` (controle físico).
3. **MONTAR**: card do nó (a versão escolhida), zoom semântico, inspetor com "mais…" recolhendo o raro (espelho, B
   crua, modo de mistura, semear/limpar), biblioteca. `ui-density` (denso) + `power-ui` (teclado).
4. **Teclado e movimento**: mapa de atalhos completo com dicas visíveis (`?` abre a referência); Esc em cadeia;
   animações só da lista aprovada (`animate`/`choreograph`), depois `remove-animations` e `animation-performance`.
5. **Pior caso e polimento**: `break-ui` (com cena de teste, não a do Paulo), `review-animations`, `impeccable` polish.
6. **(Opcional, só com ok)** 2–3 átomos de vitrine com `shader-dev`/`genart-ops`, passando no `atom_check` e na matriz.

Fora do escopo: o motor, várias janelas físicas, `dash.html`/`dash2–4.html` (v1–v4), o site `docs/`.

## Critério de aceite
- Prints antes/depois de TOCAR e MONTAR nas 3 resoluções, lado a lado.
- Nenhum knob coberto por fio, rótulo ou aviso, em 3 tensões e 2 opacidades de cabo, com zoom.
- TOCAR operável SÓ com teclado + MIDI: GO, troca de cena, blackout, socorro.
- Contraste: todo texto passa APCA 60 (ou WCAG AA) no fundo dele; as 4 cores se distinguem em simulação de
  deuteranopia/protanopia.
- Desempenho: trace do Chromium com o SSE ativo e um knob sendo girado: nenhum frame longo (> 16 ms) causado pelo
  dash; a saída do native não perde fps com o dash aberto (compare antes/depois).
- `break-ui`: a lista de pior caso sem nada quebrado (ou com o motivo de cada exceção).
- Cena antiga abre igual (mesmo `/frame` antes e depois).

## Regras (valem do começo ao fim)
- **Tudo em segundo plano, NADA aparece na tela.**
  - Native: sempre `PRISMA_HIDDEN=1 PRISMA_NO_BROWSER=1`, com backup/restauro do `tuning.py` (do repo e, se rodar a
    cópia do app, o da pasta de dados). Porta 8765 ocupada = o prisma do Paulo aberto: não abra outro.
  - Navegador só headless (Brave em `/usr/bin/brave-browser`; Playwright num venv do scratchpad com `executable_path`),
    perfil isolado. Arrasto que trava no meio → PointerEvents dentro da página.
  - Nunca `pkill -f` com algo do próprio comando; use o PID.
  - A câmera pode entregar quadros pretos: use o vídeo de `media/` pros prints.
- **Teste como gente**: aperte, espere ~0.5 s, aí arraste; abra em MONTAR (F2) pra editar.
- Todos os testes do `CLAUDE.md` passando (inclui a matriz de emergência).
- Toda mudança vai pro app na hora: `dist/prisma/` **e** a pasta de dados.
- Ao fim: atualize `CLAUDE.md` (enxuto), o comentário de decisões do `dash5.html`, `PLANO_CONVERSA.md` §8.5,
  `BACKLOG.md` e o `GLOSS` do `docs/index.html` se surgir palavra nova.

## Entrega final
Em português simples:
- os 10 problemas da auditoria e como cada um foi resolvido (print antes/depois);
- o `DESIGN.md` numa página;
- as decisões dos [aberto] (e por quê, com a skill que embasou);
- o que mudou em TOCAR e em MONTAR;
- prints do critério de aceite;
- o que ficou pra depois.
