# Plano do atraso (fase 2, 2026-12-16)

Medido nesta máquina (RTX 3060), **não no notebook do show**: `tests/medir_atraso.py --vezes 4` sobre o `18f6d39`, janela escondida.
ms = mediana (p95). "Simulado" = fora do motor, com o mesmo detector. "Conta" = deduzido, não medido.

## O que sobra em cada caminho

### Knob: 62,9 (69,3) até 90% do caminho
| Parte | ms | De onde vem |
|---|---|---|
| pedido → 1º quadro que muda | 16,0 (23,3) | HTTP, espera do próximo quadro (0 a 16,7) e o desenho |
| 1º quadro → 90% | 47 (conta: 62,9 − 16,0) | `_smooth`, `PARAM_SMOOTH_MS = 80` |

### Som: kick 31,8 (57,4) · grave 57,5 (80,7)
| Parte | ms | De onde vem |
|---|---|---|
| ataque → bloco que detecta | 17 em média, até 43 (simulado) | o som chega em pedaços de ~941 amostras e o bloco só fecha com 1024: quase sempre espera a chegada seguinte |
| detecção → quadro na tela | ~18 em média (conta: média 35,2 − 17) | espera do próximo quadro e o desenho |
| só no grave: subir até aparecer | ~26 (conta: 57,5 − 31,8) | ataque da suavização (`BAND_ATTACK`) e a FFT longa de 93 ms (`GraveLongo`) |

O medidor começa a contar quando o som **chega** na captura. Antes disso há o bloco do PipeWire (1024 a 48 kHz = 21 ms; em média ~11 de
espera, conta). Ele não aparece nos números, e o mínimo configurado nesta máquina já é 1024.

### Câmera: 19,2 (23,5) do quadro no leitor até a troca
Varia de 7 a 19 ms entre sessões com o mesmo código: é a fase entre a câmera e o laço, que muda a cada abertura. Fora do medidor: o atraso da
própria câmera e do USB (`PRISMA_LAT`, com a câmera vendo a tela).

### Trocar de vídeo: 176 (213), sem preto
| Parte | ms | De onde vem |
|---|---|---|
| abrir o ffmpeg até o 1º quadro | ~155 (medido em 1080p h264, `MEDIDAS.md`) | processo, sonda do arquivo, decodificador da placa |
| resto | ~20 (conta) | o laço que vê a troca (até 20 ms) e o quadro |

**Troca de CENA (GO):** marcar a PRÓXIMA devia abrir os vídeos dela, mas pelo código isso nunca acontece: a marca não entra na assinatura que o
`video_thread` confere. Pelo mesmo motivo, o vídeo da cena que saiu numa transição segue decodificando. Medir antes de mexer (caminho `go`).

### Fora do medidor, em todo caminho
O vsync, o compositor e o telão. Só a prova física (`PRISMA_LAT`) mostra.

## Mudanças, por ganho ÷ risco
**1, 2 e 3 feitas em 16/12** (`e4725eb`, `0270b77`, `1039987`), **a 4 em 17/12**; resultado em `MEDIDAS.md`. Da 5 em diante, nada começado.

| # | Mudança | Ganho esperado | Risco | Como provar |
|---|---|---|---|---|
| 1 | **Espiada do kick**: entre dois blocos, olhar a janela que termina na amostra mais nova, com o estado congelado. Os blocos de 1024 ficam iguais, então o BPM não muda | −11 no kick (simulado) | baixo | `medir_atraso som`; blocos iguais bit a bit em música real |
| 2 | **Espiada dos níveis** (grave, volume, faixas): só adianta a subida | ~−10 no grave | baixo | idem |
| 3 | **PRÓXIMA cena já aberta**, parada no 1º quadro | GO de ~170 para ~20, com ~0% de CPU na espera | médio: mexe em quem abre e fecha vídeo | caminho `go`; `leitor.py` |
| 4 | Espiada dos ataques (caixa, chimbal, golpe) | ~−11 | médio: limiar por fluxo, mais fácil de errar | `medir_atraso ataque` (linha de base: 36 a 38) |
| 5 | `PARAM_SMOOTH_MS` 80 → 40 | ~−23 no knob (conta) | gosto: knob MIDI (128 passos) pode mostrar degrau | ver na tela com o usuário |
| 6 | Compositor fora do caminho em tela cheia | ~1 quadro (BACKLOG) | baixo, mas é configuração do notebook | `PRISMA_LAT` no telão |
| 7 | Laço acompanhar a fase da câmera | até ~8 (conta) | alto: mexe no ritmo dos 60 fps | só se a prova física pedir |

Não entram: **bloco menor** para tudo (256 ou 512). Na simulação, 512, 256 e 128 contaram o mesmo bumbo mais vezes, e toda constante
por bloco (BPM, seção, decaimentos) teria de mudar. A refatoração do `main()` (BACKLOG) não reduz atraso: fica depois.
