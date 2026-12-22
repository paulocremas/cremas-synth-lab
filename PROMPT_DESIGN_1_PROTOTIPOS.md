# PROMPT 1/3 — design novo do painel: protótipos para escolher (sem mexer no dash5)

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Leia antes: `CLAUDE.md`, `DECISOES.md` ("O que vale
hoje"), o topo do `dash5.html` (regras de ACABAMENTO e peles `SKINS`) e `design/revisao-design/ARQUITETURA.md`.

**Esta sessão só produz protótipos.** Nada de código no `dash5.html`, no motor ou no `tuning.py`. O resultado é um artefato que o
usuário abre, clica e escolhe. A implementação é o PROMPT 3, depois da escolha dele.

## O que o usuário aprendeu no show (o porquê)
- Não achava O QUE estava ligado EM QUÊ (qual knob preso em qual fader, botão, LFO ou evento do som).
- Os cabos confundiam: fios cruzando e o fluxo difícil de seguir.
- Os alvos eram pequenos e ele clicava errado na pressa e no escuro.
- Tinha medo de mexer no ar, sem certeza do que ia para o telão.
- Não conseguia mexer na PRÓXIMA cena: queria ajustar a seguinte e conferir que os controles e os soft switches funcionavam antes
  do GO, sem tocar na cena no ar.
- Não via se um controle MIDI atribuído já tinha PEGADO o valor (soft takeover = `pegou`/`pegaArma` no dash5) ou se ainda estava
  esperando passar pelo valor.

## O que ele quer (palavras dele, resumidas)
- **Continua MODULAR**: módulos ligados entre si, com cabos ou o equivalente. Mas a POSIÇÃO é AUTOMÁTICA e PADRONIZADA: ninguém
  arrasta caixa para arrumar. Cada módulo é uma "listinha": o nome em cima e, embaixo, uma linha por knob, botão ou porta. Os cortes
  e espaços são bem definidos (grade fixa).
- Ainda dá para ligar fader, knob ou botão (MIDI, alterador, evento) em qualquer controle. Fica CLARO, em cada linha, O QUE está
  fixado ali (fader 3, LFO 1, kick, botão…) e o TIPO de interação (contínuo, gatilho, alterna, gate/ADSR), além do estado da
  pegada (pegou / esperando).
- **A prévia da tela continua** (monitor PROGRAMA no canto, prévia da PRÓXIMA).
- **Substitui** o canvas G6 atual. Por isso os protótipos não precisam reaproveitar a geometria dele.
- **Orientado a teclado**: tudo dá para fazer pelo mouse, mas o caminho principal é o teclado. Há paleta de comandos (Ctrl+K: busca
  qualquer ação ou módulo), setas andam entre os módulos e as linhas, e a tecla de atalho aparece ao lado do rótulo.
- **Modo PRÉ-SELEÇÃO** (MUTE da coluna 8 do AKAI MIDI Mix, ou tecla): o painel passa a mostrar e editar a PRÓXIMA cena, a prévia
  dela aparece no monitor e o telão segue na atual. Esse modo precisa ser INCONFUNDÍVEL e passar confiança para mexer (moldura,
  cor, faixa, o que funcionar). No ar = verde, escolhido = laranja, perigo = vermelho: a cor do modo pré não pode brigar com
  essas.

## Entrega
1. Leia o `guide` do servidor de artefatos (intent `design`) e faça UM artefato com MUITAS variações lado a lado. O usuário pediu
   "muitos designs mostrando bem as variações". Meta: 8–12 variações, agrupadas pelo eixo que muda:
   - **arranjo automático**: colunas por cadeia, linhas de fluxo da esquerda para a direita, grade de trilhas tipo DAW, árvore
     recolhível, ou mesa de mixer…;
   - **forma do módulo-lista**: compacta, larga com valores, com a portinha à esquerda e à direita de cada linha, ou com os
     controles inline;
   - **como mostrar a ligação**: cabo curto só entre módulos vizinhos, etiqueta/chip na linha ("F3", "LFO1", "kick"), ou cor e
     ícone por tipo de interação, com o estado da pegada (pegou / esperando + a seta mostrando para que lado mexer);
   - **modo pré-seleção**: 3 jeitos de deixar claro que se está editando a próxima;
   - **teclado**: foco visível, paleta Ctrl+K e atalhos nas linhas.
2. Use UMA cena de mentira realista em todas (câmera + vídeo → 4–6 efeitos com nomes reais de `shaders/presets/atomos/` → mixer →
   saída; 2 alteradores, 1 botão+ADSR, 3 controles no MIDI, um deles ainda sem pegar). Assim dá para comparar maçã com maçã.
3. Cada variação é clicável o mínimo para sentir: foco por teclado, ligar o modo pré e ver a pegada mudar. Tudo escuro;
   legibilidade de longe; alvos ≥ 24 px; mostre 2–3 das peles (`SKINS`).
4. Embaixo de cada variação: 2 linhas de prós/contras e o custo estimado de implementar (P/M/G). No fim, a SUA recomendação, com
   o porquê, ligada aos aprendizados do show acima.
5. Coloque um jeito de o usuário marcar a escolha e deixar comentário (db do artefato ou comentários). O PROMPT 3 lê isso.

**Pare depois de publicar.** Responda com o link, um resumo de 5 linhas das famílias de variação e a sua recomendação.
