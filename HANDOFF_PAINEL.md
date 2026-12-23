ESTADO: rodada 4 + TODA a lista "falta antes da rodada 5" feita e COMMITADA no `master` local (22/12/2026: Q com os blocos, MÃO, L com eventos, a lente da etapa, o menu pelo direito, a medida), NÃO enviada (push/tag/release só quando ele pedir) · PRÓXIMO: (1) as conferências pendentes abaixo; (2) a rodada 5 (cortar o G6) SÓ com a aprovação dele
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

## PENDENTE de conferir (o chat anterior acabou com a suíte rodando)
- `tests/tudo.sh --lento` foi disparado antes do commit e NÃO teve o resultado lido; no meio dele o `dash5.html` ganhou 2 acabamentos (o direito nas linhas
  extras da lente abre o menu da etapa; a faixa de teclas mostra "Enter: abre a lista"/"▶ da marca" na lente). Rodar de novo: `tests/tudo.sh --lento`.
- `.venv/bin/python tests/quadros.py --contra 8e7a83d` (pedido dele; ainda não rodou). Não rodar junto com o `tudo.sh` (os dois usam o motor e a porta dos gestos).
- `.venv/bin/python tests/dash_gestos.py mapa` (8 testes: topo, desenho, teclado, q_blocos, l_eventos, lente, menu, midi_mapa) depois do acabamento.
- O app já tem o `dash5.html` deste commit (`dist/prisma` e `~/.local/share/prisma`, conferido com `cmp`); se mudar algo, entregar de novo.

## Rodada 5 (só quando o de cima estiver feito e ele aprovar)
Cortar o G6: os 143 testes conforme a tabela §9 do inventário (42 seguem, 28 trocam a consulta, 33 portar, 24 trocar o gesto, 4 viram conferência, 12 saem);
`v6_open` e as consultas `NK`/`CT`/`CTXY`/`CJXY`/`SRC`/`FREE` passam a ler os dados. Fora do bloco G6 há 55 usos (`G6.scene` 17, `G6.dirty` 10, `G6.swatch` 9…).
Mudam junto: `tests/estetica.py`, `tela_foto.py`, `paineis_foto.py`, `v6_foto.py`, `medir_dash.py`, `stress.py` (o macaco e o `t_escala`). CLAUDE.md: a parte do
"Dash" reescrita curta; wiki (`#tela`, `#teclas`) e a página leiga.

## Armadilhas que já custaram tempo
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
