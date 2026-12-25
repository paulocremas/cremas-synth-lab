# Achados da preparação do plano (25/12/2026, commit `8af756f`, notebook)

A tabela é o retrato de antes dos consertos; o que mudou está em [Fase 1](#fase-1-o-que-foi-feito-25122026). Gravidade: **quebra o show** / **atrapalha** / **incomoda**. "Reproduzido" = aconteceu no painel isolado dos testes; "lido" = visto só
no código. Cena de teste = a fixa do `tests/dash_gestos.py` (`v6_open`): câmera → Contornar → Matiz, um mixer, três saídas.

## Bugs reproduzidos (o certo não depende de escolha)

| # | O quê | Gravidade | Como reproduzir | Evidência |
|---|---|---|---|---|
| A1 | **Fio desenhado por cima das caixas** quando um efeito do caminho tem um movimento ligado | atrapalha | cena de teste; `applyPreset` no Matiz (1 movimento) e no Contornar (2) | [foto](fotos/fio-sobre-caixas-1366.png). Sem movimento: 0 fios por dentro. Com 1: A2→M atravessa A3. Com 2: três fios atravessam A2, A3 e o mixer. O roteador sabe (`L.avisos` = "fio A1 → M sem caminho livre") e o painel não mostra |
| A2 | Com a lista de teclas (`?`) aberta, **as teclas agem no mapa por trás**: `Shift+Del` apagou a etapa em foco | atrapalha | `?`, depois `Shift+Del` | 7 módulos → 6 (`Ctrl+Z` volta) |
| A3 | `Esc` **não fecha a gaveta Cenas**, e as setas mudam o foco do mapa atrás dela | incomoda | abrir pelo nome da cena, `→`, `Esc` | o foco andou de caixa; `body.cn-open` continuou |
| A4 | A lista de efeitos mostra **12 de 160** e a roda ou dois dedos **não rolam**: sem digitar, só `↓` item por item | atrapalha | foco num efeito, `Enter`, rolar sobre a lista | a lista não mudou; `pintaOv` só desenha 12 e não há `wheel` nela |
| A5 | Na lista do `L`, a família sai cortada ("novo · Relóg") e frases longas também | incomoda | foco num controle, `L` | [foto](fotos/lista-L-1366.png); 7 textos cortados nas 3 larguras |
| A6 | O **■ do título não liga nem desliga** a etapa. O inventário aprovado (seção 4) diz que esse clique fica | atrapalha | clicar no ■ | nenhum clique trata `.lg`. Com o mouse: escolher a caixa e clicar "0 liga" na faixa de baixo, que some em janela com menos de 720 px de altura |
| A7 | O aviso de saída nova manda ir em "Saída → Saídas no palco", nome que não existe mais | incomoda | `Ctrl+K` › saída nova | `dash5.html:4419`; hoje é Equipamento › Telão › 3 · saídas |
| A8 | `t6_mapa_lente` **falha neste PC**, também sozinho | teste | `.venv/bin/python tests/dash_gestos.py mapa_lente` | o primeiro vídeo do `MEDIA` daqui tem "rebater", que trava a marca. O teste depende da mídia do PC; o painel está certo |

Causa provável do A1 (lida, não provada): o vão entre colunas tem 40 px e o plugue do movimento ocupa 36; não sobra passagem para o fio que pula uma
caixa. Nenhum teste vê: `_F4_CABE` e `_F3_CONFERE` não olham fios, e o `tests/mapa_layout.py` aqui só tem cenas pequenas.

## Fase 1: o que foi feito (25/12/2026)

Cada teste novo falhou no painel de `8af756f` e passa agora. Todos em `tests/dash_gestos.py`, sem o `t6_`; fotos em [fotos/fase1](fotos/fase1).

| # | Conserto | Teste |
|---|---|---|
| A1 | O vão onde um fio vira ao lado de um plugue ganha 12 px de passagem; do 3º fio que chega na coluna em diante, 6 px por fio. **Ele escolheu esta versão, mais larga, pelas fotos.** Sem conserto havia fio sem caminho até sem movimento, com 3 saídas ou mais | `mapa_fio_plugue`; `tests/mapa_layout.py` com movimento em 0, 1, 2 e todos os efeitos de 9 mesas |
| A2 | Com a lista `?` aberta nada age no mapa; GO e blackout seguem | `mapa_teclas_seguras` |
| A3 | `Esc` fecha a gaveta Cenas (um menu aberto fecha antes) e as teclas não vão pro mapa atrás dela | `mapa_gaveta_cenas` |
| A4 | A lista tem todos os itens e rola; o mapa atrás não anda | `mapa_lista_rola` |
| A5 | Lista mais larga (760 px); frase longa quebra a linha | `mapa_lista_sem_corte` (1280, 1366 e 1920) |
| A6 | O ■ do título liga e desliga a etapa (alvo de 28 px de largura); quem tem marca (▒, ↺) mostra a marca e o ■ | `mapa_liga_no_titulo` |
| A7 | O aviso diz "Equipamento › Telão › 3 · saídas" | `mapa_aviso_saida_nova` |
| A8 | O teste tira o "rebater" do vídeo antes de mexer na marca | `mapa_lente` |

Achado novo, **não consertado**: **A9** (incomoda) — o título do menu do direito corta nome de arquivo muito comprido. `menus_sem_corte` falha neste PC por causa
de um vídeo com nome de 80 letras. Já falhava antes da Fase 1.

## Ensaio das 10 tarefas (25/12/2026): achados novos; só o A10 consertado

> **Paulo: leia depois de fazer o [ROTEIRO](ROTEIRO.md).** Aqui aparecem caminhos das tarefas.

Feito pelo Claude numa cópia, com o motor de verdade, som falso (bumbo a 124 BPM), mouse e teclado pelo navegador de teste, 1366×768, MIDI simulado. Não é teste com usuário.
As 10 tarefas chegaram ao fim. Nenhum erro de JS nem invariante quebrada.

| # | O quê | Gravidade | Como reproduzir | Evidência |
|---|---|---|---|---|
| A10 | **O motor trava ao fechar** quando a placa de som está ocupada por outra sessão do computador | quebra o show | outra sessão com som aberta; SIGTERM no motor | 4 de 5 fechamentos passaram de 8 s (um, de 30 s). Pilha: `pygame.quit()` → `Mix_CloseAudio` espera a thread de áudio do SDL. Com `SDL_AUDIODRIVER=dummy`: 3 de 3 em menos de 1 s. O motor não usa o mixer do pygame; quem o abre é o `pygame.init()`. O `grava_ao_fechar` vem **depois** desse ponto: matar o processo preso perde o que ainda não foi pro disco. No mesmo estado, só o `pygame.init()` levou 30 s |
| A11 | Dois fios de fontes diferentes desenhados **na mesma reta**: parecem um só | atrapalha | três fontes, cada uma alimentando duas faixas (34 caixas) | F1→C2 e D1→A2 dividem x = 644, de y 764 a 1113; `L.avisos` = "fio D1 → A2 sem caminho livre". Não passa por cima de caixa. O vão tem 24 px |
| A12 | Ao entrar no PRÉ, a caixa do vídeo e a do 1º efeito mostram a **imagem de outra cena** até o vídeo abrir | atrapalha | passar por uma cena grande, voltar, marcar a próxima (com vídeo), `P` | 3 de 3, por 0,4 a 2 s. Provável: textura nova sem limpar (lido, não provado). Na saída não apareceu, em 4 cortes |
| A13 | A faixa do PRÉ cobre o caminho e os botões lente, quem mexe, zoom e tudo, e corta o nome dos níveis | atrapalha | `P` | faixa de y 54 a 92; botões de 56 a 78; nomes dos níveis começam em 84. As teclas e a faixa de baixo seguem |
| A14 | Fonte com nome comprido **alarga a caixa** (634 px em vez de 184) e empurra a saída para fora da tela | atrapalha | vídeo com nome de 80 letras e três efeitos, 1366 px | `minW` mede o título inteiro. Parente do A9 |
| A15 | Avisos errados: a saída criada já ligada diz "ligue o que vai pra essa tela"; dois avisos citam "cena ▾", nome que não existe mais | incomoda | direito › mandar pra uma saída; GO sem próxima | `dash5.html:4387`, `3844`, `3850` |
| A16 | A dica da mesa sem fonte fica escrita por cima da caixa CENAS | incomoda | apagar a fonte e deixar a saída | foto do ensaio |
| A17 | Na lente do bloco, a frase da 1ª linha sai cortada à direita | incomoda | `Q`, `Z`, 1366 px | "…segue o som/a i" |
| A18 | Corte seco com GO logo depois de marcar a próxima: a saída pisca preto por volta de 0,1 s | incomoda | transição "none", GO até 0,3 s depois de marcar | 2 de 2; com 2,5 s de espera, 0 de 1. A transição padrão não mostra isso |

**A10 consertado em 25/12/2026**, com o OK dele: o motor e o simulador do telão (`src/telao_sim.py`) abrem só a janela (`pygame.display.init()`), sem saída de som. Com a placa ainda ocupada:
abre em 1,1 a 1,4 s e fecha em 0,3 a 0,5 s, 3 de 3. Teste: `tests/fechar_motor.py` ("o SDL nao abriu saida de som"), que falha no código de antes. A janelinha de atualização
(`packaging/updater.py`, `ask`) tem o mesmo `pygame.init()` e **não foi mexida**: vai dentro do executável e só mudaria com um build novo.

Fps: 24 (mediana) com um vídeo e cinco efeitos **sem painel aberto**, 14 com o navegador de teste; 75 °C, carga entre 8 e 15 e a outra sessão aberta. Não vale como medida (Fase 6), mas abaixo do limite o painel
põe a moldura vermelha.

## Questões de design (viram proposta com foto; quem escolhe é ele)

| # | O quê | Gravidade | Evidência |
|---|---|---|---|
| D1 | A barra de valor nas caixas só pega em **8 px de altura** (a linha tem 32). Na lente, 16 | atrapalha | ponto a ponto na linha: 8 de 32 px respondem |
| D2 | Com a paleta aberta, **Espaço e `.` viram texto**: GO e blackout não agem até o `Esc`. MIDI e mouse seguem. Com a lente ou o Equipamento abertos, o `.` age | atrapalha (numa emergência, quebra o show) | reproduzido: no ar não mudou, blackout desligado, busca = " ." |
| D3 | Soltar um MIDI (`Del`) **não volta** com `Ctrl+Z` | atrapalha | lido: o próprio aviso diz (`solta`, `soltaMidi`) |
| D4 | Não existe tecla ou botão MIDI para **ligar e desligar uma etapa** | a ver com ele | os alvos (`regAlvos`) só têm os valores do efeito |
| D5 | Não há vista do mapa inteiro: `H` volta ao começo em 100%, o zoom mínimo é 35% | a ver com cena grande | lido (`vistaInicial`, `ZMIN`) |
| D6 | "● NO AR" e o ■ em cinza com contraste **4,12:1** em 11 px (o mínimo usual é 4,5). O resto do mapa passa | incomoda | `ferramentas/audita.py` |
| D7 | As **10 peles não mudam o mapa nem o cabeçalho**, só o fundo, as gavetas e os menus. Em 4 delas (sóbrio, braun, brinquedo, brutal) a gaveta Cenas tem 5 textos abaixo de 4,5 (o pior, 3,84) | incomoda | idem |
| D8 | Gavetas e menus com canto redondo, sombra e outra fonte, textos de 9,5 px; o mapa é plano e monoespaçado | incomoda | [cenas](fotos/gaveta-cenas-1366.png), [equipamento](fotos/equipamento-1366.png) |
| D9 | Os 8 botões do cabeçalho têm 22 px de altura; no mapa, 38 de 57 alvos têm menos de 24 | incomoda | idem, igual nas 3 larguras |
| D10 | A caixa CENAS fica no fim da coluna SAÍDA: com 3 saídas, já sai cortada em 1366×768 | a ver com ele | [foto](fotos/lente-1366.png) |

## Conferido e descartado
- Funcionaram uma vez na sonda e **só faltam testes**: tecla Menu, `.` do blackout, clique no número do nível, arrastar com o botão do meio, `Shift+Enter`
  até o fim, "pôr a MÃO" pela paleta, mover fonte, mixer e saída (o lugar volta ao recarregar a página).
- Passam hoje neste PC: `tests/gira_motor.py`, o gesto `video_marca_inverter`, e `tests/stress.py --stress estado` nas sementes 20261205, 7 e 20261225.
  O id repetido `k1` não apareceu; três rodadas não provam que sumiu.
- `t6_mapa_arrasta` falhou uma vez com 4 processos juntos e passou sozinho.
- Sobram do canvas: o ramo `t.evm` do `moduleMenu` e o comentário do botão "mapa novo" no alto do `MAPAV`. Há duas listas de teclas, com tamanhos diferentes.

## Medidas de hoje
- Painel, 38 caixas, 1920×1080, sem tela: 60,2 fps parado, 60 com a lente, 11,3 ms para refazer o mapa.
- Motor, 9 caixas: 17 fps, com trechos de 6 a 27. **Não vale como medida**: 75 °C, carga 3,4 e uma sessão de área de trabalho remota aberta.
