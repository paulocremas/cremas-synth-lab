# Backlog

Ideias combinadas e ainda não feitas. Ao começar uma, mover pro código/commit e tirar daqui.

## HANDOFF (2026-12-09, fim da rodada) — vídeo: inverter longo, ▶ liso, lugar atual (feitos) + conferir no app
**Estado** (branch `roda-painel`): itens 1–3 do handoff anterior FEITOS (ver `DECISOES.md` 12-09): inverter em PEDAÇOS de 5 s com a
falha visível (`vpos[5]`) e o % (`vpos[3]`); PRONTIDÃO no ▶ (sem 🔊); LUGAR ATUAL arrastando a agulha / knob MIDI `vpos:` (segue tocando).
Medidas: `tests/medir_inverso.py` (27 min: ponto em 2,7 s, tudo em 5 min 46 s, 1 GB), `tests/medir_play.py` (sem som: imagem parada no
▶ 0,4–0,75 s → 35 ms = 1 quadro). Testes: `t6_video_inverter_falha`, `t6_video_lugar_atual`, `video_motor.py` (+ `/vid {t}`),
`medir_video.py` (invertido quadro a quadro em binário). Os 3 vídeos da galeria JÁ ESTÃO invertidos no cache (`~/.cache/prisma/reverso`).
**Falta:**
1. **▶ liso COM 🔊**: segue com ~0,2–0,5 s parado (a prontidão não serve: o `-re` corre pra alcançar o tempo parado no pipe, e o som
   salta). Ideia: o com 🔊 sem `-re`, no ritmo do leitor (como o sem som), e o `audio_thread` tomando o som desse ritmo — mexe no
   alinhamento do som; medir com `tests/medir_play.py`.
2. **Conferir no app REABERTO**: ◀ nos 3 vídeos (os da galeria já em cache: deve inverter na hora); arrastar a agulha (touchpad); MIDI
   learn na agulha × na barra; ▶ sem travada; um botão do MIDI Mix em 2 alvos; ⏸; cabo do kick no ▶; LEDs apagando tudo ao fechar.
3. Arrastando a agulha num vídeo 1080p a imagem só troca a cada busca (~0,1–0,4 s): se incomodar, busca só no keyframe durante o
   arrasto (`-noaccurate_seek`) e a exata ao soltar.
4. Stress `escala` "fps arrastando um módulo, o pior segundo" ≥ 30 oscila 17–32 (no `23d237e` também) — investigar, sem afrouxar.

## Ruído do prelúdio com costura rara (achado em 2026-12-18)
- `hash`/`noise` do `ATOM_PRELUDE`: de vez em quando o arredondamento da placa troca um valor perto de 0 por um perto de 1 entre duas casas vizinhas, e aparece um corte reto no ruído
  (visto no Óleo, `tamanho` 0,7). Os 24 efeitos novos usam um ruído dobrado próprio (`liso`). Conserto geral: o mesmo `abs(h * 2 - 1)` no `noise` do prelúdio; muda o desenho do Ruído e de quem
  usa `noise`/`fbm` nas cenas prontas, então é ele quem decide.

## Pedidos do show, 2026-12-20/21 (feitos: botão com ADSR, lista da fonte, MIDI learn, PRÉ — ver `DECISOES.md`) — o que ficou
- PRÉ: os vídeos da PRÓXIMA ficam parados no 1º quadro. Tocar na prévia pede um 2º leitor do mesmo arquivo (o GO tem que começar do começo).
- PRÉ: "quando um movimento passa da metade" (evento `cmp:`) na prévia ainda segue os movimentos da cena no ar; no GO fica certo.
- PRÉ: M1–M4, tocar vídeo (▶, agulha) e enquadrar câmera são de todas as cenas, então ficam bloqueados. Se fizer falta: valor por cena.
- Tecla de TECLADO por controle (hoje o B aperta o botão escolhido): pedir se um botão só não bastar.
- Falham também sem as mudanças destas rodadas: `tests/gira_motor.py` ("sem fim": −1,13 volta seguida), `t6_video_marca_inverter` (arrastar na barra não
  leva a marca) e `transicoes.py` (o custo na placa da luz e do mergulho vai de 0,7 a 3,7 ms entre rodadas, no código velho também: o limite de 2 ms pega ruído). Investigar.

## Pedidos de 2026-12-17 (ainda não feitos)
- FEITO em 17/12 (branch `refatora-atraso`): o Equipamento inteiro, com Arquivos em peças (`design/refatora/EQUIPAMENTO.md`). No app desde 17/12.
- FEITO em 17/12 (branch `refatora-atraso`): 13 transições de cena, em famílias. No app desde 17/12.
- FEITO em 18/12: mais 10 (23 ao todo). Pendente: em `tests/transicoes_motor.py`, "a cena que ENTRA nasce pronta" falha 1 em 8 com a máquina carregada (já era assim com as
  antigas): ver se é a janela de 0,15 s do teste ou atraso de verdade na troca.

- **Síntese visual** (pesquisa em `design/refatora/PESQUISA.md`; ele escolhe): 1. FEITO em 18/12 (átomo Linhas); 2. FEITO em 18/12 (átomos Varredura e Eco; memória nova no motor só se
  um dia o atraso tiver de ser liso, quadro a quadro); 3. cabo de imagem entrando num knob (o `modulate*` do Hydra como regra; pede desenho antes).
- **Ler melhor a música** (pedido: o TAP não é útil, e o que muda "na batida" funciona mal). Medir: `tests/medir_tempo.py`. Um commit por vez:
  1. FEITO em 17/12: detector novo (`MEDIDAS.md`). Ficou: rock ao vivo e rap seguem perto do acaso; pode sair o dobro, a metade ou o contratempo.
  2. FEITO em 17/12: o "1", a metade/dobro e o contratempo pelo `Tempo.MOLDE`. Ficou: só com bateria o "1" acerta 45%; a seção (drop, pausa) ainda
     não usa a confiança do "1"; falta medir com gravação anotada de verdade.
  3. FEITO em 17/12: sem tempo firme (`Tempo.tem`) a grade e a troca de cena vão no bumbo, ou em 1 s; o visor apaga o BPM.
  4. FEITO em 17/12: o TAP saiu da barra (painel do visor e MIDI).
  5. Se 1–3 não bastarem em rock ao vivo e rap: rede neural causal (BeatNet, beat_this), em ONNX pra não exigir torch.
- FEITO em 17/12: um arquivo com todas as cenas (`src/arquivo_cenas.py`). Ficou: ele dizer se quer o arquivo como o documento vivo do show; a fonte de câmera
  vai pelo endereço (`/dev/video0`), não pelo nome.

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
- **Vídeo na fonte**: marca, ▶, pausa, inverter, evento no ▶ e 🔊 feitos (12-08); falta marca/inverter com REBATER. (A bandeja de
  cartuchos saiu em 12-16: uma fonte = um arquivo.)
- **Evento vira cabo**: gate de verdade com duração (hoje os eventos são instantes: o LIGA ALTERNA a cada evento); pads MIDI e seção
  (`secao:*`, `pad:N`) como jacks no módulo (hoje só pelo cabo que já exista); o evento que dispara ação grava o `tuning.py` a cada vez
  (`grid_apply` com `save=True`) — se pesar, aplicar só ao vivo.
- **Pele única**: a letra condensada não entrou no canvas (decisão fechada dos módulos). (O tema `cel`, o CSS do canvas HTML e o painel
  do módulo SAÍRAM na revisão de design, fases 1 e 4a.)

## Acabamento 2026-11-26 (topo do `dash5.html`, "ACABAMENTO"; fotos e patch em `design/acabamento/`) — o que ficou
- **Popover do movimento e menus** (o painel do módulo saiu na revisão de design, fase 1): as fichas continuam web — fazer com as peças
  do canvas (tecla, seletor de entalhes) se ficar estranho ao lado dos módulos.
- **Fader e seletor**: ainda sem a luz única (sombra/brilho do acabamento); o osciloscópio do alterador podia ter o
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
- **Zoom da câmera** (zoom falso, no lugar da lente varifocal): recorte por câmera, `zoom` + posição (x, y), feito NA ENTRADA
  (ffmpeg `crop` antes do `scale`) pra usar todos os pixels do sensor. O átomo Rodar já tem `zoom`, mas só no centro e amplia
  a imagem já reduzida. (MJPEG em alta FEITO 2026-12-14: câmera em 720p60, textura `CONTENT_RES`.)
- **Aperfeiçoar o rastreio** (`src/rastreio.py`, `track_thread`/`_track_smooth` no native) — SINCRONIA, DETALHE, DETECÇÃO:
  - Sincronia: o resultado é de um quadro VELHO (tempo do detector + `sleep(0.03)`) desenhado sobre o quadro NOVO — a máscara
    anda atrás do corpo. Medir ms por detector; carimbar o resultado com a hora do quadro e PREVER até a hora do render
    (velocidade). Trocar a média fixa (`TRACK_SMOOTH` 0.5 por detecção = atraso) por filtro One Euro (liso parado, rápido
    em movimento). Suavização e o sumir (`on -= 0.15` por volta) são por VOLTA do laço, não por tempo: mudam com o PC e o detector.
  - Detalhe: os detectores leem o quadro inteiro em 640×480; rosto/olho/corpo pequenos e longe perdem pontos. Recortar a
    região (rosto, caixa do corpo) do quadro em ALTA antes do detector fino.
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

## Caminho da imagem — depois do show de 18/12/2026 (revisão de 2026-12-15; feito antes do show: `tests/leitor.py`, `tests/quadros.py`, rede no laço GL, câmera pelo nome, vigia do leitor, "↻ reabrir")
Nada daqui entra na `dashboard-channels-output` antes do show. Cada item = uma mudança, com teste, provada pelo `tests/quadros.py`.
- **Bugs pequenos que ficaram**
  - `_sync_overlays`/`_sync_pool` reabrem a fonte quando o canvas muda (`e['win'] != win`), mesmo em `fill` (que não depende do
    canvas), e o ffmpeg novo nasce antes de o leitor velho terminar o `_kill` (v4l2 é exclusivo: pode nascer com "busy").
    Correção: reabrir só se a fonte é `fit`, e `join` no leitor velho antes de abrir.
  - HDMI que cai e volta: hoje é o botão "↻ reabrir" (Equipamento › Telão). Falta recolocar a janela SOZINHA — vigiar o
    `xrandr` (via `plat`, fora do laço GL) e reabrir quando o monitor pedido reaparece.
  - `subject_thread` sem `try` por volta: uma exceção mata a thread e o Assunto fica parado até reabrir (mesma rede do `video_thread`).
  - `READER_STALL_S = 8`: baixar só cronometrando com a C922 de verdade (quanto ela demora pra entregar o 1º frame depois de
    replugada no cabo ativo de 10 m) — abaixo disso o vigia mata câmera que só está acordando.
  - `_watch_readers` não cobre a leitura DIRETA da fonte selecionada dentro do `video_thread` (o `read_exact` sem leitor
    próprio): ffmpeg que trava no meio de um frame ali prende o `video_thread`. Fora do caminho da saída quando a câmera é camada viva.
  - Reabrir a janela deixa `own`/`node_tex`/`lay_tex` com nomes de textura do contexto MORTO; o `layer_targets()` apaga depois
    com `glDeleteTextures` de nome velho. Hoje inofensivo pela ordem (apaga antes de criar), mas frágil — sai no passo 4 da refatoração.
- **Refatorar o `main()`** (branch separada; cada passo = um commit provado por `tests/quadros.py` igual ao commit anterior,
  + AST/`git diff -w` quando for só mover):
  1. a simulação de fluido vira função;
  2. `read_async`, `pv_grab` e as prévias do fim do quadro;
  3. `layer_program`, `trans_program`, `use_program` saem de `main()`;
  4. os dicionários de textura num objeto só, recriado ao reabrir a janela;
  5. `blend_into`, `stack_into`, `own_tex`, `copy_flip`, `src_texture`, `set_uniforms` saem do `while`;
  6. `render_mix` e depois `run_state`, `run_row`, `mix_node`, um por commit;
  7. o corpo do `while` vira `quadro()`.
- **Desempenho** (uma mudança por vez; medir com `PRISMA_LAT` e o fps da saída, antes e depois NA MESMA sessão, várias amostras — a
  máquina carregada mexe mais no número do que a mudança):
  - textura por FONTE no lugar de por canal (`file#N` sobe a mesma imagem 2×);
  - `_composite` sem as fontes a 0% e sem a cópia do `prev_frame_buf` quando a simulação está parada;
  - `OUT_ANALYSIS_ENABLED` e as leituras do `Limiter` (ler o canvas de volta custa; só quando alguém usa);
  - `audio_dash_data` só com cliente do dash conectado.
  - Já descartado (não refazer): ler a câmera pelo cv2 (v4l2 direto, sem ffmpeg) = ~2 ms a menos (medido 12-15, DECISOES);
  - Atraso que ainda dá pra tirar (fora do código): `unredirect-fullscreen-windows` do Cinnamon (~1 quadro), modo jogo da TV/telão,
    câmera de 120 fps. Medir luz a luz (`PRISMA_LAT` com a câmera vendo a saída) no telão do show.
  - Já descartado (não refazer): a análise do grafo por quadro (`_graph_wants`, `_overlay_items`, `_source_frames`, `graph_order`)
    custa 0,15 ms no total; cabeçalho de shader malformado não levanta nos parsers do `dash_data`.
