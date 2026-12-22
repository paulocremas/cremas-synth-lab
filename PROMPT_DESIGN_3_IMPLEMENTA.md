# PROMPT 3/3 — implementar o design novo do painel (substitui o canvas G6) + teclado

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. **Só comece depois do PROMPT 1 (protótipos escolhidos)
e do PROMPT 2 (pedidos do show).** Leia antes: `CLAUDE.md`, `DECISOES.md`, `PROMPT_DESIGN_1_PROTOTIPOS.md` (os aprendizados do show
e o que o usuário quer estão lá) e o artefato dos protótipos com a ESCOLHA e os comentários do usuário: https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU.
**Escolhida em 21/12/2026: a fusão 2, "mapa com caixas"** ("ele tem melhor visibilidade do fluxo"). O clicável dela sai do
`PROMPT_DESIGN_1D_CLICAVEL.md` e mora em `design/prototipos-painel/clicavel/`: implemente o que ele aprovar lá, não as fotos da rodada 3.
**Aprovado em 21/12/2026: o clicável** (com os fios limpos) **e a PRÉ = moldura** (borda roxa em volta do que vai mudar; a SAÍDA fica de fora,
porque segue no ar). Comece pelo `clicavel/layout.js`, que já é o layout puro e roda em node, e pelo `confere()` do `clicavel/app.js`, que vira o
teste. O `clicavel/gestos.py` tem os caminhos de teclado do show. O detalhe está no `DECISOES.md`, na entrada "2026-12-21 — o clicável aprovado".

Se a escolha não estiver marcada no artefato, pergunte antes de qualquer código.

## Objetivo
Trocar o canvas G6 (o "jogo" com cabos, posição livre) pelo design escolhido: modular, posição AUTOMÁTICA e padronizada, cada
módulo uma lista, ligações claras (o que está fixado e o tipo de interação, mais o estado da pegada), prévia da tela mantida, modo
pré-seleção inconfundível e orientado a teclado (paleta Ctrl+K, setas entre módulos e linhas, atalhos visíveis), com o mouse
fazendo tudo também.

## Como (rodadas, cada uma entregue e testada)
1. **Inventário antes de cortar**: liste TUDO que o canvas G6 faz hoje (gestos: `plug`/`unplug`/`cableEnd`/`linkMv`/`dupNode`,
   `dropOnWire`, sacudir, roda `openWheel`, marca MIDI `midiAlvos`, learn no canvas, menu do direito…) e os testes de
   `tests/dash_gestos.py` que dependem dele. Cada item vira: mantém (onde mora no design novo), troca (por qual gesto/tecla) ou
   sai (por quê). Mostre a tabela ao usuário e espere o OK antes de apagar qualquer coisa. CLAUDE.md: "trocar de A até B = listar
   antes o que há entre A e B (já sumiram 8 testes assim)".
2. **Layout puro primeiro**: uma função PURA (grafo → posições/linhas), testável sem navegador, no lugar de `hzLayout`. A 2 desenha fios: a função devolve também o caminho de cada fio, e nenhum fio
   passa por cima de texto nem por dentro de caixa (o `confere()` do clicável vira teste). Os dados
   continuam os mesmos (`migrate_graph`, `dash_data.MODULES`, `invariants`); o design novo é casca, não formato novo de cena.
3. **Desenhar** respeitando o ACABAMENTO do topo do dash5 e as peles (`SKINS`, `skinContrast`). Medir o fps real com a cena
   grande (~37 nós), não só o ms. Imagem em toda etapa = até 25 prévias ao vivo (hoje o motor só manda as pedidas): medir os 60 fps
   do telão já na primeira entrega.
4. **Teclado**: foco, navegação, paleta Ctrl+K (ações + módulos + cenas), atalhos nos rótulos. Teste de gestos para cada caminho
   de teclado do show (GO, pré, learn de um tiro, trocar imagem, botão+ADSR).
5. **Cortar o G6** só quando o novo cobrir o inventário, com os testes portados ou trocados com motivo.

Regras de sempre: `tests/tudo.sh --lento` antes de fechar rodada; entrega em `dist/prisma/` **e** na pasta de dados; backup do
`tuning.py` e do `tuning.painel.json` antes de qualquer mudança de formato; decisões em `DECISOES.md`; `CLAUDE.md` atualizado (a
parte do "Dash" muda inteira: reescrever curta); verbetes do `docs/wiki.html` e a página leiga. **Commit só se o usuário pedir.**

## No fim
Responda em pt-BR com fotos antes/depois (`tests/estetica.py`), o fps medido, o que mudou para quem usa, o que saiu e por quê, e
o lembrete de reabrir o app e de fazer o commit.
