# synth — GLSL puro & SuperCollider, da base

## Objetivo
Aprender síntese de sinal de baixo nível com o mesmo vocabulário em dois domínios:
**SuperCollider** (áudio: amplitude × tempo) e **GLSL puro** (imagem: cor × pixel, por frame).
Cada ferramenta isolada, depois comparar, só então compor.

## Ambiente (2026-12-09)
- SuperCollider 3.13.0 cru. GLSL: VS Code `circledev.glsl-canvas` + `slevesque.shader`; `shaders/check.frag` = smoke-test.
- PRISMA: `src/native_synth.py` (motor PyOpenGL; fontes via `ffmpeg` + áudio FFT → grafo de shaders → janela) com `dash_server.py`
  (HTTP+SSE stdlib, porta 8765) dentro; `dash_data.py` (puras); painel `dash5.html`. Partes explicadas: `docs/wiki.html`; arquivos:
  [README.md](README.md); instalar: [INSTALAR.md](INSTALAR.md); mapa do estado: `design/revisao-design/ARQUITETURA.md`.
- **Linux + Windows**: tudo que toca o sistema passa por `src/plat.py` — nunca `xrandr`/`parec`/`select`/`/dev/video` direto.
  Windows só testado no CI (sem GPU: o smoke para no 1º OpenGL).
- **App `prisma`** (PyInstaller, `packaging/launcher.py`) roda uma CÓPIA na pasta de dados (`~/.local/share/prisma/` |
  `%LOCALAPPDATA%\prisma` | `<pasta>/dados` com `portable.txt`), recopiando `src/*.py` (menos `tuning.py`) e `dash*.html` a cada
  abertura; `shaders/`, `transitions/`, `models/` via `updater.sync_data` + `.entregue.json` (intocado atualiza, editado fica, apagado
  não volta). Código novo no app já → `src/*.py` pra `<pasta>/src/` e `dash5.html` pra raiz, em `dist/prisma/` **e** na pasta de dados. Import novo em `src/` → listar no `if False:`
  do `launcher.py` (`packaging/check_imports.py` acusa).
- **Release**: tag `vX.Y.Z` → `.github/workflows/release.yml` (`.deb`, `.exe`, zip); tag com `-` = pré. `updater.py` compara `VERSION`
  com a última Release. Publicado: `v0.1.0-beta.19`.
- Dash = Chromium `--app` próprio (`_open_dash_window`; Edge no Windows; `PRISMA_NO_BROWSER=1` nos testes). SEGURAR Esc 2 s fecha
  TUDO (dash `POST /quit`; na saída o native conta, `output.esc`); Esc TOCADO sai da tela cheia ao SOLTAR.
  Todo fim passa pelo `finally` (`grava_ao_fechar`: o que está só ao vivo, `_vivo`, vai pro disco); o atexit mata o perfil do dash (`plat.kill_by_arg`).
- `tuning.py` só é RELIDO quando mudou DE FORA (`le_tuning`/`_meu`): reler a própria gravação no meio de uma troca gravava uma cena na outra.
- O que o painel guarda (`LS`: mapa MIDI, LEDs, pele) mora TAMBÉM em `src/tuning.painel.json` (`/painel`; por chave vale a mais nova; só de vista =
  `LS_SO_AQUI`). Cópias com data de tuning + painel em `<raiz>/copias/` a cada abertura (`src/copias.py`, antes do `import tuning`; estragado volta da cópia).
- Hot-reload por mtime: `.frag`, `transitions/*.glsl`, `tuning.py`, `dash_server.py`, `dash_data.py`, `dash*.html`.
  **`native_synth.py`, `ritmo.py` e `telao_sim.py` só reabrindo** (dash novo + native velho não combinam).

## Armadilhas / convenções
- `tuning.py` só pelo `_tx` (troca só o VALOR pelo AST, confere a releitura ANTES, grava atômico, patcha o módulo `tuning` na hora
  (o reload do native mora no loop de áudio, que pode parar), rev+1). `None` nunca vai pro `tuning.py` (`_scene_with` tira); flags = `1`,
  não `True`. Bloco de lista/dict = `_linhas`/`_linhas_dict`. Rota POST nova = `@rota('/x')` (devolve a resposta; erro = 400 no `do_POST`).
- **ESTADO**: mesa viva só por `_set_layers`/`set_bindings`; invariantes `dash_data.invariants` (= `invariants` no dash) com
  `PRISMA_CHECK=1`. Dash: TODO POST por `post`/`postForm`; a mesa de um gesto vai num pedido só (`mesaEnvia` → `/mesa` → `lote_da_mesa`).
  Duas abas = MESCLA (`merge3`, depois `chaves_unicas`/`solta_fios`/`um_movimento`); troca de cena = barreira (409); o SSE só adota a mesa sem pedido
  próprio pendente (`inflight`, `revMine`) e fora de gesto (`TOUCH_MS`); trocou a cena = base segura até vir a mesa NOVA (`mesaCena`, `revHold`). Porta, controle ou item de menu novo entra PRIMEIRO no contrato
  `dash_data.MODULES` (`t6_contrato_dos_modulos`).
- TRAVAS sempre na ordem `_SHOW_LOCK` (disco de cenas/mesa: `_no_show`, `_write_show`, `_grava_mesa`) → `_GRID_LOCK` (só a mesa
  viva, SEM disco) → `_knob_lock` (dentro do `_tx`); fora de ordem = deadlock (`PRISMA_CHECK=1` acusa). Estado do `dash_server` que
  sobrevive ao hot-reload = `_fica(...)`. O app aberto recarrega o `dash_server` com o `plat.py` VELHO: função nova do `plat` chamada dali
  = `hasattr` (senão o servidor cai na entrega).
- Dash: mexer num controle por QUALQUER caminho (arrasto, MIDI, roda, teclado) = `io.touch()`; o laço agenda o próximo quadro ANTES de
  tudo. Elemento recriado a cada SSE perde clique/pointer capture — atualizar no lugar. Classe CSS / `const` global nova = `grep` antes (colide:
  `body.blackout`, `.sw`; `const` repetida derruba o script inteiro). Cortar código = conferir o bloco INTEIRO (só a 1ª linha de uma regra CSS/função saindo engole a seguinte; o
  self-check confere as chaves do CSS); trocar "de A até B" = listar antes o que há entre A e B (já sumiram 8 testes assim).
  O que roda na ABERTURA do script (`fader`/`reg` → `paintMidiMark` → `midiAlvoExiste`) não lê `let`/`const` declarado abaixo: espera `MIDI.pronto`
  (última linha). Os gestos abrem com `localStorage` vazio; o perfil dele (`~/.config/prisma/dash-browser`) não.
- **REABRIR = COMO ESTAVA** (regra do usuário, 18/12/2026): ajuste novo nasce gravado (cena, `tuning.py` ou `LS` do dash), nunca só em `state`. Saída =
  `SAIDA` (`_guarda_saida` ← `set_output`; `saida_ao_abrir`: monitor ausente = janela), som = `SOM_ENTRADA`, `TELA_ACESA`; a linha de comando manda.
  Não voltam de propósito: congelar, TAP/BPM, PRÓXIMA. Teste `tests/reabrir_motor.py`.
- Cena ativa **é** o estado vivo e auto-salva (`save_active_scene`); troca = `request_scene` → `apply_scene(defer=True)` no fim do
  frame GL (disco em `_persist_scene` numa thread: gravar no loop = frame perdido); a que SAI é fotografada em `_persist['sai']` (gesto ainda sem gravar não se perde); transição VIVA em `render_mix` (`lt['old']`):
  cena FORA do ar = texturas em `grafo_fora` e movimentos próprios (`mix_fora`); a que entra NASCE nos valores dela (`entra`, sem deslizar).
  A cena que vai entrar (`_cena_chegando`: PRÓXIMA há `PROX_S`, ou a troca esperando a batida) já abre os VÍDEOS, parados no 1º quadro (`e['espera']`,
  ~0% de CPU); câmera e vídeo com 🔊 só no ar. Vídeo que sai fecha depois de `SOLTA_S`. Quem precisa de leitor = o GRAFO
  (cabo, entrada do mixer ligada), não a lista de fontes: `_falta_leitor` (a cada `FALTA_S`) abre o que falta e troca leitor morto; só ABRE (desligar a
  entrada ao vivo não fecha o vídeo).
- Ao vivo: knobs/opacidades/intensidade (`OUTPUT_GRADE.fxamt`) passam por `_smooth` (`PARAM_SMOOTH_MS` = tempo até CHEGAR, 3 constantes); som e
  master/blackout NÃO. Dash: envio ao vivo = `aoVivo` (1º na hora, depois a cada 25 ms).
- **Som** (`src/ritmo.py`: `Tempo`, `Key`, `Secao`, `Ataque`): o `audio_thread` alimenta o `Tempo` com TODO chunk (pular distorce o BPM);
  entre dois blocos de 1024 a `espiada` (janela que acaba na amostra mais nova) só ADIANTA kick e ataques (`Kick.espia`, `Ataque.espia`) e níveis que sobem:
  nada que acumula por bloco anda nela. `Kick` devolve (bateu, NOVA): só a NOVA conta (`beats`; 1 por bumbo, `Kick._nova`).
  BPM só muda por `Tempo._set_bpm` (reancora o `t0`: senão `pos` salta e os LFOs/contadores pulam); a fase só DESLIZA (`falta`, nunca pra trás).
  O "1" = `p0` (compasso/frase/seção contam dele; `lfo_pos` = o relógio dos LFOs > 1 batida); `conf` = chance de a batida estar certa; `tem` = dá pra
  confiar (a `conf` com folga): o que ESPERA a batida passa por `_espera_a_batida` (sem `tem` = o próximo bumbo, ou 1 s).
  Mexeu no detector = `tests/tempo_banco/nota.py` (bateristas reais; `--prova` só no fim, nunca pra ajustar; `treina.py` refaz o `MOLDE`) e
  `tests/medir_tempo.py --contra <commit> [músicas]`.
  Eventos do som (`dash_data.SOUND_EVENTS`) = SÓ do som; substituto do relógio só com `ev.rel = 1`. `Ataque` usa fluxo LINEAR (não log).
  Faixa = magnitude / teto da PRÓPRIA faixa, teto ≥ `BAND_FLOOR` × pico longo (sem piso, faixa vazia amplifica o chiado). Faixas/espectrograma/calibrar leem o espectro COMBINADO (`GraveLongo`); kick/ataques/tempo seguem na FFT curta.
  CALIBRAR SILÊNCIO (`POST /silencio` → `tuning.SILENCIO`) só vale na `fonte` medida.
- **Movimento** (`shaders/ATOMO.md` §10): `mod[knob]` → `_mod_value`/`_mod_total`; MESMO `id` = o mesmo movimento, menos o que é da LIGAÇÃO
  (`lo`/`hi`/`mais`/`pausa`/`gira` = SEM FIM, só em knob `// volta:`: `_MOV_FAIXA` = `INV_FAIXA`; estado em `_MV`,
  sinal em `MV_OUT` → SSE `mv` + `mv_t`). Eventos = CONTADORES (`_music_events` → `state['ev']`). GRADE `/grid` → `grid_q` →
  `grid_apply`. Vocabulário em `dash_data` (`MOV_PRESETS`, `EVENTS`, `/vocab`). Alterador = item de `~ctl` com `mod.sinal`; `syncCtls`
  nunca apaga; `forEachMod`/`dropMod` tratam knob, extra (`mais`) e camada igual. Evento vira cabo: o cabo mora no DESTINO (`acao`).
  Botão = `modo:'botao'` → `POST /btn` → `dash_data.btn_step` (espelho `btnStepJs`); com a forma dentro = `btn.adsr` + a/d/s/r (o da roda, 12-20; `isBtnAdsr`), sem = gate; ADSR no fio = `modo:'adsr'` + `ent` (`adsr_step`/`adsrStepJs`, `native._ctl_recipe`); idem `env_ciclo`/`envCiclo` e `lfo`/`lfoNow` (FREQUÊNCIA: `r` = batidas | `hz` = segundos, `periodo`/`lfoClk`): mudar os dois.
- Testar o native: em segundo plano, `PRISMA_HIDDEN=1` (`PRISMA_GL_CHECK=1` religa a checagem do PyOpenGL). Com o app aberto: numa
  CÓPIA com `PRISMA_PORT` e HOME próprios + navegador de mentira e `--screen` (o padrão abre a webcam) — modelos
  `tests/escurece_motor.py`, `fechar_motor.py`, `video_motor.py` (leitor de vídeo sem GL: `medir_video.py`); editar o `tuning.py` pelo AST.
- **Câmera do palco** (12/2026): MJPEG 720p60 (`plat.cam_input_args` ← `cam_modes`); textura de TODA fonte = `CONTENT_RES` (1280×720,
  só reabrindo); `CAM_PRESET` = controles v4l2 por nome. **Câmera PELO NOME** (Equipamento › Câmera): `tuning.CAM_NAME = {'/dev/video0': 'C922'}` → `_cam_device`
  (`plat.find_cam`) a CADA abertura; ausente NÃO abre outra (backoff). Atraso câmera→saída: `PRISMA_LAT=N` (`lat_thread`); TODO caminho: `tests/medir_atraso.py [--contra <commit>]`
  (números em `design/refatora/MEDIDAS.md`; mexeu no laço/leitor/som = medir antes e depois).
  Show: `./show.sh --app --monitor <saída>` (o APP; sem `--app` = o código do repo, no branch em que estiver) reabre o native se cair (log `~/prisma-show.log`); exceção num quadro GL é largada (rede no laço,
  `FRAME_FAIL_S`); vigia `_watch_readers` mata o ffmpeg preso no meio de um frame; Telão › "↻ reabrir" = `/output` com `again`.
- Câmera NUNCA presa: ffmpeg nasce via `plat.child_cmd` (`--pdeathsig`; criar só de thread longa); `plat.reap_orphans`; `_pool_reader`
  reabre o travado. v4l2 é exclusivo → `/select` não mexe na saída (`_feed` copia do `_ovl`). UMA FONTE = UM ARQUIVO (sem bandeja nem pool; trocar = `_ponte_frame` segura o último quadro). LISTA DA FONTE = `OVERLAYS[].lista` (só nomes): ▶▶ `vnext:<id>` | `acao.proxima` → `/grid src_next` → `lista_proxima`. Canal `file#N` = mesma fonte 2×; pilha por
  canal em `BINDINGS` pela POSIÇÃO (pilha pela chave = arquivo; fonte que saiu fica lembrada).
  O QUE ESTÁ NA MESA FUNCIONA: nada filtra efeito/fonte por uma lista à parte (o `pool` das cenas saiu em 18/12/2026; `tests/mesa_vale_motor.py`).
- 60 fps: `src_tex`/`comp_last` só refazem se o frame é OUTRO objeto (`is`); ritmo = QUADRO TARDE (vsync + `glFinish`; começa p90 do trabalho
  + folga antes do vblank: `late_start`/`late_margin`; sem vsync = prazo absoluto `pace_t`; `QUADRO_TARDE = 0` desliga; `__GL_YIELD=USLEEP` no topo do native: sem ele o `glFinish` gira em falso, +60% de CPU); nada de análise no loop
  GL (prévias só enquanto pedidas: `comp_want`/`out_want`). Vídeo: `fps=30` ANTES do `scale`; o ritmo
  é do `_pool_reader` (sem `-re`; conta os quadros → `vpos`; marca/▶/⏸/inverter = `OVERLAYS[].ini`/`.pausa`/`.rev` + `/vid` (evento: `acao.tocar`), `_apply_play`), só o vídeo com 🔊 usa `-re` (a pausa dele mata o ffmpeg). GIF animado = vídeo (`_gif_animado`).
- Grafo (`render_mix`, nós/camadas: ver `migrate_graph`): CORRENTE = UM SOBRE O OUTRO (decisão do usuário: átomo lendo outro age só na
  MARCA dele, `mark_tex`); laço = quadro anterior. Passes: mistura → `SCENE_GRADE` → transição → `OUTPUT_GRADE` →
  `OUTPUT_MAP_SRC`. Sem saída = cena ANTIGA (`migrate_graph` cria uma com tudo), salvo `semsaida` nas fileiras (última saída apagada).
  Item não-átomo nas pilhas sai ao abrir (`dropLegacy`).
- Canvas = SEMPRE o palco (`SCREENS` + vãos; `_stage` = `stageOf`/`canvasOf`). Telão = `PIXEL_MAP` (`_out_blocks`); `isBlock`:
  redimensionar no palco não mexe em pw/ph. `telao_sim.py` captura a saída pelo WM_CLASS `prisma.prisma` (o título do dash também tem
  "Saída"). Unidades de textura ocupadas: 8 `u_poly`, 10/11/12 `in`/`ins`, 13 `u_subject`. `cv2` precisa estar no `.venv`.
- **PRÉ** (editar a PRÓXIMA; `DECISOES.md` 12-21): o pedido diz a cena (`X-Prisma-Cena` → `_req.pre`, só nas `_PRE_ROTAS`; `_PRE_NAO` = 400) e quem lê/grava a mesa vai
  pra `_persist['sai'][cena]` (`_fora`, `_foto_fora`, `_poe_fora`, `_grava_fora`): rota nova que mexe na MESA entra em `_PRE_ROTAS`, a que vale pra todas as cenas em
  `_PRE_NAO`. Dash: `PRE.cena`, trocada só no `preMesa` (mesa inteira na mensagem, fora de gesto); `activeScene` = a cena da MESA, `noAr` = a do telão (não confundir). MIDI
  no PRÉ = `preBarra`. Motor: `_cena_do_pre` (`lv` = botões/pads dela), prévias `pre~<chave>`, viva enquanto pedem `/frame?which=cue&src=pre`. Teste `tests/pre_motor.py`.
- **ÁTOMO** = `.frag` em `shaders/presets/atomos/` (regras: `shaders/ATOMO.md`; `parse_meta`/`atom_check`; `src/matriz.py` = todo par). Átomo que
  ANDA = `// anda: rapidez, angulo` → `u_anda` (o motor soma; nunca `u_time*knob`); teste `tests/anda_motor.py`.
  FADER do módulo = a `forca` onde ela é o "quanto" (`dash_data.atom_quanto` → `meta.quanto` → `faderDe`), senão a opacidade (só mexe em luz/cor = `// fader: opacidade`); opacidade mexida numa
  cena antiga aparece como knob (`opVelha`).
  Átomo novo = desenhar o pictograma (`atomIcon`; teste `cards`). Receitas: `shaders/receitas/*.json`.
- **Dash** = `dash5.html` (único); DECISÕES em `DECISOES.md` (decisão nova = lá). A vista = o MAPA (rodada 5, 23/12/2026: o canvas G6 saiu de vez;
  inventário do que cada gesto virou: `design/painel-novo/INVENTARIO.md`). O que mexe nos dados = `plug`/`unplug`/`linkMv`/`dupNode`/`entraNo`
  (módulo novo: nunca `lastOverlays.push` + `binding`: a chave pode ter a pilha de um apagado); `connect()` é o SSE! A mesa mudou = `mesaMudou()`
  (os alvos do MIDI dos módulos saem dos DADOS: `regAlvos`, os ids de sempre `bar:`/`row:`/`lay:`/`vini:`…). Cenas + variações = a gaveta
  (`abreCenas`, `#left` com `cn-open`). Família = cor plana (`famCor` ← `FAMHUE`). MIDI (camadas em `midiMap`; tecla = UM alvo ou LISTA: `midiMapAll`/`midiAdd`/`midiDel`, `midiRun` age em todos): LEDs = `LEDCFG`/`midiLeds` (+ `ledSeq`; despedida ao fechar = `/luzes-fim` → `plat.midi_despedida`, processo solto; `midiAllOff`); learn = SESSÃO (`setLearn`, Shift+M, SOLO = `learn` se livre) | UM TIRO (`umTiro`, M); fixos por cima = `recAuto` (`recOn()`), `recModAuto`
  (REC ARM = mutador, `mod.pausa`: o motor segue calculando o sinal), `mixFixos` (BANK, SEND ALL, MUTE 8 = PRÉ); clique no learn = `learnArm` (`MIDI.pickFor`), REC ARM no learn = `recLearnPress`; pegada = `pegou` (REC ARM/limite), `pegaCena`/`pegouCena` (troca de cena: todos soltos, por tecla>alvo); módulo
  apagado tira o atalho (`midiPoda`; alvo que mora num módulo = camada da CENA, `midiLayer` + `midiAlvoExiste`). Fase de LFO/envelope ao mudar r = `dash_data.fase_continua`. Peles = `SKINS`, todas
  ESCURAS. Segurando knob, `renderBoxes` espera (`knobHeld`). Nada que encha a tela a cada quadro (rasterização que o ms do JS não vê) — medir o fps, não só o ms.
- **MAPA** (painel novo, `PROMPT_DESIGN_3_IMPLEMENTA.md`; rodadas 1–5): bloco `MAPA` (layout puro, `MAPA.topo`/`MAPA.LY`; `tests/mapa_layout.py`, precisa do node) +
  `MAPAV` (desenho em Shadow DOM `#mapa`, depois do `#top`). Mapa que não cabe ROLA (pros dois lados: `refaz` tenta áreas maiores; `LY.monta` desiste cedo quando
  nem o mais compacto cabe). Prévias de toda
  etapa = UM pedido `/frame?which=atlas&src=k1|k2…` (≤25 células 192×108, 8 Hz, uma leitura PBO). Medir: `tests/medir_dash.py [--mapa]`, `tests/medir_previas.py`.
  TECLADO do mapa (rodada 4) = um `keydown` do `MAPAV` na CAPTURA da janela (`stopPropagation`: o Esc segurado segue); tabela `MAPAV.TECLAS` (`donoRepetido`), paleta `itensPal`
  (`Ctrl+K` tem também fonte nova, mixer, saída, receitas, a gaveta das cenas e as peles),
  ligar = `liga_` (nó novo no meio do fio: NÓ = ÁTOMO); `alvoMidi` = o controle em foco. Teste `t6_mapa_teclado` (os caminhos do show).
  Q = `blocos()` (um por FONTE: alterador, botão, ADSR, MIDI, evento por `acao` = `evLigas`, MÃO; escolhido por `qmCh`; `MAPAV.abreBloco('c:<id>')`) → lente do bloco = painel `qml`
  (`linhasQ`: o objeto da mesa se busca NA HORA, o SSE troca os objetos); `L` = `itensPal('mexe')` (+ eventos, entrada do mix). Testes `t6_mapa_q_blocos`, `t6_mapa_l_eventos`.
  Lente da etapa = controles + EXTRAS (`extras(id)` → `XL`, foco.ci depois dos controles; recebe de = `saidasPara` + `plug`; entrada do mix = `entradaPal`; vídeo/fundo/fonte).
  O foco acha a caixa também pela FILEIRA (`focoDe`, `foco.rid`: `renameRowKey` muda a chave). Direito = `moduleMenu` (sem `t.lente` = abre a lente pela chave); soltos religam (`religa` → `poeDepois`).
  Testes: os ajudantes do mapa em `tests/dash_gestos.py` (`KX`/`RX`/`RK`/`SRCK`/`OUTK`, `mx`/`caixa`/`foca`/`linha`/`ci_de`, `_mapa_monta`/`_mapa_aj`); `GESTOS_SLOT=k` = portas próprias.
- **Equipamento** (gaveta `#eq`): partes = `EQ_LIN`, nomes velhos = `EQ_GROUP`, luzes = `EQ_LUZ` (lê só o stream + `telaPoll`, 5 s com a gaveta aberta:
  `/tela`, `/camera`); abrir já desdobrado = `abreDobra(parte, linha)`. Linha que dobra = `.eq-dob`, conferido = `.eq-ck`. LUGAR = `/lugar` (`tuning.LUGARES`; lê `CASAS`
  e `AUDIO_PERFIS` antigos). Chave que saiu da tela segue LIDA (inventário: `design/refatora/EQUIPAMENTO.md`).
- **Transições** (`transitions/*.glsl`: `// ms:`, `// cat:`, `// nome:`, frase): começo = a cena que sai, fim = a que entra, sem piscar (passam DEPOIS do
  anti-estrobo): `tests/transicoes.py` (placa) e `transicoes_motor.py`. Família nova = `TRANS_FAMS` no dash + `FAMS` no teste.
- **Arquivo de cenas** (`.prisma` = zip; `src/arquivo_cenas.py` + rotas `/cenas-*`): é CÓPIA; abrir faz backup em `cenas/copias/` e nunca sobrescreve
  mídia/efeito. Teste no motor: `tests/cenas_motor.py`. SVG = `svgPng` no dash vira PNG ao enviar (`/media-add?fit=fit`); fundo da imagem = `OVERLAYS[].fundo` (`_still_fundo`).
- SSE manda overlays/bindings/source_fit SÓ quando mudam (`_SSE_DIFF`). Prévias `/frame?which=…` só enquanto pedidas.

## Testes
`tests/tudo.sh` = os self-checks; os GESTOS só com `--lento` (+ motor com GL); `--stress` ≈ 15 min. STRESS
(`tests/stress.py`, falha com NÚMERO; `hypothesis` no .venv, fora do requirements): os limites do `escala` = TRAVA CONTRA PIORA (não
afrouxar sem dizer por quê). Self-checks avulsos: `.venv/bin/python src/dash_server.py`, `src/native_synth.py --selfcheck`, `src/plat.py`,
`src/dash_data.py`, `src/ritmo.py`, `src/telao_sim.py --selfcheck`, `packaging/updater.py`, `packaging/check_imports.py` (o CI roda).
LEITOR: `tests/leitor.py` = `_pool_reader` real com ffmpeg falso, sem GL. QUADROS: `tests/quadros.py [--grava|--contra <commit>|--anterior]`
= o native INTEIRO desenhando cenas fixas, pixel a pixel contra o commit anterior (referência em `tests/.quadros/`, fora do git).
GESTOS: `tests/dash_gestos.py [palavra | i/n = a parte i de n]` (CDP, porta 8799; parte i > 1 = 8800+i) — todo bug de usabilidade vira teste; rodar antes de entregar mudança no dash5;
recusa rodar se a 9333 tem navegador órfão (matar pelo PID: `pkill -f prisma-gestos-` mata o próprio shell); alguns falham só na suíte. Medir o dash: `tests/medir_dash.py`. Fotos:
`tests/estetica.py`, `tests/paineis_foto.py`, `tests/tela_foto.py`. TELÃO: `tests/ficha_hdmi.py` (grava EDID/modos/fps/som/protetor em `~/prisma-telao/`; `confere` no dia). Build fora do `dist/`: `DIST=<pasta> packaging/build.sh`.
Testes que gravam usam `tuning_path` temporário (e dão flush antes de devolver). Rodar o native do repo migra o `src/tuning.py` do repo;
porta 8765 pode ser o prisma aberto; arrastar no dash do app aberto GRAVA no `tuning.py` vivo — backup antes.

## Docs
- Leiga: <https://paulocremas.github.io/cremas-synth-lab/> (`docs/index.html`) —
  respeitar o glossário (`#gl` + `linkify`), cor = significado (imagem/sinal/evento), `<details>` retraído.
- WIKI: `docs/wiki.html` = um `<article>` por parte (molde no comentário do topo; menu e busca saem dele). Comportamento mudou = conferir o verbete.
- [MAPA.md](MAPA.md) = índice dos currículos. [BACKLOG.md](BACKLOG.md) = combinado e ainda não feito.

## Vocabulário (onda / sinal)

| Conceito | SuperCollider | GLSL |
|---|---|---|
| Oscilador | `SinOsc`, `Saw`, `Pulse` | `sin()`/`fract()` numa shaping function |
| Frequência | `.freq` | repetições do padrão na tela |
| Fase | `.phase` | offset no `sin()`/`fract()` |
| Amplitude | `.mul`, `EnvGen` | brilho da cor |
| Ruído | `LFNoise`, `WhiteNoise` | `random()`, `noise()` |
| Filtro | `LPF`/`HPF`/`RLPF` | blur, convolução |
| Feedback | `LocalIn`/`LocalOut` | pingpong buffer |
| Amostragem | sample rate (tempo) | resolução/fps (espaço) |

## Plano de estudo
[Book of Shaders](https://thebookofshaders.com/) · [Fieldsteel](https://github.com/elifieldsteel/SuperCollider-Tutorials).

| Fase | SuperCollider | GLSL |
|---|---|---|
| 0 · navegação | tut. 1–5 | cap. 00–08 |
| 1 · oscilador/fase | `SinOsc` | cap. 05 |
| 1 · ruído | `LFNoise`/`WhiteNoise` | cap. 10–11 |
| 1 · padrões | tut. 10 (Pbind) | cap. 09 |
| 1 · filtro | `LPF`/`HPF`/`RLPF` | cap. 17–18 |
| 1 · feedback | tut. 20 | fora do livro |
| 2 · avançado | 21–23, 25–26 | cap. 13–14 |
| 3 · fusão | RMS → OSC → uniform | uniform de áudio no shader |

Fase 3 já existe no native (`parec`/numpy no lugar de SC→OSC).
