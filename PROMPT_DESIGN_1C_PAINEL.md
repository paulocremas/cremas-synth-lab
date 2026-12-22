# PROMPT 1C: painel novo, 3ª rodada — juntar A + C, com lente, trilho e ADSR

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Vem depois do 1B (rodadas 1 e 2, já feitas) e antes do
PROMPT 3 (implementar).

**Esta sessão só pesquisa e desenha.** Não mexa no `dash5.html`, no motor nem no `tuning.py`. Outra sessão pode estar fazendo o PROMPT 2
na mesma pasta: não toque nos arquivos modificados que não são seus. Commit só se o usuário pedir.

## Leia antes
1. `CLAUDE.md` e `DECISOES.md` ("O que vale hoje" e a parte **Movimento**).
2. Os rascunhos da rodada 2: `design/prototipos-painel/` (`A.png` a `E.png`; o código é o `index.html`). No link:
   <https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU>. Leia também os comentários do artefato.
3. `design/revisao-design/PESQUISA.md` (já cobre VCV, TouchDesigner, Resolume, Bitwig, Ableton, QLab: não refaça) e
   `design/revisao-design/INVENTARIO.md`.
4. `PROMPT_DESIGN_1_PROTOTIPOS.md`, só a seção "O que o usuário aprendeu no show".

## O que o usuário disse da rodada 2 (21/12/2026)
| Versão | O que ele disse | O que isso pede |
|---|---|---|
| **A** tmux em níveis | gosta da simplicidade e de como é direto | é a BASE: grade fixa, caixas de linha fina, imagem em cima, controles embaixo |
| **B** tmux com lente | "como uma função é bem legal" | a lente é uma FUNÇÃO (tecla Z), não uma tela à parte |
| **C** patchbay em níveis | gosta; esclarece bem onde as coisas se mixam | o caminho da imagem e o ponto da mistura têm que ficar visíveis como na C |
| **D** patchbay + lente | interessante como zoom da C, mas perde muita informação | o zoom NÃO pode esconder valores nem quem mexe nas outras etapas |
| **E** trilho de quem mexe | legal, mas ocupa muito espaço | o trilho é uma EXPANSÃO: abre quando chamado, fecha e devolve o espaço |

Já recusados, não voltar: linha de comando, tracker, fita de filme, matriz de pinos, cartões arredondados, colunas descendo, PRÓXIMA fixa
na tela.

## O que continua valendo
- Cara de terminal: monoespaçada, flat, linha fina, sem sombra, degradê ou canto redondo.
- A imagem de cada etapa sempre à vista. O fluxo vai sempre da esquerda para a direita. A posição é automática.
- **Níveis com nome:** 1 FONTE → 2 EFEITOS DA FAIXA → 3 MIX → 4 EFEITOS GERAIS → 5 SAÍDA. O mix diz quem fica em cima.
- **Cor = quem mexe:** MIDI azul, alterador amarelo, som rosa, tecla ciano, só a mão cinza, com o nome escrito junto (a cor nunca fica
  sozinha). Estados: no ar = verde, foco = laranja, perigo = vermelho, PRÓXIMA = roxo. Atenção: o painel de hoje usa cabo azul = imagem,
  âmbar = sinal, verde = evento. Proponha a tabela final de cores e diga o que muda.
- Teclado primeiro (setas, Ctrl+K, tecla escrita ao lado do rótulo) e tudo também pelo mouse. Alvos de pelo menos 24 px, legível de longe
  no escuro.
- Pegada do MIDI: pegou ou esperando, e para que lado mexer.

## Etapa 1: pesquisa (antes de desenhar)
Pesquise a fundo na internet, de preferência em manual e documentação oficial. A pergunta é: **o que o terminal faz melhor que os programas
de VJ, o que eles fazem melhor que o terminal, e o que dá para juntar?**
- **tmux e TUIs** (tmux, Zellij, lazygit, btop, k9s): zoom de um painel e como se volta; como mostram qual painel está ativo e que há um
  zoom ligado; numeração para pular direto; prefixo e modos de tecla; linha de status; como ensinam as teclas na própria tela; o que fazem
  quando não cabe.
- **VJ** (Resolume, VDMX, MadMapper, Synesthesia, Modul8, TouchDesigner, Smode): como mostram camadas, ordem e modo de mistura; efeito da
  camada × efeito geral; prévia × no ar; onde aparece o que está ligado ao áudio ou ao MIDI; do que os usuários reclamam nos fóruns.
- **Modulação e ADSR** (Bitwig, Ableton, Vital, Serum, VCV): como mostram faixa de modulação, valor vivo, vários moduladores no mesmo
  controle e o caminho de volta ("o que este LFO move?"); como desenham e editam um envelope em pouco espaço e só pelo teclado.
- **Mesa de corte de vídeo** (PGM/PVW, como a ATEM): como deixam inconfundível o que está no ar e o que está em preparo.

Entregue em `design/prototipos-painel/PESQUISA_VJ_TMUX.md`: tabela curta com o que faz, a fonte (link) e o que entra no nosso desenho. No
fim, de 5 a 8 princípios. Separe o que leu na fonte do que é conclusão sua. Pegue ideias de interação; não copie o visual de um produto.

## Etapa 2: o que o desenho precisa caber (funções que já existem)
Confira no código antes de desenhar; os nomes estão em `src/dash_data.py` (`MODULES`, `MOV_MODES`, `MOV_PRESETS`, `EVENTS`, `LFO_SHAPES`).
- **BOTÃO com ADSR** (pronto desde 20/12, um módulo só): tecla SEGURAR (sobe, assenta, fica no nível, cai ao soltar) e DISPARAR (a forma
  inteira), com cinco knobs: quanto, sobe, assenta, nível, cai. Também existem o botão gate, sem forma, e o ADSR no fio (`modo:'adsr'` + `ent`).
- **LFO:** formas `sin tri saw sq rnd sh gat passos`, frequência em batidas ou em segundos. `passos` é uma sequência desenhada.
- **Outros modos de movimento:** `disparo` (um evento dispara a forma) e `segue` (acompanha uma faixa do som ou o rastreio de rosto, mão,
  corpo, objeto).
- **Em cada ligação:** faixa mínimo/máximo, mais de um movimento no mesmo knob (`mais`), pausa pelo REC ARM (`pausa`), giro sem fim
  (`gira`). O MESMO movimento pode mandar em vários knobs.
- **Eventos:** kick, caixa, chimbal, golpe, batida, compasso, frase, seções (intro, sobe, drop, pausa). Um evento também pode ser uma ação
  (`acao`), não só um valor.
- **MIDI:** o mesmo controle em vários alvos, atalhos por cena, learn, LEDs, pegada.
- **Fonte:** lista de imagens e vídeos com "próxima" (▶▶) e item atual / total (PROMPT 2, entrando agora: confira o estado no código);
  vídeo tem marca, ▶, ⏸ e inverter. Um evento pode mandar no ▶ e no ▶▶.
- **Etapas:** liga/desliga, opacidade ou força no fader, modo de mistura, máscara, texto e seletor além de knob, geradores sem fonte.
- **Cena, transição, master, PROGRAMA e PRÓXIMA.**

**O ADSR merece desenho próprio.** Mostre os três lugares: (a) resumido na linha do controle; (b) o módulo na grade, com a curva desenhada
em estilo terminal; (c) aberto na lente, com os cinco knobs editáveis e um ponto andando na curva enquanto a tecla está segurada. Sem
degradê: linha e blocos.

**Grafos que não são duas faixas simples.** O modelo de faixas quebra nestes casos; resolva cada um no desenho: uma fonte indo para dois
caminhos; mixer dentro de mixer; mixer com 4 ou mais entradas; átomo que lê a MARCA de outro (`mark_tex`); laço (lê o quadro anterior); duas
saídas; módulo solto sem ligação. Cena grande real para medir: a `default` do `src/tuning.py` (só leitura), com cerca de 28 pilhas. Diga o
que acontece quando não cabe na tela: rolar, dobrar faixa, ou outra saída.

## Etapa 3: três fusões em imagem, e PARE
Desenhe 3 maneiras diferentes de juntar A e C, na mesma cena de teste:
1. **Grade da A com os fios da C** correndo nos vãos entre as caixas, e a mistura desenhada como junção.
2. **Mapa da C com as caixas da A** no lugar dos nós (imagem + controles com barra).
3. **Uma ideia sua**, tirada da pesquisa.

Cada uma aparece em 4 estados: normal; lente ligada (Z) sem perder valores nem quem mexe nas vizinhas; trilho de quem mexe aberto por
tecla; ADSR sendo tocado. Mais uma foto de cada com a cena grande.

Publique as imagens, diga qual você escolheria e por quê, e **espere o usuário responder**. Ele pediu para ver simplificado antes do final.

## Etapa 4: protótipo clicável da escolhida
Uma versão só, bem feita, que responda a teclado e mouse: andar pelas etapas e controles, mudar valor, Z abre e fecha a lente, abrir e fechar o
trilho, escolher quem mexe e acender os alvos, segurar e soltar a tecla do ADSR vendo a curva e o valor andarem, MIDI de mentira pegando
o valor, Ctrl+K, entrar e sair da PRÓXIMA. Para a PRÓXIMA, mostre os três jeitos da rodada 1 (moldura roxa, negativo, borda listrada) num
seletor: ele ainda não escolheu.

## Onde guardar
Tudo em `design/prototipos-painel/rodada3/`. Use os quadros reais que já estão em `design/prototipos-painel/img/`. **Nunca só em `/tmp`:**
em 21/12 o computador reiniciou e os rascunhos sumiram de lá. Atualize o mesmo artefato (slug `55139b34-fc87-432c-a838-017016201037`) com a
rodada 3 em cima e as anteriores guardadas embaixo.

## Defeitos da rodada 2 para não repetir
- Texto cortado nas caixas estreitas da B e etiqueta de quem mexe sumindo.
- Na C, "tamanho 80" passa por cima do fio e "velocidade 100" encosta na coluna ao lado.
- Na D, os quadradinhos de quem mexe sumiram no limiar e no neon.
- Muito espaço preto vazio embaixo dos controles; o PROGRAMA gasta uma faixa inteira no alto.

## Confira antes de publicar
Abra cada tela no navegador em 1280×720 e 1920×1080 e olhe a foto. Nenhum texto cortado ou encavalado, nenhuma etiqueta escondida, fio que não
passa por cima de texto. Teste cada tecla do clicável de verdade. Se algo falhar e ficar, diga.

## No fim
Responda com o link, o que mudou, a sua recomendação e o custo de implementar (P, M ou G). Quando ele escolher, cole o link e a escolha no
`PROMPT_DESIGN_3_IMPLEMENTA.md`, onde está `<COLE AQUI O LINK>`, e registre a decisão em `DECISOES.md`.
