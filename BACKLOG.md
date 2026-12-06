# Backlog

Ideias combinadas e ainda não feitas. Ao começar uma, mover pro código/commit e tirar daqui.

## HANDOFF (2026-12-06) — MIDI Mix: animação ao ligar + REC ARM sempre "mutador" do fader
**Estado ao parar** (branch `roda-painel`, commitado junto deste handoff; já entregue no app — `dist/prisma` + pasta de dados):
`mixFixos` (BANK/SEND ALL fixos), `LEDCFG.toque` = 0, `midiAllOff` (luzes apagam ao fechar), pisca do REC ARM partindo do aperto
(`LED.ph`/`ledOffAt`), + `CLAUDE.md`/`DECISOES.md`/testes. Os testes de MIDI passam sozinhos; a SUÍTE INTEIRA ainda não rodou limpa com
isso (a última rodou com o `dash5.html` mudando no meio: 95/97, as 2 falhas passam sozinhas) → rodar `tests/dash_gestos.py` sem mexer
em nada, depois `/push`.

**1. Animação das luzes ao ligar** (pedido: "padrões interessantes quase infinitos com MUTE e REC ARM, BANK desligado, no máximo
1,5–2 s, depois as luzes ficam de acordo com o PRISMA").
- Onde: `midiLeds` (dash5.html) já tem a trava `LED.test` (o laço para de mandar) — usar a mesma ideia: `ledIntro()` chamada quando o
  MIDI Mix aparece (o `hook` dentro de `midiInit`, junto do `bankCena()`; também no `onstatechange` = plugou depois), uma vez por
  conexão. Grade = 2 linhas × 8 (MUTE `note/1/(3i+1)`, REC ARM `note/1/(3i+3)`: `MIX_LEDS`); BANK (25/26) e SOLO apagados.
- "Quase infinito": gerar o padrão por SEMENTE (`Math.random` no início) escolhendo 1 de N geradores e parâmetros — ex.: onda
  varrendo (fase = coluna × k), espelho do centro pras pontas, xadrez alternando, autômato celular 1D (regra 30/90/110 sobre 8
  colunas, a 2ª linha = a geração anterior), "chuva" aleatória com decaimento, Lissajous (linha = sin, coluna = cos). Quadros de
  ~60–80 ms, total ≤ 1,8 s, os últimos ~200 ms apagando tudo, então `LED.test = 0; midiLeds(true)` (o estado do PRISMA).
- Só manda o que MUDOU (como o `midiLeds`: diff contra o último quadro) — 16 notas por quadro no pior caso.
- Interromper se o usuário mexer (qualquer `midiMsg` durante a intro = acaba e mostra o estado na hora). Não rodar em teste
  (`PRISMA_NO_BROWSER`/headless: o teste chama direto) e nem se `MIDI.learn`.
- Config: caixa "animação ao ligar" em Controle › LEDs (`LEDCFG.intro`, padrão 1). Teste novo: fake outputs (como
  `t6_leds_mapeado_e_learn`), `ledIntro()` → só notas de `MIX_LEDS` acendem, BANK nunca, termina em ≤ 2 s com o estado normal.

**2. REC ARM = SEMPRE o "mutador" do fader da coluna** (pedido: "troquei a cena e o botão do arm rec além de estar servindo de botão
não parece ligado no fader… que seja sempre o mutador, podendo vincular um fader a algo clicando no arm rec até").
- CAUSA achada: (a) o mapa do FADER é POR CENA (`midiLayer`: `bar:`/`lay:`/`row:` → `'scene'`), então na outra cena o fader n não
  tem alvo e o `recModOf` dá null (luz apagada, aperto só avisa); (b) um REC ARM aprendido por learn (camada global/cena) VENCE o
  `recModAuto` (que fica por BAIXO no `midiMap`) — por isso ele "serve de botão".
- Mudar: `recModAuto` vai pra camada FIXA de cima (como `mixFixos`: `midiMap = …, recAuto(), mixFixos(), recModFix()`), com o
  `recOn()` (REC ARM = cenas) ainda vencendo se ligado; o learn RECUSA REC ARM (`MIX_FIXOS` += os 8 REC ARM quando `!recOn()`, com
  mensagem "REC ARM = mutador do fader n"); mapas velhos de learn nos REC ARM saem uma vez (como o `recMigrate`).
- "Vincular clicando no REC ARM": REC ARM n com o fader n SEM alvo (nesta cena) = arma o learn do FADER ao contrário — entra num
  modo "escolha o alvo do fader n" (barra do learn: "clique no knob/fader da tela que o fader n vai controlar"); o 1º controle
  clicado vira `MIDI.scenes[activeScene]['cc/1/(MIX_CC(n)+3)'] = id` (camada da cena, a do `midiLayer`). Esc cancela. Reusar
  `MIDI.learn`/`MIDI.armed` com um campo novo (ex.: `MIDI.pickFor = 'cc/1/…'`): no clique do canvas (`pointerdown`, ramo do learn
  que hoje faz `MIDI.armed = p.c.id`) — se `pickFor`, grava o mapa em vez de armar.
- Luz: igual hoje (`recmod`: apagado = fader sem alvo OU alvo sem alterador · aceso = o fader manda · pisca suave = o alterador manda;
  pisca desde o aperto). Avaliar: fader com alvo SEM alterador = aceso fraco? (o aparelho só tem aceso/apagado → ficar apagado).
- Testes: `t6_rec_arm_quem_manda` (trocar de cena e voltar: o mutador segue o mapa daquela cena; learn em REC ARM recusado;
  REC ARM sem alvo → clicar num knob vincula o fader), e rever `t6_midi_learn_claro`/`t6_rec_arm` (o learn em REC ARM hoje é aceito
  quando `!recOn()`). Docs: wiki (MIDI), `DECISOES.md`, linha do MIDI no `CLAUDE.md`.

## Sync com a música — o que ficou (feito: movimento loop/disparo/segue, presets, grade, frase, seção, rastreio como fonte)
- Pads de EVENTO (`pad:1..4`) no MIDI learn / teclado: o motor já dispara (`/grid {op: 'ev'}`), falta o controle na tela.
- Calibrar a SEÇÃO com 2–3 faixas reais (heurística: falha sem bumbo e em drop sem pausa); teclas/pads pra forçar seção.
- Beat/downbeat neural (BeatNet, beat_this) e estrutura de faixa analisada antes do show (All-In-One): exige torch.
- `luz`/`mov` por CAIXA (hoje = a imagem de entrada inteira); sustentação de envelope com gate (ADSR); forma desenhada à mão.
- Ableton Link / MIDI clock como relógio externo; pinça (dois dedos) pro zoom no toque.
- Movimento com gesto de rastreio em `disparo` compartilhado entre caixas: o contador é por caixa — id próprio por caixa.

## Em cima / v6 (historico/PLANO_CONVERSA.md; feito: marca, em cima com memória/espaço/B/opacidade, card ↳, zona = card, auditoria §5.3)
- Prévia fora do ar ao soltar EM CIMA (o `/try` só troca a pilha principal).
- Arrastar a linha ↳ pra FORA do card (vira nó no fio) e um nó do fio PRA DENTRO de outro card (vira em cima).
- Filtro que RECORTA (alfa < entrada) com algo em cima: a marca volta por cima da entrada e o recorte some ali.

## ÁTOMO v2 — o que ficou (feito: prelúdio, estado 16F + passo fixo, semear/limpar, loop retorno, no:<id>, matriz, onda a/b/c)
- UI do PLANO_PADROES §11 (feito: knobs redondos no card do nó): loop visível (↻ no nó), receitas dobráveis com macros,
  adicionar/remover.
- `// ritmo:` só declarado: falta o knob de velocidade TRAVAR no BPM (divisões da batida) no motor e no dash.
- `// escala:` em átomo SEM estado (Brilhar a meia resolução) — hoje só o estado tem resolução própria.
- Interação 2 de verdade: Reação semeada pela máscara **Mãos** (testado com um Limiar no lugar: headless não tem pessoa).
  Máscara como IMAGEM na corrente (o cinza dela como B de outra caixa) seria a regra geral pra isso.
- Fluido: confinamento de vorticidade de verdade (curl → gradiente do |curl|) e uma vista "vetor" (liquify num Deslocar).
- Matriz: teste de borda escura de átomo de média sobre cobertura parcial; checar o sinal do vetor de quem escreve vetor.
- Knobs renomeados na migração (valor volta ao padrão em cena antiga): Níveis `quantos` → `forca`; Feedback perdeu
  `zoom`/`giro` (vão no loop ↻ com Rodar). O `in: fb` (feedback de 8 bits da caixa) segue rodando nas cenas antigas.
- Physarum (agentes) como átomo com estado; presets antigos (Clássicos) virarem RECEITAS de átomos.

## v5 — canvas de caixas (feito: caixas, fios, SAÍDA, máscara por caixa com Assunto/Brilho/Cor, cadeado)
- Máscaras que faltam: Olhos (precisa de modelo de rosto), Movimento (precisa da entrada 1 quadro atrás, não o `fb` da caixa).
- Caixa salva na biblioteca (a caixa como preset; os grupos da v4 só aparecem na Biblioteca do equipamento).
- Prévia fora do ar ao soltar MÁSCARA (o `/try` só troca a pilha) e miniatura de cada átomo da caixa escolhida.
- Teste com tela de toque e MIDI físico na v5; caixa que recorta + quem lê ela recebe só o RGB (sem o alfa do recorte).

## Card do nó (v5) — o que ficou (feito 2026-11-02: entrada × saída, nome do jack por dentro, LED no ar, nó sem entrada)
- Prévia do ÁTOMO (miniatura no cabeçalho) só quando escolhido: hoje só fonte, staging e saída têm (custo de `/frame`).
- Teste em sala escura e com tela de toque no palco (zoom padrão 72%).

## Grafo / cabos VCV — o que ficou (feito 2026-11-01: entradas com nome, fio grudado + menu, stagings, várias saídas no palco, espelhos)
- Saída com aspecto diferente do palco: as camadas esticam pra caber (como o `rect` de antes); a textura da saída com átomos
  é do tamanho da mistura (círculo vira elipse no `asp()`). Saída com resolução própria = junto com "Várias saídas" (janelas).
- Entrada B dos átomos DEPOIS da mistura (staging/saída) e máscara num staging: o motor roda, a bolinha não existe no card.
- Cor do cabo escolhida à mão (hoje = a do nó de onde sai); arrastar várias pontas de uma vez (Ctrl no VCV).
- Alt+arrastar (espelho) pode ser pego pelo gerenciador de janelas no Linux: o menu e o botão do inspetor fazem o mesmo.
- Espelho de átomo de MÁSCARA e de modificador paralelo (`post`); "ir ao original" com destaque piscando.
- Nó com prévia pedida roda mesmo fora de uma saída (como o viewer do TouchDesigner): com muitos nós soltos, custo de GPU.
- v3/v4 não editam cena com staging/saída (o motor migra o que elas mandam; a v5 é o dash do app).
- GERADOR SEM ENTRADA (o oscilador do VCV): hoje Listras/Pontos/Ruído só nascem lendo um fio. Uma fonte "vazio" (transparente)
  faria um gerador virar camada sozinho num staging — o fio já leva o alfa (2026-11-02).
- Encaixe no palco pelo pixel mais perto: a fileira lida por camada (`u_snap`) e o caminho de antes às vezes escolhem a linha
  VIZINHA (a cada ~11 linhas, conforme a escala das telas). Invisível; só some com uma regra de amostragem única pra tudo.

## v4 — patch (feito na v4: ligação por zona, ramos, LFO/som/macro como peça, variações, prévia por passo, grupos, publicados no Show, custo por fileira)
- Modulador por imagem de UM módulo ou fonte (hoje `luz`/`mov` = a imagem de entrada inteira, ~14 Hz).
- Teste em tela de toque de verdade (alvos já ≥ 44 px no Show) e com controlador MIDI físico na v4.

## Canvas / telas — o que falta
Feito: telas do palco físico (`tuning.SCREENS`, metros + pixels, editor na aba Saída) cujo contorno
é o canvas; fontes posicionadas nele (`OVERLAYS[i].rect`, vista Canvas da mesa no Palco, com prévia
com efeitos e bandeja arrasta-e-solta); fora das telas = preto. Tela com forma livre (`rot` + `poly`,
editor com giro/vértices/formas prontas/lápis; native, pixel map e telao_sim).
Ainda não:
- **Várias saídas**: no grafo já há várias SAÍDAS (cada uma um `rect` no palco), mas o pixel map (`PIXEL_MAP` + blocos
  `ox/oy/pw/ph`) segue um raster/janela só. Falta mais de um (uma janela por saída/monitor) pra parede maior que um 4K ou
  LED + projetor. Espelho por bloco.
- **Rotação** e **recorte** (crop) por OBJETO (fonte no canvas). Tela com keystone/quad livre (projeção;
  hoje o painel é retângulo girado + polígono). Ímã com tela girada (hoje desliga).
- Imagem da cena e calibração ainda passam na janela inteira; a análise/fumaça (`_composite` na
  CPU) ignora `rect`/telas; shaders da pilha rodam com `u_resolution` da janela.

## Telão simulado — o que falta (`src/telao_sim.py` já desempacota o raster no palco)
- Grade de LEDs/módulos visível no zoom; projetor com keystone/sobreposição.
- Versão Windows (hoje X11: wmctrl/xwininfo/x11grab por id).

## Saída no telão real
- Reconhecimento automático só roda com o dash aberto (`pollOutputs`); telão que some deixa a janela de saída
  sem destino (só avisa) — voltar pra janela normal?
- vsync explícito na janela de saída (tearing no LED); fontes/shaders em 640×480 deixam o conteúdo mais mole
  que o painel.

## Windows / distribuição
- 1º teste real no Windows: `v0.1.0-beta.1` (pré-lançamento, zip portátil) foi pra um amigo — esperar o
  `prisma.log` (`dados\prisma.log` no portátil). Pontos não vistos rodando: OpenGL com driver de verdade,
  loopback WASAPI (`plat.PcmProc`), câmera dshow, dash no Edge, monitores DPI-aware.
- `--region`/`--window` e `_raise_output_over_dash` só no Linux.
- Release final `v0.1.0`: juntar `dashboard-channels-output` no `master` e taggear de lá.
- Actions avisa Node 20 depreciado (`checkout@v4`, `setup-python@v5`) — subir as versões.
- Instalador/zip sem assinatura de código (SmartScreen avisa).

## Plano geral 2026-11-26 (Claude Doc "PRISMA — plano geral: gestos, estética e fluidez") — o que ficou de fora
- **Verbos de patch com versão** (cada gesto = uma operação pequena + desfazer pela inversa): feito só o "estado por diferença" no SSE;
  as travas `boxDrag`/`TOUCH_MS`/`swallowClick` continuam. Mexe no formato da cena — fazer com calma, com teste de cada gesto.
- **Executável**: o `launcher.py` novo copia só `dash5.html` + `favicon.png`; o binário de agora ainda copia os 4 dashes antigos (por isso
  eles continuam só dentro de `dist/prisma/`). Refazer o build (`packaging/build.sh`) e aí apagar `dist/prisma/dash{,2,3,4}.html`.
- **Leitor de cartuchos**: controles do VÍDEO (pausa, velocidade, voltar ao início) — o motor não tem; arrastar um cartucho PRA FORA da
  bandeja (hoje: Ctrl+clique tira).
- **Evento vira cabo**: gate de verdade com duração (hoje os eventos são instantes: o LIGA ALTERNA a cada evento); pads MIDI e seção
  (`secao:*`, `pad:N`) como jacks no módulo (hoje só pelo cabo que já exista); o evento que dispara ação grava o `tuning.py` a cada vez
  (`grid_apply` com `save=True`) — se pesar, aplicar só ao vivo.
- **Pele única**: a letra condensada não entrou no canvas (decisão fechada dos módulos). (O tema `cel`, o CSS do canvas HTML e o painel
  do módulo SAÍRAM na revisão de design, fases 1 e 4a.)

## Acabamento 2026-11-26 (topo do `dash5.html`, "ACABAMENTO"; fotos e patch em `design/acabamento/`) — o que ficou
- **Popover do movimento e menus** (o painel do módulo saiu na revisão de design, fase 1): as fichas continuam web — fazer com as peças
  do canvas (tecla, seletor de entalhes) se ficar estranho ao lado dos módulos.
- **Cartucho, fader e seletor**: ainda sem a luz única (sombra/brilho do acabamento); o osciloscópio do alterador podia ter o
  traço com brilho de fósforo (halo do `led()`).
- **Modo leve**: liga pelo custo do JS (`G6.stats.ms`), que não vê rasterização — medir também o fps real antes de ligar.

## Poda 2026-11-26 (TOCAR saiu) — próximos cortes
- **Coluna da direita** (`#right`): as macros viraram o módulo MÃO (repaginada 2026-11-27); o `#right` ainda existe escondido (os
  faders `#macros` registram o MIDI `macro:N`, o `#pgm-p`/`#next-p` são levados pra janela do PROGRAMA) — desmontar com calma.
- **Código morto**: SAIU na revisão de design 4a (2026-12-05: painéis antigos do `#insp`, o `#cv` HTML, o tema `cel`, a biblioteca
  escondida — 520 linhas). Fica: a geometria /v5 (`tvH`/`tvGeo`: serve a módulo dobrado e espelho) e `s.pub` nas cenas (dado).
- **Socorro**: os avisos já moram na boia (2026-11-27); se o "congelar movimentos" e a "imagem crua" ganharem tecla, a gaveta pode virar só o diagnóstico.
- **Seção como jack** no RELÓGIO E SOM (os pads já são jacks na MÃO; o envelope por seção mostra o nome no gatilho, sem cabo).

## Revisão da pele 2026-11-26 (`design/revisao/`, `tests/estetica.py`) — o que ficou
- **Gaveta ENTRADA**: as colunas das faixas (kick, amp, Sub-bass…) ainda têm os knobs web teal e os campos numéricos crus — fazer com o
  knob/fader do canvas.
- **Janela de saída** sem dados (sem o native) mostra campos vazios e um quadro preto grande: um "aguardando a saída" no lugar.

## Repaginada 2026-11-27 (proposta B "cantos", topo do `dash5.html`; book `design/repaginada.html`) — o que ficou
- **Peles (feito 27/11)**: 10 peles escuras no menu ⋯. Ficou: as GAVETAS (Equipamento/Socorro) e o painel do módulo só trocam o material nas peles
  que definem `--pnl`; teclas/seletores/faders DENTRO dos módulos continuam com o desenho de hoje; as fontes de cada pele dependem do que o
  sistema tem (sem internet = a reserva); o book `design/esteticas.html` ainda mostra as versões CLARAS (as do app viraram noturnas).
- **MÃO**: fader sem Alt+roda (só arrasto/MIDI); a MÃO não entra no retângulo de seleção nem no ARRUMAR; um por cena.
- **Monitor do PROGRAMA** pode cobrir módulos no canto de baixo (rolar a vista / recolher na aba NO AR).

## Revisão geral 2026-11-27 (book "PRISMA — revisão geral" = `design/revisao-geral/`; decisões em `DECISOES.md`) — o que ficou
Feito em 8 rodadas: consertos, segurança no show (desfazer por cena, cena segurada, a grade não grava a cada evento), canvas (Ctrl+F,
G, módulo nasce ligado, alvos 24 px, nomes de longe, menu do direito), biblioteca (lista única com busca, ★/↺, receitas, Fundo oculto),
entrada simples/avançada + perfis, TELÃO (aba, teste por bloco no motor, PNG, casa, setas), erros de átomo à vista, concordância JS×Python,
poda (≈460 regras CSS, grupos v4, código Python sem uso), `historico/`, `tests/tudo.sh`, gaveta ≤ 640 px, dica no canvas vazio, HUD do motor.
- **F1 · migração única no Python** (ids determinísticos, ao ler a cena; o JS `graphFix` é hoje o migrador de verdade) — risco alto: rodada própria.
- **F6 · bloco CONTROLES** fora de `BINDINGS` (`~ctl`/`~ev`/`~mao`, com migração) e **F8 · plano do quadro** extraído do `render_mix` (testável no CI).
- **F7 · `tuning.py` como banco** → `scenes.json`: depois de F1/F2.
- **Etapa 7**: dividir o `native_synth.py` (motor_grafo, movimento, captura, análise, saída — nomes NOVOS). (Etapa 8, o painel em pasta = a
  4d da revisão de design, no fim; a etapa 4, build novo = "Executável" no Plano geral; os sets de shader/mídia = "rotas sem tela", no fim.)
- **1ª abertura**: a semente do repo agora é VAZIA (com a dica); falta um vídeo de demonstração que possa ir no pacote (a pasta `media/` não está no git).
- **P6**: várias saídas/telões, warp e borda suave entre projetores. **Entrada**: o `// ritmo:` dos átomos (travar no BPM) segue só declarado.
- **Motor**: a medida de ms por quadro (HUD) e o erro de shader por arquivo só foram testados de forma estática — conferir abrindo o app.
- **Limpeza de disco** (fora do git, só apagar à mão): `build/` (536 MB, gerado), `dist/prisma_0.60+9358291_amd64.deb` (27 MB, de 23/09).


## Câmera do palco (pesquisa: `pesquisa/camera-palco.md`; decisão 2026-11-28: webcam USB C920/C922, palco pequeno, 30 fps bastam)
- **MJPEG em alta**: `plat.cam_input_args` pede `yuyv422` 640×480 e SÓ força o formato em `/dev/video0` (a C922 ao lado da webcam
  do notebook vira `/dev/video2` = formato que a câmera quiser). Pedir MJPEG 720p/1080p em qualquer câmera; a textura
  (`WIDTH/HEIGHT` 640×480) também precisa subir, senão a resolução extra some.
- **Zoom da câmera** (zoom falso, no lugar da lente varifocal): recorte por câmera, `zoom` + posição (x, y), feito NA ENTRADA
  (ffmpeg `crop` antes do `scale`) pra usar todos os pixels do sensor. O átomo Rodar já tem `zoom`, mas só no centro e amplia
  a imagem já reduzida. Depende do MJPEG em alta.
- **Aperfeiçoar o rastreio** (`src/rastreio.py`, `track_thread`/`_track_smooth` no native) — SINCRONIA, DETALHE, DETECÇÃO:
  - Sincronia: o resultado é de um quadro VELHO (tempo do detector + `sleep(0.03)`) desenhado sobre o quadro NOVO — a máscara
    anda atrás do corpo. Medir ms por detector; carimbar o resultado com a hora do quadro e PREVER até a hora do render
    (velocidade). Trocar a média fixa (`TRACK_SMOOTH` 0.5 por detecção = atraso) por filtro One Euro (liso parado, rápido
    em movimento). Suavização e o sumir (`on -= 0.15` por volta) são por VOLTA do laço, não por tempo: mudam com o PC e o detector.
  - Detalhe: os detectores leem o quadro inteiro em 640×480; rosto/olho/corpo pequenos e longe perdem pontos. Recortar a
    região (rosto, caixa do corpo) do quadro em ALTA (depende do MJPEG em alta) antes do detector fino.
  - Detecção: luz de show (escuro, contraluz, gelatina) derruba; corpo = UMA pessoa (BlazePose), palco tem vários. Futuro:
    câmera de profundidade/infravermelha só pro rastreio (enxerga sem depender da luz; silhueta pronta pro Assunto).

## Revisão de design (2026-12-03…05, branch `revisao-design`) — o que ficou
Feito: fases 0–6 (book local `design/revisao-design/index.html`; decisões em `DECISOES.md` › "decididas pelo padrão"; mapa do estado em
`design/revisao-design/ARQUITETURA.md`). Sem push: o branch espera o usuário.

**PENDENTE — decisão do usuário** (perguntado no fechamento, 05/12, sem resposta ainda; nada implementado):
- **Canvas com show GRANDE** (`tests/stress.py escala`): no Chromium sem tela (pintura em software) 55 fps com 40 módulos à vista, 41 com
  60, ~20 com 150; num show de 150 o JS do quadro também cresce (3,5 → 11,6 ms com 60 à vista: cabos, sprites, controles e a cadeia
  `ctlInverted → ctlRowsOf → mvUses → forEachMod` por alterador a cada quadro). O modo LEVE automático olha só o ms do JS (> 8 ms), não o
  fps real — com 30–60 à vista ele nunca liga. Pergunta: medir no APP, na máquina do show (com GPU), antes de otimizar? Ideias: camada de
  cabos parados em cache (as "duas camadas de canvas" do plano de 26/11), memo do `ctlInverted` por estrutura, leve automático pelo fps real.
- **Trackers SUPER PRECISOS** (pedido de 05/12, no meio da fase 5) = um PLANO próprio — antes ou depois de fechar a revisão (o merge)?
  Começar medindo (ms por detector, atraso quadro→render, tremido parado, perda com luz de show) num vídeo de referência e atacar na ordem
  de "Câmera do palco › Aperfeiçoar o rastreio": sincronia (carimbo + previsão + One Euro), detalhe (recorte em alta), detecção.
- **Decisões pelo padrão da fase 5 — manter?** (1) o cabo pro nó que OUTRA aba apagou SOME depois da mescla (`solta_fios`); (2) a PRÓXIMA
  SAI quando a cena dela é apagada (e segue o nome ao renomear). Como reverter: `DECISOES.md` › decididas pelo padrão, itens 8 e 9.
- **4d — separar o `dash5.html` em arquivos?** (9,5 mil linhas: HTML + CSS + JS num arquivo só). Proposta: `dash5.html` (só o HTML),
  `dash5.css`, e o JS em ~8 arquivos na ordem de hoje (base e camada de comandos · mesa e cenas · canvas G6 · menus e popover · MIDI ·
  equipamento · saúde/caixa-preta · o resto). Precisa: o servidor servir os arquivos novos (e o hot-reload olhar o mtime de TODOS, não
  só do `dash5.html`), o `launcher.py`/`updater.sync_data` copiarem, o `packaging/build.sh`, os workflows e o `check_imports.py`
  conhecerem, e um build testado (`DIST=<pasta> packaging/build.sh`). Ganha: navegar, diffs menores, achar as coisas. Custa: uma sessão
  e mexe no release. Recomendação: só vale se o dash continuar mudando muito. (A fase 4a e a 6 acharam 2 cortes pela metade — `portXY`
  e uma regra CSS — que arquivos menores e um linter pegariam antes.)
- **Rotas sem tela**: `/shader-set*`, `/media-set*` (sets de shader/mídia por show) e `/shader-key`, `/media-key` (teclas) existem no
  servidor mas nenhum dash chama desde que o v1–v4 saiu (a partida e o self-check de mídia ainda usam os sets). Tirar (o PRISMA fica sem
  sets de mídia por pasta) ou devolver a tela?

**Não testado / não feito:**
- **Câmera nunca presa sob stress**: não testado (o motor de teste usa `--screen` e vídeo: a webcam do app aberto não pode ser tocada).
  Fazer com o app FECHADO: a cópia do motor com a webcam, trocas de cena e `kill -9`, contando ffmpeg órfão e o `/dev/video*` livre depois.
- **Soak de 1 h** (`tests/stress.py --soak`): nunca rodado (o `--stress` roda 10 min do motor).
- **"Trocar efeito…" no menu do módulo** (sobra da fase 1): trocar o átomo no lugar, mantendo os fios; o PLANO sugeria abrir a roda ali —
  não existia no painel, ficou fora pra não inventar comportamento.
- **Ordem dos pedidos da mesma aba** (hipótese da fase 6, NÃO provada): o servidor é um thread por pedido e a aba não espera a resposta;
  um envio ao vivo do arrasto poderia ser processado depois do envio final e a mescla poria o valor velho por cima. Um `seq` por aba na
  `/mesa` (o servidor ignora a lista de um pedido mais velho que o último aplicado da mesma aba) foi tentado e desfeito: não era a causa
  da falha que eu via (a causa era o 409 da base parada). Fazer só com um teste que prove a corrida.
- **Arquitetura**: `TOUCH_MS` pode encolher (com `inflight`/`rev`; medir os gestos); comandos menores que a lista inteira (`layer_set`);
  o menu e a roda DERIVADOS do contrato `MODULES` (hoje só conferidos contra ele) — `ARQUITETURA.md` › "O que ficou depois da fase 4".
