# Ponto de partida (Fase 0, 25/12/2026)

O que já falhava **antes** de qualquer conserto, no commit `8af756f`. Medido numa cópia congelada do repo, no notebook `karma-nb`. Máquina em uso: outra sessão gráfica
aberta por área de trabalho remota, carga entre 4 e 5,5 antes e entre os testes. Por isso os números de tempo daqui não servem como medida de desempenho (isso é a Fase 6).

## Resultado

| bateria | passou | falhou |
|---|---|---|
| self-checks rápidos (11) | 11 | 0 |
| `tests/stress.py` rápido, `tests/leitor.py` | 2 | 0 |
| gestos do painel, em 4 partes, duas por vez (149) | 147 | 2 |
| `arquivos_pecas` com WebGL | 1 | 0 |
| motor (15 testes, contando o `native_synth --selfcheck` e o `quadros`) | 12 | 3 |
| stress longo, sozinho (64 medidas, 851 s) | 63 | 1 |

## Cada falha, com a causa

| teste | o que dá | rodadas sozinho | causa |
|---|---|---|---|
| gesto `mapa_lente` | a marca do vídeo não anda | falha sempre | **o teste**: o 1º vídeo deste PC tem "rebater", que trava a marca. É o A8, consertado na Fase 1 |
| gesto `menus_sem_corte` | 2 textos cortados | falhou nas 2 baterias (base e painel novo) | a mídia deste PC: o nome de 80 letras de um vídeo não cabe no título do menu. Achado novo, **A9** |
| `gira_motor` | 1,1 volta em vez de 1,3 ou mais | 0 de 5 | **o teste**: a velocidade está certa (0,25 volta/s), mas aqui a 1ª imagem demora 1,6 s e sobram 4,4 s de medida, não 6. Horas antes passou neste PC |
| `video_motor` | o salto para 4,5 s chega um pouco adiantado | 3 de 3 passam | instável: falhou uma vez, na sequência da bateria |
| `transicoes` | `estilhaco.glsl` leva 4,6 a 6,4 ms por quadro (limite 2) | 0 de 2 | acima do limite em todas as rodadas; provável: a placa do notebook. Falta comparar com o PC de mesa. Outras 5 passaram do limite só na 1ª rodada |
| stress `monkey`, semente 20261205 | "cena no ar por um arrasto" | falha sempre com esta semente; passa com 7 e 20261225 | **o teste**: o gesto 181 é um tremido de menos de 8 px em cima do botão GO, ou seja, um clique no GO. O painel fez o certo |

Não apareceram: o id repetido `k1` das duas abas (o `estado` passou com 129 casos) e a falha antiga do `transicoes_motor`.

## Pendente

- **As cenas grandes (Zander, Garage Fuzz).** O caminho do `.prisma` veio sem preencher no pedido, e não há nenhum `.prisma` neste notebook. Sem ele ficaram **sem testar**:
  o `mapa_layout` com uma cena sua de 30 caixas ou mais (a maior aqui tem 9), o A1 nessas cenas e a trava de fios cruzados (`CRUZA_REAIS`, 116; aqui dá 0 porque as
  cenas são pequenas). No lugar delas, a Fase 1 usou as mesas do clicável, uma mesa de 5 efeitos por faixa e a de 150 caixas do stress.
- **A base no PC de mesa.** Não rodada. É ela que diz se `estilhaco` e `gira_motor` são só deste notebook.

## Como repetir
`GESTOS_SLOT` não é preciso com `1/4` a `4/4`: cada parte tem a porta dela. O resto é um por vez: `tests/tudo.sh --lento` e `.venv/bin/python tests/stress.py --stress`.
