# Revisão de design — DIÁRIO (histórico longo; o HANDOFF fica curto)

## Sessão 1 — 2026-12-03 — fase 0 (pesquisa + diagnóstico)
- Branch `revisao-design` criado a partir de `dashboard-channels-output` (36a3fdb).
- Pesquisa na web → `PESQUISA.md` (inspetor: VCV/TD/Max/Bitwig/Resolume/Figma/Blender + NN/g; cenas: Ableton/Launchpad/QLab/grandMA3/
  Resolume/VDMX/MadMapper/Elektron/Prophet/MIDI Mix; estado atômico: Redux/Elm/event sourcing/CQRS/SSE id/rename+fsync; stress:
  Hypothesis/gremlins/CDP metrics; estrobo: WCAG 2.3.1, Kdenlive, PEAT).
- Fotos: `antes/` = `tests/estetica.py` (19 superfícies) + `tests/paineis_foto.py` (NOVO: painel de cada tipo p1–p7 + cenas p8–p10).
- `INVENTARIO.md`: cada controle do painel e das cenas → o que faz, onde mais existe, se leigo entende, destino.
- `PLANO.md`: fases 0B–6 com as decisões propostas.
- Achados que valem lembrar: evento e MÃO não abrem nada no duplo clique; átomo tem 2 cabeçalhos; clicar numa cena PÕE NO AR;
  nome do banco cortado na barra; a ⚙ da cena abre o editor fora da vista.
- Pista da fase 0B (NÃO provada): `Limiter.step` divide a luminância do quadro lido ASSÍNCRONO (`pv_grab` → renderizado com o ganho
  de 1–2 quadros antes) pelo ganho ATUAL `self.g` → durante o ataque (50 ms) o "raw" calculado salta → inversões falsas → o
  anti-estrobo pode se REALIMENTAR e segurar o master em 0,35. `LIMITS` não existe no `tuning.py` → liga por padrão (on=1, flash=1).
  Também: `FLASH_STEP` 0,10 na MÉDIA do quadro inteiro (WCAG fala de área ≥ ~25% do campo central) — pulso no kick + chimbal dispara.
- `hypothesis` NÃO está no `.venv` (instalar na fase 5: `.venv/bin/pip install hypothesis`; só teste, não vai no app).
