# Pesquisa de síntese visual (etapa 8, 17/12/2026)

A pergunta: o que os sintetizadores de vídeo e os programas de VJ fazem que falta no PRISMA? Só entrou aqui o que foi lido na fonte; o que veio de resumo
de busca está marcado com (r). A parte de atraso e a do Equipamento não foram refeitas: já foram medidas (`MEDIDAS.md`) e entregues (`equipamento/`).

## Resposta curta
O vocabulário está coberto: rampa, chave (keyer), colorizador, dobra, realimentação e "uma imagem entorta a outra" já são átomos. Faltam duas coisas que
nenhuma combinação de átomos de hoje consegue fazer: **o tempo virar espaço** (cada ponto da tela mostra um instante diferente) e **a imagem desenhada em
linhas que sobem com o brilho** (Rutt/Etra).

## O que cada um faz, e o que existe aqui
| Referência | O que faz | No PRISMA |
|---|---|---|
| [Sandin Image Processor](https://en.wikipedia.org/wiki/Sandin_Image_Processor) (1971–73) | módulos com uma função cada, ligados por cabo: oscilador, realce de borda, classificador de amplitude (degraus de brilho → cor), gerador de função, codificador de cor | o mesmo desenho. Contornar, Níveis + Paleta, Limiar, Rampa |
| [Rutt/Etra](https://rutt-cadetra.blogspot.com/2017/12/a-rutt-etra-design.html?m=1) | soma o brilho à rampa vertical: a parte clara puxa a linha pra cima, parece relevo 3D; tamanho, profundidade e posição são tensões | **falta** (proposta 1) |
| [LZX Memory Palace](https://modulargrid.net/e/lzx-industries-memory-palace) (r) | memória de quadro com chave: os efeitos agem DENTRO da realimentação, e `delay` segura N quadros no laço (eco) | Feedback com átomos no meio (↻) faz a 1ª parte; o atraso de N quadros **falta** (proposta 2) |
| [Hypno](https://sleepycircuits.gitbook.io/sleepy-circuits/hypno/hypno-manual) (r) | dois osciladores de forma, colorizador, modos de realimentação com ganho positivo e negativo | Listras, Pontos, Rampa, Polar, Feedback. O ganho negativo falta, e é pequeno |
| [Hydra](https://github.com/hydra-synth/hydra-synth/blob/main/src/glsl/glsl-functions.js) | toda transformação tem a versão "modulada": `modulateRotate`, `modulateScale`, `modulateKaleid`, `modulatePixelate`, `modulateHue`… | só o deslocamento (Deslocar) e a máscara; o resto **falta** como regra geral (proposta 3) |
| [MilkDrop](https://www.geisswerks.com/milkdrop/milkdrop_preset_authoring.html) | o quadro anterior volta com zoom, giro, entorte e `decay` (0,98 recomendado); grave, médio e agudo valem 1 = normal, com uma versão instantânea e outra amortecida | Feedback + Rodar; as faixas com teto próprio; a suavização no movimento |
| [TouchDesigner, Time Machine](https://docs.derivative.ca/Time_Machine_TOP) | guarda uma pilha de quadros; uma segunda imagem diz, ponto a ponto, de que instante mostrar (preto = o mais velho, branco = o mais novo) | **falta** (proposta 2) |
| [TouchDesigner, cook](https://docs.derivative.ca/Cook) e [Perform Mode](https://docs.derivative.ca/Perform_Mode) | só calcula o que alguém está puxando; no show, só a janela de saída é desenhada | igual: prévia só enquanto pedida, fonte só aberta se está na cena |
| [Resolume](https://resolume.com/support/en/parameter-animation) | qualquer parâmetro anda por tempo, por batida ou pelo som do próprio clipe | o movimento no knob e os cabos. O som do próprio vídeo como sinal não existe |

## Propostas, da melhor para a mais cara
1. **Átomo "Relevo em linhas" (Rutt/Etra).** Linhas horizontais que sobem com o brilho, na cor da imagem. Knobs: altura, quantas linhas, espessura. É um
   passe só, sem memória. Com a câmera e o bumbo na altura, é o efeito mais reconhecível da lista. Risco: baixo.
2. **Átomo "Tempo" (atraso e slit-scan).** Uma pilha de quadros; knobs: quanto tempo e de onde vem o atraso (a tela toda = eco; de cima para baixo; do centro;
   ou a entrada B). Conta de memória na placa, com 8 bits a 640×360: 0,9 MB por quadro, 60 quadros (1 s a 60 fps) = 55 MB por módulo. Precisa de um tipo novo de memória
   no motor (hoje o `// estado:` guarda 1 quadro). Risco: médio.
3. **"Modulado por imagem" em qualquer knob de geometria e cor.** O cabo de imagem entrar num knob, e o valor mudar ponto a ponto (o `modulate*` do Hydra
   como regra, não como 8 átomos novos). É a ideia mais forte e mexe no contrato dos módulos: pede desenho antes. Risco: alto.

## O que não vale copiar
- Um átomo por combinação (Hydra tem 8 `modulate*`; Resolume, mais de 100 efeitos). A lista daqui já tem 51; a regra da casa é tirar antes de somar.
- Escrever código ou equação no palco (Hydra, MilkDrop): aqui tudo é cabo e knob.
