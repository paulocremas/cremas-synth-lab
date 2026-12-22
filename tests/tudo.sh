#!/usr/bin/env bash
# TODOS OS TESTES num comando (revisao geral E3, 2026-11-27).
#   tests/tudo.sh           = os RAPIDOS (self-checks puros, ~1 min; nao abrem janela nem navegador)
#   tests/tudo.sh --lento   = + o motor com GL (native --selfcheck: matriz de emergencia, padrao de teste; tests/quadros.py:
#                             o native inteiro desenhando cenas fixas, comparadas com o commit anterior), a CAIXA-PRETA no motor
#                             inteiro (tests/escurece_motor.py, fechar_motor.py, video_motor.py, cenas_motor.py e anda_motor.py, transicoes_motor.py, reabrir_motor.py, mesa_vale_motor.py, botao_motor.py, lista_motor.py, pre_motor.py: copia, portas 8796/8797/8795/8794/8793/8792/8791/8790/8788/8787/8786, sem webcam) e os GESTOS do painel
#                             (tests/dash_gestos.py, Chromium sem tela, em 2 metades juntas). Rodar antes de entregar mudanca no dash5.html.
#   tests/tudo.sh --stress  = + os testes de STRESS longos (tests/stress.py --stress, <= 15 min: navegador e motor numa copia).
#                             O stress RAPIDO (so' Python, ~1 min) roda sempre. Da' pra juntar: tudo.sh --lento --stress
# Nenhum grava no src/tuning.py do repositorio (usam tuning temporario); o script confere isso no fim.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
antes=$(sha1sum src/tuning.py)
falhou=()
roda(){ echo "== $*"; if ! "$PY" "$@" > /tmp/prisma-teste.log 2>&1; then tail -15 /tmp/prisma-teste.log; falhou+=("$*"); fi; }
# JUNTOS (12-21): cada argumento = um comando, com o proprio log; so' os que nao medem tempo e nao dividem porta (os do motor vao um por vez)
juntos(){ local d i=0 pids=(); d=$(mktemp -d)
  for c in "$@"; do echo "== $c"; $PY $c > "$d/$i" 2>&1 & pids+=($!); i=$((i+1)); done
  i=0; for c in "$@"; do wait "${pids[$i]}" || { echo "-- $c"; grep -E "^FALHA|^ +->|ok, [0-9]+ falha" "$d/$i" || tail -15 "$d/$i"; falhou+=("$c"); }; i=$((i+1)); done; rm -rf "$d"; }
juntos src/dash_data.py src/ritmo.py src/arquivo_cenas.py src/copias.py src/caixa_preta.py src/plat.py src/dash_server.py \
  "src/telao_sim.py --selfcheck" packaging/updater.py packaging/check_imports.py tests/mapa_layout.py   # mapa_layout = o layout do painel novo no node
roda tests/stress.py
roda tests/leitor.py
lento=0; stress=0
for a in "$@"; do case "$a" in --lento) lento=1;; --stress) stress=1;; esac; done
if [ $lento = 1 ]; then
  roda src/native_synth.py --selfcheck
  roda tests/quadros.py --anterior   # o motor de verdade: cenas fixas iguais as do commit anterior (~1 min)
  roda tests/transicoes.py           # cada .glsl: comeca e acaba igual as cenas, nao pisca, custo na placa
  roda tests/escurece_motor.py
  roda tests/fechar_motor.py
  roda tests/video_motor.py
  roda tests/anda_motor.py
  roda tests/gira_motor.py
  roda tests/botao_motor.py          # o botao com a forma (ADSR) no motor: o sinal e a saida seguem a curva
  roda tests/lista_motor.py          # a lista da fonte: troca sem preto, so' o video do ar com leitor, gravada na cena
  roda tests/transicoes_motor.py
  # estes nao medem tempo: juntos (arquivo de cenas; reabrir = como estava; o que esta' na mesa funciona; PRE: editar a PROXIMA nao muda um byte da saida)
  juntos tests/cenas_motor.py tests/reabrir_motor.py tests/mesa_vale_motor.py tests/pre_motor.py
  export GESTOS_WEBGL=1; roda tests/dash_gestos.py arquivos_pecas; unset GESTOS_WEBGL   # as transicoes rodando na peca (os outros gestos vao sem WebGL)
  echo "== tests/dash_gestos.py (gestos, em 2 metades juntas; o que falhar na suite roda de novo SOZINHO: so' conta se falhar tambem ali)"
  d=$(mktemp -d); "$PY" tests/dash_gestos.py 1/2 > "$d/1" 2>&1 & p1=$!; "$PY" tests/dash_gestos.py 2/2 > "$d/2" 2>&1 & p2=$!   # (3 juntas: carga 59 em 12 nucleos, 9 falhas de tempo)
  wait $p1; r1=$?; wait $p2; r2=$?; grep -hE "ok, [0-9]+ falha" "$d"/*
  for i in 1 2; do r=r$i; [ "${!r}" = 0 ] || grep -q "^FALHA _" "$d/$i" || { tail -15 "$d/$i"; falhou+=("tests/dash_gestos.py $i/2 (parou no meio)"); }; done
  for g in $(grep -hoE "^FALHA _[a-z0-9_]+" "$d"/* | sed "s/^FALHA _//"); do roda tests/dash_gestos.py "$g"; done; rm -rf "$d"
fi
if [ $stress = 1 ]; then
  echo "== tests/stress.py --stress (<= 15 min)"
  "$PY" tests/stress.py --stress | grep -E "^FALHA|^stress:" ; [ "${PIPESTATUS[0]}" = 0 ] || falhou+=("tests/stress.py --stress")
fi
[ "$antes" = "$(sha1sum src/tuning.py)" ] || falhou+=("um teste MUDOU o src/tuning.py do repositorio")
if [ ${#falhou[@]} -eq 0 ]; then echo "tudo ok"; else printf 'FALHOU: %s\n' "${falhou[@]}"; exit 1; fi
