ESTADO: EM ANDAMENTO
FASE ATUAL: etapa 5 (Equipamento) FEITA em 17/12 · PRÓXIMO PASSO: tirar o resto do multisource, depois a etapa 6 (arquivo com todas as cenas)

## ANTES DA ETAPA 6: terminar de tirar o "multisource" (pedido de 17/12)
A ideia dele: **uma fonte é um arquivo só; quem quer mais fontes liga cada uma num MIXER, antes da cadeia de efeitos.** O motor e o módulo já são assim neste
branch (`f53333a`, 12-16). Falta:
1. Apagar o resto morto no `dash5.html`: `#tray`, o CSS `.tray` e o comentário "Bandeja = fontes FORA do ar" (perto de `paintStage`/`canvasOf`).
2. Procurar outra porta que aceite várias fontes sem mixer e levar pro mixer. A SAÍDA com várias entradas mistura camadas: não mexer sem perguntar a ele.
3. Dizer o caminho na wiki (`docs/wiki.html`, verbetes das fontes e do mixer): fonte + fonte → mixer → efeitos → saída. Conferir se a roda ajuda a fazer isso.
O app instalado (`59c6e87`) ainda TEM a bandeja: ela só some na entrega, depois de 19/12.

## PRÓXIMO PASSO: etapa 6 do `PROMPT_CONTINUA_REFATORA.md` (arquivo `.prisma` com todas as cenas)
1. A proposta está no `BACKLOG.md` ("Um arquivo com todas as cenas"). Sem resposta do usuário = CÓPIA: salvar; abrir somando ou substituindo, com backup antes.
2. Lugar na tela: Equipamento › Arquivos (mais uma ficha do `ARQ_TABS`) ou o menu "cena ▾": decidir pelo padrão e registrar.
3. Nunca levar o que é da máquina: `CAM_NAME`, `SCREENS`, `PIXEL_MAP`, `SILENCIO`, `LUGARES`.
Depois: etapa 7 (mais transições; as peças do painel já rodam qualquer `.glsl`) e 8 (pesquisa e fechamento).

FEITO:
- Fase 1 (medidor + linha de base): `33f01c8`; números em `design/refatora/MEDIDAS.md`
- Pedido extra, uma fonte = um arquivo: `f53333a`
- Fase 2 (plano): `b150b26`
- Fase 3a: som `bec6e8b`, knobs `c70d624`, painel `46c9eb5`, vídeo na placa `f6d1aa1`, espera sem girar `aa9ce8a`
- Fase 3b: espiada do kick `e4725eb`, espiada dos níveis `0270b77`, PRÓXIMA cena já aberta `1039987`
- Pedidos de 17/12: um bumbo = 1 batida `1dcaf89`; MIDI `1d69b22`
- 17/12, etapas 1 e 2: suíte inteira verde no `8f5a3e0`; detector de tempo novo (`ritmo.Tempo`); `show.sh --app`
- 17/12, etapa 3, 1ª metade: o "1", dobro/metade e contratempo (`Tempo.MOLDE`, `tests/tempo_banco/`)
- 17/12, etapa 3, 2ª metade: sem tempo firme a grade vai no bumbo `8509dd7`; o visor apaga `294b2ad`; o TAP saiu da barra `7d58355`
- 17/12, etapa 4: o medidor ganhou o caminho `ataque` (`b9b48ae`); caixa, chimbal e golpe espiados entre os blocos (o commit seguinte)
- `59c6e87` (QUADRO TARDE) está no app instalado; o `roda-painel` não tem
- 17/12, etapa 5: o Equipamento inteiro, commits "equipamento 1/7" a "7/7" (lista com luzes, Arquivos, Som, Telão, MIDI/Teclas/Luzes, Lugar, Câmera) +
  documentação + conserto da prévia velha (abaixo). Escolhas no `DECISOES.md` (última entrada de 12-17)

NÃO FEITO: fase 0 (pesquisa), fase 6 (fechamento); pedidos de 17/12 no `BACKLOG.md`

ESPERA O USUÁRIO: o arquivo de cenas é cópia (padrão) ou o documento do show?

SHOW (18/12, NESTE PC, com o app instalado = `59c6e87`; não haverá notebook; ele ainda não conseguiu ligar no telão):
- Processadora: Grecko, "LED video processor" de 1U (foto de 17/12). Entradas DVI, HDMI1 (a acesa), HDMI2, VGA, USB, SDI. Os números da telinha não dão
  pra ler. No rack há uma caixa com antenas, pelo texto um extensor HDMI sem fio
- A placa tem 1 HDMI (ocupada pelo monitor) e 3 DisplayPort livres: telão + monitor pede adaptador DP → HDMI. A saída nova deve aparecer como `DP-n`
- Abrir com `./show.sh --app --monitor <saída>` ou pelo ícone. **Sem `--app` o `show.sh` abre este branch, com as cenas do repo**
- (O app do show tem o Equipamento ANTIGO, de 6 abas.) O app não tem telas em Equipamento › Telão (`SCREENS` vazio): a saída ocupa o quadro inteiro e a processadora é que encaixa no LED
- Protetor, bloqueio e apagar a tela estão ligados no Cinnamon (15 e 30 min); o código do app não os desliga
- Cenas do app: ele as esvaziou de propósito em 17/12. Cópia das cheias em `~/prisma-backup/2026-12-17/`, se um dia quiser

ATRASO (ms, mesma máquina, mediana; início → agora, medidos em sessões diferentes): knob até 90% 195 → 63 · kick 50 → 21 a 30 · grave 62 → 41 a 52 ·
caixa 35 → 31 (média 36 → 28) · chimbal 35 → 24 · golpe 36 → 24 ·
câmera sem ganho (varia de 7 a 19 entre sessões) · trocar de vídeo na cena 11 → ~180, sem preto (custo aceito) · GO com PRÓXIMA 219 → 32
(só nesta sessão; no corte seco havia 186 ms de preto) · CPU dos ffmpeg depois de uma transição 64 → 30%

DECISÕES PELO PADRÃO: `DECISOES.md`, as entradas de 2026-12-16 e 12-17

TESTES: em 17/12, no `b18a92e`: gestos 117 de 117; self-checks, `leitor`, `quadros` (igual pixel a pixel ao de antes do Equipamento), `escurece`, `fechar`,
`video` e stress rápido, verdes
NÃO testado: o Equipamento com telão, MIDI Mix e câmera de verdade; Windows (CI); `--stress`. As fotos e os testes usam monitores e controlador de mentira

NA ENTREGA (depois de 19/12): ele está montando cenas no app instalado. Antes de trocar o código: copiar `~/.local/share/prisma/src/tuning.py` e a mídia
pra `~/prisma-backup/<data>/`, abrir as cenas DELE na versão nova numa cópia (nunca testado com elas) e conferir quais tinham bandeja: fica só o vídeo
que tocava, então dizer a ele quais são antes.

ARMADILHAS:
- Prévia da saída: o motor só lê a tela enquanto alguém pede. O 1º `/frame?which=out` depois de uma pausa vem vazio (204) e o de verdade chega em ~0,15 s;
  antes vinham 2 quadros velhos (o `escurece_motor.py` acusou como anti-estrobo quebrado; o filtro estava certo)
- Duas suítes ao mesmo tempo: portas 8799/9333 são fixas no `dash_gestos.py`; numa `git worktree` trocar as duas e copiar a `media/` (fora do git)
- Nada vai pro app, pro `roda-painel` nem pro remoto antes de 19/12. Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. Pra editar enquanto mede, rodar numa `git worktree`
- Nada mais rodando durante a medida: um teste em paralelo somou 3 ms no kick. `MEDIR_VISIVEL=1` abre uma janela na tela
- `ritmo.py` e `native_synth.py` só valem reabrindo o app (na entrega: os dois + `dash_server.py` juntos)
- Espiada dos ataques: mexeu na margem (`ritmo.ESPIA_ATAQUE`) = conferir as repetições com os bateristas do banco, não só o atraso (`MEDIDAS.md`)
- Avisar na entrega: o Equipamento mudou inteiro (`dash5.html`, `dash_server.py`, `native_synth.py` e `plat.py` juntos, reabrindo o app); um bumbo conta 1 batida (cena que anda por kick fica 2 a 4 vezes mais lenta) e o BPM vai mudar (antes errava na maioria:
  LFO e envelope ajustados de ouvido com o BPM errado andam noutra velocidade). E mais duas: o TAP mudou de lugar (clique no visor), e com a grade
  ligada e nenhum som a troca leva 1 s (era na hora)
- `Tempo.tem` = "dá pra confiar no relógio"; `conf` sozinha engana no silêncio digital (1 bumbo dava 1,0). Quem decidir algo pela batida usa `tem`
- O banco do tempo mora em `~/.cache/prisma-tempo/` (1,2 GB, refeito por `tests/tempo_banco/banco.py`). Ajustar só com `nota.py`; `--prova` é a
  conferência final
- `medir_tempo.py` nas músicas dele não serve de alvo: três delas ficam no acaso em qualquer versão, e não se sabe o BPM certo da "musica lua"
- GO antes de 0,25 s de PRÓXIMA marcada, ou 2 cliques direto na cena = o vídeo abre na hora, como antes
- O texto do botão GO no `dash5.html` diz que a seguinte vira a próxima; desde 06/12 fica sem PRÓXIMA (a wiki foi corrigida, o dash não)
- vdpau com Ctrl+Alt+F não foi testado
