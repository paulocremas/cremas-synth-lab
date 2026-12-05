ESTADO: FEITO (fases 0–6, 05/12; branch `revisao-design` SEM push — o merge no `master`/`dashboard-channels-output` espera o usuário)
FASE ATUAL: nenhuma · PRÓXIMO PASSO: as decisões PENDENTES do usuário (BACKLOG › "Revisão de design … o que ficou"): (1) canvas com show
  grande — medir no app com GPU antes de otimizar?; (2) trackers super precisos — plano próprio, antes ou depois do merge?; (3) manter as 2
  decisões da fase 5 (cabo pro nó apagado por outra aba some; PRÓXIMA sai ao apagar a cena dela)?; (4) 4d, dash em arquivos?; (5) rotas sem tela.
BOOK: `design/revisao-design/index.html` (local, abre direto; antes/depois, decisões pelo padrão com como reverter, números, bugs). Não publicado.
FEITO na 6: CLAUDE.md, DECISOES ("decididas pelo padrão" numerada), BACKLOG, memória `prisma-revisao-design`, o book. Achados e consertados:
  regressão da 4a no CSS (títulos da lista da roda; self-check das chaves do CSS) e, com a máquina carregada, o 409 da base parada na
  mescla de duas abas (foto da base por aba, `_mesa['fotos']`); o teste `midi` com controle de piso. Entregue no app (dist + pasta de dados).
TESTES: `tests/tudo.sh --lento --stress` = tudo ok em 05/12 (gestos 85 ok, stress 63 ok / 855 s, 23 min), com o app do usuário aberto.
ARMADILHAS: app do usuário ABERTO na 8765 (dados em ~/.local/share/prisma/) — não tocar. Motor = CÓPIA (escurece 8796, fechar 8797,
  stress 8795; HOME próprio + PRISMA_NO_BROWSER + navegador de mentira). Navegador de teste = 8799 + CDP 9333 (um de cada vez).
  Nada pode gravar no `src/tuning.py` do repo (o `tudo.sh` e o `stress.py` acusam). Heredoc com `$$` no Bash é barrado: script .py.
  Cortar código no dash5 = conferir o bloco INTEIRO (2 cortes pela metade passaram calados: `portXY` na 4a, a regra CSS achada na 6).
