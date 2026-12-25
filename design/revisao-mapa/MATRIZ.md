# Matriz função × caminho × teste (25/12/2026, commit `8af756f`)

As linhas saem de `dash_data.MODULES`, `MAPAV.TECLAS`, `itensPal` e do inventário. As células saem da leitura do painel e dos testes.

**nome** = teste que FAZ o gesto e confere o resultado (`tests/dash_gestos.py`, sem o `t6_`) · **SEM TESTE** = o caminho existe, ninguém testa (Fase 3)
· **só presença** = o teste vê o item e não usa (Fase 3) · **—** = o caminho não existe. Um "—" só vira trabalho se o roteiro ou a análise mostrar falta.

## Ver e andar
| função | mouse | teclado | paleta | menu | MIDI |
|---|---|---|---|---|---|
| escolher caixa ou controle | menu_modulo | mapa_teclado (`→` entre caixas: SEM TESTE) | mapa_teclado, ir_ate | — | — |
| pular para um nível (1–5) | SEM TESTE | mapa_teclado (1 e 5; 2, 3, 4: SEM TESTE) | — | — | — |
| arrastar a vista | mapa_solto (fundo); botão do meio: SEM TESTE | — | — | — | — |
| zoom | mapa_solto | — | — | — | — |
| vista inicial | — | mapa_solto (`H`) | — | — | — |
| abrir a lente | menu_modulo (2 cliques) | mapa_teclado | SEM TESTE | mapa_menu | — |
| abrir o Q e um bloco | mapa_q_blocos | mapa_teclado, mapa_q_blocos | SEM TESTE | menu_nada_sem_caminho | — |
| paleta · lista de teclas | SEM TESTE (botões) | mapa_teclado | — | — | — |

## Montar
| função | mouse | teclado | paleta | menu | MIDI |
|---|---|---|---|---|---|
| fonte nova · mixer · saída | — | — | mais_fontes_no_mixer, sem_saida_mais_saida | sem_saida_mais_saida ("mandar pra uma saída") | — |
| trocar a fonte | mapa_lente, trocar_fonte | mapa_lente | mapa_teclado | — | lista_da_fonte (▶▶) |
| lista da fonte | — | — | "a próxima": SEM TESTE | lista_da_fonte | lista_da_fonte |
| ligar um efeito depois | botão da faixa de teclas: SEM TESTE | mapa_teclado | SEM TESTE | — | — |
| ligar em paralelo | — | `Shift+Enter`: SEM TESTE | SEM TESTE | — | — |
| pôr no meio de UM fio | mapa_arrasta | — | — | "mover" e soltar no fio: SEM TESTE | — |
| ligar um solto | mapa_menu | SEM TESTE | — | — | — |
| recebe de (efeito e saída) | mapa_lente | mapa_lente | fio_escolhe_delete | — | — |
| entrar no mix · mais uma entrada | mapa_lente (+ entrada) | mapa_lente (+ entrada) | SEM TESTE | mapa_menu (entrar no mix) | — |
| máscara | — | — | mascara_vira_no | mapa_menu | — |
| fora da máscara · juntar máscaras | — | — | — | SEM TESTE | — |
| soltar da corrente | — | — | SEM TESTE | mapa_menu | — |
| duplicar | — | ctrl_duplica, teclado | SEM TESTE | só presença | — |
| apagar | — | mapa_teclado | SEM TESTE | menu_nada_sem_caminho (alterador; etapa: só presença) | — |
| ligar e desligar a etapa | mapa_liga_no_titulo (o ■: efeito e fonte) | mapa_teclado (`0`) | SEM TESTE | "tirar do ar": só presença | — (D4) |
| mover a caixa: efeito | mapa_arrasta | mapa_arrasta | — | mapa_arrasta | — |
| mover a caixa: fonte, mix, saída | SEM TESTE | SEM TESTE | — | SEM TESTE | — |
| lugar automático · arrumar o mapa | — | — | mapa_arrasta | mapa_arrasta | — |
| renomear mix e saída | — | — | — | menu_modulo (saída); mix: SEM TESTE | — |
| virar saída · virar mistura | — | — | — | SEM TESTE · só presença | — |
| no palco · posição e tamanho | — | — | — | só presença | — |
| copiar saída | — | — | — | copiar_saida | — |
| espelhar · variações | — | — | — | só presença | — |
| mistura do efeito | — | — | — | menu_modulo | — |
| entrada B sem cabo | — | — | — | SEM TESTE | — |
| semear, limpar (agora e sozinho em…) | — | — | — | SEM TESTE | — |
| preencher a tela | — | — | — | só presença | — |
| auto-nível | — | — | — | menu_nada_sem_caminho | — |
| rebater · usar o som deste vídeo | — | — | — | SEM TESTE | — |
| 4 consertos de cena antiga | — | — | — | só presença | — |

## Mexer
| função | mouse | teclado | paleta | menu | MIDI |
|---|---|---|---|---|---|
| valor de um controle | knob_gira (lente) | mapa_teclado, fader_liga | — | — | midi_learn_claro |
| escolha (opções) | seletores, teclas_no_card | seletores | — | — | seletores |
| entrada do mix: liga, mistura | mapa_lente | mapa_lente | — | menu_modulo (mistura) | saida_fader_olho (opacidade) |
| vídeo: marca, agulha, ▶ ⏸ ⇄ | mapa_lente, video_lugar_atual | mapa_lente | SEM TESTE | — | video_marca_inverter, video_lugar_atual |
| fundo da imagem | mapa_lente | mapa_lente | SEM TESTE | — | fundo_da_imagem |
| níveis: efeitos e master | grade_um_por_vez | — | — | — | midi_learn_claro |

## Quem mexe
| função | mouse | teclado | paleta | menu | MIDI |
|---|---|---|---|---|---|
| ligar um movimento | botão da faixa: SEM TESTE | mapa_teclado (`L`) | SEM TESTE | menu_modulo | — |
| ligar um evento (kick, caixa…) | — | mapa_l_eventos | — | mapa_menu (abre a lista) | — |
| pausar | — | mapa_teclado (`X`) | SEM TESTE | — | rec_arm_quem_manda |
| soltar o movimento | — | mapa_teclado (`Del`) | SEM TESTE | — | — |
| soltar um MIDI | — | `Del`: SEM TESTE | — | midi_mesmo_botao | — |
| a faixa: andar, abrir, fechar | alterador_faixa | mapa_q_blocos | — | — | rec_arm_quem_manda (o teto) |
| inverter ⇅ · sem fim ∞ | inverter_alterador · sem_fim | — | — | — | — |
| abrir o "sinal" do alterador ou do ADSR | mapa_q_blocos | mapa_q_blocos | — | menu_nada_sem_caminho | — |
| botão (`B`) | envelope_de_botao | mapa_teclado | — | — | botao_adsr |
| MÃO: pôr, tocar, tirar | mao | mapa_q_blocos | "pôr a MÃO": SEM TESTE | — | mao |

## Show
| função | mouse | teclado | paleta | menu | MIDI |
|---|---|---|---|---|---|
| GO | botão: SEM TESTE | mapa_teclado | SEM TESTE | — | bank_escolhe_cena |
| escolher a PRÓXIMA | cenas_lista | — | "→ PRÓXIMA": SEM TESTE | — | bank_escolhe_cena |
| cena pela letra | — | cena_segurar | — | — | rec_arm |
| PRÉ | pre_edita_a_proxima | mapa_teclado, pre_edita_a_proxima | SEM TESTE | — | pre_midi_so_na_proxima |
| blackout | pele_unica | mapa_teclas_seguras (`.`, com a lista `?` aberta) | SEM TESTE | — | pre_midi_so_na_proxima |
| learn: um tiro · sessão | learn_um_tiro · learn_sessao | mapa_teclado · learn_sessao | SEM TESTE | menu_direito | learn_sessao (SOLO) |
| desfazer · refazer | — | teclado · refazer: SEM TESTE | SEM TESTE | — | — |

## Guardar, reabrir e gestos no meio de outra coisa
| situação | coberto por | falta |
|---|---|---|
| reabrir com a caixa no lugar | mapa_arrasta (efeito, recarregando a página) | fonte, mix e saída; reabrir o MOTOR (`tests/reabrir_motor.py` não cita `mp`) |
| duas abas | duas_abas_mesclam (opacidade) | uma aba move a caixa enquanto a outra mexe nela ou a apaga |
| troca de cena no meio do gesto | troca_de_cena_nao_vaza, cena_fica_como_deixei | com a caixa na mão; com a lente, o Q ou a paleta abertos |
| PRÉ no meio do gesto | pre_edita_a_proxima (barra na mão) | entrar, sair e GO com a caixa na mão; mover e soltar no fio dentro do PRÉ |
| desfazer por cena | desfazer_por_cena | desfazer depois do GO vindo do PRÉ |
| larguras | cabecalho_colunas (só o cabeçalho) | mapa, lente, Q e listas em 1280 e 1920 |
