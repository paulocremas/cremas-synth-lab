# PROMPT 2/3 — pedidos do show no painel atual: botão+ADSR, trocar imagem, MIDI learn, pré-seleção de cena

Responda sempre em pt-BR. Repo `cremas-synth-lab`, branch `refatora-atraso`. Leia antes: `CLAUDE.md`, `DECISOES.md` ("O que vale
hoje"), `BACKLOG.md`.

O painel vai ser redesenhado (PROMPT 3), mas estes pedidos valem JÁ. Coloque a lógica no motor/`dash_data` e em funções do dash5
que não dependam do canvas G6, para que o design novo só troque a casca. Quatro rodadas, nesta ordem (da menor para a maior). Cada
rodada termina com teste verde e é entregue em `dist/prisma/` **e** na pasta de dados (`~/.local/share/prisma/`). O
`native_synth.py` só vale reabrindo o app.

**Pare e pergunte só** se uma mudança puder perder o trabalho dele (cenas, `tuning.py`, mapa MIDI, mídia). Backup do `src/tuning.py`
**e** do da pasta de dados no scratchpad antes de mudar formato de dados. **Commit só se o usuário pedir.**

## Regras (as de sempre)
- `tests/tudo.sh` a cada rodada; `tests/tudo.sh --lento` antes de fechar rodada que mexa no dash5 ou no motor. Todo bug de
  usabilidade vira teste em `tests/dash_gestos.py`. Porta, controle ou item de menu novo entra PRIMEIRO no contrato
  `dash_data.MODULES`.
- REABRIR = COMO ESTAVA: ajuste novo nasce gravado (cena, `tuning.py` ou `LS`/`tuning.painel.json`).
- Lógica que existe nos dois lados (como `btn_step`/`btnStepJs`, `adsr_step`/`adsrStepJs`): mudar os dois, com teste que compara.
- Decisão nova em `DECISOES.md`, o que sobrar no `BACKLOG.md`, nome/arquivo novo no `CLAUDE.md` (curto). O verbete do `docs/wiki.html`
  acompanha.

## Rodada 1 — módulo BOTÃO + ADSR (um só)
Hoje são dois alteradores (`modo:'botao'` e `modo:'adsr'` com `ent` = o id do botão), e o usuário precisa ligar um no outro. Faça
UM módulo: o botão (tela, MIDI, teclado) abre o gate e o próprio módulo tem os knobs A, D, S e R. Segurar = sustenta; soltar =
release. A saída vai direto num knob. Os dois modos de hoje continuam funcionando (cenas velhas abrem iguais; sem migração
forçada). Reaproveite `adsr_step`/`_ctl_recipe`; nada de motor paralelo. Testes no motor e nos gestos (apertar, segurar, soltar →
o valor do knob segue a curva).

## Rodada 2 — trocar a imagem da fonte com um botão
Decisão do usuário: **lista por fonte**. Cada fonte ganha uma listinha de imagens/vídeos, e um botão (MIDI, tecla, evento do som
como o kick, ou o `acao` de um cabo de evento) passa para a próxima. Leia em `DECISOES.md` por que a bandeja saiu em 18/12 ("UMA
FONTE = UM ARQUIVO") e não traga de volta o que a derrubou: a fonte continua sendo UM leitor por vez, e a troca usa
`_ponte_frame` (segura o último quadro, sem preto). Os vídeos da lista que não estão no ar ficam fechados. Mostre o item atual / o
total na fonte. A lista é gravada na cena. Teste no motor (`tests/cenas_motor.py` como modelo) e nos gestos.

## Rodada 3 — MIDI learn (`setLearn`, `learnArm`, `midiAssign`, `MIDI.pickFor` no dash5)
O usuário quer DOIS jeitos:
- **Sessão de learn** (como hoje): associar várias coisas seguidas e sair quando quiser. O sair hoje é ruim (só "Esc"). Faça uma
  faixa fixa e visível "MAPEANDO MIDI" com o botão de sair grande, e um botão do controlador que liga e desliga o learn
  (proponha qual: o SOLO `note/1/27` está livre; confira o `MIX_APAGA`/LEDs).
- **Atalho de um tiro**: com um controle selecionado na tela, uma tecla (proponha qual; ela aparece no rótulo) arma o learn SÓ para
  ele. Mexeu no controlador, a atribuição é feita e o learn sai sozinho, com o visor (`#toast`) dizendo "fader 3 → força do Neon".
Durante o learn, cada alvo mostra a tecla que já tem. Testes nos gestos para os dois caminhos, e o Esc continua saindo.

## Rodada 4 — PRÉ-SELEÇÃO de cena (a maior)
Decisões do usuário:
- O MUTE da extrema direita do AKAI MIDI Mix (coluna 8, `note/1/22`; confira o que ela faz hoje e se está no `mixFixos`) e uma
  tecla ligam e desligam o **modo pré**: o painel mostra e EDITA a PRÓXIMA cena (`lastCue`/`scene_cue_sc`), e o telão segue na
  atual.
- **A prévia dela no monitor**: já existe (`/frame?which=cue`, `cue_pv`, `mix_fora('cue', …)`, `cue_mv` com os movimentos dela). No
  modo pré, ela ocupa o monitor do canto e fica claro qual é qual (NO AR × PRÓXIMA).
- **O MIDI mexe SÓ na próxima** enquanto o modo está ligado. A pegada (`pegou`/`pegouCena`) recomeça ao entrar e ao sair do modo,
  para que nenhum fader pule a cena no ar.
- Sem próxima marcada = o MUTE escolhe a seguinte da lista (proponha; pergunte se ficar ambíguo).
- **Confiança visual**: o modo é inconfundível (moldura e faixa no painel inteiro, com cor própria que não brigue com verde = no
  ar, laranja = escolhido, vermelho = perigo) e o LED do MUTE aceso. O GO leva a próxima já editada.

O ponto difícil: hoje a mesa viva (`_set_layers`/`set_bindings`, `/mesa`, `save_active_scene`) é SEMPRE a cena no ar. Editar a
próxima precisa de um caminho que grave na cena dela sem tocar no estado vivo, respeitando as TRAVAS (`_SHOW_LOCK` → `_GRID_LOCK` →
`_knob_lock`) e a mescla entre abas. Desenhe isso antes de codar, escreva o desenho em `DECISOES.md` e só então implemente. Testes:
no motor (editar a próxima não muda nenhum pixel da saída; `tests/quadros.py`), no GO (entra com o valor editado) e nos gestos
(modo, LED, pegada).

## No fim
Responda em pt-BR com o que mudou para quem usa, os desvios e o motivo de cada um, o que ficou e o lembrete de reabrir o app e de
fazer o commit.
