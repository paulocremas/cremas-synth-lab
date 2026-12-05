# PROMPT — revisão geral do DESIGN + refatoração total + testes de stress (autopiloto)

HANDOFF: HANDOFF_REVISAO_DESIGN.md

Responda sempre em pt-BR. Repo `cremas-synth-lab`. Leia antes de tudo: `CLAUDE.md`, `DECISOES.md` ("O que vale hoje"), o fim do
`BACKLOG.md`, `shaders/ATOMO.md` e a memória do projeto (`MEMORY.md`: visão "super sintetizador de imagem", estética vem do canvas,
touchpad, peles todas escuras, preferir tirar a acrescentar). Se o arquivo de HANDOFF existir, ele manda: continue de onde parou.

## O pedido do usuário (nas palavras dele, resumido)
1. "Revisão geral do design, incluindo as visualizações de duplo clique no módulo: **não gosto dessa aba abrindo e tem muito botão
   lá que eu nem sei como usar**."
2. "Revisão do design das **cenas e bancos**, que está confuso de visualizar."
3. "**Refatoramento total** e **testes de stress**. Garanta o design do framework dos módulos com uma engenharia que garanta que
   **tudo está interagindo atomicamente**."
4. "Procure na net antes de tudo. Fique à vontade pra pesquisar e pensar em melhoria."
5. "Tudo feito **sem interrupções**."

## Autorização e limites (autopiloto: não há ninguém pra responder)
- O usuário autorizou fazer TUDO sem perguntar. Decisão de design que seria dele: **decida pelo melhor padrão da pesquisa**, registre
  em `DECISOES.md` como "decidido pelo padrão (reverter se pedido)" e siga. Nunca pare pra pedir licença.
- **Pare** (handoff com `ESTADO: PRECISA DO USUÁRIO` e o motivo) só se: uma mudança puder PERDER trabalho dele (cenas, bancos,
  `tuning.py`, mídia, mapas MIDI do localStorage) sem caminho de volta, ou se os testes ficarem vermelhos e você não achar a causa
  depois de 3 tentativas honestas.
- Git: trabalhe num branch `revisao-design` (crie a partir do branch atual na 1ª execução). **Commit no fim de cada fase** (mensagem
  em pt-BR, com a linha de co-autoria do sistema). **Nada de push**, nada de tag/release.
- O app do usuário pode estar ABERTO (porta 8765, pasta de dados `~/.local/share/prisma/`). Nunca mexa no show dele pelo dash aberto
  (arrastar ali GRAVA no `tuning.py` vivo), nunca mude a cena no ar dele, nunca mate o processo dele. Testes usam as portas e o
  `tuning_path` próprios (`tests/dash_gestos.py` = 8799). Backup do `src/tuning.py` e do `tuning.py` da pasta de dados no scratchpad
  antes de mexer em formato de dados; formato novo = migração que lê o velho (`migrate_graph`/`migrateGraph` são o modelo).
- ENTREGA no app (copiar pra `dist/prisma/` E pra pasta de dados, ver CLAUDE.md) só no FIM de cada fase e só com todos os testes
  verdes. `native_synth.py` só vale reabrindo; se mexer nele, diga no handoff.
- Regras do CLAUDE.md valem (plat.py, hot-reload, `if False:` do `launcher.py` pra import novo, `check_imports.py`, 60 fps).
- Motor inteiro com o app aberto: só numa CÓPIA com `PRISMA_PORT` e `--screen` (o modo padrão abre a WEBCAM e prende a câmera do
  app) — o modelo é `tests/escurece_motor.py`. Nunca `--device /dev/video0`.
- Entrega no app: o dash entregue na pasta de dados RECARREGA SOZINHO no app aberto; `native_synth.py` só reabrindo — diga no handoff.

## Modo de trabalho: UMA FASE POR EXECUÇÃO + HANDOFF
Cada execução é uma sessão nova (o script `rodar_prompt.sh` chama de novo). Pra o contexto nunca estourar:
- Faça **uma fase** (ou uma sub-fase, se a fase for grande — divida no handoff: 4a, 4b…). Terminou → testes verdes → commit →
  entrega → **atualize o HANDOFF** → termine a resposta com um resumo curto.
- Atualize o HANDOFF também NO MEIO (a cada passo que valha a pena não refazer): se a sessão cair, a próxima retoma dali.
  E dê um COMMIT de trabalho em andamento (`wip: …`) a cada passo desses: o LIMITE DE USO corta a sessão no meio de um comando
  (aconteceu na 0B: 17 min de trabalho sem handoff nem commit). Começo de sessão: `git status` — trabalho sem commit de uma sessão
  que caiu é PRA CONTINUAR (nunca checkout/reset/stash por cima).
- Formato do HANDOFF (curto, é lido inteiro a cada execução; histórico longo vai em `design/revisao-design/DIARIO.md`):
  ```
  ESTADO: EM ANDAMENTO | FEITO | PRECISA DO USUÁRIO (motivo)
  FASE ATUAL: <n — nome> · PRÓXIMO PASSO: <o que fazer primeiro na próxima execução>
  FEITO: <fases/sub-fases fechadas, com o commit>
  DECISÕES PELO PADRÃO: <lista curta, cada uma com onde está no DECISOES.md>
  TESTES: <o que roda, o que falha e por quê (as 2 falhas antigas: _painel e _pele_unica)>
  ARMADILHAS: <o que a próxima sessão precisa saber pra não quebrar nada>
  ```
- Só escreva `ESTADO: FEITO` quando a fase 6 fechar.

## Fases

### Fase 0 — pesquisa na web + diagnóstico (antes de mudar qualquer coisa)
Pesquise de verdade (WebSearch "extended" quando o "standard" vier raso; vá às fontes, não ao resumo). Saída:
`design/revisao-design/PESQUISA.md` com o que cada referência faz, a fonte (link) e o que serve pro PRISMA. No mínimo:
- **Painel de propriedades / inspetor em editores de nós e instrumentos:** VCV Rack (menu do módulo, sem painel), TouchDesigner
  (parameter window), Max/MSP (inspector), Bitwig (inspector + painel do device), Resolume (clip/layer panels), Figma (properties
  panel), Blender (N panel). Princípios: *progressive disclosure* (NN/g), "controle no próprio objeto", popover vs. painel fixo,
  rótulo sempre visível vs. ícone.
- **Cenas, bancos e setlists:** Resolume (decks/colunas), Ableton (Session View, cenas, launch), grandMA (páginas, sequências,
  executores), QLab (cue list, standby/GO), MadMapper e VDMX (cues/presets), sintetizadores (bancos de 8 programas: Prophet,
  Elektron, Korg), o AKAI MIDI Mix (o que já fizemos: REC ARM 1–8 = posição, LED fixo/lento/rápido).
- **Engenharia de estado atômico:** fonte única de verdade, padrão command/transação (Redux, event sourcing, Elm), número de
  revisão monotônico pra descartar atualização velha (SSE), escrita atômica de arquivo (rename), invariantes checadas a cada mutação,
  concordância JS↔Python.
- **Testes de stress:** property-based e *stateful/model-based testing* (Hypothesis `RuleBasedStateMachine`), *monkey testing* de UI
  (gremlins.js e similares via CDP), *soak test*, caos de rede (SSE caindo, 2 abas), flood de MIDI, medição de fps/memória/nós do DOM
  ao longo do tempo, `kill -9` no meio da gravação.
Diagnóstico: `tests/estetica.py design/revisao-design/antes` (fotos de TODAS as superfícies) + fotos do painel de duplo clique em
cada tipo de módulo (fonte, átomo, mistura, saída, alterador, evento, MÃO) + o painel "cena ▾". Faça o INVENTÁRIO do painel de
duplo clique: cada botão/controle → o que faz, se já existe em outro lugar (no próprio módulo, no menu do direito, na roda), se um
leigo entende sem ler o código. Mesma coisa pra cenas/bancos. Termine com `design/revisao-design/PLANO.md` (o que muda em cada
fase, o que sai, o que fica e por quê). Commit.

### Fase 0B — "às vezes a tela de saída simplesmente escurece" (FEITA em 2026-12-04 numa sessão manual: ver DIARIO/DECISOES)
Pedido do usuário (2026-12-03). Ele não sabe por quê. Ache a causa com PROVA, não com palpite. Suspeitos já conhecidos no código:
- **Limiter** (`native_synth.Limiter`, `tuning.LIMITS`): o anti-estrobo (WCAG 2.3.1) baixa o MASTER pra `FLASH_GAIN` 0,35 quando há
  > 3 flashes/s e segura `HOLD_S` 1 s depois de parar; o teto de brilho (`bright`) também baixa. Visual que pulsa no kick dispara
  isso fácil. O aviso é o `#lim-top` na barra — ele é visível o bastante? o usuário nunca ligou o aviso ao escuro.
- Transição padrão `dip_black.glsl` (`TRANSITION_DEFAULT`): toda troca passa pelo preto; GO repetido / troca quantizada esperando.
- Auto-nível (`_auto_levels` → `u_lv`), `SCENE_GRADE`/`OUTPUT_GRADE` (master, `fxamt`), BLACKOUT/master pelo MIDI (fader encostado,
  SEND ALL despejando valores), alterador/movimento levando opacidade a 0, ação de evento (`acao` alterna/desliga camada),
  máscara do Assunto vazia (`region: subject`), fonte travada (`_pool_reader`, `READER_STALL_S`), `/mv-freeze`.
Como: (1) **caixa-preta** no native: um buffer circular (últimos ~30 s, barato, fora do loop GL) com a luminância média da saída e
cada multiplicador que pode escurecer (ganho do Limiter + `why`, master, blackout, fxamt, `u_lv`, progresso da transição, opacidade
das camadas, estado das fontes); quando a luminância cai mais que X% em menos de Y s sem a fonte ter escurecido, grava o retrato com
os CULPADOS em ordem (`/escureceu` ou no SSE) e o SOCORRO/boia do dash mostra "a saída escureceu por: limitador anti-estrobo (6
piscadas/s)". (2) Reproduza cada suspeito num teste do native em segundo plano (`PRISMA_HIDDEN=1`). (3) Conserte o que for defeito;
o que for proteção vira escolha CLARA (ex.: o anti-estrobo pode suavizar só o que pisca em vez de escurecer tudo, ter força/limiar
ajustáveis e um aviso impossível de não ver) — decida pela pesquisa (WCAG, como Resolume/MadMapper/consoles tratam estrobo) e
registre. O teste de stress do native (fase 5) passa a checar "nenhum escurecimento sem culpado registrado".

### Fase 1 — o módulo sem "aba abrindo"
Meta: o usuário não vê mais uma aba grande se abrindo com botões que não entende. Direção (confirme ou corrija com a pesquisa):
- O que se usa no show fica NO PRÓPRIO MÓDULO no canvas (knobs, seletores, liga/desliga, jacks) — já é a regra "o canvas é o palco".
- O raro vai pra um lugar pequeno e explicado (menu do direito / um "⋯" no módulo / popover curto ancorado), cada item com
  verbo claro ("trocar efeito", "duplicar", "apagar") e uma linha do que faz. Sem ícone sem texto.
- O que ninguém usa ou duplica outra coisa: **sai** (preferir tirar). Cada corte vai no `DECISOES.md` com o motivo.
- Duplo clique passa a fazer algo óbvio e pequeno (ex.: enquadrar/ampliar o módulo, ou abrir o popover só com o essencial) —
  decida pela pesquisa. Nada pode ficar SEM caminho (todo controle que sai do painel tem outro lugar; teste prova).
- Testes novos em `tests/dash_gestos.py` pros gestos novos; os antigos que dependiam do painel viram os novos (não apagar
  cobertura). Fotos depois em `design/revisao-design/depois`.

### Fase 2 — cenas e bancos legíveis
Hoje: barra de cima (◀ banco › cena ▾ ▶ · próx · GO), o painel "cena ▾" (seletor de banco, lista com R1–R8, página ‹ ›,
"pôr neste banco", transição, grade/dura), arrastar pra ordenar, MIDI Mix (REC ARM, BANK, SOLO+BANK, SEND ALL = GO, desenho no
Equipamento › Controle). O usuário acha confuso de VISUALIZAR. Redesenhe pra que de relance se veja: em que banco estou, qual cena
está NO AR, qual é a PRÓXIMA, o que o GO vai fazer, quais 8 cenas estão nos REC ARM. Ideias a avaliar (não obrigatórias): o banco
como uma fileira/grade de 8 "programas" igual ao controlador (mesmas cores/estados dos LEDs: vazio · tem · no ar · próxima); bancos
como abas/fichas em vez de `<select>`; "todas as cenas" como biblioteca separada de onde se põe cena no banco (arrastar ou "+");
transição/grade num lugar só, longe da navegação. Mantenha TODOS os comportamentos de MIDI/teclado e os testes
(`t6_rec_arm_e_banco`, `t6_sets_e_midi_por_set`, `t6_cena_*`). Barra de cima ≤ 1366 px (`_botoes_parados`).

**PARADA PRA REVISÃO (pedido do usuário):** fechou a fase 2 (commit + entrega + fotos `depois/`) → HANDOFF com
`ESTADO: PRECISA DO USUÁRIO (revisar o visual das fases 1 e 2 nas fotos design/revisao-design/depois antes da refatoração)` e
termine. Ele volta o ESTADO pra EM ANDAMENTO quando aprovar.
**REVISÃO FEITA (2026-12-05): aprovado com os AJUSTES 2b do HANDOFF. Não parar de novo aqui: 2b → fase 3 → … → 6.**

### Fase 3 — framework dos módulos ATÔMICO (engenharia antes da refatoração) — FEITA em 2026-12-05 (via chat: ver ARQUITETURA.md)
Escreva `design/revisao-design/ARQUITETURA.md` e implemente:
- **Contrato do módulo:** um registro único (tipo → entradas, saídas, knobs, eventos, o que a roda/canvas/MIDI/testes usam), igual
  em JS e Python (estenda o `t6_js_python_concordam`).
- **Toda mutação é uma TRANSAÇÃO:** no servidor, um caminho só (trava → aplica numa cópia → checa INVARIANTES → grava atômico →
  publica com `rev` monotônico); no dash, um caminho só (comando → otimista → confirma ou desfaz), o desfazer por cena usa os mesmos
  comandos. Nenhum ponto mexe direto no estado compartilhado fora desse caminho (crie um teste de ARQUITETURA que procura no código
  `post('/...')` de mutação fora da camada de comandos, e o mesmo pros setters do `dash_server`).
- **Invariantes** (função pura em `dash_data.py` + espelho JS, checadas depois de cada transação em teste/debug): ids únicos, todo
  cabo aponta pra nó que existe, `mod` com `id` coerente (`_MV`), camadas/`bindings` só com fontes que existem, cenas dos bancos
  existem, alvos do MIDI existem ou são descartáveis, `tuning.py` relê igual ao que foi gravado (ida e volta).
- **SSE com revisão:** a aba descarta estado mais velho que o que já tem (2 abas mexendo ao mesmo tempo não se desfazem).
- Native: troca só na fronteira do quadro (já é assim) — documente e teste.

### Fase 4 — refatoração total (comportamento igual, código menor e mais claro) — FEITA em 2026-12-05 (via chat; 4d com o usuário)
- Antes de mexer em cada parte: testes de CARACTERIZAÇÃO do comportamento atual (o que não tem teste ganha um).
- `dash5.html` (~9,5 mil linhas) e `dash_server.py` (~4,5 mil): tire código morto, junte caminhos duplicados, nomes coerentes
  (o glossário `GLOSS` e o vocabulário do CLAUDE.md), funções grandes em partes. Separar o dash em arquivos só se o empacotamento
  acompanhar (o app recopia `dash*.html` e `src/*.py`: arquivo novo precisa entrar no `launcher.py`, `updater.sync_data`,
  `packaging/build.sh`, `.github/workflows` e no `check_imports.py`) — se for separar, faça isso numa sub-fase própria e teste o
  build (`DIST=<scratchpad> packaging/build.sh`). **No autopiloto, NÃO separe** (mexe no empacotamento e no release): anote a
  proposta no BACKLOG pro usuário decidir.
- Divida em sub-fases pequenas (4a, 4b…), cada uma com commit e testes verdes. Meça antes/depois: linhas, fps, ms do quadro.

### Fase 5 — testes de stress (`tests/stress.py`, entra no `tests/tudo.sh --stress`)
Níveis: rápido (≤ 2 min, roda no `tudo.sh`), `--stress` (≤ 15 min), `--soak` (1 h, opcional). Cada um falha com número, não com
impressão. Cubra no mínimo:
- **Estado (model-based):** Hypothesis `RuleBasedStateMachine` contra as funções do `dash_server` com `tuning_path` temporário:
  criar/renomear/apagar cena e banco, pôr/tirar/mover, PRÓXIMA/GO (incl. GO duplo), grafo (nó, cabo, laço, apagar com cabos),
  mod/eventos; invariantes depois de CADA passo; o `tuning.py` relido = o estado.
- **UI (monkey via CDP, porta própria):** N mil gestos aleatórios (clique, duplo, direito, arrasto curto/longo, roda, pinça, teclas,
  Esc) por M minutos: zero erro de JS, fps ≥ 55 (o real, não só `G6.stats.ms`), memória do JS e nº de nós do DOM sem crescer,
  nenhum clique pós-arrasto pondo cena no ar.
- **Concorrência:** 2–5 abas mexendo juntas (`TOUCH_MS`), SSE derrubado e religado no meio de arrasto, servidor reiniciando (hot-
  reload) durante gesto.
- **MIDI:** flood de 1000 CC/s, rajadas de SEND ALL, BANK/REC ARM martelados; LEDs com taxa de envio limitada; mapa sem lixo.
- **Escala:** 200 cenas, 50 bancos, 150 nós, 40 alteradores; tempo de abrir/trocar/arrastar medido.
- **Disco:** `kill -9` durante gravação do `tuning.py` → arquivo velho OU novo inteiro, nunca meio; arquivo corrompido → abre com
  o `.bom` e avisa.
- **Native** (em segundo plano, `PRISMA_HIDDEN=1`, webcam, ver CLAUDE.md): troca de cena a cada 100 ms por 10 min, fps e memória
  estáveis, nenhum ffmpeg órfão no fim (`plat.reap_orphans`), câmera nunca presa.
Bug achado = conserto + o caso vira teste permanente.

### Fase 6 — fechamento
- `CLAUDE.md` curto e atualizado (nomes/arquivos novos), `DECISOES.md` ("o que vale hoje" + histórico), `BACKLOG.md` (o que ficou),
  memória do projeto (uma linha nova no `MEMORY.md` apontando pra uma memória da revisão).
- `design/revisao-design/index.html` = book local antes/depois (fotos, o que saiu, o que mudou, decisões pelo padrão pra o usuário
  revisar e reverter se quiser).
- `tests/tudo.sh --lento` e `--stress` verdes; entrega no app; commit; HANDOFF com `ESTADO: FEITO` e o resumo pro usuário.
