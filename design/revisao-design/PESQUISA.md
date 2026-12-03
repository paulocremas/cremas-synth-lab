# Revisão de design — PESQUISA (fase 0, 2026-12-03)

O que cada referência faz, a fonte e **o que serve pro PRISMA**. As decisões tiradas daqui estão no [PLANO.md](PLANO.md) e, quando
aplicadas, no `DECISOES.md` como "decidido pelo padrão (reverter se pedido)".

---

## 1. Painel de propriedades / inspetor

| Referência | O que faz | Fonte |
|---|---|---|
| **VCV Rack** | NÃO tem painel. Tudo o que se toca está NO MÓDULO (knob, chave, jack). Direito no **painel do módulo** = menu do módulo (duplicar, inicializar, apagar, preset, opções raras do autor, manual). Direito num **knob** = menu curto do parâmetro (digitar um valor exato, voltar ao padrão, mapear). Duplo clique num knob = volta ao padrão. Opção rara do autor (ex.: "correção de DC" no VCO da Bogaudio) mora no menu do direito, com texto. | [VCV — key commands](https://vcvrack.com/manual/KeyCommands) · [VCV — menu](https://vcvrack.com/manual/MenuBar) · [Bogaudio (opções no menu)](https://github.com/bogaudio/BogaudioModules) · [fórum: limpar o menu do parâmetro](https://community.vcvrack.com/t/removing-unnecessary-context-menu-options/18664) |
| **TouchDesigner** | Parameter Dialog: janela flutuante OU encaixada com TODOS os parâmetros do operador, em PÁGINAS (abas). Abre com a tecla **P** ou direito › "Parameters…". O nó no canvas quase não tem controle — o oposto do VCV. | [Parameter Dialog](https://docs.derivative.ca/Parameter_Dialog) · [Parameter](https://docs.derivative.ca/Parameter) |
| **Max/MSP** | Inspector = lista de atributos do objeto escolhido (vários escolhidos = só os comuns); FILTRO de texto no topo; abas **Recent / All** (o recente primeiro); nome de exibição por padrão; voltar ao padrão no menu. É ferramenta de construção, não de show. | [The Object Inspector](https://docs.cycling74.com/max8/vignettes/inspector) · [inspector toolbar](https://docs.cycling74.com/api/latest/max8/vignettes/inspector_toolbar) |
| **Bitwig** | Duas coisas separadas: o **Device Panel** (o aparelho em si, com os knobs, NA cadeia — é o "controle no objeto") e o **Inspector** (lateral, só metadados e o raro do que está escolhido: nome, modulação, cor). Remote Controls = 8 knobs por página, mapeados ao controlador. | [Device Panel](https://www.bitwig.com/userguide/bws44-504/the_device_panel) · [Inspector Panel](https://bitwig.com/userguide/latest/meet_inspector_panel) · [MIDI Controllers](https://www.bitwig.com/userguide/latest/midi_controllers) |
| **Resolume** | Painéis FIXOS (clip, layer, composition) que mostram o escolhido; podem ser desencaixados. No show, o que se toca fica na GRADE de clips + faders da layer. | [Interface Layouts](https://www.resolume.com/support/en/layouts) · [Vocabulary](https://resolume.com/support/en/vocabulary) |
| **Figma** | Properties panel à direita, CONTEXTUAL (muda a cada escolha), agrupado por tarefa. Reclamações conhecidas: ações escondidas no "mais" difíceis de achar, tudo pequeno, painel não recolhe. | [Navigating UI3](https://help.figma.com/hc/articles/23954856027159) · [fórum: ações confusas](https://forum.figma.com/suggest-a-feature-11/properties-panel-selection-actions-quite-confusing-41667) |
| **Blender** | Properties editor com abas de ícone + busca (Ctrl+F) + PIN (prende num objeto); a barra N do viewport = o essencial do objeto escolhido. Ícone-aba sem texto é a crítica clássica. | [Properties Editor](https://docs.blender.org/manual/en/4.5/editors/properties_editor.html) |

**Princípios**
- **Progressive disclosure (NN/g, Nielsen 2006):** adiar o avançado/raro pra uma tela secundária deixa o programa mais fácil de
  aprender e com menos erro. Duas coisas a acertar: a DIVISÃO entre o inicial e o secundário, e o CAMINHO óbvio até o secundário.
  "O fato de algo aparecer na tela inicial diz ao usuário que é importante." Mais de um nível é permitido. —
  [NN/g](https://www.nngroup.com/articles/progressive-disclosure/) · [IxDF](https://ixdf.org/encyclopedia/progressive_disclosure.html)
- **Ícones precisam de rótulo de texto VISÍVEL** (não só no hover: custa interação e não funciona no toque). Sem padrão de uso, o ícone
  sozinho é ambíguo. — [NN/g Icon Usability](https://www.nngroup.com/articles/icon-usability/) · [NN/g vídeo](https://www.nngroup.com/videos/icon-text-labels/)
- **Popover × painel lateral × modal:** popover = pequeno, ancorado no objeto, pra ação curta ligada A ELE, some sem bloquear;
  painel lateral = conteúdo de apoio que se consulta ENQUANTO trabalha; modal = só decisão grave. Aviso nunca em popover (some fácil).
  — [Apple HIG popovers](https://developer.apple.com/design/human-interface-guidelines/popovers) · [SAP Fiori popover](https://www.sap.com/design-system/fiori-design-web/v1-139/ui-elements/popover/usage) · [GitLab popover](https://design.gitlab.com/components/popover) · [Visa panel](https://design.visa.com/components/panel/usage/)

**O que serve pro PRISMA**
1. O PRISMA já é VCV/Bitwig-Device (o canvas é o palco: knob, seletor, liga, jack, fader e olho estão NO MÓDULO). O painel de hoje
   é um **TouchDesigner/Max inspector enxertado** — repete o que está no módulo (fader de opacidade, olho, liga, apagar) e mistura
   com o raro (máscara e/ou, memória, fonte crua/1 quadro atrás, legado v4). Isso é o "aba abrindo com botão que eu não sei usar".
2. Seguir o **VCV**: duplo clique NÃO abre painel. O raro mora no **menu do direito do módulo**, com VERBO + uma linha do que faz
   (o padrão de menu do PRISMA já tem título + linha: `ctxMenu`). Opção de estado (liga/desliga) no menu = item com ✓.
3. O que precisa de mais espaço que um menu (o MOVIMENTO: modo/forma/ciclo/passos/fontes) vira **popover ANCORADO no próprio knob/
   alterador** (≤ 1 coisa por vez, fecha ao clicar fora) — é a "ação curta ligada AO objeto". Nunca uma coluna inteira.
4. **Duplo clique = enquadrar** (G já faz isso: "enquadra o escolhido, de novo = volta"). Óbvio, pequeno, reversível, sem botão novo;
   é o mesmo gesto do Blender (numpad . = foca o escolhido) e do zoom-to-fit de editores de nó.
5. Todo item com TEXTO (sem ícone solto), como pede a NN/g e a regra do projeto "rótulos curtos, sem frase".

---

## 2. Cenas, bancos e setlists

| Referência | O que faz | Fonte |
|---|---|---|
| **Ableton Live (Session)** | Cenas = FILEIRAS; o botão ▶ da cena dispara tudo; quantização global (Control Bar) decide QUANDO entra; **"Select Next Scene on Launch"**: a de baixo vira a escolhida (= nosso GO AVANÇA); cancelar disparo pendente pelo menu. ESCOLHER uma cena ≠ DISPARAR (só o ▶ dispara). | [Session View](https://www.ableton.com/en/live-manual/12/session-view/) · [Launching Clips](https://www.ableton.com/en/live-manual/12/launching-clips) |
| **Launchpad / Push / APC** | Estados do pad, iguais em todo controlador da família: **apagado = vazio · aceso = tem · pulsa LENTO = tocando · pisca RÁPIDO = disparado, esperando entrar**. A tela do software mostra a MESMA grade. | [Launchpad Pro guide](https://fael-downloads-prod.focusrite.com/customer/prod/s3fs-public/novation/downloads/10594/launchpad-pro-user-guide-en.pdf) · [Using Push 2](https://www.ableton.com/en/manual/using-push-2) |
| **QLab** | Lista de cues + **PLAYHEAD** (▷ na cue em standby) + painel de standby acima com o NOME e as NOTAS da próxima; **GO** (espaço) dispara a que está em standby e o playhead anda. "Lock playhead": escolher/inspecionar uma cue sem mudar a próxima. | [QLab (manual 4, cópia)](https://www.scribd.com/document/531056261/QLab-4-Reference-Manual) · [fundamentos](https://techie-docs.pages.dev/qlab/qlab-fundamentals) |
| **grandMA3** | Cues dentro de SEQUÊNCIAS (pool); EXECUTORES = os controles físicos que tocam uma sequência; **páginas** de executores; Go / Go− / Goto (Goto = pular direto). | [Cue playback](https://help.malighting.com/grandMA3/2.5/HTML/cue_playback.html) · [executor](https://help.malighting.com/grandMA3/2.5/HTML/qsg_cue_executor.html) |
| **Resolume** | DECKS (abas embaixo da grade) = coleções de clips em colunas; trocar de deck não corta o que toca; 7.18 ganhou um menu de deck pra show grande. | [Resolume — decks](https://resolume.com/article/9) · [Vocabulary](https://resolume.com/support/en/vocabulary) |
| **VDMX / MadMapper** | VDMX Cue List: TRANSPORTE no topo (anterior/próxima/GO), a LISTA embaixo com busca. MadMapper: Cenas + Cues e um agendador. | [VDMX Cue List](https://vdmx.vidvox.net/tutorials/introduction-to-the-cue-list-plugin) · [MadMapper Cue Scheduler](https://madmapper.com/files/07-Cue%20Scheduler.pdf) |
| **Elektron (Digitakt)** | 8 BANCOS (A–H) × 16 padrões; banco = BANK + tecla, padrão = PTN + tecla; trocar no meio = ENFILEIRA e entra no fim do padrão (= nossa grade/PRÓXIMA). | [Digitakt (manual)](https://www.bhphotovideo.com/lit_files/1001265.pdf) · [SOS review](https://www.soundonsound.com/reviews/elektron-digitakt) |
| **Prophet-6 / Korg** | Bancos de programas numerados; o VISOR mostra banco + número + nome; selecionar = botões numéricos. | [Prophet-6 manual](https://manualmachine.com/sequential/prophet6/20322638-operation-manual) |
| **AKAI MIDI Mix** | LED do MUTE/REC ARM só obedece NOTA (não CC), velocidade > 0 acende, 0 apaga; BANK ◀ ▶ = andar de 8 em 8. O que o PRISMA já faz bate com isso (REC ARM = posição, LED fixo/lento/rápido). | [Akai — LED em apps de terceiros](https://support.akaipro.com/en/support/solutions/articles/69000875651-akai-pro-midimix-led-feedback-in-3rd-party-applications) · [Cantabile — LEDs por nota](https://community.cantabilesoftware.com/t/akai-midimix-leds-and-semi-complex-bindings/3295) · [Zynthian wiki](https://wiki.zynthian.org/index.php/Akai_MIDI_MIX) |

**O que serve pro PRISMA**
1. **O banco É uma fileira de 8 programas** (Elektron/Launchpad/MIDI Mix): na tela, a MESMA grade de 8 com os MESMOS estados dos LEDs
   (vazio · tem · NO AR pulsa lento · PRÓXIMA pisca rápido). De relance: qual banco, qual no ar, qual é a próxima, o que está em cada R1–R8.
2. **Escolher ≠ disparar** (Ableton, QLab com lock): clicar numa cena na lista hoje PÕE NO AR na hora — num show isso é o erro mais caro.
   Padrão: clique = marca PRÓXIMA (standby); GO (ou duplo clique / o ▶ da linha) = no ar. Mantém o "cena por letra = segurar".
3. **Standby à vista** (QLab): a barra de cima mostra NO AR e PRÓXIMA com os nomes inteiros, e o GO diz o que vai fazer.
4. **Bancos como abas** (decks do Resolume, bancos A–H do Elektron), não `<select>`; "todas as cenas" = a BIBLIOTECA (de onde se põe
   cena no banco), separada da navegação.
5. **Transição/grade longe da navegação** (Ableton: quantização na Control Bar, não na lista): um lugar só, embaixo, recolhido.

---

## 3. Engenharia de estado atômico

| Ideia | De onde | Fonte |
|---|---|---|
| **Fonte única de verdade** + **reducer puro** `(estado, ação) → estado` | Redux (os 3 princípios), Elm (`update`) | [Redux — three principles](https://redux.js.org/introduction/threeprinciples) · [Redux — prior art (Elm)](https://redux.js.org/introduction/priorart) |
| **Comando / evento + desfazer por COMPENSAÇÃO** (o desfazer é outro comando, a história só cresce); consumidores IDEMPOTENTES (o evento pode chegar 2×) | Event sourcing | [Microsoft — Event Sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing) |
| **Concorrência otimista com VERSÃO**: o comando leva a versão que leu; versão velha = recusa. Atualização otimista no cliente guarda o anterior e desfaz se o servidor recusar; reconciliar SÓ com a confirmação do próprio pedido (id do cliente) pra resposta atrasada não pisar no novo. | CQRS | [Optimistic updates and CQRS](https://medium.com/resolvejs/optimistic-updates-and-cqrs-b87a3bd9b350) · [Salesforce eng.](https://engineering.salesforce.com/?p=1870) |
| **SSE com `id:`** — o navegador guarda o último `id` e manda `Last-Event-ID` ao reconectar; o servidor decide o que reenviar; `retry:` limita a martelada | WHATWG HTML §9.2 | [WHATWG SSE](https://html.spec.whatwg.org/dev/server-sent-events.html) · [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events) |
| **Escrita atômica**: temp NO MESMO diretório → `fsync` do arquivo → `rename` por cima → `fsync` do DIRETÓRIO (sem ele a entrada nova pode sumir num crash) | POSIX na prática | [GNOME — rename method](https://blogs.gnome.org/alexl/?p=92) · [atomicfile (Go)](https://pkg.go.dev/github.com/cplieger/atomicfile) |

**O que serve pro PRISMA**
- O `dash_server` já grava com `_write_atomic` e patcha o módulo `tuning`. Falta: UM caminho de mutação (trava → cópia → aplica →
  **invariantes** → grava → publica com **`rev` monotônico**), conferir se o `_write_atomic` faz o `fsync` do diretório, e o SSE levar
  `rev` pra aba descartar estado mais velho (2 abas). Desfazer por cena = comandos de compensação (já é "por cena").
- Invariantes = função PURA em `dash_data.py` (testável sem servidor) com espelho JS — o mesmo modelo do `migrate_graph`/`migrateGraph`.

---

## 4. Testes de stress

| Ferramenta / técnica | O que faz | Fonte |
|---|---|---|
| **Hypothesis `RuleBasedStateMachine`** | gera SEQUÊNCIAS de ações (regras), checa `@invariant` depois de CADA uma, `@precondition` filtra regra impossível, `Bundle` guarda o que foi criado; quando falha, ENCOLHE até a menor sequência que quebra | [Stateful tests](https://hypothesis.readthedocs.io/en/latest/stateful.html) |
| **gremlins.js** (monkey) | "horda" de gremlins (clicker, toucher, formFiller, scroller, typer) + mogwais (fps, alert, gizmo = para depois de N erros); semente fixa = reproduzível | [gremlins.js](https://github.com/marmelab/gremlins.js) · [shinytest2 + gremlins](https://cran.r-project.org/web/packages/shinytest2/vignettes/using-monkey-testing.html) |
| **CDP `Performance.getMetrics`** | `JSHeapUsedSize`, `Nodes`, `JSEventListeners`… a cada N s = curva de memória/DOM do soak; `HeapProfiler.collectGarbage` antes de medir | [Performance.pdl](https://chromium.googlesource.com/devtools/devtools-frontend/+/HEAD/node_modules/devtools-protocol/pdl/domains/Performance.pdl) · [puppeteer metrics](https://pptr.dev/api/puppeteer.metrics) |
| **Soak / caos** | horas de uso com a curva de memória (inclinação ~0), queda de rede no meio, `kill -9` no meio da escrita | (prática; ver §3 escrita atômica) |

**O que serve pro PRISMA**: o monkey NÃO precisa do gremlins.js (sem npm no app): o `tests/dash_gestos.py` já fala CDP com eventos de
mouse/teclado de verdade — um gerador com SEMENTE fixa (reproduzível) por cima dele, `Runtime.exceptionThrown` = erro de JS, fps real
por `requestAnimationFrame` contado na página, `Performance.getMetrics` pra heap/nós. Hypothesis entra no `.venv` (só nos testes).

---

## 5. Estrobo / "a tela escurece" (pra fase 0B)

| | | Fonte |
|---|---|---|
| **WCAG 2.3.1** | no máx. **3 flashes em 1 s**, OU abaixo do limiar. Flash = par de mudanças opostas de luminância ≥ 10% (WCAG 2.0/2.1: relativa, com a mais escura < 0,80) — em 2.2: ≥ 20 cd/m² com o escuro < 160 cd/m²; vermelho saturado tem teste próprio; ÁREA importa (> 25% de ~341×256 px numa tela de 1024×768 ≈ 1/4 do campo de visão central). | [W3C Understanding 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html) |
| **Ferramentas** | PEAT (análise), o filtro "Photosensitivity" do Kdenlive (SUAVIZA o flash no tempo em vez de escurecer tudo); patentes de "correção de flash" baixam a VARIAÇÃO, não o nível. Nenhum VJ grande (Resolume/MadMapper) tem limitador embutido: é responsabilidade do artista/produção. | [Kdenlive Photosensitivity](https://docs.kdenlive.org/en/effects_and_filters/video_effects/stylize/photosensitivity.html) · [Trace/PEAT](https://trace.umd.edu/?p=1669) · [patente](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/10621950) |

**O que serve pro PRISMA**: um anti-estrobo que **escurece a imagem inteira** (o master a 0,35 por 1 s) parece DEFEITO pra quem não vê
o aviso. O padrão das ferramentas é **suavizar a variação** (filtro temporal na luminância: o flash vira um pulso lento) e deixar o nível
médio. Decisão concreta na fase 0B, com PROVA da caixa-preta.
