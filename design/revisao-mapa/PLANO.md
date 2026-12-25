# Plano da revisão do painel novo (25/12/2026)

Base: commit `8af756f`, o mesmo da beta.21 publicada hoje. Este arquivo é o que você aprova. Ao lado: [ACHADOS.md](ACHADOS.md) (o que já apareceu, com reprodução), [MATRIZ.md](MATRIZ.md)
(função × caminho × teste) e [ROTEIRO.md](ROTEIRO.md) (o que você faz no app). Nada do programa foi mudado para escrever isto.

## O que já se sabe
- **O fio passa por cima das caixas** assim que um efeito do caminho ganha um movimento (A1). Você escolheu o mapa pela leitura do fluxo, e é isso que quebra.
- **Com touchpad, três coisas travam:** a lista de efeitos não rola (12 de 160 à vista, A4), a barra de valor só pega em 8 px (D1) e o ■ do título não
  liga nem desliga a etapa (A6).
- **Com a paleta aberta, GO e blackout pelo teclado não agem** até o `Esc` (D2).
- Os caminhos sem teste que experimentei funcionaram. Falta o teste, não o recurso.

## Ordem, e por quê
Primeiro os bugs que já têm prova: são poucos, e atrapalhariam o seu teste. Logo depois, o seu roteiro no app, porque você usou pouco o mapa e o que ele
mostrar decide o resto. Depois os testes que faltam, a análise e o visual. A limpeza vem no fim, quando nada mais depende do código velho.

| fase | o quê | depende de você |
|---|---|---|
| 0 | ponto de partida | arquivo das cenas grandes; rodar, ou liberar, o PC de mesa; decisões 1 a 4 |
| 1 | consertar A1 a A8 | olhar o A1 no app |
| 2 | o seu roteiro | uns 38 minutos |
| 3 | testes para as células vazias da matriz | não |
| 4 | análise das tarefas do show | escolher entre as propostas |
| 5 | visual | escolher entre as fotos |
| 6 | desempenho nos dois PCs | rodar, ou liberar, o PC de mesa |
| 7 | limpeza | aprovar a rodada 6a |
| 8 | fechamento | OK final |

## Fase 0 — ponto de partida
- **Objetivo:** saber o que já falha hoje, nos dois PCs, para não culpar a revisão depois.
- **Passos:** `git fetch`; `pgrep -af "native_synth|dash_gestos|stress.py|tudo.sh"` vazio; guardar o seu `.prisma` fora do git e copiar as cenas para uma
  pasta de teste; rodar a bateria; repetir `tests/mapa_layout.py` com as suas cenas.
- **Comandos:** `tests/tudo.sh`; os gestos em partes, até duas ao mesmo tempo (`GESTOS_SLOT=1 .venv/bin/python tests/dash_gestos.py 1/4`); o resto por
  `tests/tudo.sh --lento`; stress sozinho: `.venv/bin/python tests/stress.py --stress`.
- **Evidência:** `design/revisao-mapa/BASE.md`, com a lista de falhas de cada PC.
- **Pronto quando:** toda falha da base tem nome e causa, ou "instável" com 3 rodadas sozinha; e o `mapa_layout` rodou com ao menos uma cena sua de 30
  caixas ou mais (hoje, neste PC, a maior tem 9 e a trava de fios cruzados não testa nada).

## Fase 1 — os bugs com prova
- **Objetivo:** o seu teste não esbarrar em problema que já conhecemos.
- **Passos:** um por vez, na ordem A1, A4, A6, A2, A3, A5, A7, A8. Primeiro o teste que falha, depois o conserto. No A1, o teste mede **fio por dentro de
  caixa** com 0, 1 e 2 movimentos, na cena fixa e nas suas, e o `tests/mapa_layout.py` ganha casos com plugue.
- **Comandos:** `.venv/bin/python tests/dash_gestos.py mapa` e `.venv/bin/python tests/mapa_layout.py`; fotos com `ferramentas/fotos.py`.
- **Evidência:** a saída de cada teste antes e depois, e foto antes e depois do A1, A5 e A6.
- **Pronto quando:** cada teste novo falhou antes e passa depois; fios por dentro de caixa = 0 em todas as cenas; nenhuma caixa mudou de lugar sem o
  conserto pedir; entregue no app deste PC com o app fechado, conferido com `cmp`.
- **Se o A1 pedir vão maior entre colunas**, o mapa fica mais largo: você vê antes e depois em foto e escolhe.

## Fase 2 — usabilidade com gente: você
- **Objetivo:** ver onde você trava de verdade, antes de gastar trabalho no que não incomoda.
- **Passos:** o [ROTEIRO.md](ROTEIRO.md) no notebook, no escuro, com touchpad e MIDI Mix; três tarefas repetidas no PC de mesa.
- **Evidência:** `design/revisao-mapa/USO.md`: por tarefa, conseguiu ou não, tempo, onde travou, nas suas palavras.
- **Pronto quando:** as 10 tarefas têm resultado, e cada travada virou bug (Fase 3) ou questão de design (Fase 4).
- **Limite:** é uma pessoa, e é quem aprovou o desenho. Não mostra se outro VJ entenderia, nem o erro sob pressão (o roteiro explica).

## Fase 3 — funcionalidade: fechar a matriz
- **Objetivo:** todo caminho que existe tem um teste que faz o gesto e confere o resultado.
- **Passos:** quatro lotes. Um teste novo que falha vira achado e segue a regra dos consertos.
  1. **Teclas e mouse do show:** `.`, tecla Menu, botão GO, refazer, clique no nível, `2` a `4`, `→` entre caixas, botão do meio, botões da faixa de baixo.
  2. **Montar:** `Shift+Enter` até o fim, ações da paleta, "mover" e soltar no fio, mover fonte, mix e saída.
  3. **Itens do menu "só presença" ou sem teste:** virar saída e mistura, espelhar, variações, semear e limpar, entrada B, máscaras, rebater, som do vídeo.
  4. **Guardar e interromper:** o lugar das caixas ao reabrir o motor; duas abas; cena, GO e PRÉ com a caixa na mão; desfazer depois do GO.
- **Comandos:** `GESTOS_SLOT=1 .venv/bin/python tests/dash_gestos.py <palavra>`, até dois ao mesmo tempo com slots diferentes; o que falhar junto roda de novo sozinho.
- **Evidência:** a [MATRIZ.md](MATRIZ.md) preenchida e a saída dos testes novos.
- **Pronto quando:** não sobra "SEM TESTE" nem "só presença" na MATRIZ: cada célula tem o nome de um teste ou o número de um achado.

## Fase 4 — usabilidade por análise
- **Objetivo:** contar gestos e achar as travas que o seu roteiro não pega.

Isto é Claude percorrendo as telas. **Não é teste com usuário** e não será apresentado como se fosse. A contagem abaixo saiu do código (escolher o
efeito digitando conta 1); a fase confere na tela, inclusive só com o touchpad.

| tarefa do show | gestos no melhor caminho | onde olhar |
|---|---|---|
| fonte numa mesa vazia | 3 (`Ctrl+K`, nome, `Enter`) | sem digitar, a lista não rola |
| três efeitos | 9 (`Enter`, nome, `Enter`, três vezes) | só com o mouse não há caminho bom |
| efeito no meio do fio | 1 arrasto, se ele já existe; 3 se é novo | `Enter` troca TODOS os leitores da etapa; o arrasto, só aquele fio |
| movimento no kick | 3, com o controle em foco | "evento kick" e "pulsa" parecem a mesma coisa |
| mapear um fader | 2, com o controle em foco | soltar não tem volta (D3) |
| PRÓXIMA e GO | 2 (clique na cena, Espaço) | a caixa CENAS pode estar fora da vista (D10) |
| editar no PRÉ | 2, mais a edição | fica claro que a SAÍDA segue na outra cena? |
| achar uma caixa em mapa grande | 3 (`Ctrl+K`, nome, `Enter`) | quem não lembra o nome precisa rolar (D5) |
| sair de um problema | 1 (`.`) ou 2 cliques | paleta aberta (D2) |

- **Ordem:** achar e ligar; depois mexer ao vivo; depois ver e se localizar (as três áreas que você marcou).
- **Evidência:** `design/revisao-mapa/TAREFAS.md`, com gestos, travas, o que não dá para descobrir e onde se erra sem volta.
- **Pronto quando:** as 9 tarefas têm contagem na tela, por teclado e só por touchpad; cada trava tem achado; e D1 a D5 e D10 viraram proposta com foto e
  recomendação. As 15 pendências do `HANDOFF_PAINEL.md` só voltam se o roteiro ou a análise sentir falta.

## Fase 5 — visual
- **Objetivo:** ler e acertar os controles no escuro, com touchpad, em qualquer das três larguras.
- **Passos:** auditar contraste, alvos, fonte e texto cortado em 1280, 1366 e 1920, nas 10 peles; fotografar no escuro o que ficar em dúvida.
- **Comandos** (as três larguras juntas, um slot cada; ~20 s a auditoria):
  `GESTOS_SLOT=1 .venv/bin/python design/revisao-mapa/ferramentas/audita.py 1280 720 <saida.json>` e
  `GESTOS_SLOT=1 .venv/bin/python design/revisao-mapa/ferramentas/fotos.py 1280 720 <pasta>` (o `tests/estetica.py` em qualquer largura).
- **Evidência:** a tabela da auditoria em `design/revisao-mapa/VISUAL.md` e as fotos das propostas em `fotos/`.
- **Pronto quando:** nenhum texto cortado; todo texto com contraste de 4,5 ou mais; todo alvo de arrastar ou clicar com 24 px ou mais, ou uma exceção
  aprovada por você; D6 a D9 viraram propostas em foto (na D7, inclui decidir se as peles ainda servem); e o que passou virou teste, já que o de contraste saiu com o canvas.

## Fase 6 — desempenho e escala
- **Objetivo:** ter números confiáveis; os de hoje do motor não são.
- **Passos:** com a máquina sozinha e fria (sem área de trabalho remota, sem outro teste; carga abaixo de 1), medir cena pequena, a sua maior e o show de 150
  caixas, nos dois PCs, três vezes, com temperatura anotada. Uma medida por vez, nunca em paralelo.
- **Comandos:** `.venv/bin/python tests/medir_dash.py --mapa`; `.venv/bin/python tests/medir_previas.py` (com `FAIXAS`, `EFEITOS` e `GERAIS` iguais aos da sua maior
  cena); `.venv/bin/python tests/stress.py --stress escala`.
- **Evidência:** a tabela dos dois PCs em `design/refatora/MEDIDAS.md`.
- **Pronto quando:** a tabela tem as três cenas nos dois PCs, com as três rodadas; o painel faz 55 fps ou mais na sua maior cena; o stress `escala` passa; e as
  prévias do mapa não baixam o telão além da variação entre rodadas. Telão abaixo de 60 por peso do motor é registrado, não consertado aqui.

## Fase 7 — limpeza (só depois do seu OK na 6a)
- **Objetivo:** não sobrar código, teste ou texto do desenho que já saiu.
- **Código:** tirar o "caber" (`NIV`, `NIV2`, `cabe`, `janela`, tiras, `dobItens`, `dobraTags`, modos `mini`, `dob`, `est` e o CSS deles), o ramo `t.evm`, e juntar as duas
  listas de teclas numa só. Tirar ou reescrever os testes que medem o desenho velho.
- **Documentos:** inventário (zoom, arrastar e mover voltaram), `CLAUDE.md` (diz beta.19; a publicada é a beta.21) e a wiki, verbete por verbete contra a tela: `tela`, `cenas`,
  `mao`, `teclas`, `saida`, `abas` e os outros que citarem o painel; depois a página leiga.
- **Evidência:** o diff, a comparação do layout e a lista dos verbetes conferidos, em `design/revisao-mapa/LIMPEZA.md`.
- **Pronto quando:** o layout de todas as cenas sai igual, ponto a ponto, antes e depois; nenhuma função ou classe CSS tirada é citada em outro lugar; e cada verbete citado foi conferido.

## Fase 8 — fechamento
- **Objetivo:** provar que a revisão não quebrou nada.
- **Passos:** `tests/tudo.sh --lento` e o stress à parte; comparar com a BASE; auditoria visual de novo; atualizar `DECISOES.md`, `BACKLOG.md` e o handoff.
- **Evidência:** a BASE com a coluna "depois".
- **Pronto quando:** nenhuma falha nova contra a BASE; todo achado está consertado, recusado por você ou no BACKLOG; o app instalado é igual ao repo.

## Regras dos consertos
- Todo achado: gravidade (**quebra o show** / **atrapalha** / **incomoda**), como reproduzir e evidência (foto, número ou teste).
- Bug com reprodução: primeiro o teste que falha, depois o conserto. Mudança de design: proposta com foto, e espera a sua escolha.
- Decisão fechada não se redesenha: mapa com caixas, sem compressão, lente modal, caixa livre, cabeçalho em colunas, cara de terminal, peles escuras, PRÉ como moldura.

## Segurança
- Motor só numa cópia, com `HOME` e `PRISMA_PORT` próprios, `PRISMA_HIDDEN=1`, `PRISMA_NO_BROWSER=1` e `--screen` (modelo: `tests/escurece_motor.py`).
- A porta 8765 pode ser o seu app aberto: não se mexe nela. O `src/tuning.py` tem mudança sua sem commit: não se toca, não se reverte, não entra em commit.
- Medida e stress rodam sozinhos. Commit, push, tag e release só com o seu pedido.

## Fica de fora
- O desenho interno do Equipamento e do telão: entram só onde encostam no mapa (abrir, fechar, teclas, visual, o telão seguir certo).
- Deixar o motor mais rápido: o gargalo é anterior ao painel e pede um plano próprio.
- Teste com outro VJ: hoje só você testa. É o que mais falta para saber se o mapa se explica sozinho.
- O id repetido `k1` na mescla de duas abas: é do servidor e não apareceu em 3 rodadas hoje. Só entra se voltar na Fase 0 ou na 3.

## O que preciso que você decida
1. **As cenas grandes** (Zander, Garage Fuzz) não estão neste notebook. Você salva um `.prisma` no PC de mesa e copia para cá? **Recomendo sim**: sem ele, as fases 0, 1
   e 6 não testam cena de verdade.
2. **Consertar A1 a A8 antes do seu roteiro?** **Recomendo sim**; senão o teste gasta o seu tempo em problema já conhecido.
3. **Commits:** posso fazer um commit local por fase num branch `revisao-mapa`, sem push? **Recomendo sim**, para dar para voltar atrás por partes.
4. **O roteiro primeiro no notebook?** **Recomendo sim**: é onde estão o touchpad e a tela menor.
5. **Rodada 6a (mapa solto):** aprovada de vez? **Recomendo responder depois do roteiro**; só a Fase 7 espera por isso.
