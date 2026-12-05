# Revisão de design — PLANO (fase 0, 2026-12-03)

Base: [PESQUISA.md](PESQUISA.md) (fontes) + [INVENTARIO.md](INVENTARIO.md) (cada controle). Uma fase por sessão; cada uma fecha com
testes verdes, commit, entrega e o HANDOFF. Decisões marcadas **(padrão)** vão pro `DECISOES.md` como "decidido pelo padrão
(reverter se pedido)" quando forem APLICADAS.

## Fase 0B — "a saída escurece" (FEITA 2026-12-04 — o que mudou do plano: ver DIARIO.md; caixa-preta exige escuro que FICA 2 s)
1. **Caixa-preta** no native (`src/caixa_preta.py`, puro + testável; o native só empurra amostras): anel de ~30 s a 10 Hz com
   luminância média da SAÍDA (já medida no `out_analysis_thread`/`image_levels_lite` — nada no loop GL) + cada multiplicador:
   `Limiter.gain` + `why`, master, blackout, `fxamt`, `u_lv`, progresso da transição + arquivo, opacidade efetiva das camadas (com
   `_mod_total`), `acao`, fonte travada/sem quadro, `mv_freeze`, máscara do Assunto vazia. Detector: queda > 50% em < 1,5 s com a
   ENTRADA (fonte crua) sem cair → retrato com CULPADOS em ordem (o multiplicador que mais caiu primeiro). `/escureceu` + SSE
   `escureceu` → a BOIA do SOCORRO: "a saída escureceu por: limitador anti-estrobo (6 piscadas/s)".
2. Reproduzir cada suspeito num teste do native em segundo plano (`PRISMA_HIDDEN=1`, webcam): kick pulsando a opacidade (Limiter),
   GO repetido (dip_black), fader master encostado/SEND ALL, `acao` desliga, máscara vazia, fonte travada. Cada um tem que aparecer
   como culpado certo. Os puros (detector, ordem dos culpados) no self-check sem GL.
3. Conserto pela pesquisa: o anti-estrobo passa a **suavizar a variação** (filtro temporal na luminância do que pisca: o ganho segue
   a MÉDIA móvel em vez de baixar o master pra 0,35), com força/limiar no `LIMITS` e um aviso que não dá pra não ver (a boia acende +
   a barra diz "anti-estrobo segurando"). **(padrão)**. Outros culpados: defeito = conserta; proteção = escolha clara no Equipamento.

## Fase 1 — o módulo sem "aba abrindo"
- **Duplo clique no módulo = ENQUADRAR** (o mesmo do G: amplia o módulo na vista; de novo = volta) — em TODO tipo (fonte, átomo,
  mistura, saída, alterador, evento, MÃO). **(padrão: VCV/Blender; NN/g progressive disclosure)**
- **O painel `#insp` sai.** Direito parado no módulo = **MENU DO MÓDULO** (o `ctxMenu` que já existe: título + 1 linha), com VERBO, ✓
  pra estado, ▸ pra escolha (submenu). Itens por tipo = a coluna "destino" do inventário:
  - todos: enquadrar · duplicar (Ctrl+D) · apagar (Delete) · renomear… (mistura/saída)
  - átomo: trocar efeito… (abre a roda no lugar) · mistura ▸ · espelhar (mesmos knobs) · variações (4 sugestões) · entrada B sem cabo ▸
    (só com B) · semear agora / limpar agora (só com memória)
  - fonte: preencher a tela ✓ · auto-nível ✓ · rebater ✓ / usar o som deste vídeo ✓ (vídeo) · tirar do ar / pôr no ar · fora da
    máscara ▸ / máscaras ▸ (só com máscara)
  - mistura/saída: virar saída / virar mistura · no palco ▸ (saída) · posição e tamanho… (abre o TELÃO)
  - LINHA de entrada (mixer/saída), direito nela: mistura ▸ · movimento… · entra em ▸ / sai em ▸
- **Movimento = POPOVER ancorado** no knob/fader/alterador (direito no controle › "movimento…"; clicar na tampa acesa): presets à
  vista (1 toque), "ajustar…" com modo/forma/ciclo/passos/fontes. Uma coisa por vez, fecha ao clicar fora/Esc. Mesmo componente pro
  alterador (`mod.sinal`).
- **Legado** (lê fonte crua, só na batida, região v4) → migração automática no `graphFix`/`migrate_graph` (Python e JS iguais,
  teste de concordância); os botões saem.
- **Teste "nada sem caminho"**: lista de TODAS as ações do painel antigo (o inventário) × onde estão agora — o teste chama cada uma
  pelo menu/popover e confere o dado. Os 2 testes que usam o painel (`t6_painel`, `t6_saida_fader_olho`) viram os do menu/popover.
- Fotos `depois/` com `tests/estetica.py` + `tests/paineis_foto.py`.

## Fase 2 — cenas e bancos legíveis
- **Barra de cima** (≤ 1366 px): `◀  BANCO · CENA NO AR  ▶ | PRÓXIMA: nome | GO →` com os nomes INTEIROS (2 linhas pequenas no botão
  da cena: banco em cima, cena embaixo) e o GO dizendo pra onde vai.
- **Painel "cena ▾"** de cima pra baixo: (1) ABAS dos bancos (fichas; "+ banco"; direito = renomear/apagar) · (2) a **GRADE de 8** do
  banco (página atual) com os ESTADOS do LED do MIDI Mix — vazio · tem · NO AR (pulsa lento, verde) · PRÓXIMA (pisca rápido, laranja) —
  R1…R8 impressos como no aparelho; páginas ‹ › quando > 8 · (3) a lista do banco (arrastar = ordem) · (4) **BIBLIOTECA** "todas as
  cenas" recolhida, com "+" pra pôr no banco · (5) TRANSIÇÃO (grade, dura, entra com, cor da cena) recolhida embaixo.
- **Clique numa cena = PRÓXIMA (standby); GO / duplo clique / ▶ da linha = NO AR** **(padrão: Ableton escolher≠disparar, QLab
  standby/GO)**. Direito = menu da cena (renomear, tecla, tirar do banco, apagar, cor da cena). Teclado/MIDI iguais.
- Mantém `t6_rec_arm_e_banco`, `t6_sets_e_midi_por_set`, `t6_cena_*`, `_botoes_parados`; testes novos: estados da grade = LEDs,
  clique não põe no ar, nome inteiro na barra a 1366 px.

## Fase 3 — framework ATÔMICO (`ARQUITETURA.md`) — FEITA 2026-12-05 (via chat; o que mudou do plano: ARQUITETURA.md, DIARIO.md)
- **Contrato do módulo** `MODULES` em `dash_data.py` (tipo → entradas, saídas, knobs, eventos, itens do menu) + espelho JS; o
  `t6_js_python_concordam` compara os dois.
- **Servidor: UM caminho de mutação** `transact(fn)` = trava → cópia profunda → `fn` → `dash_data.invariants(estado)` → `_write_atomic`
  (+ `fsync` do diretório) → `rev += 1` → publica. Todos os setters passam por ele; teste de ARQUITETURA procura escrita fora dele.
- **Dash: UM caminho** `cmd(nome, args)` = otimista → `post` → confirma (rev) ou desfaz; o desfazer por cena usa os mesmos comandos.
  Teste procura `post('/…')` de mutação fora da camada.
- **Invariantes** (puras, Python + JS): ids únicos; cabo → nó que existe; `mod.id` coerente; camadas/bindings → fontes que existem;
  cenas dos bancos existem; alvos MIDI existem ou descartáveis; `tuning.py` relido = gravado.
- **SSE com `rev`** (`id:` do SSE = rev): a aba ignora estado com rev ≤ o que já tem.
- Native: troca só na fronteira do quadro — documentar e testar.

## Fase 4 — refatoração (sub-fases 4a…) — FEITA 2026-12-05 (4a–4c; a 4d, dash em arquivos, ficou pro usuário: BACKLOG)
Caracterização antes de cada parte. Ordem: (4a) código morto do dash5 (`cel`, `if (G6) return` antigo, `tvH/tvGeo` sem uso,
`renderPalette`, o resto do `#insp` e do `#right`) · (4b) caminhos duplicados (sendOverlays/sendBindings + renderX → comando) ·
(4c) `dash_server`: rotas em tabela, setters pelo `transact` · (4d, se valer) dash em arquivos — só com o empacotamento junto
(`launcher.py`, `updater.sync_data`, `build.sh`, workflows, `check_imports.py`) e o build testado. Medir linhas, fps, ms.

## Fase 5 — stress (`tests/stress.py`, `tudo.sh --stress`) — FEITA 2026-12-05 (via chat)
Hypothesis (`RuleBasedStateMachine` nas funções do `dash_server` + invariantes a cada passo) · monkey CDP com SEMENTE (erro de JS = 0,
fps real ≥ 55, heap/nós sem crescer, clique pós-arrasto nunca põe cena no ar) · 2–5 abas + SSE derrubado + hot-reload no meio do
gesto · MIDI flood 1000 CC/s · escala (200 cenas, 50 bancos, 150 nós, 40 alteradores) · `kill -9` na gravação · native 10 min com
troca a cada 100 ms + "nenhum escurecimento sem culpado" (caixa-preta da 0B) + nenhum ffmpeg órfão.

## Fase 6 — fechamento — FEITA 2026-12-05 (via chat; as decisões que ficaram: BACKLOG › "Revisão de design … o que ficou")
CLAUDE.md, DECISOES.md, BACKLOG.md, memória; `design/revisao-design/index.html` (antes/depois + decisões pelo padrão); `tudo.sh
--lento` e `--stress` verdes; entrega; HANDOFF `ESTADO: FEITO`.

## O que NÃO muda
Cabo clique-pega/clique-solta, roda, MÃO, peles (todas escuras), atalhos, MIDI (REC ARM/BANK/SEND ALL/learn), formato do `tuning.py`
(só ganha migração), 60 fps.
