ESTADO: EM ANDAMENTO
FASE ATUAL: 0B — "a saída escurece" · PRÓXIMO PASSO: ler `design/revisao-design/PLANO.md` §0B e o fim do `DIARIO.md` (pista do
  Limiter); escrever `src/caixa_preta.py` (puro, self-check) + ligar no native fora do loop GL; reproduzir cada suspeito em segundo
  plano (`PRISMA_HIDDEN=1`); provar/derrubar a pista; consertar; `/escureceu` + boia do SOCORRO.
FEITO: fase 0 (pesquisa + diagnóstico) — commit "revisão de design · fase 0" no branch `revisao-design` (de 36a3fdb).
  Saídas: design/revisao-design/{PESQUISA,INVENTARIO,PLANO,DIARIO}.md, fotos `antes/` (19 superfícies + p1–p10), tests/paineis_foto.py.
DECISÕES PELO PADRÃO: só PROPOSTAS no PLANO.md (nada aplicado; vão pro DECISOES.md quando aplicadas): duplo clique = enquadrar e o
  painel #insp sai (raro → menu do direito com verbo; movimento → popover no knob) · cena: clique = PRÓXIMA, GO/duplo/▶ = no ar ·
  bancos em abas + grade de 8 com os estados do LED · anti-estrobo suaviza em vez de escurecer tudo.
TESTES: `tests/tudo.sh` verde. Gestos (linha de base 2026-12-03): 73 ok, 2 FALHAS ANTIGAS (`_painel`, `_pele_unica`) — não são desta
  revisão. `hypothesis` NÃO está no .venv (fase 5: `.venv/bin/pip install hypothesis`, só teste).
ARMADILHAS: app do usuário ABERTO na 8765 (processo `prisma`, dados em ~/.local/share/prisma/, tuning em .../src/tuning.py) — não
  tocar, não matar. Gestos = 8799 + CDP 9333 (recusa se tiver navegador órfão). `LIMITS` não existe no tuning → Limiter LIGADO por
  padrão (flash=1). Fotos: `tests/estetica.py <pasta>` e `tests/paineis_foto.py <pasta> [palavra]`. Fase 0 não mexeu no app (nada a
  entregar). Se mexer no native_synth.py: só vale reabrindo — dizer no handoff.
