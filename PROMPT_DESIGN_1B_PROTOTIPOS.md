# PROMPT 1B/3: painel novo, 2ª rodada de protótipos (substitui o PROMPT 1)

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Antes de tudo, leia o `CLAUDE.md`, o `DECISOES.md`
("O que vale hoje") e o topo do `dash5.html` (peles `SKINS`).

**Esta sessão só faz protótipos.** Não mexa no `dash5.html`, no motor nem no `tuning.py`. O resultado é um artefato que o usuário
abre, clica e usa para escolher. A implementação fica para o PROMPT 3.

## A 1ª rodada foi recusada (20/12/2026). Não repita
Canvas recusado: <https://claude.ai/artifact/2eZRj61u4jxM3qiczdhF4Y>. Abra só para ver o que NÃO fazer.
- **"Todos muito parecidos".** As 13 variações eram UM componente com parâmetros: mesmos cartões arredondados, mesma barra de cima,
  mesma coluna da direita, só trocando um detalhe. Para o usuário, isso conta como um protótipo só.
- **Não tinha a cara que ele imaginou.** Eram cartões de app com cantos redondos, chips coloridos e degradês.
- **A imagem de cada etapa sumiu.** Só havia um monitor no canto. A imagem por etapa é o que ele mais usa hoje: no canvas G6, cada
  módulo tem a sua tela.
- **A PRÓXIMA ocupava a tela o tempo todo** (monitor fixo, chip na barra). Ele mexe nela só às vezes.
- **O fluxo descia em colunas.** O ideal é sempre o fluxo HORIZONTAL.

## O que ele quer (palavras dele, resumidas)
- **Cara de TERMINAL:** simplista, técnica, bem FLAT. Pense em TUI (htop, tmux, ranger, tracker tipo Renoise, ncurses): fonte
  monoespaçada, grade de caracteres, linhas finas ou desenho de caixa (┌─┐ │ └─┘), sem sombra, sem degradê, sem canto arredondado,
  poucas cores. A cor carrega significado e nada mais.
- **SEMPRE a imagem de cada etapa.** Toda etapa da cadeia (fonte, cada efeito, mixer, saída) mostra a miniatura da imagem como ela
  sai DAQUELA etapa. O motor já entrega isso: `/frame?which=steps&key=<canal>` devolve a imagem depois de cada módulo,
  e `which=fx`, `which=out` e `which=src` também existem (`src/native_synth.py`, `_preview_frame`). As miniaturas ficam em
  posição fixa e são grandes o bastante para ver a diferença de longe.
- **Fluxo HORIZONTAL sempre:** da esquerda para a direita, fonte → efeitos → mixer → saída. Com duas fontes, são duas faixas
  horizontais que se juntam no mixer. Nada de colunas descendo.
- **Continua MODULAR, com posição automática** (ninguém arrasta caixa). Dá para ligar fader, knob, botão, LFO ou evento do som em
  qualquer controle. Cada controle deixa claro O QUE manda nele (F3, LFO1, kick, tecla J), o TIPO (contínuo, gatilho, alterna,
  gate/ADSR) e a pegada do MIDI (pegou ou esperando, com a seta para que lado mexer).
- **Teclado primeiro:** setas andam entre etapas e controles, Ctrl+K abre a paleta, a tecla aparece ao lado do rótulo. O mouse
  também funciona. Alvos de pelo menos 24 px, legível de longe, tudo escuro.
- **PRÓXIMA sob demanda:** não fica na tela. É chamada com o MUTE da coluna 8 do AKAI MIDI Mix ou com uma tecla, troca a vista para
  editar a próxima (o telão segue na atual) e some ao sair. Quando aparece, não dá para confundir com o no ar. Cores: no ar = verde,
  escolhido = laranja, perigo = vermelho, MIDI = azul. O modo pré precisa de uma cor ou marca que não brigue com essas.
- O monitor PROGRAMA (o que vai ao telão) continua visível, pequeno.

## Entrega
1. Leia o `guide` do servidor de artefatos (intent `design`) e crie UM canvas NOVO. Não reaproveite o recusado.
2. **De 6 a 8 direções DE VERDADE diferentes**, cada uma no seu próprio quadro, com markup próprio. Não é permitido um componente
   comum com parâmetros que mude só um detalhe. Diferentes = outra estrutura de tela, outra maneira de mostrar a etapa, outra
   maneira de mostrar a ligação. Ideias de partida (pode trocar por melhores):
   - **linha de comando:** a cadeia como uma linha `cam ▸ limiar ▸ neon ▸ mix ▸ grão ▸ out`, uma miniatura em cima de cada palavra e
     os controles da etapa em foco abertos embaixo, como um REPL;
   - **tracker:** cada etapa é uma coluna da esquerda para a direita, com a miniatura no topo e os controles como linhas de números
     (valor, fonte da ligação, tipo);
   - **painéis tmux:** uma caixa de linhas finas por etapa, lado a lado, todas com a mesma altura; a miniatura ocupa a metade de
     cima e a lista de controles a de baixo;
   - **fita de filme:** as miniaturas grandes numa tira contínua no alto (o fluxo É a imagem) e, embaixo, uma tabela fixa de
     controles alinhada com cada quadro;
   - **patchbay ASCII:** duas faixas (câmera e vídeo) desenhadas com caracteres que convergem no mixer (`──┐` / `──┘`); a ligação
     MIDI ou LFO aparece como uma anotação na linha;
   - **htop:** uma linha por etapa com medidores de barra em texto (`[|||||    ] 55`) e a miniatura à esquerda de cada linha, ainda
     lendo da esquerda para a direita.
3. **A mesma cena de mentira em todas:** câmera e vídeo → 4 a 6 efeitos com nomes reais de `shaders/presets/atomos/` → mixer →
   saída. Inclua 2 alteradores (um LFO e Graves), 1 botão com ADSR, o kick do som e 3 controles no MIDI Mix, um deles ainda sem pegar.
   As miniaturas mudam de etapa para etapa de um jeito coerente com cada efeito. Se der, use QUADROS DE VERDADE: um quadro de um
   vídeo da mídia do usuário (pasta de dados `~/.local/share/prisma/`, extraído com ffmpeg) ou as fotos do painel em
   `design/revisao-design/antes|depois/`, enviados como imagem do artefato; o efeito de cada etapa pode ser aproximado com filtro
   CSS. Sem degradê genérico no lugar da imagem.
4. **Clicável o mínimo para sentir:** foco por teclado andando no fluxo, abrir a PRÓXIMA sob demanda e fechar, ver a pegada mudar ao
   mexer num MIDI de mentira e abrir a Ctrl+K.
5. Embaixo de cada direção: 2 linhas de prós e contras e o custo de implementar (P, M ou G). No fim, a SUA recomendação, ligada aos
   aprendizados do show (no `PROMPT_DESIGN_1_PROTOTIPOS.md`, seção "O que o usuário aprendeu no show").
6. Um jeito de marcar a escolha e deixar comentário: um bilhete no canvas e os comentários do artefato. O PROMPT 3 lê os dois.

**Antes de publicar, confira as diferenças:** olhe as direções em tamanho miniatura, lado a lado. Se duas parecem iguais de longe,
uma delas não vale: refaça. Depois de publicar, olhe o resultado no navegador (as miniaturas aparecem? o texto cabe?).

**Pare depois de publicar.** Responda com o link, uma linha por direção e a sua recomendação.
