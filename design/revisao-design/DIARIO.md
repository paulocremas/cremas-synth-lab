# Revisão de design — DIÁRIO (histórico longo; o HANDOFF fica curto)

## Sessão 1 — 2026-12-03 — fase 0 (pesquisa + diagnóstico)
- Branch `revisao-design` criado a partir de `dashboard-channels-output` (36a3fdb).
- Pesquisa na web → `PESQUISA.md` (inspetor: VCV/TD/Max/Bitwig/Resolume/Figma/Blender + NN/g; cenas: Ableton/Launchpad/QLab/grandMA3/
  Resolume/VDMX/MadMapper/Elektron/Prophet/MIDI Mix; estado atômico: Redux/Elm/event sourcing/CQRS/SSE id/rename+fsync; stress:
  Hypothesis/gremlins/CDP metrics; estrobo: WCAG 2.3.1, Kdenlive, PEAT).
- Fotos: `antes/` = `tests/estetica.py` (19 superfícies) + `tests/paineis_foto.py` (NOVO: painel de cada tipo p1–p7 + cenas p8–p10).
- `INVENTARIO.md`: cada controle do painel e das cenas → o que faz, onde mais existe, se leigo entende, destino.
- `PLANO.md`: fases 0B–6 com as decisões propostas.
- Achados que valem lembrar: evento e MÃO não abrem nada no duplo clique; átomo tem 2 cabeçalhos; clicar numa cena PÕE NO AR;
  nome do banco cortado na barra; a ⚙ da cena abre o editor fora da vista.
- Pista da fase 0B (NÃO provada): `Limiter.step` divide a luminância do quadro lido ASSÍNCRONO (`pv_grab` → renderizado com o ganho
  de 1–2 quadros antes) pelo ganho ATUAL `self.g` → durante o ataque (50 ms) o "raw" calculado salta → inversões falsas → o
  anti-estrobo pode se REALIMENTAR e segurar o master em 0,35. `LIMITS` não existe no `tuning.py` → liga por padrão (on=1, flash=1).
  Também: `FLASH_STEP` 0,10 na MÉDIA do quadro inteiro (WCAG fala de área ≥ ~25% do campo central) — pulso no kick + chimbal dispara.
- `hypothesis` NÃO está no `.venv` (instalar na fase 5: `.venv/bin/pip install hypothesis`; só teste, não vai no app).

## Sessão 2 (autopiloto) — 2026-12-03 01:08–01:25 — fase 0B, CORTADA pelo limite de uso
- Escreveu `src/caixa_preta.py`, reescreveu o `Limiter` (o anti-estrobo suaviza no tempo, `ANTIFLASH_SRC`, em vez de baixar o master),
  ligou a caixa-preta no native, a boia/Proteção no dash e os testes. Cortada no meio da validação no motor: sem handoff nem commit.
- A cópia de teste dela (`/tmp/claude-sp/run`) ficou com o `tuning.py` QUEBRADO (trocou só a 1ª linha do `SCENES = [` multilinha) —
  por isso a última validação "deu erro de JSON": o motor nem subiu. E rodava o motor com `--device /dev/video0` com o app aberto.

## Sessão manual — 2026-12-04 — checagem + fecho da 0B (pedido do usuário: "rode todas as mudanças sem me pedir nada")
- Prova (simulação do `Limiter` velho, o do commit): com o atraso de 1 quadro e sem ele dá IGUAL → a pista "dividir pelo ganho de um
  quadro atrasado" está DERRUBADA. A causa: o anti-estrobo disparando de verdade — kick + chimbal (ou pulso em colcheia) = master a
  0,35 100% do tempo; só o kick a 128 BPM não dispara. Agravante: media com gama — chimbal +0,11 sRGB = +0,056 linear (abaixo do
  WCAG) disparava. A pasta de dados do app tem `LIMITS` com `flash: 1` (ligado no show).
- Consertos: `Limiter` detecta flash em luminância LINEAR (`_luma_lin`) e só conta par com o lado escuro < 0,80 (WCAG); `forca` fica
  0,8 (mais fraco deixa o estrobo 8/s acima do degrau do WCAG). Caixa-preta: só acusa escuro que FICA 2 s (`DURA_S`), na média de
  0,5 s (`MEDIA_N`), descarta se o brilho cru volta (pulso), empate = pico mais recente; o native manda a MÉDIA dos quadros entre
  amostras (1 quadro a cada 0,1 s "batia" com o BPM). Antes, um visual no kick dava 80 "escureceu"/min.
- `tests/escurece_motor.py` (NOVO, no `tudo.sh --lento`): motor inteiro numa cópia (AST no tuning, `PRISMA_PORT` 8796, `--screen` =
  sem webcam), imagem clara gerada: estrobo 8/s (age, master 1, saída estável 0,39–0,48, nada acusa) · GO dip_black (nada) ·
  BLACKOUT (acusa) · camada desligada (acusa) · teto 20% (acusa a proteção). Ele PEGOU um defeito que a conta não via: o anti-estrobo
  entrando era acusado (1 quadro branco × a média suavizada) → a média de 0,5 s.
- Hover gradual dos cabos (pedido do usuário no meio da checagem): `cabLv`/`cabEase` no dash5, teste `t6_cabo_hover_devagar`.
- Autopiloto: `rodar_prompt.sh` espera o horário do "resets" do limite (antes desistia em 2 erros); o prompt pede commit `wip:` a cada
  passo, motor só numa cópia sem webcam, PARADA pra revisão visual depois da fase 2, e não separar o dash em arquivos.
- Entregue no app (dist/prisma + pasta de dados, conferido com cmp). `native_synth.py` só vale reabrindo o app.
- Commits feitos depois, com o ok do usuário (04/12): `630dbc9` hover gradual dos cabos e o commit da fase 0B (este).

## Sessão 1 do autopiloto — 2026-12-04 — fase 1: o módulo sem "aba abrindo"
- Feito: o painel `#insp` não abre mais com nada; ficou só o POPOVER de movimento (`openPop`: `mov` knob · `lay` entrada · `sinal`
  alterador) ao lado do módulo. 2 cliques = enquadrar (`frameObj` no G6; de novo sem mexer a vista = volta; todo tipo, incl. RELÓGIO E
  SOM e MÃO). Direito = `moduleMenu` (itens de `nodeMenuItems`/`ctrlMenuItems`); `ctxMenu` ganhou ✓ (`ckon`), submenu no lugar e campo.
- `t6_painel` (falha antiga) → `t6_menu_modulo`; novo `t6_menu_nada_sem_caminho`. Fotos `depois/` (05-menu-modulo, 06-popover-*, p1–p7).
- `_pele_unica` (falha antiga): só falha depois de `t6_evento_cabo` — no começo dela os nós já vêm SEM átomos (lastBindings com 2
  chaves); refazer a cena fixa não segura. Causa provável: o servidor recusa/atrasa o bindings da cena fixa depois do evento_cabo.
  3 tentativas, sem achar — fica pra fase 5 (concorrência/SSE).
- Sem node no PC: sintaxe do dash5 = `dash_gestos.boot()` + ler `Runtime.exceptionThrown`.

## Sessão (autopiloto 2) — 2026-12-04 — fase 2: cenas e bancos legíveis
- `renderScenes` reescrito: fichas de banco (`renderBanks`/`bankMenuItems`), cenas numeradas pela posição com LED (`sceneState`/
  `ledMode`, usa `LEDCFG` do REC ARM), faixa da página a cada 8, `sceneMenuItems` (direito), `#sc-lib` (todas as cenas) e `#sc-tr`
  (transição; `trSummary` chamado também do `syncTempoCfg`). Saíram `scenePanel`, `setBox`, `sceneOpen`, `setOpen`, `.nx`, o segurar.
- Clique = PRÓXIMA; o duplo clique é por TEMPO (`padClick`, 450 ms) porque o 1º clique recria a lista (o `dblclick` do DOM se perde).
- Barra: `#cn-btn` 212 px em 2 linhas (`.cn-t`: `#set-name` pequeno azul + `#cn-name`); "banco longo de sexta" cabe (letter-spacing .05em).
- `#left` aberto: 300 px, `#scenes-p` encolhe (`flex: 0 1 auto`) → a lista rola e os recolhidos ficam à vista.
- Divergência do PLANO: grade de 8 + lista → UMA lista numerada (registrado no DECISOES, histórico fase 2).

## 2026-12-05 — revisão do usuário + 2b (via chat)
- O usuário viu as fotos das fases 1 e 2 e aprovou com 2 ajustes; o autopiloto foi solto pra 2b e CANCELADO 1 min depois ("vamos fazer
  via chat"). Ele tinha mudado só o CSS do menu (`.ctxm .nm-it b/small` quebrando em 2 linhas) — ficou.
- Medindo de verdade (`t6_menus_sem_corte`, 432 textos): com o CSS novo os ITENS já cabiam; os 77 cortes eram TODOS o título do átomo
  (a descrição inteira do cabeçalho, com o "knob = …"). Título = a 1ª frase (`firstSentence`), até 3 linhas.
- Eu tinha dito ao usuário que o "seguir" do popover repetia os presets: ERRADO — eram os movimentos que já existem na cena (os
  alteradores ESTOURA NO DROP e PULSA), com o mesmo nome do preset de que nasceram. Conserto = identidade (origem + cor do cabo +
  borda tracejada), não tirar.
- Lado do popover = o que cobre menos módulos, só ao abrir (seguindo a câmera o lado fica). Na cena das fotos o Contornar está colado
  na esquerda: não cabe à esquerda, abre à direita (correto).
- Testes: tudo.sh verde; gestos 79 ok + `_pele_unica` (antiga). Entregue (só dash5.html). Fotos `depois/` refeitas.

## 2026-12-05 — bug do Esc na saída + fase 3 (via chat)
- Esc segurado na saída em TELA CHEIA: o 1º Esc saía da tela cheia no aperto → janela reaberta → o SDL soltava o Esc (foco) → nada
  fechava e o resto caía no dash. Agora sai da tela cheia ao SOLTAR; anel no dash; grade gravada e dash fechado em todo fim
  (`tests/fechar_motor.py`, HOME e navegador de mentira). O caso do foco não dá pra reproduzir sem tela: a prova é o caminho.
- Fase 3 em 5 passos (ARQUITETURA.md). O que deu trabalho: (1) o `_tx` relendo 2× o arquivo inteiro deixava gravar ~60 ms → posições
  guardadas + leitor de JSON (bloco "um item por linha" juntado de volta); (2) a MESCLA no lugar de só recusar; (3) a página recém-aberta
  com base 0 estragava a cena guardada (achado pela invariante das CENAS — por isso ela confere cada cena quando grava as cenas);
  (4) `t6_dentro_do_relevo` intermitente = a aba adotava a foto do meio da fila → `inflight`.
- Testes: tudo.sh --lento verde; gestos 83 ok + `_pele_unica` (antiga); nenhuma invariante acusada na suíte inteira.

## 2026-12-05 — fase 4 (via chat)
- Medir antes de tudo: `tests/medir_dash.py` (linhas, abrir, fps, ms parado/andando, heap). Nenhuma sub-fase mudou os números.
- 4a: a busca por nome não acha o código morto grande (ele é citado — por código que nunca roda). Análise de ALCANCE em ponto fixo +
  ler o que fica atrás de `return`/`display: none`. Um corte meu deixou o corpo do `portXY` solto (só a 1a linha saiu) e o dash nem
  compilava — pego na hora pelos gestos (`mode is not defined`).
- 4b: troca automática SÓ das formas exatas; 3 caíram sob `if (x)` sem chaves e deixariam o redesenho condicional — consertadas.
- 4c: antes de mexer, CARACTERIZAÇÃO: os POST reais da suíte de gestos (16 rotas) + os do formato documentado + corpos de erro,
  reproduzidos num servidor limpo (pastas copiadas: rotas de shader/mídia mexem em arquivo) — determinístico (0 diferença em 2 rodadas).
  Depois: 308/319 iguais, os 11 `[]` que derrubavam a conexão viraram 400. Blocos do tuning: byte a byte igual (14 setters comparados
  contra a versão do commit anterior).
- `_vazio_abre_menu` falha só no recorte `roda arrast cabo menu cena` — igual com o dash do commit anterior (ordem dos testes).


## 2026-12-05 — fase 5 (via chat): stress
- `hypothesis` instalado com `uv pip install --python .venv/bin/python hypothesis` (pedido do usuário; só pros testes, fora do
  requirements). `tests/stress.py`: rápido (~15 s, no `tudo.sh`), `--stress` (~15 min), `--soak`. Cada teste mede e compara com um limite.
- A máquina de estados achou, em ordem: PRÓXIMA com o nome velho (2 passos: marcar A, renomear A→B); renomear cena gravando SCENES e
  SHOW_SETS separados; a mesa em dois pedidos; a MESCLA criando fio solto (apagar × ligar), juntando o `file` de uma aba com o `dup` da
  outra e descartando uma de duas fontes criadas juntas (mesmo `dup`). Um caso era defeito do MEU modelo (o `g_atomo` nascia `'@-'`).
- Threads de verdade: 450 acusações em 4 s (banco criado que sumia, banco ativo apontando pra nada) = ler-mudar-gravar sem trava comum.
  Trava do show com ORDEM fixa; a da grade sem disco (o motor pega ela no fim do quadro). Teste com o "motor" e a grade junto: sem deadlock.
- O monkey só pegava cena por acaso: painel de cenas aberto 30 de cada 100 gestos. Memória: os pontos de controle OSCILAM (painel montado
  ou não), não sobem — medir entre pontos de controle, não contra o começo (a 1a abertura de um painel monta o DOM dele uma vez).
- 5 abas: as abas de fundo processam a cada 200 ms (`document.hidden`) e não convergiam — cada aba numa janela. O hot-reload no meio do
  arrasto mostrou o bug do reload (revisão a 0, histórico perdido). Ao consertar, um teste meu gravou no `src/tuning.py` do repo (o `_cfg`
  também era recriado pelo reload e o `grid_flush` do teste foi pro caminho padrão) — restaurado do git; `_cfg` sobrevive; o `stress.py`
  confere o tuning do repo no fim. Isso também explicou a `_troca_de_cena_nao_vaza` que tinha falhado (os gestos copiam o tuning do repo).
- MIDI: o valor final da Proteção não ficava no último CC — o `set` do MIDI não marcava toque. Provado: sem o conserto o teste acusa.
- `_pele_unica` (a "falha antiga"): o dash CONGELAVA — plaqueta do cabo de evento sem módulo dentro de um comentário desde 4924d75.
  Provado com o dash do commit anterior (o gesto novo falha nele e passa no novo).
- Escala: medido com perfil do CDP — 77% do quadro é pintura fora do JS (software no Chromium sem tela; com ou sem `--disable-gpu` ele usa
  SwiftShader). Não otimizei: decisão do usuário (BACKLOG, fase 5).
- Motor 10 min (5d): verde de primeira (5 994 trocas, fps 30 → 30, +0,5 MB). O que deu trabalho foi o ENTREGAR: com o app aberto, o
  `dash_server.py` novo recarrega lá dentro com o `plat.py` VELHO — o `start()` chamaria `plat.pid_vivo` (não existe nele) e o servidor do
  dash cairia. Tolerância + teste antes de entregar; entrega com os .py primeiro e o dash5.html 5 s depois (o dash novo fala `/mesa`).
- `--stress` passava de 15 min (o motor sozinho é 10): estado 150 casos, threads 15 s, monkey 450 gestos, disco 40 mortes.


## 2026-12-05 — fase 6 (via chat): fechamento
- As respostas do usuário às decisões da fase 5 vieram EM BRANCO → PENDENTE no BACKLOG e no book; nada implementado delas.
- Refiz as fotos (`estetica.py` + `paineis_foto.py`) numa pasta temporária e comparei pixel a pixel com `depois/`: tudo < 1,5% (telas
  animadas) MENOS a roda — os títulos "FONTES"/"COR" tinham virado texto comum. Causa: a 4a cortou a 1ª linha de `#pal-cats button {` e
  deixou a 2ª (`…; }`) solta; o navegador engole a regra SEGUINTE (`.pgt`) calado. Nenhum teste mede estilo: só a comparação de fotos viu.
  Mesmo padrão do `portXY` da 4a. Conserto + chaves do CSS no self-check do `dash_server` (provado: acusa a versão quebrada).
- `depois/`: só a `06-popover-movimento` trocada (o título da 2b veio depois das fotos); o resto bate.
- CLAUDE.md (regras das fases 1–5, sem a história), DECISOES ("decididas pelo padrão" numerada, com como reverter), BACKLOG (o que
  ficou num lugar só; itens velhos do painel/tema cel/duplicatas fora), memória `prisma-revisao-design` + 4 memórias corrigidas, book
  `index.html` local.
- Suíte longa, 1ª rodada: `abas` e `midi` FALHARAM — com o código do HEAD também (não era a mudança desta fase). A máquina estava
  carregada (o PRISMA aberto do usuário ~60% de CPU, load 11–14). `abas`: tentei primeiro a ordem dos pedidos (`seq` por aba) — não
  resolveu, DESFEITO. Contei os 409: 81 numa rodada, com bases 8 e 10 = a aba nunca avançou a base; com o histórico em 4096, zero 409 e
  passa → conserto = a foto da base por aba. `midi`: `var:dist` tem piso 0,05 (CC 0 → 6) e o último CC dele calhou 0 → o teste pergunta
  ao controle.
