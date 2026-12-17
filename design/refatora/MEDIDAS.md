# Medidas do atraso e do gasto (refatoração, 2026-12-16)

Máquina de desenvolvimento (RTX 3060, monitor 60 Hz), **não o notebook do show**. Feito com `tests/medir_atraso.py` (o motor inteiro numa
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
