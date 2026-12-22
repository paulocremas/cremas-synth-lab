# PROMPT 1E — painel novo: revisar com boas práticas e propor alternativas de estética

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Vem depois do 1D (o clicável da fusão 2, aprovado em 21/12
com a PRÉ = moldura) e antes do PROMPT 3 (implementar).

**Esta sessão só pesquisa, revisa e desenha.** Não mexa no `dash5.html`, no motor nem no `tuning.py`. O `src/tuning.py` é só leitura; ele
aparece modificado no git por causa do app aberto, e isso não é seu: não entra em commit. Outra sessão pode estar na mesma pasta: não toque
nos arquivos modificados que não são seus. Commit só se o usuário pedir.

## Leia antes
1. `CLAUDE.md` e `DECISOES.md`, sobretudo as entradas de 21/12: a escolha da fusão 2, a PRÉ e a última, "o clicável aprovado".
2. **O clicável**, em `design/prototipos-painel/clicavel/`:
   - `layout.js`: o layout puro (grafo → caixas e o caminho de cada fio);
   - `app.js`: estado, desenho, teclas e o `confere()`;
   - `app.css` e `cena.js` (as três mesas: pequena, grande e lotada);
   - `foto.py`: 15 estados × 2 tamanhos, com o conferidor;
   - `gestos.py`: 73 conferências pelo teclado e pelo mouse, ~11 s.

   No artefato <https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU>, o `index.html` é o clicável. **Use-o pelo teclado antes de opinar.**
3. **O que já foi pesquisado** (não refaça: cite e vá além):
   - `design/prototipos-painel/PESQUISA_VJ_TMUX.md`: tmux e TUIs, programas de VJ, switcher de vídeo, modulação e ADSR, e os sete princípios;
   - `design/revisao-design/PESQUISA.md`: inspetor, cenas e setlists, estado, stress, estrobo.
4. **As peles do painel de hoje:** `SKINS`, `skinContrast` e `labelInk` no `dash5.html`. São todas escuras, por pedido dele.

## O que ele já aprovou (vale até ele dizer o contrário)
- **O layout da fusão 2:**
  - zonas por nível: 1 FONTE → 2 EFEITOS DA FAIXA → 3 MIX → 4 EFEITOS GERAIS → 5 SAÍDA;
  - fio branco de imagem entre as caixas;
  - quem mexe é um plugue colorido do lado de fora da caixa;
  - a lente (Z) e "quem mexe" (Q) abrem embaixo;
  - o que não cabe dobra e avisa.
- **Cara de terminal:** monoespaçado, flat, linha fina, sem sombra, sem degradê, sem canto redondo. Tudo escuro.
- **Imagem e fluxo:** a imagem de cada etapa sempre à vista; o fluxo vai da esquerda pra direita; a posição é automática.
- **Cor = quem mexe**, sempre com o nome escrito junto: MIDI azul, alterador amarelo, som rosa, tecla ciano, só a mão cinza.
- **Estados:** no ar verde, com "NO AR" escrito; foco laranja; perigo vermelho; PRÉ roxo, com a moldura.
- **As teclas e as funções do clicável.**
- **Já recusados:** linha de comando, tracker, fita de filme, matriz de pinos, cartão arredondado, colunas descendo, PRÓXIMA fixa, faixa de
  PROGRAMA no alto, espaço preto sobrando embaixo dos controles.
- **Do gosto dele:** ver o caminho da imagem pesa mais que caber mais. Variações têm que ser direções diferentes de verdade, nunca um
  componente com parâmetros (na 1ª rodada ele recusou "13 variações muito parecidas").

Uma proposta pode questionar qualquer item acima, mas só com o motivo e a fonte, e marcada como tal.

## Parte 1: revisar com boas práticas
Pesquise a fundo na internet, de preferência em norma, documentação oficial e estudo (artigo ou livro), com link pra cada fonte. Os temas
abaixo ainda não foram cobertos:
- **Ler o diagrama:**
  - o que mais atrapalha a leitura de um grafo (cruzamento, dobra, comprimento, ângulo);
  - layout em camadas (Sugiyama) e roteamento ortogonal;
  - editores de nós com imagem em cada nó (Nuke, Houdini, Blender, TouchDesigner, ComfyUI, Unreal Blueprints): como marcam o fluxo ativo,
    o nó em foco, o que está desligado e o que não cabe.
- **Tela de palco no escuro:**
  - mesas de luz (grandMA, ETC Eos, ChamSys), mesas de som e switchers de vídeo;
  - brilho, contraste, tamanho de letra lido a distância, cor que não ofusca;
  - o que pode piscar e o que nunca pisca;
  - texto claro em fundo preto e o halo que ele faz (astigmatismo).
- **Acessibilidade e cor:**
  - WCAG 2.2: contraste de texto e de elementos de interface, foco visível, alvo mínimo;
  - daltonismo: as nove cores do painel nos três tipos;
  - quantas cores com significado cabem numa tela só.
- **Tipografia e grade num painel monoespaçado:**
  - hierarquia por tamanho e peso, sem trocar de fonte;
  - alinhamento à célula do caractere e caixas em box-drawing;
  - densidade (tinta de dado × enfeite) e ritmo de espaçamento.
- **Valor ao vivo:** como mostrar um número que muda 60 vezes por segundo sem cansar nem distrair. Barra ou número? O que anda e o que fica
  parado?

Depois **meça o clicável** e traga números, não impressão:
- o contraste de cada par de cor usado (texto sobre o fundo, texto da etiqueta sobre a cor dela, fio sobre o fundo), numa tabela com o mínimo
  da WCAG ao lado;
- as nove cores simuladas em protanopia, deuteranopia e tritanopia (`cv2` com a matriz de Machado 2009, ou equivalente), dizendo quais
  pares se confundem;
- o menor texto e o menor alvo de clique em 1280×720 e em 1920×1080, e quantas cores com significado aparecem ao mesmo tempo;
- os fios: cruzamentos e dobras por vista. O `gestos.py` já varre as 198 vistas; hoje, 0 com cruzamento em 1920 e 5 em 1280, todas na lotada
  ou na grande com a lente.

Entregue em `design/prototipos-painel/REVISAO.md`:
- uma tabela por tema: a prática, a fonte, como o clicável está (ok, falta ou conflita) e a correção proposta, com custo (P, M ou G);
- o que você leu na fonte separado do que é conclusão sua;
- no fim, as 5 a 10 correções que você faria primeiro.

## Parte 2: alternativas de estética
De 3 a 4 direções **diferentes de verdade**. Não é trocar a cor de um tema: é mudar a linguagem visual. Por exemplo:
- a tipografia e o peso;
- como a linha desenha a caixa;
- como o estado aparece (preenchido, contorno ou marca);
- a densidade e o respiro;
- quanto de cor aparece.

Todas usam o mesmo layout e as mesmas funções, todas escuras e com cara de terminal, e cada uma nasce de uma prática ou de uma fonte da
Parte 1. Pegue princípios, não copie o visual de um produto. Ideias de partida (escolha, troque ou invente):
- **palco:** feita pra ler de longe no escuro. Letra maior, linha mais grossa, menos texto secundário, cor só onde é sinal.
- **fósforo:** quase monocromática, como um terminal de fósforo, com cor só pra quem mexe e pro estado.
- **célula:** tudo preso à grade de caracteres, caixas e fios em box-drawing, como uma TUI de verdade.
- **a de hoje, refinada:** só as correções da Parte 1, pra comparar.

Como fazer:
- **Um seletor de pele no clicável**, por variáveis de CSS. Se a pele muda a fonte ou o tamanho, mude também o `K` e o `cw` do `layout.js`:
  o layout mede o texto por eles.
- **A pele de hoje continua a padrão e não muda um pixel.** Compare as fotos de antes e de depois com o `cv2`.
- **Cada pele passa no conferidor e no `gestos.py`**, incluindo a trava dos fios.
- **Fotos de cada pele** nos estados normal, lente, quem mexe, ADSR, PRÉ e cena grande, em 1280×720 e em 1920×1080. Mais uma prancha com
  todas lado a lado no mesmo estado.

## Onde guardar
- A revisão em `design/prototipos-painel/REVISAO.md`; as peles dentro do `clicavel/`, no seletor; as fotos em `clicavel/fotos/peles/`.
  Nunca só no scratchpad ou em `/tmp`.
- Publique no mesmo artefato (slug `55139b34-fc87-432c-a838-017016201037`):
  - o clicável com o seletor;
  - uma página `revisao.html` com o resumo da revisão, as medidas e a prancha das peles;
  - um link pra ela no topo do clicável.

## Armadilhas já vistas
- **Pasta:** o shell volta pra raiz do repo entre comandos. Comece cada comando com `cd` no caminho absoluto.
- **Chrome sem cabeça:** use o `clicavel/cdp.py` (um Chrome só, porta 9478, métrica forçada).
- **Imagem:** não tem PIL no `.venv`; use o `cv2`.
- **O artefato é público:**
  - todo republish leva `shared_live: "public"` e `artifact_title: "PRISMA · painel novo · rascunhos"`;
  - publique só os arquivos que mudaram;
  - o `index.html` da raiz é o mesmo do `clicavel/`: um `<base>` posto por script faz ele servir dos dois lugares.
- **O link do claude.ai não abre no Chrome sem cabeça** (para na checagem anti-robô). Teste numa cópia local com a mesma árvore de pastas,
  servida por `python -m http.server`.
- **`foto.py <palavra>`** fotografa só os estados que têm aquela palavra no nome.

## No fim
1. Responda com:
   - o link;
   - as 5 a 10 correções que você faria primeiro, com custo;
   - a prancha das peles;
   - qual você escolheria, e por quê.
2. **Espere ele escolher** a pele (ou a mistura delas) e quais correções entram.
3. Só então aplique a escolha no clicável e registre:
   - no `DECISOES.md`;
   - no `PROMPT_DESIGN_3_IMPLEMENTA.md`, logo abaixo da aprovação do clicável.

   **Não comece o PROMPT 3.**
