# PROMPT 1D — protótipo clicável do painel novo: a fusão 2, "mapa com caixas"

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Leia antes:
- `CLAUDE.md` e `DECISOES.md`, sobretudo as entradas de 21/12: a escolha do painel (a última), a PRÉ e o MIDI learn.
- `design/prototipos-painel/PESQUISA_VJ_TMUX.md`, com os sete princípios no fim.
- O artefato <https://claude.ai/artifact/BWKuTvyunKwChdQu87vkMU> (slug `55139b34-fc87-432c-a838-017016201037`), rodada 3, **fusão 2**, nos cinco estados.

**Esta sessão só faz o protótipo.** Não mexa no `dash5.html`, no motor nem no `tuning.py` (`src/tuning.py` é só leitura). Outra sessão pode
estar trabalhando na mesma pasta: não toque nos arquivos modificados que não são seus. Commit só se o usuário pedir.

## A escolha
Fusão 2, "mapa com caixas". Nas palavras dele: "ele tem melhor visibilidade do fluxo". As caixas da A ficam soltas em zonas por nível
(1 FONTE → 2 EFEITOS DA FAIXA → 3 MIX → 4 EFEITOS GERAIS → 5 SAÍDA), com fio branco de imagem entre elas e o MIX no meio das faixas que
entram nele. Quem mexe é um plugue colorido do lado de fora da caixa, com fio curto até o controle. A lente (Z) abre embaixo na largura toda,
e o mapa inteiro continua em cima. Não volte à 1 nem à 3: o que delas servir entra só se resolver um defeito da 2.

## O que já vale (ele disse)
- **Cara de terminal:** monoespaçado, flat, linha fina, sem sombra, sem degradê, sem canto redondo.
- **Imagem:** a miniatura de cada etapa sempre visível. O fluxo vai da esquerda pra direita e a posição é automática.
- **Cor = quem mexe**, com o nome escrito junto: MIDI azul, alterador amarelo, som rosa (tudo que vem da música), tecla ciano, só a mão cinza.
- **Estados:** no ar verde (com "NO AR" escrito), foco laranja, perigo vermelho, PRÉ/PRÓXIMA roxo. Imagem = branco.
- **Na etiqueta:** ● pegou, ↑ ↓ pra que lado mexer até pegar, ∿ contínuo, ! a cada batida, ⌒ ADSR, ∞ gira sem fim, ‖ pausado,
  +1 mais alguém no mesmo controle.
- **Teclado primeiro e mouse também.** Alvos de pelo menos 24 px. A linha do pé mostra o caminho do foco e as teclas da hora.
- **Expansões:** "quem mexe" e a lente se abrem quando chamados e devolvem o espaço ao fechar. A PRÓXIMA nunca fica fixa na tela.
- **Já recusados:** linha de comando, tracker, fita de filme, matriz de pinos, cartão arredondado, colunas descendo, PRÓXIMA fixa, faixa de
  PROGRAMA no alto, espaço preto sobrando embaixo dos controles.

## Corrigir na 2 primeiro (defeitos vistos nas fotos da rodada 3)
1. **Miniatura pequena:** 128 px de largura em 1280×720, a menor das três (a 3 tinha 185). Ganhe espaço com zonas mais justas, plugues mais
   curtos e colunas pela largura do conteúdo, sem cortar texto.
2. **Cena grande mostra pouco:** toda caixa mostra um valor só, até a que está em foco. A etapa em foco e o MIX mostram todos os controles;
   as outras podem dobrar, mas guardam valor e quem mexe.
3. **Quem mexe (Q) cruza fios:** o fio amarelo cruza o branco. Leve o caminho por fora (embaixo do mapa, pelos vãos), ou troque o fio
   por acender os alvos com número.
4. **Lente cruza fio:** a ligação laranja da etapa até a lente cruza o fio da faixa B.
5. **Sem rolagem desenhada:** desenhe o que acontece com mais de 6 faixas ou mais de 4 etapas por faixa. O que não cabe dobra e avisa,
   nunca corta calado.

## O clicável
Uma página só. Tudo funciona pelo teclado e pelo mouse.
- **Andar e mudar:** ← → etapa, ↑ ↓ controle, 1–5 pula de nível, − + muda o valor (Shift = passo grande). Clique e arrasto na barra.
- **Lente e quem mexe:** Z abre e fecha a lente na etapa em foco. Q abre e fecha "quem mexe". Escolher um movimento acende os alvos com a
  contagem; Enter vai até o alvo, X pausa, Del solta.
- **ADSR:** J segurado mostra a curva com o ponto andando e a força subindo e caindo de verdade. Use a conta do `dash_data.btn_step`
  (tempo = 10 ms + 4 s × knob²; segurar = três retas). Soltar = cai. Os cinco knobs são editáveis na lente.
- **MIDI de mentira:** um fader na tela, ou teclas, faz o papel do F7. Mostre a pegada: traço branco = o programa, traço azul = a mão,
  seta ↑/↓ e "suba até 62 pra pegar". Ao cruzar o valor, pega (●) e passa a mandar.
- **Movimento de verdade:** LFO de mentira andando dentro da faixa dos controles que têm LFO. KICK e CAIXA batendo num pulso de 128 BPM.
- **Ctrl+K:** paleta de ações, etapas e cenas. Digitar filtra e Enter executa.
- **PRÉ:** siga o desenho registrado no `DECISOES.md` em 21/12. P tocado entra e sai: o mapa mostra e edita a PRÓXIMA, a SAÍDA segue na
  atual, Espaço = GO. Segurar letra = cena; uma cena com a letra P fica com o segurar.
  **Seletor com os três jeitos de mostrar a PRÉ:** moldura roxa, negativo e borda listrada. Ele ainda não escolheu.
- **Cena:** seletor entre a pequena e a grande (a de `rodada3/grande.js`: 25 etapas, 4 soltas, todos os casos difíceis). Na grande, avise
  que as ligações foram refeitas por nós: na `default` de verdade só 5 das 28 pilhas seguem ligadas.
- **Teclas:** `?` mostra todas. Use a tabela da rodada 3 mais o que o `DECISOES.md` diz hoje: M = learn de um tiro, Shift+M = sessão de
  learn, P = PRÉ, ponto = blackout, segurar letra = cena. Nenhuma tecla pode ter dois donos.

## Partir do que existe
Em `design/prototipos-painel/rodada3/`:
- `telas.js`: as peças `row`, `tag`, `bar`, `curva`, `adBig`, `KN` e o conferidor `confere()`.
- `f2.js`: a fusão 2.
- `grande.js`: a cena grande.
- `quadros.py`: miniaturas com os efeitos reais, pelo `src/matriz.py`.
- `foto.py`: um Chrome só via CDP, que fotografa e confere 32 telas em 13 s.

Hoje são telas paradas, montadas pela query string. O clicável precisa de estado → desenho: redesenhar a cada gesto e medir os fios depois
do layout. Reaproveite as peças e refaça o que precisar.

## Armadilhas já vistas
- **Pasta:** o shell volta pra raiz do repo entre comandos. Comece cada comando com `cd` no caminho absoluto.
- **Chrome:** sem cabeça encolhe a janela em 87 px; use `Emulation.setDeviceMetricsOverride`. Um Chrome por foto com vários ao mesmo tempo
  travou a máquina. Use um só, numa porta longe da 9333 (`tests/dash_gestos.py`); a 9477 e a 9478 já serviram.
- **Imagem:** não tem PIL no `.venv`; use o `cv2`.
- **`dash_data.atom_replaces(rel, src)`:** pede `M.at[nome][0], M.at[nome][1]`.

## Onde guardar
Tudo em `design/prototipos-painel/clicavel/`, nunca só no scratchpad ou em `/tmp`. Use as imagens reais de `design/prototipos-painel/img/`
e `rodada3/img/`. No mesmo artefato: `index.html` = o clicável; a página de hoje vira `rodada3.html`, com a 2 e a 1 guardadas dentro como hoje.

## Confira antes de mostrar
- **Conferidor:** rode-o em 1280×720 e 1920×1080, em todo estado: normal, lente, quem mexe, ADSR segurado, PRÉ nos três jeitos, cena grande e
  paleta aberta. Ele acusa texto cortado ou encavalado, etiqueta fora da caixa e fio em cima de texto ou por dentro de caixa.
- **Teste de gestos:** um teste via CDP que aperta CADA tecla e confere o efeito, e termina em cerca de 1 minuto.
- **Olhe as fotos você mesmo.** Se algo falhar e ficar, diga.

## No fim
1. Responda com o link, o que mudou da rodada 3 e uma lista curta do que ele deve testar.
2. Mostre os três jeitos da PRÉ lado a lado.
3. **Espere ele escolher o jeito da PRÉ e dar o OK no clicável.**
4. Depois registre no `DECISOES.md` e acrescente o que mudou no `PROMPT_DESIGN_3_IMPLEMENTA.md`, logo abaixo da escolha. **Não comece o
   PROMPT 3.**
