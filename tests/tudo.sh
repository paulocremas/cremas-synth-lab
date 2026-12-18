#!/usr/bin/env bash
# TODOS OS TESTES num comando (revisao geral E3, 2026-11-27).
#   tests/tudo.sh           = os RAPIDOS (self-checks puros, ~1 min; nao abrem janela nem navegador)
#   tests/tudo.sh --lento   = + o motor com GL (native --selfcheck: matriz de emergencia, padrao de teste; tests/quadros.py:
#                             o native inteiro desenhando cenas fixas, comparadas com o commit anterior), a CAIXA-PRETA no motor
#                             inteiro (tests/escurece_motor.py, fechar_motor.py, video_motor.py, cenas_motor.py e anda_motor.py, transicoes_motor.py, reabrir_motor.py, mesa_vale_motor.py: copia, portas 8796/8797/8795/8794/8793/8792/8791/8790, sem webcam) e os GESTOS do painel
#                             (tests/dash_gestos.py, Chromium sem tela, ~6 min). Rodar antes de entregar mudanca no dash5.html.
#   tests/tudo.sh --stress  = + os testes de STRESS longos (tests/stress.py --stress, <= 15 min: navegador e motor numa copia).
#                             O stress RAPIDO (so' Python, ~1 min) roda sempre. Da' pra juntar: tudo.sh --lento --stress
# Nenhum grava no src/tuning.py do repositorio (usam tuning temporario); o script confere isso no fim.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
antes=$(sha1sum src/tuning.py)
falhou=()
roda(){ echo "== $*"; if ! "$PY" "$@" > /tmp/prisma-teste.log 2>&1; then tail -15 /tmp/prisma-teste.log; falhou+=("$*"); fi; }
roda src/dash_data.py
roda src/ritmo.py
roda src/arquivo_cenas.py
roda src/copias.py
roda src/caixa_preta.py
roda src/plat.py
roda src/dash_server.py
roda src/telao_sim.py --selfcheck
roda packaging/updater.py
roda packaging/check_imports.py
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
  roda tests/cenas_motor.py
  roda tests/anda_motor.py
  roda tests/gira_motor.py
  roda tests/reabrir_motor.py
  roda tests/mesa_vale_motor.py      # o que esta' na mesa funciona (a lista velha de disponiveis nao esconde nada)
  roda tests/transicoes_motor.py
  export GESTOS_WEBGL=1; roda tests/dash_gestos.py arquivos_pecas; unset GESTOS_WEBGL   # as transicoes rodando na peca (os outros gestos vao sem WebGL)
  echo "== tests/dash_gestos.py (gestos; alguns falham as vezes so' na suite: rode o que falhou sozinho)"
  "$PY" tests/dash_gestos.py | grep -E "^FALHA|^ +->|ok, [0-9]+ falha"; [ "${PIPESTATUS[0]}" = 0 ] || falhou+=("tests/dash_gestos.py")
fi
if [ $stress = 1 ]; then
  echo "== tests/stress.py --stress (<= 15 min)"
  "$PY" tests/stress.py --stress | grep -E "^FALHA|^stress:" ; [ "${PIPESTATUS[0]}" = 0 ] || falhou+=("tests/stress.py --stress")
fi
[ "$antes" = "$(sha1sum src/tuning.py)" ] || falhou+=("um teste MUDOU o src/tuning.py do repositorio")
if [ ${#falhou[@]} -eq 0 ]; then echo "tudo ok"; else printf 'FALHOU: %s\n' "${falhou[@]}"; exit 1; fi
