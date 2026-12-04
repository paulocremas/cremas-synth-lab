ESTADO: EM ANDAMENTO
FASE ATUAL: 1 — o módulo sem "aba abrindo" · PRÓXIMO PASSO: `git status` (deve estar limpo; 0B e hover já commitados em
  04/12) e `design/revisao-design/PLANO.md` §Fase 1.
FEITO: fase 0 (ff09a1e) · fase 0B (sessão manual 2026-12-04: causa provada, conserto, caixa-preta, teste no motor inteiro;
  entregue no app) · hover gradual dos cabos (pedido do usuário 04/12; entregue).
DECISÕES PELO PADRÃO: anti-estrobo SUAVIZA (flash em luminância linear, lado escuro < 0,80) + caixa-preta só acusa escuro que FICA
  2 s → `DECISOES.md` "O que vale hoje" › Proteção + histórico 2026-12-03/04. Fases 1–2: só PROPOSTAS no PLANO.md (aplicar = registrar).
TESTES: `tests/tudo.sh` verde; `--lento`: native --selfcheck ok, `tests/escurece_motor.py` ok, gestos 75 ok + 2 FALHAS ANTIGAS
  (`_painel`, `_pele_unica`) — não são desta revisão. `_roda_no_fio` falha só no recorte `dash_gestos.py cabo fio` (ordem dos
  testes); sozinho e na suíte passa. `hypothesis` NÃO está no .venv (fase 5: `.venv/bin/pip install hypothesis`, só teste).
ARMADILHAS: app do usuário ABERTO na 8765 (processo `prisma`, dados em ~/.local/share/prisma/) — não tocar, não matar. Ele roda o
  native VELHO até reabrir (o dash novo já recarregou). Motor inteiro = CÓPIA + `PRISMA_PORT` + `--screen` (modelo
  `tests/escurece_motor.py`, porta 8796) — nunca a webcam. Gestos = 8799 + CDP 9333 (recusa se tiver navegador órfão). Fotos:
  `tests/estetica.py <pasta>` e `tests/paineis_foto.py <pasta> [palavra]`. Depois da fase 2: PARAR com PRECISA DO USUÁRIO.
