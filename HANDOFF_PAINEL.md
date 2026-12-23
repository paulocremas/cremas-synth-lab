ESTADO (23/12/2026, fim do chat): RODADA 5 (cortar o G6) EM ANDAMENTO, aprovada por ele ("pode cortar o G6, nos 3 passos"). O canvas G6 SAIU do `dash5.html`
(commits locais; TODOS os testes de gesto portados, faixas 1–4 juntas; wiki e página leiga reescritas); faltam: a limpeza, as conferências inteiras, MEDIDAS, entregar no app. NADA enviado (push/tag/release só quando ele pedir).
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

## Rodada 5 — o que FALTA (nesta ordem)
1. ~~Faixa 3~~ feita (merge `4f7772c`, `mapa` 8 ok depois do merge; a faixa sozinha 36 ok). Ela trouxe de volta: `listaPos`, a linha "lista" (▶▶) na lente da fonte, learn perto
   da agulha = `vpos:`, Ctrl+clique na barra do vídeo = marca no começo, a linha "sem som" (`ev.rel`) na lente do bloco, `ALT_FAMS` no L, e o BUG do PRÉ: o arrasto no mapa não ligava
   `activeDrag` (a troca do PRÉ podia gravar uma cena na outra) — agora liga.
2. ~~Wiki~~ reescrita (`docs/wiki.html` + `docs/index.html`, commit da wiki). REPOR na wiki 3 coisas que ela tirou e a faixa 3 devolveu: Ctrl+clique na barra do vídeo,
   "sem som: ⏱ relógio" na lente do bloco, learn da agulha (`vpos:`). As fotos do canvas saíram da página leiga (`docs/img/v6-*.jpg` sem uso; faltam fotos do mapa:
   `tests/estetica.py` faz); CSS `.anot`/`.pin`/`.legend` sem uso. Seção 12 da leiga diz "13 jeitos de passar" (são 24).
3. **Limpar**: geometria do canvas antigo que ainda roda pra dar `xy` a módulo novo (`hzLayout`, `boxH`/`boxW`, `rectOfNode`, `autoPlace`, `declutter`, `ctlSpot`/`ctlLay`/`CTL6`,
   `tvNode`/`tvSrcNode`, `filKids`, ~250 linhas; o mapa ignora `xy`: conferir quem lê antes de cortar) e, nos testes, os ajudantes velhos sem uso (`NK`, `SRC`, `CT`, `CTXY`, `CJXY`,
   `scr`, `wire_pt`, `FREE`, `INSP`, `MENU`, `menu_click`, `_evt`, `MENUS_SEM_CORTE`, `click_node`, `OUT_SRC`, `press_item`/`open_sector`) — `grep` antes.
   Ferramentas úteis (scratchpad, podem ter sumido): `ana/indef.py` (nome chamado sem definição), `ana/ids.py` (`$('#x')` sem elemento), `ana/morto.py`.
4. **Conferir**: gestos inteiros em 2 metades (`dash_gestos.py 1/2` e `2/2`, podem rodar juntas), `tests/quadros.py --contra 488ccd4`, `tests/stress.py` (monkey, abas, escala),
   self-checks, `tests/tudo.sh`.
5. **MEDIDAS** (`design/refatora/MEDIDAS.md`, prometido): medir com a máquina PARADA, antes (`488ccd4`, um worktree) × depois. Números de 23/12 com carga:
   linhas 12.435 → 9.312; abrir 1.847 → 1.088 ms; parado/andando 60 fps nos dois; heap 8,1 → 6,4 MB; `--mapa` 38 caixas 60 fps, refaz ~25 ms.
6. HANDOFF + commit; **entregar no app** (`dash5.html` + `src/*.py` menos `tuning.py` em `dist/prisma/` e `~/.local/share/prisma/`, `cmp`). Prometido: o app só recebe
   depois do passo 3. Remover os worktrees dos agentes (`git worktree remove`; o de `agent-a72e…` está `locked`: `--force` só depois do merge).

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
