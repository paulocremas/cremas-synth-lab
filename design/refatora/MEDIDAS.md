# Medidas do atraso e do gasto (refatoração, 2026-12-16)

Máquina de desenvolvimento (RTX 3060, monitor 60 Hz), que é também **o PC do show** (confirmado em 17/12; não haverá notebook). Feito com `tests/medir_atraso.py` (o motor inteiro numa
cópia, câmera e som de mentira). Antes = `59c6e87`, agora = `aa9ce8a`, rodadas alternadas na mesma sessão. ms = mediana (p95).

## Antes × agora (janela escondida, 3 rodadas)
| Caminho | Antes | Agora |
|---|---|---|
| Knob: pedido → 90% do caminho | 195 (201) | **63 (69)** |
| Knob: pedido → 1º quadro que muda | 13,6 (19,1) | 16,9 (22,6) |
| Som: bumbo → reação do kick | 49,6 (77,0) | **34,6 (58,9)** |
| Som: bumbo → reação do grave | 61,8 (90,6) | **54,5 (78,2)** |
| Câmera: quadro no leitor → troca | 6,8 (8,0) | 10,3 (14,4) |
| Trocar de vídeo: pedido → novo | 11,3 (19,0) | 168 (201) |
| Trocar de vídeo: tela preta (pior) | 15,4 | **0** |

- **Knob, 1º quadro, e câmera: sem ganho.** O mesmo código variou de 10 a 18 ms na câmera entre sessões (a fase entre câmera e laço muda a
  cada abertura), então +3 ms está dentro dessa variação; não dá pra chamar de piora nem de melhora.
- **Trocar de vídeo ficou mais lento de propósito**: antes os vídeos da bandeja ficavam abertos gastando CPU. O quadro antigo segura a tela.

## Gasto, com a janela na tela e vsync (2 rodadas; % de UM núcleo)
| Cena | Motor antes | Motor agora | ffmpeg antes | ffmpeg agora |
|---|---|---|---|---|
| Câmera + 2 vídeos 1080p | 121% | **55%** | 119% | **63%** |
| Só a câmera (galeria com 3 vídeos) | 98% | **33%** | 115% | **0,1%** |

60 fps e 0,1–0,2% de quadros perdidos nos dois. Só a câmera: o tremido subiu de 1,2 para 1,6 ms.

## Cada mudança sozinha (contra o commit anterior)
| Commit | Mudança | Efeito |
|---|---|---|
| `f53333a` | uma fonte = um arquivo, sem pool | só a câmera: ffmpeg 116 → 0,1%; troca 11 → 288 ms |
| `bec6e8b` | `parec` 50 → 20 ms | kick 48 → 34 (p95 76 → 56); grave 70 → 52 (p95 101 → 73) |
| `c70d624` | `PARAM_SMOOTH_MS` = tempo até chegar | 90% do knob 196 → 62 |
| `46c9eb5` | painel manda o 1º movimento na hora | até −40 ms no 1º movimento (espera retirada; o teste exige < 8 ms) |
| `f6d1aa1` | vdpau/cuda pelo nome | troca 297 → 160 (p95 750 → 194); AV1 108 → 41% de CPU; motor +5 pontos |
| `aa9ce8a` | `__GL_YIELD=USLEEP` | motor com vsync 118 → 56%; escondido 61 → 49% |

Tentado e revertido (sem ganho): pipe de 1 MB entre ffmpeg e motor; `sys.setswitchinterval(0.001)`.

## Abrir um vídeo 1080p: ms até o 1º quadro · % de CPU
| Modo | AV1 53 fps | h264 24 fps | h264 60 fps |
|---|---|---|---|
| auto (antes) | 87 · 108% | 305 · 42% | 304 · 44% |
| CPU | 88 · 108% | 138 · 49% | 133 · 79% |
| cuda | 267 · 41% | 305 · 42% | 301 · 45% |
| **vdpau (agora)** | 117 · 41% | 155 · 35% | 150 · 38% |

## 2ª sessão de 16/12: som entre os blocos e a PRÓXIMA cena
Cada linha contra o commit anterior, 4 rodadas alternadas, ms = mediana (p95).

| Commit | Mudança | Efeito |
|---|---|---|
| `e4725eb` | espiada do kick | kick 32,7 (57,5) → **25,0 (36,5)**; grave igual |
| `0270b77` | espiada dos níveis | grave 54,5 (77,5) → **45,1 (61,3)**; kick igual |
| `1039987` | PRÓXIMA cena já aberta | GO, pedido → vídeo novo 219,5 (242) → **31,6 (46,9)**; tela preta no corte seco 186 → **0** |

CPU dos ffmpeg no `1039987` (% de UM núcleo, vídeos 1080p h264 de cor lisa: vídeo de verdade gasta mais):

| Momento | Antes | Agora |
|---|---|---|
| só a cena no ar | 27 | 27 |
| com a PRÓXIMA marcada | 30 | 28 |
| 4 s depois de um GO com transição | 64 | **30** |

- **Antes, marcar a PRÓXIMA não abria nada** (a marca não entrava na conferência do `video_thread`) e o vídeo da cena que saiu numa transição
  seguia decodificando até a próxima mexida na mesa.
- A troca de fonte dentro da cena não mudou (180 contra 189, dentro da variação).
- Tremor do nível em 35 s de música, quedas bruscas do agudo logo depois de subir, por segundo: 0,03 antes, 0,86 com a espiada crua, 0,06 na
  versão que ficou.
- Uma rodada dos níveis foi descartada: havia outro teste rodando junto (kick +3 ms sem nada dele ter mudado).

## 17/12: um bumbo = 1 batida (simulação, sem mexer no atraso)
8 ritmos sintéticos × 3 sementes (2.313 bumbos: 4x4, 808, duplos, semicolcheias a 170, 180 BPM, com baixo contínuo):

| | pegos | perdidos | contagens a mais |
|---|---|---|---|
| antes | 2.233 | 80 | 2.493 |
| agora | 2.233 | 80 | **3** |

Em 4 músicas (2 min cada) o contador foi de 207/472/278/62 para 31/161/79/18, sem perder o começo de nenhum grupo e no mesmo instante. No
`audio_thread`, 2.583 blocos × 25 sinais: só o `beats` mudou (232 → 85).

## 17/12: detector de tempo novo (`tests/medir_tempo.py --contra 8f5a3e0`)
| | Antes | Agora |
|---|---|---|
| metrônomos de 72 a 176 BPM com o BPM certo (ou dobro/metade) | 48 de 54 | **53 de 54** |
| ritmos de bumbo, 5 desenhos × 9 andamentos | 8 de 45 | **41 de 45** |
| trocas de BPM por minuto, 6 músicas | 0 a 18 | **0** |
| relógio andando pra trás | nas 6 músicas | **nunca** |
| música nova sem pausa, 5 trocas (125→98, 98→140, 130→127, 140→90, 100→160): firma em | 3 delas não firmam em 42 s; 2 em 3 a 4 s | **7 a 10 s nas 5** |
| 30 s de silêncio ou chiado depois de 125 BPM | passeia de 72 a 173 | **fica em 125** |
| som: kick / grave (ms, 4 rodadas alternadas) | 27,9 / 51,1 | 29,5 / 51,6 (dentro da variação) |

Bumbos na batida ou na meia batida do relógio (o acaso dá ~32%):

| Música | Antes | Agora |
|---|---|---|
| Agria & Paulean | 31% | **74%** |
| amarelinha | 19% | **97%** |
| thaifighter | 39% | **100%** |
| musica lua | 27% | 39% |
| Garage Fuzz ao vivo | 28% | 35% |
| BabyChief ao vivo (rap) | 36% | 41% |

- **As três últimas seguem perto do acaso**: ali o detector não ouve tempo. A confiança delas (0,31 a 0,46) encosta na do chiado puro (0,31 a 0,41).
- Tentado e trocado: a força do ataque linear errava 22% dos metrônomos (o clique cai num ponto diferente de cada bloco). Com `log`, 2%.
- Sobra pra etapa 3: dobro/metade (78 sai 156; 170 sai 85) e contratempo (o funk de 130 sai meia batida deslocado).
- Pra etapa 3: `conf` ≥ 0,42 garante tempo; abaixo não prova que não há (um funk sincopado certo dá 0,37).

## 17/12: o "1" do compasso, dobro/metade e contratempo (`tests/tempo_banco/nota.py --prova`)
Bateristas de verdade (Groove MIDI Dataset) com BPM, batida e "1" conhecidos, tocados por uma bateria simples. 158 levadas de 6 bateristas que
o molde nunca viu, do 20º segundo em diante. "Banda" = a mesma bateria com baixo e um acorde por compasso, feitos por mim.

| | Ontem (`8f5a3e0`) | Detector da etapa 2 (`915cd32`) | Agora |
|---|---|---|---|
| BPM certo, banda / só bateria | 61 / 61% | 67 / 68% | **84 / 71%** |
| BPM nem certo, nem dobro, nem metade | 18 / 19% | 18 / 17% | **3 / 6%** |
| batida certa | 45 / 45% | 59 / 60% | **91 / 79%** |
| no contratempo | 32 / 31% | 11 / 11% | **4 / 10%** |
| o "1" certo (acaso ~15%) | 12 / 14% | 15 / 14% | **78 / 45%** |
| trocas de BPM por minuto | 5,6 / 5,9 | 0,2 / 0,3 | 0,1 / 0,2 |
| mudanças do "1" por minuto | não mudava | não mudava | 0,6 / 1,2 |

- **A confiança passou a dizer a verdade** (bateristas do treino): 0,99+ acerta a batida 95% das vezes; 0,8 a 0,9, 57%; abaixo de 0,6, perto de 20%.
- **Nas 6 músicas dele**: 3 seguem certas (confiança 0,97+). "musica lua", o rock ao vivo e o rap seguem no acaso, com confiança de 0,44 a 0,51; o
  chiado puro dá ~0,4. A "musica lua" caiu de 39% para 27% na meia batida (o BPM foi de 140 pra 93), e não sei qual é o certo.
- Bateria de sintéticos: 54 de 54 metrônomos e 43 de 45 bumbos. Troca de música: 7 a 9 s.
- Custo: 2 ms uma vez por segundo na thread do som, 0,06 ms por bloco no resto. Atraso do som igual (9 rodadas alternadas, 135 bumbos por
  versão): kick 26,7 → 26,2 ms, grave 47,3 → 46,2.
- Limite da prova: som sintético. Falta medir com gravação de verdade anotada (o Ballroom recusou o download: 403).

## 17/12: sem tempo firme, a troca vai no bumbo (`Tempo.tem`)
Tempo firme = confiança ≥ 0,9, até ficar abaixo de 0,6 por 3 contas seguidas. Por quanto do trecho (150 s de cada música) há tempo firme:

| Música | Com tempo firme | Desde | Viradas |
|---|---|---|---|
| Agria & Paulean | 95% | 7 s | 1 |
| thaifighter | 90% | 5 s | 1 |
| amarelinha | 67% | 19 s | 1 |
| Garage Fuzz ao vivo | 8% | 20 s | 2 |
| musica lua, BabyChief ao vivo (rap) | 0% | nunca | 0 |

- Nos 133 ritmos do treino, banda: firme em 96% do tempo, e aí a batida está certa em 92%; sem firmeza, em 13%. Só bateria: 82%, 84% e 41%.
  (Contas feitas antes do mínimo de ataques, que não muda o detector: a nota do banco saiu idêntica.)
- Pausas depois de 25 s de música: a confiança só cai abaixo de 0,6 depois de 11 s de silêncio e de 18 s de chiado ou acorde parado.
- **Achado**: no silêncio digital (som do PC pausado) um bumbo sozinho dava confiança 1,0. Daí o mínimo de 8 ataques (`ATAQUES`).
- De ponta a ponta, grade "no compasso", sem tempo: GO → vídeo novo em 1,02 a 1,04 s sem som, e em ~0,5 s com um bumbo tocado 0,4 s depois do GO.
- GO com a grade desligada 28 → 31 ms, kick 29 → 28, grave 47 → 47 (2 rodadas alternadas; dentro da variação).

## 17/12: linha de base da caixa, do chimbal e do golpe (`medir_atraso.py ataque`, sobre o `7d58355`)
Caminho novo do medidor: três sons sintéticos, um de cada vez, e cada evento acende uma cor; conta do som na captura até o 1º quadro com a cor.
5 rodadas, janela escondida, ms. Um render de outro projeto dele rodou junto em parte do tempo: pra comparar, só rodadas alternadas.

| Evento | Mediana | p95 | Pegos |
|---|---|---|---|
| caixa | 36,0 | 61,0 | 70 de 70 |
| chimbal | 38,0 | 61,3 | 70 de 70 |
| golpe (bumbo + caixa) | 35,8 | 60,1 | 70 de 70 |
| kick, na mesma sessão (já tem espiada) | 26,1 | 41,5 | 75 de 75 |

## 17/12: a espiada da caixa, do chimbal e do golpe (`Ataque.espia`)
Contra o `b9b48ae`, 6 rodadas alternadas, máquina quieta, ms. Os 84 sons de cada evento foram pegos nas duas versões.

| | Mediana | Média | p95 |
|---|---|---|---|
| caixa | 34,9 → **30,7** | 35,7 → 27,7 | 59,3 → 42,1 |
| chimbal | 35,4 → **24,3** | 36,2 → 24,6 | 59,5 → 42,1 |
| golpe | 35,9 → **24,2** | 35,5 → 25,2 | 60,0 → 43,1 |
| kick (não mudou) | 20,9 → 20,8 | 22,8 → 22,4 | 41,2 → 39,8 |
| grave (não mudou) | 41,3 → 46,8 | 44,1 → 44,7 | 61,7 → 60,8 |

A mediana do grave subiu 5 ms, mas a média e o p95 ficaram iguais: variação da medida, o código dele não mudou.

**Conta a mesma pancada duas vezes?** Fora do motor, com os bateristas do banco (pancadas anotadas), 2 versões de cada levada. A margem (o quanto
a mais a espiada exige) foi escolhida em 4 bateristas; a tabela é a conferência nos outros 6. "Repetida" = a pancada mais recente já tinha contado.

| | Repetidas, sem espiada | Margem 1,0 | Margem 1,75 (a escolhida) | Pancadas que o bloco perdia e agora contam |
|---|---|---|---|---|
| caixa | 4.655 | 5.619 | **4.746** (+2%) | +387 (1,3%) |
| chimbal | 7.303 | 7.667 | **7.300** | +505 (0,9%) |
| golpe | 3.506 | 3.781 | **3.505** | +141 (0,2%) |

- O adianto médio nessa simulação é de 7 ms: o som dos bateristas é mais misturado que o do medidor.
- Em 2 min de 4 músicas dele a contagem subiu de 0 a 3,6%. O maior é a caixa da thaifighter: 112 → 116.
- As repetidas que já existiam são a cauda do som passando do refratário; a espiada não as criou nem as tira.
- Tentado e largado: espiar só longe da última batida (150 a 250 ms) cortava o adianto pela metade; exigir mais só perto dela não ganhou da margem única.

## 17/12: o motor sem a análise da imagem que sai (Equipamento, passo 3)
Contra o commit anterior, 3 rodadas alternadas, só a câmera no ar, com a análise ligada no `tuning.py` (o caso dele).

| | Antes | Depois |
|---|---|---|
| CPU do motor, painel aberto (prévia do PROGRAMA) | 34,9% | **31,6%** |
| CPU do motor, painel fechado | 32,2% | **30,4%** |

`tests/quadros.py --contra`: diferença de 0 em todas as cenas.

## 21/12: PRÉ, lista da fonte e o leitor que fecha o pipe antes de matar o ffmpeg
`medir_atraso.py --contra HEAD`, alternando. Câmera = 3 rodadas; GO = 3 medidas de 3 rodadas cada (54 GOs de cada lado).

| | Antes | Depois |
|---|---|---|
| câmera: quadro → flip, mediana / p95 | 28,4 / 58,0 ms | **20,9 / 55,1 ms** |
| câmera: quadros por segundo | 50,6 | 52,2 |
| troca de fonte: pedido → novo, mediana (1 rodada) | 550 ms | **426 ms** |
| troca de fonte: tela preta, pior (1 rodada) | 32 ms | **0** |
| GO: pedido → vídeo novo, mediana (as 3 medidas) | 45,6 · 46,5 · 43,3 ms | 60,8 · 42,8 · 39,9 ms |
| GO: pior (as 3 medidas) | 124 · 182 · 94 ms | **1262** · 195 · 92 ms |
| GO: tela preta | 0 | 0 |

O GO de 1,3 s (e um de 0,5 s) saiu numa medida só e não voltou nas duas seguintes; nada do caminho do GO fora do PRÉ mudou (o PRÉ
só age com a prévia pedida). Fica de olho: se aparecer de novo, ver se o vídeo da PRÓXIMA já estava aberto na hora do GO.

## 22/12: o mapa novo com 25 prévias, no PC de mesa (Ryzen 5 3600 + RTX 3060, frio)
`tests/medir_dash.py --mapa` (Chromium sem tela, 1920×1080, cena de 38 caixas) e `tests/medir_previas.py` (o motor oculto, alternando 4 s sem
prévia, 4 s um pedido por caixa, 4 s o atlas do mapa; a mediana de cada trecho).

| | fps | ms do quadro |
|---|---|---|
| dash: o mapa parado (38 caixas) | **60,2** | refazer o desenho = 22,8 ms |
| dash: com a lente aberta | **60,1** | |
| motor, 37 caixas: sem prévia | 50,0 | 27,6 |
| motor, 37 caixas: 25 prévias, uma por caixa | 50,3 | 27,0 |
| motor, 37 caixas: 25 prévias no atlas | 50,8 | 27,2 |
| motor, 14 caixas: sem prévia | **60,2** | 10,0 |
| motor, 14 caixas: 13 prévias no atlas | **59,9** | 10,0 |

As prévias não custam nada que se meça (atlas e "sem" empatam nas duas cenas). O motor é que não segura 60 com 37 caixas: ~0,7 ms por
caixa, com a GPU a 35% — o custo é de CPU (os passes de cada nó, pelo Python), não da placa. Vem de antes do painel novo; até ~20 caixas
o telão fica nos 60 neste PC.

## 23/12: rodada 5 inteira — o canvas G6 saiu (`tests/medir_dash.py`, antes = `488ccd4`, depois = `bfea73e`)
Máquina parada (carga < 1), Chromium sem tela, mesma cena fixa. Antes = o painel com o G6 (o mapa já existia, ao lado); depois = só o mapa.

| | Antes (`488ccd4`) | Depois (`bfea73e`) |
|---|---|---|
| linhas do `dash5.html` | 12.435 | **9.060** (−27%) |
| abrir até a cena aparecer | 1.834 ms | **1.082 ms** |
| fps parado / com um knob andando | 60,2 / 60,2 | 60 / 60 |
| memória do JS depois de 1 min de uso | 8,1 MB | **6,3 MB** |
| `--mapa` (38 caixas): fps parado / com a lente | 60,2 / 60,1 | 60,1 / 60,1 |
| `--mapa`: refazer o desenho (3 medidas) | 23,1 · 23,4 · 23,3 ms | 28,1 · 26,7 · 29,1 ms |

O refazer +4 ms já estava no `44a1bfb` (26,3 · 28,2 ms), antes da limpeza de hoje: veio da rodada 5 (o mapa rola pros dois lados, as linhas
que a faixa 3 devolveu). Só refaz quando a mesa muda (não a cada quadro); a trava do `t_escala` (150 caixas, ≤ 450 ms) segue com folga: 187 ms.
Stress (`stress.py --stress`): monkey com DOM estável depois de podar as prévias (4.582 → 4.794 nós em 350 gestos; antes 5.501 → 6.233, a
árvore velha presa no PV); `escala` 150 caixas = 60 fps parado, abrir 668 ms; `motor` 59,9 fps no fim, 3 MB a mais em 10 min.
