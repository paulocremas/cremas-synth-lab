ESTADO: EM ANDAMENTO
FASE ATUAL: 2 — cenas e bancos legíveis · PRÓXIMO PASSO: `git status` (deve estar limpo) e `design/revisao-design/PLANO.md`
  §Fase 2 + INVENTARIO.md §G. Fotos de partida: `design/revisao-design/antes/07-cenas.png`, `p8`–`p10`
  (`tests/paineis_foto.py <pasta> cena`). Depois da fase 2: PARAR com PRECISA DO USUÁRIO (revisar fases 1 e 2 nas fotos depois/).
FEITO: fase 0 (ff09a1e) · fase 0B (b06a964) · hover dos cabos (630dbc9) · fase 1 (commit "revisão de design · fase 1"; entregue
  no app = só o dash5.html, recarrega sozinho): `moduleMenu`/`nodeMenuItems`/`ctrlMenuItems` (direito), `openPop`/`closePop`/
  `renderPop` (popover de movimento no `#insp`), `frameObj`/`menuTarget` no G6 (2 cliques = enquadrar), `ctxMenu` com ✓/▸/campo,
  `menuOf` (testes/fotos). Fotos em `design/revisao-design/depois/`.
DECISÕES PELO PADRÃO: anti-estrobo SUAVIZA + caixa-preta (DECISOES "O que vale hoje" › Proteção) · módulo sem painel (DECISOES
  "O que vale hoje" › Canvas › "O MÓDULO SEM PAINEL" + histórico 2026-12-04).
TESTES: `tests/tudo.sh` verde; gestos 77 ok + 1 FALHA ANTIGA `_pele_unica` (só depois de `t6_evento_cabo`: a cena fixa chega sem
  átomos — ver DIARIO, fica pra fase 5). `_painel` virou `t6_menu_modulo` (verde). `hypothesis` NÃO está no .venv (fase 5).
  Sem node no PC: sintaxe do dash5 = `dash_gestos.boot()` + `Runtime.exceptionThrown` (`mode is not defined` em todos = não carregou).
ARMADILHAS: app do usuário ABERTO na 8765 (dados em ~/.local/share/prisma/) — não tocar, não matar. Motor inteiro = CÓPIA +
  `PRISMA_PORT` + `--screen` (modelo `tests/escurece_motor.py`, 8796) — nunca a webcam. Gestos = 8799 + CDP 9333.
  Código MORTO de propósito pra fase 4a (lista no fim do BACKLOG). `native_synth.py` não mudou nesta fase.
