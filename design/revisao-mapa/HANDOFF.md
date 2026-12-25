# Handoff da revisão do mapa (25/12/2026, 05:21, notebook `karma-nb`)

Para o próximo chat do Claude, que não viu esta conversa. Leia este arquivo e o [PLANO.md](PLANO.md); os outros, quando a tarefa pedir.

## Onde fica (a pasta mudou em 25/12/2026)
```
/home/karma/Documents/cremas/lab/cremas-synth-lab/   só um agrupador: sem git e sem CLAUDE.md
├── prisma/   ESTE repo (.git, .venv, dist, CLAUDE.md): todo comando e caminho relativo deste arquivo e do PLANO parte daqui
└── fonon/    outro projeto (som, Teensy), com git próprio: não ler, não mexer, não commitar
```
- **Abrir o chat e o VS Code em `prisma/`**, não na pasta de cima: só assim o `CLAUDE.md` e a memória do projeto carregam. Se o chat abriu na de cima, `cd prisma`
  e ler o `CLAUDE.md` antes de tudo. Conferir: `git rev-parse --show-toplevel` tem de acabar em `/cremas-synth-lab/prisma`.
- Nada de criar arquivo do PRISMA na pasta de cima. A `.claude` que sobrou lá é das sessões antigas; a do projeto é `prisma/.claude`.
- Memória do Claude: `~/.claude/projects/-home-karma-Documents-cremas-lab-cremas-synth-lab-prisma/memory/`. A pasta sem o `-prisma` no fim é a antiga: não gravar nela.
- O atalho "PRISMA synth" e o `.venv` já apontam para `prisma/`. O app instalado (`~/.local/share/prisma/`) não mudou de lugar.
- Documento antigo que diz `cremas-synth-lab/<arquivo>` ou `cremas-lab/prisma`: neste notebook, ler como a pasta `prisma/` acima. No PC de mesa a pasta é outra
  (`cremas-lab/prisma`, pelo `HANDOFF_BETA20.md`): lá, conferir antes de usar caminho absoluto.

## Onde parou
- **Fases 0 e 1 prontas.** Branch `revisao-mapa`: `5a06d7a` (Fase 0) e `15ea34a` (Fase 1), em cima de `8af756f`. No GitHub desde 25/12, a pedido dele (`origin/revisao-mapa`); sem PR e fora do `master`.
- O painel novo está no repo, em `dist/prisma/` e em `~/.local/share/prisma/`, conferido com `cmp`. Só o `dash5.html` mudou; nenhum `src/*.py`.
- **A seguir: Fase 2**, o [ROTEIRO.md](ROTEIRO.md), feito por ele neste notebook. As Fases 3 a 8 não foram autorizadas: a ordem dele foi "só as Fases 0 e 1 e pare".
- **Pergunta sem resposta:** ele perguntou se o Claude executa o roteiro. Respondi que não substitui ele, e ofereci um **ensaio** das 10 tarefas numa cópia isolada, só para
  achar bug antes. Ele não respondeu; não fazer sem o sim. No ensaio, bug se avisa sem consertar, e nota de usabilidade só se mostra **depois** do teste dele.

## Cuidado: o PRISMA dele pode estar aberto
Ele abre pelo atalho do sistema, que roda o **código do repo** (`prisma/watch_synth.sh` → `src/native_synth.py`), e não o app de `dist/prisma/`. Enquanto estiver aberto:
- salvar `dash5.html`, `src/*.py`, um shader ou uma transição no repo muda na hora o que ele está usando. Conferir antes: `pgrep -af "native_synth|dist/prisma/prisma"`;
- ele grava as cenas em `src/tuning.py` do repo. O app de `dist/` usa outro, em `~/.local/share/prisma/src/`: as cenas de um não aparecem no outro.

## O que ele decidiu
1. Cenas grandes (Zander, Garage Fuzz): o caminho do `.prisma` veio sem preencher (`<CAMINHO DO .prisma>`) e não há nenhum neste notebook. Seguir sem ele.
2. A1 a A8 antes do roteiro: feito. No A1, viu as fotos e escolheu o mapa **mais largo**.
3. Um commit local por fase neste branch, com a pasta `design/revisao-mapa`. Push, PR, tag e release só quando ele pedir (o push de 25/12 ele pediu; não vale para os próximos). `src/tuning.py` fica fora.
4. O roteiro é primeiro no notebook.
5. A rodada 6a ele responde depois do roteiro: **não apagar o código do "caber"**.

## No `git status`, e não é para commitar
- `src/tuning.py`: mudança dele. Não reverter.
- `PROMPT_REVISAO_MAPA_0.md` e `_1.md`: os pedidos dele, fora do git; ele não disse o que fazer com eles.

## Pendente
- O `.prisma` das cenas grandes. Sem ele, o A1 não foi testado nessas cenas, e a tarefa 8 do roteiro pede uma cena grande.
- A base no PC de mesa ([BASE.md](BASE.md)).
- **A9**, achado novo e não consertado: o título do menu do botão direito corta nome de arquivo muito comprido.
- D1 a D10 são questões de design: proposta com foto, e ele escolhe. Só entram na Fase 4 em diante.

## Falhas que já existiam: não culpar a mudança nova
Causas no [BASE.md](BASE.md). O gesto `menus_sem_corte` (A9), o `gira_motor` e o stress `monkey` com a semente 20261205 falham sempre aqui; os dois últimos por defeito do teste.
`transicoes` falha em `estilhaco.glsl`. `video_motor` é instável (1 falha em 4).
Resultado do painel novo: gestos 155 de 156, stress `monkey` e `escala` 22 de 22. O motor não foi rodado de novo depois da Fase 1, porque nada dele mudou.

## Como trabalhar aqui
- Testar numa cópia (`rsync` sem `.git`, `dist` e `build`), nunca no repo com o PRISMA aberto. As cópias desta sessão estão em `/tmp` e podem sumir.
- Testes lentos em partes, até dois ao mesmo tempo: `tests/dash_gestos.py 1/4` a `4/4` (uns 4 min cada). Para poucos testes, `GESTOS_SLOT=1` e uma palavra do nome.
  Medida de fps e stress, sozinhos (o stress inteiro leva 14 min).
- Bug: primeiro o teste que falha, depois o conserto. Aplicar no painel antigo e no novo prova os dois lados.
- Entrega: app fechado, `dash5.html` nas duas pastas, `cmp`. Se estiver aberto, avisar ele.

## Onde está o que mudou
- `dash5.html`: buscar `revisão, A1` a `revisão, A6`. O A1 é `viradas()` e `K.PASSA`, no bloco `MAPA`. O A7 é o aviso em `newMix`.
- `tests/dash_gestos.py`: `_REV_FIOS` e os sete testes logo depois dele. `tests/mapa_layout.py`: a parte 5, movimento em 0, 1, 2 e todos os efeitos de 9 mesas.
- [ACHADOS.md](ACHADOS.md), seção "Fase 1": cada conserto e o teste dele. Fotos em [fotos/fase1](fotos/fase1), feitas com `ferramentas/fase1_fotos.py`.
