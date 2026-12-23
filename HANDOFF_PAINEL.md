ESTADO (23/12/2026, fim do 3º chat): beta.20 PUBLICADA (HANDOFF_BETA20.md). RODADA 6a FEITA e commitada (local, sem push), mas a bateria
inteira deu 5 FALHAS (lista em "Conferido" abaixo): CORRIGIR ANTES de entregar no app; depois a 6b (o plano está abaixo). Ele pediu: "quando terminar, entrega no app e segue pra 6b".

## Rodada 6 — o que ele pediu em 23/12 (memória "mapa sem compressão"; as escolhas são as recomendadas)
- 6a SEM compressão (FEITA): toda caixa cheia com todos os controles, tamanho fixo; mapa sem limite que ROLA/ARRASTA/zoom; lente MODAL.
- 6b ARRASTAR CAIXA (A FAZER): posição livre (volta ao reabrir) + soltar em cima de um fio liga ali no meio; caixa nova nasce no lugar automático;
  caminho sem segurar o clique (clique-clique); regra do touchpad (memória "usa notebook com touchpad").
- 6c CABEÇALHO: protótipo com 3 versões no artefato https://claude.ai/artifact/TYyn8NP31adHyc8BAAkmr8 (A caixas do mapa, B uma linha, C colunas
  alinhadas às do mapa). Ele disse "cabeçalho vejo depois": NÃO aplicar antes de ele escolher.

## 6a — o que foi feito (DECISOES.md, "2026-12-23 — rodada 6a")
- `LY.monta(G, {livre: true, …})`: uma montagem, toda caixa 'cheia' com `K.WL` (184), todas as faixas, vão `K.VAOL`; `out.H/W` = o que há; o foco não move caixa.
- `MAPA.topo`: faixas ordenadas pela 1ª entrada no mix (depois a saída); letras seguem. Fio cruzando nas cenas dele 309 → 116 (trava `CRUZA_REAIS = 116`).
- `refaz`: uma chamada só; guarda `scrollLeft/Top`; `mostra()` (com zoom) só quando o FOCO muda (`focoMudou`). Lente/`qml` = `.painel.le/.ql` no meio +
  `.veu` (clique fecha); Q no rodapé por cima (folga embaixo do mapa). Duplo clique foca a caixa antes de abrir a lente.
- Vista: `zoom` (CSS `zoom` na `.mapa`, 35–160%, `poeZoom` em volta do mouse no Ctrl+roda/pinça), arrastar o FUNDO (`MAIN` pointerdown, 8 px, ignora a
  barra de rolagem, `arrastou` engole o click), botão do meio, `H`/`vistaInicial`, `data-a="vista"` na linha de cima, `estado().vista`.
- Testes: `t6_mapa_solto` (novo); `_mapa_desenho` (cabe no MAPA, nada dobra), `_mapa_menu` (letra relida depois de entrar no mix), `xy()` rola `inline`
  também, `dois()` rola até o título. `tests/mapa_layout.py` porta pro solto + acha o node em `~/.local/node-*/bin` (ANTES pulava calado e já FALHAVA).
- Conferido: `dash_gestos.py mapa` 10 ok; `mapa_layout` ok; `tudo.sh` rápido ok. **`tests/tudo.sh --lento --stress` (1208 s de stress) deu 5 FALHAS**
  (log, se ainda existir: `/tmp/claude-1000/s/975062016350/scratchpad/tudo-6a.log`). Gestos: 1/2 73 ok, 2/2 71 ok + 3 que falharam também sozinhas:
  1. **stress `t_escala` — o mais grave, é da 6a:** refazer o mapa inteiro = 1895 ms (trava ≤ 450; era 200–250 ms) e o fps com o foco andando
     pelas caixas = 2,1 no pior segundo (trava ≥ 20). Suspeitas: `tenta` com `Wm/Hm = 1e6` e `colunas(G, 1e9)` tentando demais; caixas todas
     cheias (150 caixas × todas as linhas); `refaz` agora remonta tudo a cada foco (antes o foco só trocava o nível). Medir antes de mexer.
  2. `_dentro_do_relevo` (linha 3675): "fora da caixa: ENV2 [B2], LFO1 [D2], ENV2 [D2], ENV2 [M2]" no mapa cheio: a altura da caixa cheia
     (`caixaH`) não conta alguma linha desses átomos no modo solto.
  3. `_vista_padrao_e_o_h` (6034) e `_vista_centra_na_cena` (6068): "a mesa não cabe à vista: fora S1". Era a promessa velha (tudo cabe na tela);
     com o mapa solto ela não vale mais: reescrever os testes para "a cena nova começa na vista inicial (H)" em vez de "cabe inteira".
  4. `transicoes_motor` ("a cena que ENTRA nasce pronta", erro 96,6): a instabilidade conhecida do motor com a máquina carregada (ver abaixo);
     rodar sozinho para confirmar.
  5. stress `estado` (1 falha distinta): a antiga do id repetido `k1` na mescla de duas abas; não é da 6a.
- Wiki (verbete "A tela"), CLAUDE.md (MAPA) e DECISOES atualizados.
- FOTOS da cena dele: script `foto_gf.py` (estava no scratchpad; refazer: `tests/dash_gestos.py` `boot()` com `T._HERE` = pasta com uma CÓPIA do
  `~/.local/share/prisma/src/tuning.py`, abrir `/v6` SEM `v6_open` — o `v6_open` aplica a cena fixa por cima).
- Sobra da 6a (depois que ele aprovar): APAGAR o caminho "caber" do LY (níveis NIV/NIV2, `cabe`, `janela`, tiras, modos mini/dob/est, `dobItens`,
  `dobraTags`, ramos `b.dobra`/`m == 'dob'` do `caixaH`, CSS `.dob/.dobra/.tira/.mini`, o "a faixa dobrada abre" do `vaiPara`).

## ENTREGA da 6a (só depois de corrigir as 5 falhas acima e a bateria passar)
`dash5.html` → `dist/prisma/` e `~/.local/share/prisma/` (o app NÃO está aberto? conferir `pgrep -af dist/prisma`), `cmp` nas duas. Python não mudou na 6a.

## 6b — o plano (não começado; o patch do LAYOUT está pronto em `design/painel-novo/rodada6b_patch_layout.py`, aplicar com
`python3 design/painel-novo/rodada6b_patch_layout.py dash5.html`)
1. DADO: `mp: [x, y]` (px do mapa no zoom 1) no ÁTOMO (`u.it`, vai nas bindings) ou na FILEIRA (`u.row`: fonte, mix, saída). Sem `mp` = lugar automático.
   NÃO usar o `xy` (é do G6: as cenas velhas têm coordenadas do canvas antigo). O SERVIDOR FILTRA CHAVES: pôr `mp` ao lado do `xy` em
   `src/dash_server.py` `_norm_overlays` (linha ~1649, vale pras fileiras E pros itens da pilha) e no `_norm_node` (~1724, mix/saída), com self-check.
   O motor ignora (compara só file/off/audio; bindings mudam ao vivo com os knobs: sem piscar). Python muda → entregar `src/*.py` (menos tuning.py) também.
2. LAYOUT (o patch): depois de tudo posto, `G.nos[id].mp` → `b.x/b.y`, `b.solta = 1`; `W/H` crescem; a porta da caixa solta = o meio da prévia;
   `geral()` no `rota` no lugar da reta pelo meio (x das bordas das caixas; desvio com altura rente às caixas; também pra TRÁS). No dash: `roupa`
   devolve `mp` (embrulhar a `roupa` atual). `mapa_layout`: casos com caixa movida (pra frente, pra trás, em cima de um vão): monta, sem fio por dentro.
3. GESTOS no `MAPAV`:
   - arrastar pelo TÍTULO (`.bx > h3`, botão 0, 8 px; antes disso é clique): a `section` anda (`(dx, dy)/zoom`), classe `arr`; o fio embaixo do ponteiro
     (≤ 10 px/zoom, sem ser dela) acende (`data-f` nos `<path>` do `fiosSVG`); soltar = `insereNoFio` (se acendeu e ela é nó de efeito de 1 átomo) +
     `poeLugar(r, xy)` com lugar LIVRE (desce de 10 em 10 até não encavalar); Esc no meio = volta; `arrastou` engole o click.
   - `insereNoFio(r, fio)`: SÓ aquele fio (o `poeDepois` muda TODOS os leitores: não serve). Se ligada, `spliceOut` antes. Ref da origem: fileira
     (`'@' + ensureRowId`) ou átomo do meio de pilha (`'@' + ensureId(it)`); destino: entrada do mix/saída (`tu.L[fio.en].L.from`), átomo 1º da
     fileira (`renameRowKey(tu.row, nr)`), saída de 1 entrada; meio de pilha antiga = recusa com toast. Depois `renameRowKey(o, refOrigem)`; `mesa('ob')`.
   - clique-clique: menu "mover" (a caixa segue o mouse sem botão; clique solta igual ao arrasto; Esc desiste); `Alt`+setas = 20 px (Shift 100);
     menu "lugar automático" (tira o `mp`) e na paleta "arrumar o mapa" (tira todos). Itens novos no `moduleMenu` (`t.mapa`) E no contrato
     `dash_data.MODULES` (fonte, atomo, mistura, saida) — senão o `t6_contrato_dos_modulos` falha.
4. TESTE `t6_mapa_arrasta`: arrastar o título 300 px → `mp` no átomo, só ela mexe, sobrevive ao eco do servidor; soltar no fio Contornar→Grão
   liga ali (o Grão lê o novo, o novo lê o Contornar); clique-clique; Alt+↓; lugar automático; Esc cancela. Depois `tudo.sh --lento`, entrega, DECISOES, wiki.

## Armadilhas novas (6a)
- `clientHeight` da `.rola` não conta a barra de rolagem; o ponto achado no fundo pode cair NA barra (o arrasto ignora a barra: medir pelo `clientWidth/Height`).
- Entrar no mix reordena as faixas: a LETRA de uma etapa pode mudar (testes: reler `rot()` depois de religar).
- Mapa maior que a janela: ajudante de teste tem de `scrollIntoView({block:'nearest', inline:'nearest'})` antes de medir.
- Ordenar as faixas pela entrada do FIM (em vez da 1ª): testado e PIOROU (fio por dentro de caixa na Zander) — não repetir. O `geral()` da 6b ainda não foi testado.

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
