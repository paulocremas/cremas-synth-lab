ESTADO (25/12/2026): 6c FEITA — ele escolheu a C (colunas do mapa), no painel e no app; ver DECISOES.md. Falta ele olhar no app.
(antes, 23/12, 4º chat:) RODADAS 6a e 6b CONFERIDAS (bateria inteira) e ENTREGUES NO APP (dash5.html + src/*.py, cmp ok), no `master`
local (sem push). Falta: ele olhar o mapa no app e ESCOLHER O CABEÇALHO (6c); push/tag só quando ele pedir. beta.20 publicada (HANDOFF_BETA20.md).

## Rodada 6 — o que ele pediu em 23/12 (memória "mapa sem compressão"; as escolhas são as recomendadas)
- 6a SEM compressão (FEITA, ENTREGUE): toda caixa cheia com todos os controles, tamanho fixo; mapa sem limite que ROLA/ARRASTA/zoom; lente MODAL.
- 6b CAIXA LIVRE (FEITA): o lugar escolhido volta ao reabrir; soltar em cima de um fio liga ali no meio; caixa nova nasce no lugar automático;
  sem segurar o clique (direito › mover, Alt+setas); regra do touchpad (8 px).
- 6c CABEÇALHO: protótipo com 3 versões no artefato https://claude.ai/artifact/TYyn8NP31adHyc8BAAkmr8 (A caixas do mapa, B uma linha, C colunas
  alinhadas às do mapa). ESCOLHIDA a C em 25/12 (feita).

## 6a — feito, conferido, entregue (DECISOES.md, "2026-12-23 — rodada 6a", com "A conta da bateria")
- `LY.monta(G, {livre: true, …})`: toda caixa 'cheia' com `K.WL` (184), todas as faixas, vão `K.VAOL`; o foco não move caixa. `MAPA.topo`: faixas na
  ordem das entradas do mix (fio cruzando 309 → 116, trava `CRUZA_REAIS`). Vista: `zoom` (Ctrl+roda/pinça), arrastar o fundo (8 px), botão do meio, `H`.
  Lente/`qml` modais (`.veu`); Q no rodapé por cima.
- A 1ª bateria (`--lento --stress`) deu 5 falhas → 4º chat: (1) ESCALA 150 caixas: refazer 1,9 s / 2 fps com o foco andando = o layout (`cruzes`
  todo×todo e `livre` todo×todos) → retângulo + varredura no `cruzes`, obstáculos em ordem de altura no `livre` (o MESMO layout, conferido ponto a
  ponto contra o de antes) e o `refaz` REUSA o layout quando a forma não muda (`lSig`/`lMem`): refazer 69 ms, foco 44 fps, montar do zero 0,3 s
  (trava nova `monta_ms` no stress); (2)(3) os testes `_F4_CABE`/`_F3_CONFERE` mediam pela janela e acusavam o plugue da caixa cheia → medem pelo
  MAPA; (4) `transicoes_motor` passa sozinha (instável com a máquina carregada); (5) `estado` = a falha ANTIGA do id `k1` (servidor, de antes).
- 2ª bateria (`master` 791c449): tudo ok menos (4) e (5), como esperado. ENTREGUE: `dash5.html` em `dist/prisma/` e `~/.local/share/prisma/` (cmp ok).
- Sobra da 6a (depois que ele aprovar): APAGAR o caminho "caber" do LY (níveis NIV/NIV2, `cabe`, `janela`, tiras, modos mini/dob/est, `dobItens`,
  `dobraTags`, ramos `b.dobra`/`m == 'dob'` do `caixaH`, CSS `.dob/.dobra/.tira/.mini`, o "a faixa dobrada abre" do `vaiPara`).
- FOTOS da cena dele: `tests/dash_gestos.py` `boot()` com `T._HERE` = pasta com uma CÓPIA do `~/.local/share/prisma/src/tuning.py`, abrir `/v6` SEM
  `v6_open` (ele aplica a cena fixa por cima).

## 6b — feito (DECISOES.md, "2026-12-23 — rodada 6b")
- DADO `mp: [x, y]` (px do mapa, zoom 1) no ÁTOMO (bindings) ou na FILEIRA (fonte/mix/saída) — `lugarDe(u)`; a `roupa` devolve. NÃO é o `xy` (G6).
  Servidor: `_mp()` em `_norm_overlays` (fileiras e itens da pilha) e `_norm_node`, com self-check. A cópia (Ctrl+D) nasce sem `mp`.
- LAYOUT: a caixa com `mp` vai pra lá (`b.solta`), o mapa cresce; a porta = o meio da prévia; `geral()` no `rota` (x nas bordas das caixas, desvio
  rente, também pra trás). O resto NÃO desvia da caixa solta (o soltar procura lugar livre: `achaLugar`, de 10 em 10). `mapa_layout`: 5 casos movidos.
- GESTOS (`MAPAV`): título arrastado (`comecaMov`/`andaMov`/`soltaMov`, estado `mov`; caixa translúcida, título neutro, fios POR CIMA dela; na borda a
  vista rola); soltar num fio aceso (≤ 10 px de tela) = `insereNoFio` (SÓ aquele fio; ligada antes = `spliceOut`; um Ctrl+Z); a caixa movida fica em
  foco; direito › mover (clique-clique: `moverClique`) e › lugar automático (`lugarAuto`); `Alt`+setas (`empurra`, 20 / Shift 100); paleta "arrumar o
  mapa" (`arruma`); Esc no meio = volta. Contrato `dash_data.MODULES`: `mover` e `lugar automático` nos 4 módulos de imagem. Tecla na `TECLAS`.
- Testes: `t6_mapa_arrasta` (`FOTOA=<pasta>` = fotos do arrasto no fio); os 13 do mapa, contrato e menus ok; `tudo.sh` rápido ok.

## 6b — conferida e entregue (4º chat). Bateria do `master` 52f7585: tudo ok menos o `estado` antigo (148 gestos; até a `transicoes_motor` passou)
1. A bateria `tests/tudo.sh --lento --stress` do `master` 52f7585 (log: `/tmp/claude-1000/s/596690340259/scratchpad/tudo-6b.log`). Esperado: só
   `transicoes_motor` (rodar sozinha) e o `estado` antigo. NÃO rodar outro teste pesado junto (as medidas do stress ficam falsas).
2. ENTREGA: `dash5.html` E o Python (`src/dash_server.py`, `src/dash_data.py`; nunca o `tuning.py`) em `dist/prisma/` (+ `src/`) e
  `~/.local/share/prisma/` (+ `src/`), com o app fechado (`pgrep -af dist/prisma`); `cmp` em tudo.
3. Pedir a ele: olhar o mapa no app (arrastar, soltar num fio) e escolher o cabeçalho (6c). Push/tag/release: só quando ele pedir.

## Armadilhas novas (6a)
- `clientHeight` da `.rola` não conta a barra de rolagem; o ponto achado no fundo pode cair NA barra (o arrasto ignora a barra: medir pelo `clientWidth/Height`).
- Entrar no mix reordena as faixas: a LETRA de uma etapa pode mudar (testes: reler `rot()` depois de religar).
- Mapa maior que a janela: ajudante de teste tem de `scrollIntoView({block:'nearest', inline:'nearest'})` antes de medir.
- Ordenar as faixas pela entrada do FIM (em vez da 1ª): testado e PIOROU (fio por dentro de caixa na Zander) — não repetir.
- (6b) O SSE troca os objetos da mesa sem mudar a forma: o `T` (até 100 ms velho) pode apontar pro átomo VELHO → escrever no `u.it` dele perde a
  mudança. Reler (`dados()`) antes de escrever num objeto que veio do `T` (o `empurra` falhava 2 em 3 por isso).
- (6b) Worktree pra rodar testes em paralelo: precisa de `.venv` (link pro do repo) e do vídeo de `media/default/` (os testes da lente/teclado
  pedem um); portas próprias com `GESTOS_SLOT=k`. Mas NÃO durante a bateria do stress (CPU dividida = medida falsa).

(antes, 2º chat:) ESTADO (23/12/2026, 2º chat): RODADA 5 (cortar o G6) TERMINADA no `master` local; falta só ele aprovar e pedir push/tag/release (`beta.20`).
O REPO VIROU `paulocremas/prisma` (GitHub renomeado, GPL-3.0, commit `a6adfc3`; a pasta local virou `cremas-lab/prisma`; o estudo GLSL/SC ficou em `cremas-lab/cremas-synth-lab`).
Prompt-mãe: `PROMPT_DESIGN_3_IMPLEMENTA.md`. Inventário aprovado: `design/painel-novo/INVENTARIO.md`. Decisões: `DECISOES.md`, entradas de 2026-12-21/22.

## Onde está
- Branch `master` = `refatora-atraso` (tudo junto desde 22/12: os dois PCs conciliados, ver a entrada "juntar o trabalho dos dois PCs"). Trabalhar no `master`.
- App instalado (`dist/prisma` e `~/.local/share/prisma`) = o repo, conferido com `cmp`. Release publicada = `v0.1.0-beta.19` (sem os 34 efeitos de 18/12 nem o mapa);
  ele quis terminar o design ANTES de publicar a próxima (`beta.20`). Tag/push/release: perguntar.
- Branch de segurança local: `backup-antes-merge-2026-12-22` (pode apagar quando ele quiser).

## Feito (rodadas 1–4)
1. Inventário do canvas G6 → `design/painel-novo/INVENTARIO.md` (aprovado com as 5 recomendações).
2. Layout puro: bloco `MAPA:início`…`MAPA:fim` do `dash5.html` (`MAPA.topo`, `LY.monta`); `tests/mapa_layout.py` (node; aqui não há node: pula).
3. Desenho: `MAPAV` (Shadow DOM `#mapa`, botão "mapa novo" na barra = `LS.mapaNovo`); prévias = atlas do motor (`which=atlas`). G6 segue montando escondido.
4. Teclado (22/12): um `keydown` do `MAPAV` na CAPTURA da janela, só com o mapa ligado. Tabela `MAPAV.TECLAS` (+ `donoRepetido`), paleta `itensPal`
   (modos tudo | ligar | paralelo | fonte | mexe), `liga_` (efeito novo = NÓ PRÓPRIO no meio do fio), `L` = `ctl.liga` → `linkMv`, `X`/`Del` = pausa/`ctl.solta`,
   `B` = botão do controle, `alvoMidi` = o controle em foco. Faixa de teclas só com janela ≥ 720 px de altura. Teste `t6_mapa_teclado` (os 5 caminhos do show).
   Também em 22/12: botão "mapa novo" mostra só "mapa" até 1450 px (cabia mal em 1366); `tests/pre_motor.py` espera a saída assentar.

## Feito em 22/12 (depois da rodada 4) — DECISOES.md, "o Q com os blocos de verdade"
5. **Q = os blocos de verdade** (`blocos()`, `evLigas`, `linhasQ`, painel `qml`): um bloco por fonte (alterador, também o solto; botão; ADSR no fio; MIDI;
   evento com as ações; MÃO). `Z` no bloco = a lente dele: sinal, frequência (batidas | Hz), segura/sobe/cai, faixa por alvo (`− =` anda, `[ ]` fecha/abre,
   ⇅, ∞, `X`/`Del` só aquela ligação), botão com APERTA e a curva, entrada do ADSR, ações do evento (a lista troca o evento). `Shift+Del` no Q tira o bloco.
6. **MÃO no Q**: faders e pads como linhas + as faixas dos faders; "pôr a MÃO nesta cena" na paleta.
7. **`L` com eventos e na entrada do mix** (opção, pula, entra e sai, liga e desliga, ▶ e ▶▶; os faders da MÃO como "MÃO · fader M2").
   Testes `t6_mapa_q_blocos` (com `FOTOQ=<pasta>` guarda as fotos) e `t6_mapa_l_eventos`.

## Feito em 22/12 (o resto da lista "falta antes da rodada 5") — DECISOES.md, "a lente da etapa…"
8. **Lente da etapa**: linhas EXTRAS depois dos controles (`XL`, `extras(id)`, `extraAtual`; foco também pela fileira: `focoDe`/`foco.rid`): "recebe de"
   (`saidasPara`, laço marcado; `recebeA`/`recebeOut`), a ENTRADA do mix com ligada/mistura/recebe de (`entradaPal`; `0` = só a entrada), "+ entrada"
   (`maisEntrada`), a fonte (lista com câmeras/telas), o vídeo (barra: marca + agulha, ▶ ‖ ⇄ ▶▶; `vidAct`), o fundo (`fundoPoe`). Valores no lugar: `andaL`.
9. **Direito no mapa** = `moduleMenu` com `t.lente` ("abrir na lente" no lugar de "enquadrar"); numa linha = o do controle ("quem mexe aqui" = L).
   Itens novos no `nodeMenuItems` (valem no canvas também): entrar no mix (`entraNoMix`), máscara (`maskNode`), soltar da corrente (`soltaDaCorrente`).
   Soltos = botões na prateleira: clique liga depois do foco (`religa` → `poeDepois`, o mesmo do `liga_`); na paleta "ligar" também.
10. **Medida** no PC de mesa (MEDIDAS.md, 22/12): dash 60 fps (38 caixas, com e sem lente); prévias não custam; o motor faz 50 fps com 37 caixas (CPU), 60 com 14.
   Testes `t6_mapa_lente`, `t6_mapa_menu` (`FOTOL=<pasta>` = fotos); ajudantes `_mapa_monta`/`_mapa_aj` (acham as caixas pela FILEIRA, `__mkId`).

## Conferido em 23/12 (o que estava pendente)
- `tests/tudo.sh --lento`: 4 falhas, todas resolvidas: (1) `transicoes_motor` = a instabilidade conhecida (passa sozinho); (2) `contrato_dos_modulos`: os itens
  novos do menu (entrar no mix, máscara, soltar da corrente) entraram no `dash_data.MODULES`; (3) `menus_sem_corte`: o submenu "máscara" usa `fraseCurta`
  (sem parênteses, até o ':' se passa de 60 letras); (4) `reabrir_no_blackout` falhava 1 em 3: dois `/output-grade` no ar = o servidor (threads) gravava o
  VELHO por último (o fader ao vivo depois do BLACKOUT acendia o telão) → `umPorVez` no `sendGrade`/`sendSGrade`; teste novo `t6_grade_um_por_vez`.
  `t6_mapa_lente` falhava depois dos outros testes do mapa (o vídeo de um teste anterior = a mesma chave; o 2º some na mescla): o teste reusa a fonte.
- `tests/quadros.py --contra 8e7a83d`: ok (9 cenas, diferença 0). Gestos inteiros (2 metades): 157 ok. `dash_gestos.py mapa`: 8 ok.
- App (`dist/prisma` e `~/.local/share/prisma`) = o repo (`dash5.html`, `src/*.py`), conferido com `cmp`.

## Rodada 5 — o que já foi (23/12, commits no `master` local)
- `488ccd4` passo 1: alvos do MIDI dos módulos pelos DADOS (`regAlvos`, `mesaMudou`), aviso sem saída pelos dados.
- `0573954` passo 2 (1/2): o G6 sai (bloco, `#grid`, inspetor, PROGRAMA flutuante, roda, arrasto da biblioteca, popover, coluna CONTROLES, 166 regras de CSS).
  Gaveta CENAS (decisão dele: `abreCenas`, `#left` com `cn-open`); a paleta ganha fonte nova/mixer/saída/receitas/peles; família = cor plana (`famCor`).
- `23483f3` ajudantes dos gestos (`KX`/`RX`/`RK`/`SRCK`/`OUTK`, `mx`/`caixa`/`foca`/`linha`/`ci_de`) + `GESTOS_SLOT=k` (portas 8820+k / 9360+k: rodar faixas em paralelo).
- `30e5d93` passo 3 (parte): `estetica.py`/`tela_foto.py`/`paineis_foto.py`/`medir_dash.py`/`stress.py` (macaco, abas, `t_escala`) no mapa; `v6_foto.py` saiu;
  o mapa ROLA pros dois lados (`V.esq`) e `LY.monta` desiste cedo (show de 150 caixas: refaz 0,9 s → 0,2 s); `moduleMenu` sem `t.lente`; DECISOES.md 2026-12-23.
- Faixas 1, 2 e 4 dos testes de gesto portadas (merges `57d4dff`, `a034562`, `55eca72`); contrato `dash_data.MODULES` sem 'enquadrar' nem o módulo 'evento'
  (alterador/adsr = sinal, duplicar, apagar); trava `refaz_ms` ≤ 450 no `t_escala`; CLAUDE.md (Dash, MAPA) reescrito.
- Último commit: limpeza dos `if (G6…)` e do `var G6` (só sobra em comentário).

## Rodada 5 — o fim (23/12, 2º chat)
1. Faixa 3: merge `4f7772c`.
2. Wiki: Ctrl+clique na barra do vídeo, learn em cima da agulha (`vpos:`), "sem som: ⏱ relógio" no bloco; leiga: 23 transições (fora o corte seco),
   sem `.anot`/`.pin`/`.legend` nem `docs/img/` (fotos do canvas antigo e das peles: nenhuma página usava).
3. Limpeza (`32757cf`): `autoPlace()` só dá um `xy` = [0, 0] (o mapa não lê a posição; o `xy` marca "a caixa chegou": `syncCtls` espera ele, e o
   `migrate_graph` olha se há `xy`); saíram declutter/tidyPlace/ctlSpot/livrePerto/hzLayout/boxH/boxW/tvGeo/tvWide/tvH/ctlLay/rectOfNode/filKids
   (−283 linhas) e 22 ajudantes do G6 do `dash_gestos.py` (FREE, scr, wire_pt, NK, SRC, CT/CTXY/CJXY, INSP, MENUS_SEM_CORTE, click_node, OUT_SRC,
   press_item, open_sector, ATOM, empty_pt, wire_mid, mkb, FILHO, PERF, BOX_W, _evt). Ferramentas: `ana/morto.py`, `ana/indef.py` (scratchpad).
4. Conferido: `tudo.sh --lento --stress` + gestos 1/2 e 2/2 = 146 ok (os 14 a menos que no `488ccd4` saíram nas faixas 1–2, INVENTARIO §9);
   `quadros --contra 488ccd4` = 0. O STRESS achou 2 bugs da rodada 5, consertados em `bfea73e`: os faders M1–M4 da MÃO surdos ao MIDI (o `#macros`
   saiu; `midiRun1` pula alvo com elemento solto → sem `el` no CTRL; `t6_midi_mao_sem_caixa`) e o `PV` das prévias do mapa que nunca esquecia uma
   chave (segurava o mapa e a lente velhos, +700 nós a cada 100 gestos → poda no refaz; `t6_mapa_previa_nao_segura`); e 1 erro do modelo do monkey
   (2º clique numa cena com tecla no meio = duplo de verdade). Sobra 1 falha ANTIGA: `stress.py --stress estado` = id repetido `k1` na mescla de
   2 abas (já falhava no `488ccd4`; servidor, não o painel) — sessão sugerida a ele, não feita.
5. MEDIDAS (`design/refatora/MEDIDAS.md`, 23/12): linhas 12.435 → 9.060; abrir 1.834 → 1.082 ms; 60 fps nos dois; heap 8,1 → 6,3 MB; refazer o
   mapa de 38 caixas 23 → 27 ms (já no `44a1bfb`: a rolagem pros dois lados e as linhas da faixa 3; só na mudança da mesa).
6. App: `dash5.html` + `src/dash_data.py` (+ `LICENSE` no `dist/prisma`) entregues e conferidos com `cmp` nas duas pastas. Worktrees dos agentes e o
   `antes` removidos (branches `worktree-agent-*` apagados com `-d`). O `updater.py` com o endereço novo só vai no próximo build (o velho segue
   pelo redirecionamento do GitHub).

## Pendências de DESIGN pra mostrar a ele (o G6 tinha, o mapa não; não inventar gesto)
1. 2 cliques no knob = volta ao padrão. 2. Ligar o comparador (½) de um alterador no LIGA de uma etapa (`cmp:<id>`). 3. Inverter todas as ligações de um alterador
num gesto (hoje ⇅ por faixa no Q). 4. Aviso "sem saída" em cima do canvas (`#no-out`) saiu (a saída nova está na paleta/menu). 5. Favoritos e recentes da roda
(a paleta não tem). 6. Menu do direito num FIO (fio não é clicável no mapa). 7. Marca de uma tecla com vários alvos. 8. Checagem de contraste por pele saiu junto
com o `skinContrast` (testes `pele_unica`/`peles`). (`ledOutro` era código morto.)
Também (achados da wiki e da faixa 3): 9. Entrada B só "sem cabo" (crua / 1 quadro atrás), sem "recebe de" pra B (Placas, Queimar, Arrastar, Lagoa pedem). 10. Condições
do evento ("1 em cada 4", "50%") só aparecem, não se editam. 11. Envelope: voltar a "seguir o evento" (tirar `env.r`; era 2 cliques). 12. Cabo solto longe = o controle
principal. 13. Learn de ▶/‖/⇄ do vídeo por clique (os alvos existem). 14. Alt+roda num knob. 15. O alterador dono piscar quando se mexe à mão; anel do alvo no learn.

## Armadilhas que já custaram tempo
- Worktree de agente (Agent com `isolation: worktree`) nasce num commit VELHO (`f1255ef`): mandar ele fazer `git reset --hard <commit atual>` antes de começar.
- `tests/dash_gestos.py` agora tem DOIS jeitos de achar as coisas: os ajudantes do mapa (usar) e os antigos do G6 (saindo). `v6_open` espera o MAPAV montar a fixture.
- `tests/dash_gestos.py` JÁ TEM uma `def tecla(c, k, code, vk, mods=0)` (linha ~4541): uma segunda com o mesmo nome derruba testes de outros lugares. O teste do mapa usa `tecm`.
- A janela dos gestos tem 1366×635: com a lente aberta o mapa ROLA; caixa fora da vista = clique que cai em outra coisa.
- Linha de lente/bloco do Q que guarda um OBJETO da mesa (o átomo, a camada) fica velha quando o SSE troca os objetos sem mudar a forma (a lente não
  se refaz): buscar na hora pela chave/id (`evLigas` faz assim; as faixas usam `mvUseMod(u)`, o sinal `sinalDe(id)`).
- A pasta de mídia dos gestos tem UM arquivo (`default/…mp4`); a fonte trocável é a `webcam:/dev/video0`. A suíte pode deixar a cena sem ela (o teste recria).
- Dentro da faixa, a ligação de uma etapa é `T.un[r].a` (= o `uid` da anterior); `G.nos[r].de` só existe entre faixas. Comparar etapas pelo id do ÁTOMO: a chave da fileira
  muda quando o que ela lê muda (`renameRowKey`).
- `tests/quadros.py --anterior` no `master` compara com o pai do merge (o master velho): falha de tamanho. Usar `--contra <commit de antes da mudança>`.
- Shadow DOM: listener na `window` em captura vê o `host` como alvo; a paleta (input dentro da sombra) é conferida por `e.composedPath()[0]`.
- `stopPropagation` na captura da janela NÃO bloqueia os outros listeners da janela (o Esc segurado segue); bloqueia os do `document` (o teclado do canvas).

- `tests/transicoes_motor.py` ("a cena que ENTRA nasce pronta") falhou UMA vez dentro do `tudo.sh --lento` (máquina carregada) e passou sozinho com 0,0:
  instável sob carga, não é do painel (só testa o motor). Se falhar, rodar sozinho antes de procurar bug.

## Como conferir antes de entregar
`tests/tudo.sh --lento` (25 min; o `quadros` como acima) · `.venv/bin/python tests/dash_gestos.py mapa` · entrega: `dash5.html` pra `dist/prisma/` e `~/.local/share/prisma/`
(e `src/*.py` menos `tuning.py` pra `<pasta>/src/` se mexer no Python), conferindo com `cmp`.
