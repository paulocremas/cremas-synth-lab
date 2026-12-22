#!/bin/bash
# SHOW: abre o PRISMA e REABRE sozinho se ele cair (excecao no loop GL, crash do driver) — sem isso o telao
# fica mostrando a area de trabalho ate' alguem perceber. Sair de proposito (Esc 2 s, fechar pelo dash, Ctrl+C)
# encerra o laco. O app reabre no monitor em que estava (tuning.SAIDA); --monitor aqui manda nele.
#   ./show.sh --app --monitor DP-1     o APP instalado (dist/prisma, com as cenas dele): no PC onde o app mora (o show de 18/12/2026)
#   ./show.sh --monitor HDMI-1         o codigo DESTE repositorio, no branch em que ele estiver, com o src/tuning.py daqui
# (o resto dos argumentos vai pro native_synth.py)     Log: ~/prisma-show.log
cd "$(dirname "$0")"
LOG=${PRISMA_SHOW_LOG:-~/prisma-show.log}
ABRE=(.venv/bin/python src/native_synth.py)
if [ "$1" = --app ]; then shift; ABRE=(dist/prisma/prisma); export PRISMA_NO_UPDATE=1; fi   # no show ninguem quer a janela de versao nova
while true; do
  "${ABRE[@]}" "$@" >> "$LOG" 2>&1
  rc=$?
  case $rc in 0|130|143) break ;; esac   # de proposito: 0 = Esc/dash, 130 = Ctrl+C, 143 = kill
  echo "$(date '+%F %T') native caiu (codigo $rc): reabrindo" | tee -a "$LOG"
  sleep 1
done
