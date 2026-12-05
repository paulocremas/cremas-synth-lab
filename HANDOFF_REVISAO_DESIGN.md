ESTADO: PRECISA DO USUÁRIO (fase 5 FEITA via chat em 05/12; ele revisa o resumo e decide os pontos abaixo antes da fase 6 — não rodar o autopiloto)
FASE ATUAL: 6 — fechamento (PLANO.md §Fase 6) · PRÓXIMO PASSO: ler as decisões do usuário sobre: (1) otimizar o canvas pra show grande
  (BACKLOG › fase 5: medir no app com GPU antes), (2) "trackers super precisos" (BACKLOG › rastreio: plano próprio — antes ou depois da 6),
  (3) a 4d e as rotas sem tela (BACKLOG › fase 4). `git status` limpo; `tests/tudo.sh --lento --stress` verde.
FEITO: fase 5 (05/12, via chat: af2d410 = 5a–5c, o commit seguinte = 5d; ver DIARIO e DECISOES › histórico fase 5a, 5b/5c e 5d)
  · fase 4 (4a c4597b6 · 4b d186b03 · 4c 7d3cb18 + 1cbb2a3) · fase 3 (930deea · 65b2d9b · aab75b9 + 3d/3e) · Esc na saída (2ece1b9) ·
  fase 0 (ff09a1e) · 0B (b06a964) · fase 1 (b02d934) · fase 2 + 2b.
DECISÕES PELO PADRÃO: anti-estrobo SUAVIZA + caixa-preta · módulo sem painel · cenas e bancos legíveis · estado atômico (fase 3) · FASE 5:
  mesa num pedido (`/mesa`), solta fios/chaves únicas depois da mescla, trava do show com ordem fixa, PRÓXIMA segue o nome / sai ao apagar,
  `.tmp` limpo ao abrir, estado do servidor sobrevive ao hot-reload, MIDI/roda/teclado = toque, laço do dash não morre (DECISOES "O que
  vale hoje" › Estado atômico › FASE 5).
TESTES: `tests/tudo.sh` (rápido, ~1 min, com o stress rápido); `--lento` = + motor e gestos (85 ok, 0 falha — a `_pele_unica` era o dash
  congelado, consertada; `_roda_no_fio`/`_vazio_abre_menu` ainda podem falhar só em alguns recortes da suíte); `--stress` = +
  `tests/stress.py --stress` (909 s medidos = 63 ok; depois enxuguei ~40 s: monkey, 5 abas, MIDI, escala, motor 10 min). `hypothesis` no .venv (uv).
ARMADILHAS: app do usuário ABERTO na 8765 (dados em ~/.local/share/prisma/) — não tocar. Motor = CÓPIA (escurece 8796, fechar 8797,
  stress 8795; HOME próprio + PRISMA_NO_BROWSER + navegador de mentira). Gestos/stress de navegador = 8799 + CDP 9333 (um de cada vez).
  Teste que recarrega o `dash_server` (importlib.reload): o estado declarado com `_fica` sobrevive — inclusive o `_cfg['tuning_path']`;
  confira que nada grava no `src/tuning.py` do repo (o `stress.py` e o `tudo.sh` acusam). Heredoc com `$$` no Bash é barrado: script .py.
