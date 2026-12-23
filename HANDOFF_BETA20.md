ESTADO (23/12/2026, 3º chat): BETA.20 PUBLICADA. Push do master (`f1255ef..016a594`), tag `v0.1.0-beta.20` no `016a594`, workflow ok (linux, windows, release),
pré-lançamento com os 3 arquivos (.deb 89 MB, -setup.exe 161 MB, -windows-portatil.zip 214 MB) e a nota abaixo (aprovada por ele) no lugar da lista automática.
Conferido: o nome velho (`paulocremas/cremas-synth-lab`) redireciona (301) e o `fetch_releases`/`pick_release` da PRÓPRIA beta.19 escolhe a beta.20; a página leiga
publicada lê `paulocremas/prisma` e os 3 `data-asset` batem com os nomes. Smoke do Windows parou no 1º OpenGL (esperado). App local (passo 8, ele escolheu
"recompilar"): `dist/prisma` = build novo `v0.1.0-beta.20-1-g7bfbcd3` (o Ctrl+K que fecha a paleta), conferido abrindo com `PRISMA_HOME` de teste;
o antigo ficou em `dist/prisma.antes-beta20-2026-12-23`. Próximo: a direção nova do mapa (HANDOFF_PAINEL.md, "Rodada 6").
(o roteiro abaixo é histórico)
Nada foi enviado: o `master` local está 23 commits à frente do `origin/master` (`f1255ef`); tudo conferido (ver `HANDOFF_PAINEL.md`, "Rodada 5 — o fim").

## Onde está
- Pasta: `cremas-lab/prisma` (renomeada nesta sessão; era `cremas-lab/cremas-synth-lab`, que agora é só o estudo GLSL/SC, sem git).
- Repo: `paulocremas/prisma` (renomeado no GitHub em 23/12; o nome velho redireciona, então o app beta.19 instalado acha a beta.20). `origin` já aponta pro novo.
- Última release: `v0.1.0-beta.19` (`776c8ce`, ancestral do `master`; 31 commits desde ela). Próxima: **`v0.1.0-beta.20`** (com `-` = pré-lançamento).
- Branches locais que NÃO sobem: `backup-antes-merge-2026-12-22`, `roda-painel`, `so-cenas` (só `master` e a tag).

## Conferido antes de parar (no `fe73ab6`)
- `tests/tudo.sh --lento --stress`: tudo ok menos `stress.py --stress estado` (falha ANTIGA, já no `488ccd4`: id repetido `k1` na mescla de 2 abas;
  servidor; sessão sugerida a ele). O CI não roda o stress: não bloqueia a release, mas dizer a ele que segue aberta.
- Gestos 146 ok; `quadros --contra 488ccd4` = 0; os self-checks do CI (inclusive `src/luzes.py`) ok aqui.
- App local (`dist/prisma` e `~/.local/share/prisma`) = o repo (`cmp`).

## Passos (nesta ordem)
1. `cd ~/Documents/cremas/cremas-lab/prisma && git status` (limpo) e `git log --oneline -1` (= o commit deste arquivo ou depois).
2. Rápido de novo (2 min): `tests/tudo.sh` (sem `--lento`). Mexeu em algo depois? Então `--lento` também.
3. `git push origin master` — sobe os 23 commits; o GitHub Pages refaz o site (`paulocremas.github.io/prisma`, com os links novos e a GPL) em ~1 min.
4. `git tag -a v0.1.0-beta.20 -m "<nota curta>" && git push origin v0.1.0-beta.20` → `.github/workflows/release.yml`: self-checks (Linux e Windows),
   `.deb`, `.exe` (Inno) e o zip portátil, e publica a Release como pré-lançamento (`prerelease` = tag com `-`).
5. Acompanhar: `gh run watch -R paulocremas/prisma` (ou `gh run list -R paulocremas/prisma -L 3`). Falhou = ler o log (`gh run view --log-failed`),
   consertar, commit, e ou apagar a tag e refazer (`git push origin :v0.1.0-beta.20`, `git tag -d ...`) ou ir de `beta.21` — perguntar a ele qual.
   (Windows no CI não tem GPU: o `native_synth.py --selfcheck` para no 1º OpenGL, é esperado.)
6. Depois de publicada: `gh release view v0.1.0-beta.20 -R paulocremas/prisma` (os 3 arquivos: `.deb`, `-setup.exe`, `-windows-portatil.zip`);
   o workflow põe só a lista automática de commits (`generate_release_notes`): trocar pela nota abaixo, depois de ele aprovar o texto
   (`gh release edit v0.1.0-beta.20 -R paulocremas/prisma --notes-file <arquivo>`).
7. Conferir: `curl -s https://api.github.com/repos/paulocremas/cremas-synth-lab/releases?per_page=1` (o nome VELHO, como o app beta.19 pergunta)
   responde com a beta.20 depois do redirecionamento (`curl -sL`); a página leiga mostra os botões de download certos (eles leem `data-asset`).
8. App local (memória "sempre atualizar o binário"): o `dist/prisma` daqui é um build local antigo (VERSION `v0.1.0-beta.10-…-dirty`) com o código do
   repo copiado por cima. PERGUNTAR se ele quer instalar o `.deb` da beta.20 (ou `DIST=<pasta> packaging/build.sh`) antes de mexer.
9. `HANDOFF_PAINEL.md`/este arquivo/memória com "beta.20 publicada" + commit + push.

## Nota de lançamento (rascunho, pra gente leiga; ele pode mudar)
**PRISMA beta.20 — o painel novo**
- O painel virou um **mapa**: cada fonte, efeito, mixer e saída é uma caixa em fila, com a prévia ao vivo; tudo pelo teclado (setas, Enter, `Ctrl+K`)
  ou pelo mouse. A **lente** abre os controles da caixa; **Q** mostra quem mexe em cada coisa; **L** liga um movimento ou um evento num controle.
- Cenas e variações numa gaveta (o botão de cenas).
- **34 efeitos novos**, 9 receitas e 23 transições.
- Do show de 18/12: botão com envelope (ADSR), lista de vídeos por fonte (▶▶ o próximo), MIDI learn de um tiro ou em sessão, e o **PRÉ** (editar a
  próxima cena sem mexer no telão).
- Consertos: os faders da MÃO voltaram a responder ao MIDI; o painel não acumula memória em sessões longas; mexer num fader logo depois do
  BLACKOUT podia reacender o telão.
- O projeto agora se chama **paulocremas/prisma** e é software livre (**GPL-3.0**). Quem tem a beta.19 recebe a atualização normalmente.

## Frase pra colar no chat novo
"Responda em pt-BR. Repo PRISMA em ~/Documents/cremas/cremas-lab/prisma (GitHub paulocremas/prisma), branch master. Faça o push e lance a
v0.1.0-beta.20 seguindo o HANDOFF_BETA20.md, passo a passo; me mostre a nota de lançamento antes de publicar e pergunte antes de mexer no app local."
