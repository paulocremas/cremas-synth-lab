ESTADO: EM ANDAMENTO
FASE ATUAL: ler melhor a música (o detector está pronto) · PRÓXIMO PASSO: a 2ª metade da etapa 3, abaixo

## PRÓXIMO PASSO, em 3 commits
1. **Sem tempo, o que espera a batida não espera o relógio.** Hoje `next_boundary` é chamado em 2 lugares do `native_synth.py` (a GRADE, `g['at']`, e a
   troca de cena, `pend['at']`) e obedece a um relógio que pode estar chutando. Criar no `ritmo.Tempo` um "tem tempo" com folga (entra em
   `conf` ≥ 0,9, sai abaixo de 0,6, TAP/manual = sempre tem) que **aguente uma pausa curta** (no silêncio a `conf` cai, mas o relógio segue certo).
   Sem tempo: "na batida" = o próximo kick (`state['beats']` subiu) e, se não vier em ~1 s, na hora; "no compasso"/"na frase" = idem. Shift segue
   "na hora". Teste no `native --selfcheck` + `medir_atraso.py go`.
2. **A tela avisa.** `renderTempo` (`dash5.html`) já recebe `t.conf`; falta mandar o "tem tempo" no `state['tempo']` e, sem ele, apagar o BPM e os
   pontos da batida (`#m-bpm`, `#m-dots`) com uma dica curta. Legível de longe, sem texto novo na barra.
3. **TAP sai da barra** (`#tap`, linhas ~103, ~1442, ~6160): vai pro `tempoPop()` (clique no visor da música, onde já estão ×2, ÷2 e "1") e pro
   Equipamento. O `reg('tap', …)` fica, senão o mapa MIDI dele quebra; a marca no canvas usa `el`. Conferir `docs/index.html` (a lista numerada da
   tela cita o TAP), a wiki e os gestos `t6_midi_*`.
Depois disso: etapa 4 do `PROMPT_CONTINUA_REFATORA.md`.

FEITO:
- Fase 1 (medidor + linha de base): `33f01c8`; números em `design/refatora/MEDIDAS.md`
- Pedido extra, uma fonte = um arquivo: `f53333a`
- Fase 2 (plano): `b150b26`
- Fase 3a: som `bec6e8b`, knobs `c70d624`, painel `46c9eb5`, vídeo na placa `f6d1aa1`, espera sem girar `aa9ce8a`
- Fase 3b: espiada do kick `e4725eb`, espiada dos níveis `0270b77`, PRÓXIMA cena já aberta `1039987`
- Pedidos de 17/12: um bumbo = 1 batida `1dcaf89`; MIDI `1d69b22`
- 17/12, etapas 1 e 2: suíte inteira verde no `8f5a3e0`; detector de tempo novo (`ritmo.Tempo`); `show.sh --app`
- 17/12, etapa 3, 1ª metade: o "1", dobro/metade e contratempo (`Tempo.MOLDE`, `tests/tempo_banco/`)
- `59c6e87` (QUADRO TARDE) está no app instalado; o `roda-painel` não tem

NÃO FEITO: fase 0 (pesquisa), 4–6 (Equipamento, docs finais); pedidos de 17/12 no `BACKLOG.md`

ESPERA O USUÁRIO: o arquivo de cenas é cópia (padrão) ou o documento do show?

SHOW (18/12, NESTE PC, com o app instalado = `59c6e87`; não haverá notebook; ele ainda não conseguiu ligar no telão):
- Processadora: Grecko, "LED video processor" de 1U (foto de 17/12). Entradas DVI, HDMI1 (a acesa), HDMI2, VGA, USB, SDI. Os números da telinha não dão
  pra ler. No rack há uma caixa com antenas, pelo texto um extensor HDMI sem fio
- A placa tem 1 HDMI (ocupada pelo monitor) e 3 DisplayPort livres: telão + monitor pede adaptador DP → HDMI. A saída nova deve aparecer como `DP-n`
- Abrir com `./show.sh --app --monitor <saída>` ou pelo ícone. **Sem `--app` o `show.sh` abre este branch, com as cenas do repo**
- O app não tem telas em Equipamento › Telão (`SCREENS` vazio): a saída ocupa o quadro inteiro e a processadora é que encaixa no LED
- Protetor, bloqueio e apagar a tela estão ligados no Cinnamon (15 e 30 min); o código do app não os desliga
- Cenas do app: ele as esvaziou de propósito em 17/12. Cópia das cheias em `~/prisma-backup/2026-12-17/`, se um dia quiser

ATRASO (ms, mesma máquina, mediana; início → agora, medidos em sessões diferentes): knob até 90% 195 → 63 · kick 50 → 25 a 30 · grave 62 → 45 a 52 ·
câmera sem ganho (varia de 7 a 19 entre sessões) · trocar de vídeo na cena 11 → ~180, sem preto (custo aceito) · GO com PRÓXIMA 219 → 32
(só nesta sessão; no corte seco havia 186 ms de preto) · CPU dos ffmpeg depois de uma transição 64 → 30%

DECISÕES PELO PADRÃO: `DECISOES.md`, as entradas de 2026-12-16 e 12-17

TESTES: `tudo.sh --lento` verde inteiro em 17/12 (109 de 109 gestos), antes e depois de cada mudança do detector. NÃO rodados: `--stress`, Windows (CI)

ARMADILHAS:
- Nada vai pro app, pro `roda-painel` nem pro remoto antes de 19/12. Branch `refatora-atraso`, sem push
- `medir_atraso.py` copia `src/` a cada rodada: não editar durante a medida. Pra editar enquanto mede, rodar numa `git worktree`
- Nada mais rodando durante a medida: um teste em paralelo somou 3 ms no kick. `MEDIR_VISIVEL=1` abre uma janela na tela
- `ritmo.py` e `native_synth.py` só valem reabrindo o app (na entrega: os dois + `dash_server.py` juntos)
- Avisar na entrega: um bumbo conta 1 batida (cena que anda por kick fica 2 a 4 vezes mais lenta) e o BPM vai mudar (antes errava na maioria:
  LFO e envelope ajustados de ouvido com o BPM errado andam noutra velocidade)
- O banco do tempo mora em `~/.cache/prisma-tempo/` (1,2 GB, refeito por `tests/tempo_banco/banco.py`). Ajustar só com `nota.py`; `--prova` é a
  conferência final
- `medir_tempo.py` nas músicas dele não serve de alvo: três delas ficam no acaso em qualquer versão, e não se sabe o BPM certo da "musica lua"
- GO antes de 0,25 s de PRÓXIMA marcada, ou 2 cliques direto na cena = o vídeo abre na hora, como antes
- O texto do botão GO no `dash5.html` diz que a seguinte vira a próxima; desde 06/12 fica sem PRÓXIMA (a wiki foi corrigida, o dash não)
- vdpau com Ctrl+Alt+F não foi testado
