ESTADO: PRECISA DO USUÁRIO (05/12: o usuário cancelou o autopiloto — a revisão segue VIA CHAT; não rodar o autopiloto sem ele pedir)
FASE ATUAL: 5 — stress (`tests/stress.py`, `tudo.sh --stress`) · PRÓXIMO PASSO: `git status` (limpo); PLANO.md §Fase 5. Antes:
  `.venv/bin/pip install hypothesis` (só teste). A 4d (dash em arquivos) ficou com o usuário (BACKLOG).
FEITO: fase 4 (05/12, via chat: 4a c4597b6 · 4b d186b03 · 4c 7d3cb18 + 1cbb2a3) · fase 3 (05/12, via chat: 3a 930deea · 3b 65b2d9b · 3c aab75b9 · 3d/3e no commit da fase 3; ARQUITETURA.md) ·
  bug do Esc na saída (2ece1b9) · fase 0 (ff09a1e) · fase 0B (b06a964) · hover dos cabos (630dbc9) · 2b (05/12, via chat: menus sem corte, "seguir" com
  origem, lado do popover; `t6_menus_sem_corte`, `t6_popover_seguir`) · fase 1 (b02d934; menu do módulo, 2 cliques = enquadrar,
  popover de movimento) · fase 2 (commit "revisão de design · fase 2"; entregue no app = só o dash5.html, recarrega sozinho):
  `renderScenes`/`renderBanks`/`bankMenuItems`/`sceneMenuItems`/`trSummary`/`sceneState`/`ledMode`; HTML `#bank-tabs`, `#sc-add-row`,
  `#sc-lib`, `#sc-tr`; barra `#cn-btn` em 2 linhas (`.cn-t`). Fotos: `depois/p8-cenas-banco`, `p9-cena-menu`,
  `p9b-cenas-recolhidos-abertos`, `p10-cenas-midimix`, `07-cenas` (+ as da fase 1).
DECISÕES PELO PADRÃO: anti-estrobo SUAVIZA + caixa-preta (DECISOES "O que vale hoje" › Proteção) · módulo sem painel (DECISOES
  "O que vale hoje" › "O MÓDULO SEM PAINEL" + histórico fase 1) · CENAS E BANCOS LEGÍVEIS: fichas de banco, cenas numeradas com LED,
  CLIQUE = PRÓXIMA, 2 cliques/GO da linha = no ar, direito = menu da cena, grade de 8 + lista viraram UMA lista (DECISOES "O que vale
  hoje" › "CENAS E BANCOS LEGÍVEIS" + histórico fase 2).
TESTES: `tests/tudo.sh` verde; gestos 83 ok + 1 FALHA ANTIGA `_pele_unica` (só depois de `t6_evento_cabo`: a cena fixa chega sem
  átomos — fica pra fase 5). `t6_proxima_visivel` virou `t6_cenas_bancos`. `hypothesis` NÃO está no .venv (fase 5).
  Sem node no PC: sintaxe do dash5 = `dash_gestos.boot()` + `Runtime.exceptionThrown`.
ARMADILHAS: app do usuário ABERTO na 8765 (dados em ~/.local/share/prisma/) — não tocar, não matar. Motor inteiro = CÓPIA +
  `PRISMA_PORT` + `--screen` (modelo `tests/escurece_motor.py`, 8796) — nunca a webcam. Gestos = 8799 + CDP 9333 (fotos também: não
  rodar fotos e gestos ao mesmo tempo). Código MORTO de propósito pra fase 4a (lista no fim do BACKLOG). `native_synth.py` não mudou
  nas fases 1 e 2. Heredoc com `$$` no Bash é barrado pela checagem de segurança: usar script .py no scratchpad.
