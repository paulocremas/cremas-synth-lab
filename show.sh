#!/bin/bash
# SHOW: roda o native e REABRE sozinho se ele cair (excecao no loop GL, crash do driver) — sem isso o telao
# fica mostrando a area de trabalho ate' alguem perceber. Sair de proposito (Esc 2 s, fechar pelo dash, Ctrl+C)
# encerra o laco. A saida so' lembra o monitor pela linha de comando: passe aqui.
# Uso: ./show.sh --monitor HDMI-1     (mesmos argumentos do native_synth.py)     Log: ~/prisma-show.log
cd "$(dirname "$0")"
LOG=${PRISMA_SHOW_LOG:-~/prisma-show.log}
while true; do
  .venv/bin/python src/native_synth.py "$@" >> "$LOG" 2>&1
  rc=$?
  case $rc in 0|130|143) break ;; esac   # de proposito: 0 = Esc/dash, 130 = Ctrl+C, 143 = kill
  echo "$(date '+%F %T') native caiu (codigo $rc): reabrindo" | tee -a "$LOG"
  sleep 1
done
