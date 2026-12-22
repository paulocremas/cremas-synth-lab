# Painel novo · rodada 1 · o que o canvas de hoje faz e para onde vai

PROMPT 3 (`PROMPT_DESIGN_3_IMPLEMENTA.md`). Nada sai do `dash5.html` antes do OK do usuário nesta tabela.
Fonte: o bloco G6 do `dash5.html` (linhas 8792–10629: o `pick`, os `pointerdown`/`pointerup` e o `keydown` dele), o contrato
`dash_data.MODULES` (as portas, os controles e os menus de cada módulo) e o clicável aprovado (`design/prototipos-painel/clicavel/`).

**mantém** = continua, no lugar dito · **troca** = a mesma função, por outro gesto · **sai** = deixa de existir, com o porquê.
Os dados não mudam (`OVERLAYS`, `BINDINGS`, `migrate_graph`, `MODULES`, `invariants`): o painel novo é casca, não formato novo de cena.

## 1. A vista (câmera)

| hoje | como | painel novo |
|---|---|---|
| andar pela mesa | arrastar com o botão do meio ou o direito | **sai**: o mapa cabe inteiro, a posição é automática |
| zoom | roda do mouse, `+` `−`, a barra −/+/% | **sai**: `−` `=` passam a mudar o valor (como no clicável); chegar perto = a lente (`Z`) |
| caber tudo, enquadrar o escolhido | `H`, `G`, 2 cliques no corpo, "enquadrar" no menu | **troca**: "enquadrar" vira "abrir na lente" (`Z`); `H` e `G` saem |
| a vista anda sozinha na borda ao arrastar | `edgeV` | **sai**: não há arrasto de caixa |

## 2. Arrumar a mesa (posição)

| hoje | como | painel novo |
|---|---|---|
| mover um módulo | arrastar o corpo | **sai**: a posição é automática (pedido do show) |
| escolher vários, mover juntos | retângulo no vazio, `Shift`+clique | **sai** |
| apagar | `Delete` com o módulo escolhido; "apagar" no menu | **troca**: `Shift+Del` na etapa em foco, "apagar" no menu e na paleta (`Ctrl+Z` volta). O `Del` sozinho solta o movimento do controle (como no clicável) |
| copiar | `Ctrl`+arrastar o corpo; "duplicar" no menu | **troca**: "duplicar" no menu e na paleta; `Ctrl+D` na etapa em foco |

## 3. O que liga em quê (fios de imagem)

| hoje | como | painel novo |
|---|---|---|
| ligar um fio | arrastar da saída (bolinha à direita) até a entrada; `Ctrl`/`Shift` na saída = fio novo | **troca**: os fios saem da estrutura e são desenhados sozinhos. Mudar o que entra = na lente (`Z`), a linha "recebe de" é um seletor com as saídas que cabem ali; na paleta, "ligar A em B" |
| fio grudado no cursor | clicar na saída ou na entrada sem arrastar; o próximo clique decide | **sai**: vira a mesma lista da lente/paleta |
| tirar ou mudar um fio | puxar pela entrada; direito no fio = ir à origem, ao destino, tirar | **troca**: na lente, "recebe de" e "manda pro" levam até lá (`Enter`); "tirar" no menu da etapa |
| entrar no MIX | soltar a fonte na zona "entra no mixer"; o olho liga e desliga cada entrada | **troca**: na lente do MIX, uma linha por entrada (liga/desliga, mistura, opacidade); "entrar no mix" no menu da fonte e na paleta |
| pôr um efeito no meio de um fio, ou depois de outro | soltar módulo solto num fio, arrastar da biblioteca até o "+" do fio ou "depois de"; `Shift` = em paralelo (cru) | **troca**: `Enter` liga um efeito depois da etapa em foco (paleta "ligar", como no clicável); `Shift+Enter` = em paralelo (cru) |
| tirar da corrente | sacudir o módulo | **troca**: "soltar da corrente" no menu e na paleta; o solto aparece na lista de soltos (clicar = liga de volta, como no clicável) |
| máscara, entrada B, ler outro (cena antiga) | soltar na zona "só onde a máscara acha"; os itens do menu | **mantém** no menu da etapa; a entrada aparece na lente ("lê", como o "▒ A2" do clicável) |
| a roda (biblioteca de efeitos, receitas, fontes) | 2 cliques no vazio ou num fio | **troca**: `Ctrl+K` e `Enter`; a roda segue aberta pelo menu |

## 4. Os controles de cada módulo

| hoje | como | painel novo |
|---|---|---|
| knob, fader | girar / arrastar no desenho | **mantém** como linha da caixa: a barra arrasta; `−` `=` mudam (`Shift` = 10) |
| seletor de entalhes, rotativo | arrastar entre as paradas; clique = a próxima; `Shift` = a anterior | **mantém** como linha de opções: clique na opção; `−` `=` trocam |
| botão, tecla | clicar | **mantém** como linha: clique no botão; pelo teclado, a letra dada a ele (como o `J` do clicável) |
| LIGA do efeito (o vidro vermelho) | clicar no canto | **mantém**: o "liga" no título da caixa; pelo teclado, **`0`** liga e desliga a etapa em foco (o 0/1 do botão de energia) |
| o olho de cada entrada do MIX | clicar | **mantém** na linha da entrada (caixa do MIX e lente) |
| vídeo: marca, agulha, ▶, ⏸, inverter, ▶▶ (a próxima da lista) | clicar e arrastar na barra do vídeo | **mantém** como a linha "vídeo" da caixa da fonte (barra com a agulha e a marca, ▶ ⏸ ⇄ ▶▶) |
| trocar a fonte (a lista ali) | clicar no nome da fonte | **mantém**: a linha do nome da fonte abre a lista; "trocar a fonte" na paleta |
| fundo da imagem (sem, claro, escuro) | clicar | **mantém** como seletor na caixa da fonte |
| MIX e SAÍDA: o fader, a opacidade de cada entrada | arrastar | **mantém** como linhas |

## 5. Quem mexe (movimentos, eventos, MIDI)

| hoje | como | painel novo |
|---|---|---|
| alterador (LFO, sinal do som), ADSR no fio, evento do som, MÃO: caixas no canvas | caixas com jacks | **troca**: saem do mapa e moram no **Q** (um bloco por fonte de movimento, como no clicável); a lente (`Z`) num bloco abre os controles dele: sinal, frequência (batidas ou segundos), botão com ADSR, a entrada do ADSR |
| ligar um movimento num controle | puxar o cabo do jack do alterador até o knob; clique = cabo na mão; `Shift` = vários | **troca**: com o controle em foco, **`L`** abre "quem mexe aqui": os movimentos que já existem e os novos (LFO, ADSR, som, MIDI). No Q, `Enter` segue indo até o alvo (ver pergunta 2) |
| trocar ou tirar o movimento de um knob | puxar o cabo pelo centro do knob até outro knob ou o vazio | **troca**: `L` troca, `Del` solta (como no clicável) |
| a faixa (de quanto a quanto), inverter, sem fim | arrastar as pontas na linha do alterador; os botões ⇅ e ∞ | **troca**: na lente do controle (a linha mostra "de 20 a 45"); na lente do movimento, uma linha por alvo com a faixa, ⇅ e ∞ |
| knob ligado não gira (aviso); pausado (REC ARM) gira | | **mantém**: `X` pausa (como no clicável) |
| frequência: arrastar na vertical; 2 cliques = o padrão; batida/segundo | o knob FREQUÊNCIA | **mantém** na lente do movimento: linha com `−` `=`; a unidade é um seletor |
| cabo de evento (kick, caixa, compasso…) até o LIGA, um seletor, o ▶ do vídeo, um alterador, um knob; escolher o fio + `Delete` tira | o jack quadrado do módulo evento | **troca**: pelo mesmo `L` (a lista tem os eventos do som, com a ação: tocar, próxima, alterna, opção); `Del` solta |
| botão com a forma dentro (aperto, disparar/segurar, sobe/assenta/nível/cai) | clicar no botão e nos knobs dele | **mantém** como no clicável: a letra dada a ele (segurar = aperto) e a lente com a curva |
| MÃO: faders e pads de tocar ao vivo | arrastar o fader, bater no pad | **troca**: um bloco no Q com os faders e os pads como linhas (ver pergunta 3) |
| MIDI learn: clicar no alvo arma; clicar fora desfaz; a tecla `M` pega o que está embaixo do mouse | | **mantém**: `M` no controle em foco ou embaixo do mouse; `Shift+M` sessão; clicar na linha arma |
| a marca do MIDI e a pegada (pegou / esperando) | o desenho no knob | **mantém**: o plugue azul com o rótulo ("F3"); oco = esperando, com a seta (como no clicável) |

## 6. Menus e painéis que não são do canvas (DOM)

| hoje | como | painel novo |
|---|---|---|
| menu do módulo (todos os itens do `MODULES[...].menu`) | botão direito no módulo | **mantém**: direito na caixa; a tecla de menu (ou `Shift+F10`) abre o da etapa em foco |
| menu do controle (movimento, eventos, mistura desta entrada, aprender MIDI, o módulo) | botão direito no knob | **mantém**: direito na linha |
| o painel do módulo escolhido, que segue a caixa (`#insp`, a "tampa") | escolher o módulo | **troca**: a lente (`Z`) |
| prévia de cada módulo | só os que estão na vista, até 6 pedidos ao mesmo tempo, 8 por segundo | **mantém**, agora em toda caixa (até 25 ao vivo): medir os 60 fps do telão já na 1ª entrega |
| PROGRAMA, PRÓXIMA, cenas, GO, blackout, gavetas, equipamento | | **mantém** (não são do canvas) |

## 7. O desenho do canvas

| hoje | painel novo |
|---|---|
| metal, plaquetas, sombra, brilho, os pontos da mesa, o estilo do knob, o caimento dos cabos, a cor do cabo por origem, o destaque ao passar o mouse | **sai**: o visual é o do clicável (plano, terminal). As peles (`SKINS`, `skinContrast`) continuam valendo para as cores |
| a contagem de quadros (`G6.stats`) | **mantém** um medidor para o teste de fps |

## 8. Perguntas antes de cortar

1. **Alteradores, ADSR, evento e MÃO saem do mapa e moram no Q.** É o que o clicável já mostra (o FLASH). Recomendo.
2. **Ligar um movimento num controle:** `L` no controle em foco abre "quem mexe aqui" (recomendo); ou manter o "cabo na mão" (clicar no
   plugue do movimento e depois no controle). A letra `L` hoje pode ser de uma cena: tocar = a função, segurar = a cena (a regra do clicável).
3. **MÃO:** um bloco no Q (recomendo) ou uma faixa fixa embaixo do mapa, sempre à mostra, como uma mesa de fader.
4. **Apagar:** `Shift+Del` na etapa em foco (`Del` sozinho solta o movimento, como no clicável). Recomendo.
5. **Durante a troca:** o mapa novo entra atrás de um botão na barra ("mapa novo"), gravado como o resto (reabrir = como estava), até cobrir
   esta tabela; o canvas de hoje só sai na rodada 5. Recomendo.

## 9. Os testes que dependem do canvas

`tests/dash_gestos.py` tem **143** testes. Todos abrem pelo `v6_open`, que espera o `G6.scene` e chama `G6.fit`: ele e as consultas
`NK`, `CT`, `CTXY`, `CJXY`, `SRC` (achar um nó, um controle, um fio) e `FREE` (um ponto vazio) passam a ler os DADOS e o painel novo.

| destino | quantos | testes |
|---|---|---|
| não usam o canvas | 42 | seguem como estão (cenas, MIDI, LEDs, equipamento, arquivos, abas, desfazer, telão…) |
| usam o canvas só para achar algo | 28 | seguem, com as consultas acima trocadas |
| **portar**: o comportamento fica, muda só onde se clica (a caixa, a linha, a lente) | 33 | contrato_dos_modulos, menu_modulo, menu_nada_sem_caminho, menu_direito, teclas_e_desfazer, teclado, knob_gira, fader_liga, saida_fader_olho, teclas_no_card, seletores, forca_no_fader, uma_fonte_um_arquivo, trocar_fonte, fundo_da_imagem, lista_da_fonte, video_marca_inverter, video_pausa_evento, video_inverter_falha, video_lugar_atual, envelope_de_botao, botao_adsr, adsr_no_fio, frequencia_do_tempo, frequencia_em_hz, inverter_alterador, sem_fim, alterador_faixa, envelope_e2, learn_um_tiro, midi_marca_sempre, canvas_vazio, ir_ate (vira a paleta) |
| **trocar**: o gesto muda (o cabo vira a lente, a paleta, o `Enter` ou o `L`); o teste confere o mesmo resultado nos dados | 24 | puxar_ponta_e_ligar, clique_pega_cabo, out_pega_cabo, in_ate_o_out, fio_escolhe_delete, vazio_abre_menu, mais_fontes_no_mixer, ritmo_humano, fio_recebe_modulo, roda_no_fio, lista_arrasta_pro_card, roda_vazio, ctrl_duplica, sacudir_solta, mascara_vira_no, cabo_de_controle, cabo_clique_clique, knob_jack, oscilador_opacidade, cabo_no_knob_mais_perto, shift_so_onde_parou, evento_cabo, evento_sem_modulo, mao |
| **viram conferência** (o `confere()` do clicável e a medida de fps) | 4 | dentro_do_relevo, fader_ao_lado_da_tela, alvo_24px, desempenho |
| **saem**, com o gesto | 12 | t_v6_jogo (zoom, a cena do jogo), mover, retangulo_grupo, touchpad_rola, borda_rola, barra_zoom, enquadrar_e_nome_longe, cabo_hover_devagar, cabo_cor_fixa (o fio de imagem é branco), knob_jack_peca, alterador_arrasta, popover_seguir (vira a lente) |

Também usam o canvas e mudam junto: `tests/estetica.py`, `tela_foto.py`, `paineis_foto.py`, `v6_foto.py` (fotos), `medir_dash.py` (fps)
e `stress.py` (o macaco clica em alvos do canvas; o `t_escala` mede o fps dele).
Fora do bloco do canvas, o `dash5.html` chama ele em 55 lugares (`G6.scene` 17, `G6.dirty` 10, `G6.swatch` 9…): somem na rodada 5.
