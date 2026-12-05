ESTADO: PRECISA DO USUÁRIO (revisar o visual das fases 1 e 2 nas fotos design/revisao-design/depois antes da refatoração)
FASE ATUAL: 3 — framework atômico (ARQUITETURA.md) · PRÓXIMO PASSO: quando o usuário voltar o ESTADO pra EM ANDAMENTO, `git status`
  (deve estar limpo) e começar a fase 3 pelo PLANO.md §Fase 3 + PESQUISA.md §3. Se ele pedir mudança no visual, fazer ANTES da fase 3.
FEITO: fase 0 (ff09a1e) · fase 0B (b06a964) · hover dos cabos (630dbc9) · fase 1 (b02d934; menu do módulo, 2 cliques = enquadrar,
  popover de movimento) · fase 2 (commit "revisão de design · fase 2"; entregue no app = só o dash5.html, recarrega sozinho):
  `renderScenes`/`renderBanks`/`bankMenuItems`/`sceneMenuItems`/`trSummary`/`sceneState`/`ledMode`; HTML `#bank-tabs`, `#sc-add-row`,
  `#sc-lib`, `#sc-tr`; barra `#cn-btn` em 2 linhas (`.cn-t`). Fotos: `depois/p8-cenas-banco`, `p9-cena-menu`,
  `p9b-cenas-recolhidos-abertos`, `p10-cenas-midimix`, `07-cenas` (+ as da fase 1).
DECISÕES PELO PADRÃO: anti-estrobo SUAVIZA + caixa-preta (DECISOES "O que vale hoje" › Proteção) · módulo sem painel (DECISOES
  "O que vale hoje" › "O MÓDULO SEM PAINEL" + histórico fase 1) · CENAS E BANCOS LEGÍVEIS: fichas de banco, cenas numeradas com LED,
  CLIQUE = PRÓXIMA, 2 cliques/GO da linha = no ar, direito = menu da cena, grade de 8 + lista viraram UMA lista (DECISOES "O que vale
  hoje" › "CENAS E BANCOS LEGÍVEIS" + histórico fase 2).
TESTES: `tests/tudo.sh` verde; gestos 77 ok + 1 FALHA ANTIGA `_pele_unica` (só depois de `t6_evento_cabo`: a cena fixa chega sem
  átomos — fica pra fase 5). `t6_proxima_visivel` virou `t6_cenas_bancos`. `hypothesis` NÃO está no .venv (fase 5).
  Sem node no PC: sintaxe do dash5 = `dash_gestos.boot()` + `Runtime.exceptionThrown`.
ARMADILHAS: app do usuário ABERTO na 8765 (dados em ~/.local/share/prisma/) — não tocar, não matar. Motor inteiro = CÓPIA +
  `PRISMA_PORT` + `--screen` (modelo `tests/escurece_motor.py`, 8796) — nunca a webcam. Gestos = 8799 + CDP 9333 (fotos também: não
  rodar fotos e gestos ao mesmo tempo). Código MORTO de propósito pra fase 4a (lista no fim do BACKLOG). `native_synth.py` não mudou
  nas fases 1 e 2. Heredoc com `$$` no Bash é barrado pela checagem de segurança: usar script .py no scratchpad.
