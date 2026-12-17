ESTADO: EM ANDAMENTO
FASE ATUAL: etapa 5, Equipamento: inventário e desenho prontos, sem código · PRÓXIMO PASSO: o sim dele, abaixo

## PRÓXIMO PASSO: ele aprovar o desenho do Equipamento; depois, o código
1. Ele abre `design/refatora/equipamento/index.html` (antes × depois, protótipo que clica, 5 perguntas com o padrão ao lado).
2. Com o sim: o código na ordem do fim de `design/refatora/EQUIPAMENTO.md`, um commit por passo (lista à esquerda, Arquivos, Som, Telão, MIDI e
   Teclas, Lugar, Câmera). Esse arquivo também diz o que não pode quebrar (chaves antigas lidas, links que abrem abas, testes).
Enquanto ele não responde: a etapa 6 do `PROMPT_CONTINUA_REFATORA.md` (arquivo com todas as cenas) não depende disto.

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
- 17/12, etapa 5: inventário (`EQUIPAMENTO.md`), protótipo e antes × depois, só desenho

NÃO FEITO: fase 0 (pesquisa), 5–6 (código do Equipamento, docs finais); pedidos de 17/12 no `BACKLOG.md`

ESPERA O USUÁRIO: o sim do desenho do Equipamento · o arquivo de cenas é cópia (padrão) ou o documento do show?

SHOW (18/12, NESTE PC, com o app instalado = `59c6e87`; não haverá notebook; ele ainda não conseguiu ligar no telão):
- Processadora: Grecko, "LED video processor" de 1U (foto de 17/12). Entradas DVI, HDMI1 (a acesa), HDMI2, VGA, USB, SDI. Os números da telinha não dão
  pra ler. No rack há uma caixa com antenas, pelo texto um extensor HDMI sem fio
- A placa tem 1 HDMI (ocupada pelo monitor) e 3 DisplayPort livres: telão + monitor pede adaptador DP → HDMI. A saída nova deve aparecer como `DP-n`
- Abrir com `./show.sh --app --monitor <saída>` ou pelo ícone. **Sem `--app` o `show.sh` abre este branch, com as cenas do repo**
- O app não tem telas em Equipamento › Telão (`SCREENS` vazio): a saída ocupa o quadro inteiro e a processadora é que encaixa no LED
- Protetor, bloqueio e apagar a tela estão ligados no Cinnamon (15 e 30 min); o código do app não os desliga
- Cenas do app: ele as esvaziou de propósito em 17/12. Cópia das cheias em `~/prisma-backup/2026-12-17/`, se um dia quiser

ATRASO (ms, mesma máquina, mediana; início → agora, medidos em sessões diferentes): knob até 90% 195 → 63 · kick 50 → 21 a 30 · grave 62 → 41 a 52 ·
caixa 35 → 31 (média 36 → 28) · chimbal 35 → 24 · golpe 36 → 24 ·
câmera sem ganho (varia de 7 a 19 entre sessões) · trocar de vídeo na cena 11 → ~180, sem preto (custo aceito) · GO com PRÓXIMA 219 → 32
(só nesta sessão; no corte seco havia 186 ms de preto) · CPU dos ffmpeg depois de uma transição 64 → 30%

DECISÕES PELO PADRÃO: `DECISOES.md`, as entradas de 2026-12-16 e 12-17

TESTES: `tudo.sh --lento` verde inteiro em 17/12 (111 de 111 gestos), já com a etapa 4. A etapa 5 não mexeu em código e não rodou a suíte. NÃO rodados: `--stress`, Windows (CI)

ARMADILHAS:
- Equipamento: o alvo MIDI do TAP é registrado no botão de Equipamento › Entrada (`#tp-fix`); mudar de lugar antes de tirar o bloco
- Nada vai pro app, pro `roda-painel` nem pro remoto antes de 19/12. Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. Pra editar enquanto mede, rodar numa `git worktree`
- Nada mais rodando durante a medida: um teste em paralelo somou 3 ms no kick. `MEDIR_VISIVEL=1` abre uma janela na tela
- `ritmo.py` e `native_synth.py` só valem reabrindo o app (na entrega: os dois + `dash_server.py` juntos)
- Espiada dos ataques: mexeu na margem (`ritmo.ESPIA_ATAQUE`) = conferir as repetições com os bateristas do banco, não só o atraso (`MEDIDAS.md`)
- Avisar na entrega: um bumbo conta 1 batida (cena que anda por kick fica 2 a 4 vezes mais lenta) e o BPM vai mudar (antes errava na maioria:
  LFO e envelope ajustados de ouvido com o BPM errado andam noutra velocidade). E mais duas: o TAP mudou de lugar (clique no visor), e com a grade
  ligada e nenhum som a troca leva 1 s (era na hora)
- `Tempo.tem` = "dá pra confiar no relógio"; `conf` sozinha engana no silêncio digital (1 bumbo dava 1,0). Quem decidir algo pela batida usa `tem`
- O banco do tempo mora em `~/.cache/prisma-tempo/` (1,2 GB, refeito por `tests/tempo_banco/banco.py`). Ajustar só com `nota.py`; `--prova` é a
  conferência final
- `medir_tempo.py` nas músicas dele não serve de alvo: três delas ficam no acaso em qualquer versão, e não se sabe o BPM certo da "musica lua"
- GO antes de 0,25 s de PRÓXIMA marcada, ou 2 cliques direto na cena = o vídeo abre na hora, como antes
- O texto do botão GO no `dash5.html` diz que a seguinte vira a próxima; desde 06/12 fica sem PRÓXIMA (a wiki foi corrigida, o dash não)
- vdpau com Ctrl+Alt+F não foi testado
