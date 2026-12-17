# PROMPT — continuar a refatoração: ler melhor a música, Equipamento, arquivo de cenas

HANDOFF: HANDOFF_REFATORA.md

Responda em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Leia primeiro, nesta ordem: `HANDOFF_REFATORA.md` (onde parou; em
conflito com este arquivo, ele manda), "Pedidos de 2026-12-17" no `BACKLOG.md`, as entradas de 12-16 e 12-17 no `DECISOES.md`. O pedido
original e o detalhe das fases 4 a 6 estão em `PROMPT_REFATORA_ATRASO_EQUIPAMENTO.md`: abra só a fase que for fazer.

## Limites
- **Show em 18/12/2026. Antes de 19/12 (confira `date`)**: nada de push, release, merge no `roda-painel` ou entrega no app (`dist/prisma`,
  `~/.local/share/prisma`). Vale mais que a memória "sempre atualizar o binário". Depois de 19/12, entregar no app só com tudo verde.
  Push, release e merge são sempre do usuário.
- O PRISMA dele pode estar aberto (porta 8765): não mexer, não matar, não trocar a cena. O motor só roda em cópia (modelo:
  `tests/escurece_motor.py`), nunca com `/dev/video0`.
- Cenas, `tuning.py`, mídia e mapas MIDI dele são sagrados: formato novo lê o velho.
- Uma mudança por commit, medida antes e depois na mesma sessão. Sem ganho no número = reverter e anotar em `design/refatora/MEDIDAS.md`.
- O que os arquivos já decidem, não pergunte: siga o padrão e registre no `DECISOES.md`. Pare só se puder perder trabalho dele.

## O que fazer: uma etapa por sessão, nesta ordem
1. **Conferir a base.** Com a máquina livre, rodar `tests/tudo.sh --lento` inteiro. Falhou: rodar sozinho antes de culpar o código.
2. **Detector de tempo novo.** `tests/medir_tempo.py [músicas]` compara o `ritmo.Tempo` de hoje com o protótipo `Novo` (só no script). Levar a
   ideia pro `Tempo` sem mudar a interface (`pos`, `phase`, `next_boundary`, `tap`, `scale`) e mantendo o relógio sem salto (`_set_bpm`).
   Pronto quando: acerta o BPM nos 4 ritmos sintéticos, de preferência sem dobro/metade; nenhuma música pior que hoje; menos trocas de BPM por
   minuto; `medir_atraso.py som` igual. A referência das músicas é fraca em rock ao vivo e rap: não ajustar o detector só pra ela.
3. **O "1" do compasso** e o dobro/metade do tempo. Depois, **sem confiança no tempo**: o que espera a batida usa o kick (ou age na hora) e a
   tela avisa. Só então tirar o **TAP** da barra (fica no Equipamento e no MIDI, com x2, /2 e "1").
4. **Espiada de caixa, chimbal e golpe** (item 4 do `design/refatora/PLANO.md`). Antes, dar ao `medir_atraso.py` um caminho que os meça.
5. **Equipamento** (fases 4 e 5 do prompt original): inventário e desenho antes do código. Inclui a aba **Arquivos**, que ele achou ruim: 88
   efeitos numa lista só. Mostrar a ele antes × depois.
6. **Arquivo com todas as cenas** (`.prisma`, proposta no `BACKLOG.md`). Falta ele dizer se é cópia ou o documento do show; sem resposta, fazer
   a cópia (salvar / abrir somando ou substituindo, com backup antes).
7. **Mais transições de cena** (`transitions/*.glsl`, hoje 3), com uma escolha que não vire outra lista enorme.
8. **Pesquisa de síntese visual** (fase 0, pulada) e **fechamento** (fase 6: wiki, docs, revisão de uso no notebook).

## Fim de cada sessão
Testes verdes, commit, `HANDOFF_REFATORA.md` atualizado (curto, no mesmo formato) e um resumo de 5 linhas em português dizendo o que foi medido,
o que não foi testado e o que depende dele.
