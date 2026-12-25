#!/usr/bin/env python3
"""Sintese de imagem nativa: webcam ou tela (ffmpeg) + audio do sistema (parec/PulseAudio)
alimentando shaders/image.frag numa janela OpenGL, sem navegador nenhum no meio.

Layout: este arquivo + dash_server/dash_data/tuning vivem em src/; os .frag em shaders/
(image.frag + presets/*.frag); dash.html e favicon.png na raiz.

Uso: .venv/bin/python src/native_synth.py [--screen [--source NOME]] [--fullscreen | --monitor [NOME]]
"""
import argparse
import collections
import colorsys
import copy
import ctypes
import importlib
import glob
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback

import numpy as np
# WM_CLASS da janela de saida = a do dash (--class no dash_server) -> uma pilha so' na barra
os.environ.setdefault('SDL_VIDEO_X11_WMCLASS', 'prisma')
# NVIDIA: esperar a placa/o vblank DORMINDO. Sem isto o glFinish do QUADRO TARDE gira em falso: motor a 118% de um nucleo na janela com
# vsync, 56% com (medido 2026-12-16, mesmo atraso, 0,1% de quadros perdidos). So' vale antes de a libGL carregar; outras placas ignoram.
os.environ.setdefault('__GL_YIELD', 'USLEEP')
import pygame
import OpenGL
# checagem de erro do PyOpenGL = 1 glGetError extra por chamada (~25% de cada uma, centenas por frame).
# Erro de compilacao de shader nao depende disso (glGetShaderiv). PRISMA_GL_CHECK=1 religa pra depurar.
OpenGL.ERROR_CHECKING = bool(os.environ.get('PRISMA_GL_CHECK'))
from OpenGL.GL import *

# SEM .pyc: o hot-reload (importlib.reload) reaproveita o .pyc quando o arquivo e' regravado no MESMO SEGUNDO com o MESMO
# TAMANHO (o cache do Python so' confere segundo inteiro + tamanho) — o dash gravava PIXEL_MAP "on": 0 -> 1 ou um knob
# 0.501 -> 0.502 logo depois de outra gravacao e o native voltava pro valor VELHO, com o arquivo e o dash dizendo o novo.
sys.dont_write_bytecode = True
if __name__ == '__main__' and '--selfcheck' not in sys.argv:   # (antes do import: um tuning.py estragado volta da copia; bom = mais uma copia)
    import copias
    copias.ao_abrir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tuning.py'))
import tuning
import dash_server
import dash_data
import plat   # Linux x Windows: monitores, captura, audio, pipes (ver plat.py)
import luzes  # refletores/fitas LED (Art-Net) seguindo a saida + o som
import ritmo  # BPM/fase (TAP, troca no compasso) + tom da musica (cor do tom)
import caixa_preta  # (fase 0B) a saida escureceu? os ultimos 30 s e os CULPADOS em ordem

plat.init_process()   # Windows: DPI-aware (pixel fisico; senao o pixel map nao e' 1:1)

_HERE = os.path.dirname(os.path.abspath(__file__))          # src/
_ROOT = os.path.dirname(_HERE)                              # raiz do repo
SHADERS_DIR = os.path.join(_ROOT, 'shaders')               # image.frag + presets/*.frag
MEDIA_DIR = os.path.join(_ROOT, 'media')                    # galeria da aba Visuais (imgs/videos)
TRANS_DIR = os.path.join(_ROOT, 'transitions')             # galeria "Transições": *.glsl
TUNING_PATH = os.path.join(_HERE, 'tuning.py')
# hot-reload por mtime, junto com o tuning.py: editar e salvar aplica na hora, sem re-executar.
# dash_server: para o servidor antigo e sobe um novo (o SSE do browser reconecta sozinho).
# dash_data: so importlib.reload (chamado por dash_data.audio_dash_data, nao por nome fixo).
# native_synth.py em si -> watch_synth.sh (restart do processo).
DASH_SERVER_PATH = os.path.join(_HERE, 'dash_server.py')
DASH_DATA_PATH = os.path.join(_HERE, 'dash_data.py')

# de quantos em quantos chunks de audio (~23ms) o dash (terminal + HTTP) recalcula/redesenha.
# menor = mais rapido, mas a analise de imagem (~16ms) roda dentro do audio_thread e nao pode
# passar do budget do chunk. 3 -> ~14 Hz. 1 seria ~43 Hz e arrisca atrasar a leitura do parec.
DASH_EVERY_N_CHUNKS = 2   # analise de imagem pro dash a cada 2 chunks de audio (~21 Hz)

# resolucao do conteudo (textura de TODA fonte); recalculada no --screen. 1280x720 = a camera do palco em 720p60 MJPEG
# (plat.cam_input_args); PC fraco: CONTENT_RES = (640, 480) no tuning.py (vale ao reabrir)
WIDTH, HEIGHT = getattr(tuning, 'CONTENT_RES', (1280, 720))
# camera do palco: controles TRAVADOS (luz de show engana o automatico). Chave = pedaco do nome da camera
# (`v4l2-ctl --list-devices`); valores = nomes/limites do `v4l2-ctl -d /dev/videoN -l`. Sobrescreve com
# CAM_PRESET no tuning.py: salvar ja' reaplica. Exposicao em 1/10 ms: 166 = 1/60 s (o teto a 60 fps), 83 = 1/120 s
# (rede 60 Hz pisca a 120 Hz: multiplo de 83 nao tremula). focus_absolute 0 = infinito (palco a varios metros).
CAM_PRESET = {'C922': {'power_line_frequency': 2, 'auto_exposure': 1, 'exposure_dynamic_framerate': 0,
                       'exposure_time_absolute': 166, 'gain': 64, 'white_balance_automatic': 0,
                       'white_balance_temperature': 4000, 'focus_automatic_continuous': 0, 'focus_absolute': 0}}
# CAMERA PELO NOME: {id da fonte na cena: pedaco do nome da camera}. A cena guarda 'webcam:/dev/video0', mas o numero
# muda a cada plugada (e o 0 costuma ser a webcam do notebook): com CAM_NAME = {'/dev/video0': 'C922'} no tuning.py, a
# fonte '/dev/video0' abre a C922 onde ela estiver, e reencontra depois de uma queda do USB (_cam_device). So' a fonte
# listada e' redirecionada: uma 2a camera na mesma cena segue pelo caminho dela. CAM_NAME = 'C922' (so' o nome) = a
# fonte da camera padrao (plat.default_cam: '/dev/video0').
CAM_NAME = {}
WIN_W, WIN_H = WIDTH, HEIGHT  # resolucao da janela; recalculada no --fullscreen
# CANVAS = o contorno das TELAS do palco fisico (tuning.SCREENS, dash v2 > Saida; ver _stage) ou,
# com o PIXEL MAP ligado (telao), o RASTER dele inteiro; encaixado na janela com barras. FIT_W:FIT_H =
# o aspecto que o 'fit' das fontes mira (o do canvas; sem telas, o da janela) — recalculado a cada frame
FIT_W, FIT_H = WIN_W, WIN_H
# MISTURA (texturas das camadas, u_resolution dos shaders da pilha) = a janela
CMP_W, CMP_H = WIN_W, WIN_H
FRAME_SIZE = WIDTH * HEIGHT * 3  # rgb24
SIM_W, SIM_H = WIDTH // 4, HEIGHT // 4  # grade da simulacao de fumaca — Jacobi nao precisa de
# resolucao de tela, so de mais iteracoes; recalculada junto com WIDTH/HEIGHT em main()
FRAG_PATH = os.path.join(SHADERS_DIR, 'image.frag')

MAX_CHANNELS = 8  # teto do array u_chan/u_chan_hit no shader; tuning.CHANNELS pode ter menos


VERT_SRC = """
attribute vec2 a_pos;
void main() { gl_Position = vec4(a_pos, 0.0, 1.0); }
"""

# --- TRANSIÇÕES entre SETS (galeria "Transições" no dash). Um arquivo transitions/*.glsl e' so
# uma func `vec4 transition(vec2 uv)` estilo gl-transitions; aqui embrulhamos num harness com
# getFromColor (imagem FINAL que sai, capturada da tela) / getToColor (o set novo) / progress,
# e rodamos como o ultimo passe do frame na troca de set (ver main()). Cabecalho "// ms: N" =
# duracao (ausente -> 400).
_TRANS_HEAD = """\
#ifdef GL_ES
precision highp float;
#endif
uniform vec2 u_resolution;
uniform float u_progress;
uniform sampler2D u_from;
uniform sampler2D u_to;
#define progress u_progress
vec4 getFromColor(vec2 uv) { return texture2D(u_from, uv); }
vec4 getToColor(vec2 uv) { return texture2D(u_to, uv); }
"""
_TRANS_TAIL = "\nvoid main() { gl_FragColor = transition(gl_FragCoord.xy / u_resolution.xy); }\n"
_trans_ms_cache = {}


def _wrap_transition(src):
    return _TRANS_HEAD + "\n" + src + _TRANS_TAIL


def _transition_ms(path):
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return 400
    if key not in _trans_ms_cache:
        try:
            head = open(path, encoding='utf-8').read(2000)
        except OSError:
            head = ''
        m = re.search(r'//\s*ms:\s*(\d+)', head)
        _trans_ms_cache[key] = int(m.group(1)) if m else 400
    return _trans_ms_cache[key]


def _resolve_transition(tn):
    """(caminho_abs, ms) da transicao `tn` ('<x>.glsl'), ou (None, 0) = corte seco ('none',
    vazio ou arquivo sumido). Quem resolve '' -> TRANSITION_DEFAULT e' dash_server.scene_transition_name."""
    tn = str(tn or 'none')
    if tn == 'none':
        return (None, 0)
    p = os.path.join(TRANS_DIR, os.path.basename(tn))
    return (p, _transition_ms(p)) if os.path.isfile(p) else (None, 0)

# --- FUMAÇA (EFEITO 6 do Caos.frag): simulação de fluido de verdade — Stable Fluids
# (Jos Stam, "Real-Time Fluid Dynamics for Games", 1999) + confinamento de vorticidade
# (Fedkiw/Stam, pra repor o detalhe turbulento que a advecção discretizada apaga sozinha).
# Roda numa GRADE PRÓPRIA menor que o conteúdo (SIM_W x SIM_H — Jacobi não precisa de
# resolução de tela, só de mais iterações; ver main()) em 7 passes por frame:
#   1. ADVECT_VEL   — velocidade se advecta por si mesma (semi-Lagrangiana) + empuxo (a
#                      densidade guia: mais densa/"quente" perto da fonte sobe mais rápido)
#                      + impulso onde o vídeo real tem movimento (frame atual x anterior)
#   2. VORTICITY    — rotacional da velocidade (curl escalar em 2D)
#   3. CONFINEMENT  — soma de volta o giro que a advecção discreta amortece sozinha
#   4. DIVERGENCE   — quanto a velocidade "nasce/some" em cada célula (devia ser 0: fluido
#                      incompressível)
#   5. PRESSURE     — resolve ∇²p = ∇·u por relaxação de Jacobi (PRESSURE_ITERS iterações,
#                      ping-pong) pra achar a pressão que cancela essa divergência
#   6. PROJECT      — tira o gradiente de pressão da velocidade -> campo sem divergência
#   7. ADVECT_DENS  — densidade (o que a gente VÊ) se advecta pelo campo final + injeção de
#                      movimento + decaimento
# Resultado (densidade 0..1 em .r) disponível pra QUALQUER preset via
# `uniform sampler2D u_texture_smoke;` (ver Caos.frag) — o preset nem sabe que tem um
# solver de Navier-Stokes por trás, só lê uma textura.
_SIM_HEAD = """
#ifdef GL_ES
precision highp float;
#endif
uniform vec2 u_res;
"""

SIM_ADVECT_VEL_SRC = _SIM_HEAD + """
uniform float u_dt;
uniform sampler2D u_vel;          // velocidade do frame anterior
uniform sampler2D u_density;      // densidade do frame anterior (guia o empuxo)
uniform sampler2D u_texture_0;    // frame de video atual (full-res)
uniform sampler2D u_texture_prev; // frame de video anterior

float random(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 vel = texture2D(u_vel, uv).xy;

    // ADVECCAO SEMI-LAGRANGIANA (Stam): em vez de empurrar a grade pra frente (instavel),
    // pergunta "de onde essa particula veio ha um instante?" e le a velocidade de la
    vec2 back_uv = uv - vel * u_dt;
    vec2 advected = texture2D(u_vel, back_uv).xy;

    // EMPUXO: densidade = proxy de "calor" perto da fonte -> acelera pra cima (+y na
    // convencao de tela do Caos.frag). decai sozinha conforme sobe, como esfriar subindo.
    float density = texture2D(u_density, uv).r;
    advected.y += 1.4 * density * u_dt; // <- edita aqui: forca do empuxo

    // IMPULSO: onde o video tem movimento de verdade, a fonte "sopra" ar
    vec3 cur = texture2D(u_texture_0, uv).rgb;
    vec3 prev = texture2D(u_texture_prev, uv).rgb;
    float motion = clamp(length(cur - prev) * 3.0, 0.0, 1.0); // <- edita aqui: sensibilidade
    vec2 jitter = vec2(random(uv + u_dt) - 0.5, random(uv * 1.7 + u_dt) - 0.5);
    advected += (jitter * 0.6 + vec2(0.0, 0.8)) * motion * u_dt; // <- edita aqui: forca do sopro

    gl_FragColor = vec4(advected, 0.0, 1.0);
}
"""

SIM_VORTICITY_SRC = _SIM_HEAD + """
uniform sampler2D u_vel;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 texel = 1.0 / u_res;
    float vx1 = texture2D(u_vel, uv + vec2(0.0, texel.y)).x;
    float vx2 = texture2D(u_vel, uv - vec2(0.0, texel.y)).x;
    float vy1 = texture2D(u_vel, uv + vec2(texel.x, 0.0)).y;
    float vy2 = texture2D(u_vel, uv - vec2(texel.x, 0.0)).y;
    float curl = (vy1 - vy2) - (vx1 - vx2); // rotacional 2D (escalar)
    gl_FragColor = vec4(curl, 0.0, 0.0, 1.0);
}
"""

SIM_CONFINEMENT_SRC = _SIM_HEAD + """
uniform float u_dt;
uniform sampler2D u_vel;
uniform sampler2D u_vorticity;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 texel = 1.0 / u_res;
    float cL = texture2D(u_vorticity, uv - vec2(texel.x, 0.0)).x;
    float cR = texture2D(u_vorticity, uv + vec2(texel.x, 0.0)).x;
    float cB = texture2D(u_vorticity, uv - vec2(0.0, texel.y)).x;
    float cT = texture2D(u_vorticity, uv + vec2(0.0, texel.y)).x;
    float cC = texture2D(u_vorticity, uv).x;

    // gradiente da MAGNITUDE da vorticidade -> aponta pro centro de cada redemoinho
    vec2 grad = 0.5 * vec2(abs(cR) - abs(cL), abs(cT) - abs(cB));
    vec2 n = grad / (length(grad) + 1e-5);

    // forca de confinamento (Fedkiw/Stam): repoe o detalhe turbulento que a advecao
    // discreta apaga sozinha — sem isso a fumaca fica "lisa demais" depois de alguns frames
    vec2 force = 6.0 * u_dt * vec2(n.y * cC, -n.x * cC); // <- edita aqui: 6.0 = forca do confinamento

    vec2 vel = texture2D(u_vel, uv).xy + force;
    gl_FragColor = vec4(vel, 0.0, 1.0);
}
"""

SIM_DIVERGENCE_SRC = _SIM_HEAD + """
uniform sampler2D u_vel;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 texel = 1.0 / u_res;
    float L = texture2D(u_vel, uv - vec2(texel.x, 0.0)).x;
    float R = texture2D(u_vel, uv + vec2(texel.x, 0.0)).x;
    float B = texture2D(u_vel, uv - vec2(0.0, texel.y)).y;
    float T = texture2D(u_vel, uv + vec2(0.0, texel.y)).y;
    float div = 0.5 * ((R - L) + (T - B));
    gl_FragColor = vec4(div, 0.0, 0.0, 1.0);
}
"""

SIM_PRESSURE_SRC = _SIM_HEAD + """
uniform sampler2D u_pressure;
uniform sampler2D u_divergence;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 texel = 1.0 / u_res;
    float L = texture2D(u_pressure, uv - vec2(texel.x, 0.0)).x;
    float R = texture2D(u_pressure, uv + vec2(texel.x, 0.0)).x;
    float B = texture2D(u_pressure, uv - vec2(0.0, texel.y)).x;
    float T = texture2D(u_pressure, uv + vec2(0.0, texel.y)).x;
    float div = texture2D(u_divergence, uv).x;
    float p = (L + R + B + T - div) * 0.25; // relaxacao de Jacobi pra ∇²p = ∇·u
    gl_FragColor = vec4(p, 0.0, 0.0, 1.0);
}
"""

SIM_PROJECT_SRC = _SIM_HEAD + """
uniform sampler2D u_vel;
uniform sampler2D u_pressure;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 texel = 1.0 / u_res;
    float L = texture2D(u_pressure, uv - vec2(texel.x, 0.0)).x;
    float R = texture2D(u_pressure, uv + vec2(texel.x, 0.0)).x;
    float B = texture2D(u_pressure, uv - vec2(0.0, texel.y)).x;
    float T = texture2D(u_pressure, uv + vec2(0.0, texel.y)).x;
    vec2 vel = texture2D(u_vel, uv).xy - 0.5 * vec2(R - L, T - B); // projeta pra campo sem divergencia
    gl_FragColor = vec4(vel, 0.0, 1.0);
}
"""

SIM_ADVECT_DENS_SRC = _SIM_HEAD + """
uniform float u_dt;
uniform sampler2D u_vel;
uniform sampler2D u_density;
uniform sampler2D u_texture_0;
uniform sampler2D u_texture_prev;

void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 vel = texture2D(u_vel, uv).xy;
    vec2 back_uv = uv - vel * u_dt;
    float old = texture2D(u_density, back_uv).r;

    vec3 cur = texture2D(u_texture_0, uv).rgb;
    vec3 prev = texture2D(u_texture_prev, uv).rgb;
    float motion = clamp(length(cur - prev) * 3.0, 0.0, 1.0); // <- edita aqui: sensibilidade

    float density = clamp(old * 0.985 + motion * 0.6, 0.0, 1.0); // <- edita aqui: decaimento / injecao
    gl_FragColor = vec4(density, density, density, 1.0);
}
"""

PRESSURE_ITERS = 20  # <- edita aqui: mais = fumaca "gruda" menos, mas cada um custa 1 passe

# --- FUMAÇA "de verdade" (EFEITO 6 do Caos.frag / Fumaca.frag). A sim de fluido acima
# (Stable Fluids) virou o EFEITO 7 "SILHUETA" — interessante mas nao parece fumaca (grade
# baixa + confinamento de vorticidade forte = blobs grandes, nao fibras finas).
# Essa aqui e' proceduralizada: motion (frame atual x anterior) decide ONDE nasce densidade;
# a FORMA de como ela se move usa "turbulence" (tecnica classica de fogo/fumaca/fluido em
# shader 2D barato — ver GM Shaders "Xor", mini.gmshaders.com/p/turbulence): desloca a
# posicao de LEITURA com senos cuja fase e' a propria posicao girada por uma matriz de
# rotacao que acumula giro a cada iteracao (frequencia sobe, amplitude cai — como fBm, so
# que deformando coordenada em vez de somar ruido). Sozinha, sem ruido aleatorio nenhum, ja
# da o jeito "puxado"/fibroso que curl noise generico nao dava. + difusao (4 vizinhos) +
# decaimento nao-uniforme (esse sim usa ruido, so pra variar quanto tempo cada "fio" dura).
# Roda numa unica textura, na resolucao do CONTEUDO (1 passe so' — ver p_fumaca/u_fumaca em main()).
SMOKE_SRC = """
#ifdef GL_ES
precision mediump float;
#endif
uniform vec2 u_resolution;
uniform float u_time;
uniform sampler2D u_texture_0;    // frame atual
uniform sampler2D u_texture_prev; // frame de 1 iteracao atras (mesma fonte)
uniform sampler2D u_smoke_prev;   // buffer de fumaca do frame anterior (ping-pong)

float random(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

// so' pro decaimento nao-uniforme (passo 3) — a advecao em si usa turbulence(), nao isso
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    float a = random(i), b = random(i + vec2(1.0, 0.0));
    float c = random(i + vec2(0.0, 1.0)), d = random(i + vec2(1.0, 1.0));
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(a, b, u.x) + (c - a) * u.y * (1.0 - u.x) + (d - b) * u.x * u.y;
}

void main() {
    vec2 uv = gl_FragCoord.xy / u_resolution;
    vec2 texel = 1.0 / u_resolution;

    // 1) MOVIMENTO: diferenca de cor entre o frame atual e o anterior = objeto se mexendo ali
    vec3 cur = texture2D(u_texture_0, uv).rgb;
    vec3 prev = texture2D(u_texture_prev, uv).rgb;
    float motion = clamp(length(cur - prev) * 3.0, 0.0, 1.0); // <- edita aqui: sensibilidade

    // 2) ADVECCAO por TURBULENCIA — 5 iteracoes de "seno com fase = posicao girada":
    float local = texture2D(u_smoke_prev, uv).r; // densidade aqui ANTES de deslocar, so pra guiar a subida
    vec2 tp = uv * 3.0 + u_time * 0.1;
    float freq = 2.0;
    mat2 rot = mat2(0.6, -0.8, 0.8, 0.6);
    vec2 turb = vec2(0.0);
    for (int i = 0; i < 5; i++) {                  // <- edita aqui: mais iteracoes = mais fibra fina (mais caro)
        float phase = freq * (rot * tp).y + 0.4 * u_time + float(i);
        turb += rot[0] * sin(phase) / freq;
        rot *= mat2(0.6, -0.8, 0.8, 0.6);
        freq *= 1.4;
    }
    vec2 wind = turb * 0.025;                      // <- edita aqui: 0.025 = forca da turbulencia
    wind.y += 0.004 + 0.012 * local;                // <- edita aqui: fumaca densa (perto da fonte) sobe mais rapido

    // difusao: mistura o centro com 4 vizinhos -> a fumaca dissolve/amacia em vez de ficar
    // com cara de ruido estatico (sem isso cada "fio" fica com borda dura)
    float old = texture2D(u_smoke_prev, uv + wind).r * 0.4
              + texture2D(u_smoke_prev, uv + wind + vec2(texel.x, 0.0)).r * 0.15
              + texture2D(u_smoke_prev, uv + wind - vec2(texel.x, 0.0)).r * 0.15
              + texture2D(u_smoke_prev, uv + wind + vec2(0.0, texel.y)).r * 0.15
              + texture2D(u_smoke_prev, uv + wind - vec2(0.0, texel.y)).r * 0.15;

    // 3) DECAIMENTO NAO-UNIFORME: um ruido lento e grande decide quais "fios" de fumaca
    // duram mais e quais dissipam rapido — sem isso tudo desbota junto e parece um filtro
    // de video, nao fumaca de verdade
    float clump = vnoise(uv * 2.0 - u_time * 0.03);
    float decay = mix(0.945, 0.975, clump);              // <- edita aqui: 0.945 dissipa rapido .. 0.975 dura mais
    float density = clamp(old * decay + motion * 0.5, 0.0, 1.0); // <- edita aqui: 0.5 = injecao no movimento

    gl_FragColor = vec4(density, density, density, 1.0);
}
"""

state = {'frame': np.zeros(FRAME_SIZE, dtype=np.uint8), 'amp': 0.0, 'bass': 0.0, 'mid': 0.0, 'treble': 0.0,
         'kick': 0.0, 'beats': 0.0, 'build': 0.0, 'dominant': (0.5, 0.5, 0.5),
         # ritmo.py: u_bpm, posicao na batida/compasso (0..1, calculada no render) e o TOM (matiz da cor
         # do tom, menor 0/1, confianca 0..1)
         'bpm': 0.0, 'beat': 0.0, 'bar': 0.0, 'key_hue': 0.0, 'key_minor': 0.0, 'key_conf': 0.0,
         'bpos': 0.0, 'phrase': 0.0, 'now_t': 0.0, 'ev': {}, 'energia': 0.0,   # batidas desde o '1', continuo (relogio dos LFOs do dash v4; sem tempo = 120 BPM)
         # faixas finas de mixagem (Sub-bass..Air) — controlam u_subbass..u_air no shader
         'subbass': 0.0, 'lowmid': 0.0, 'midrange': 0.0, 'highmid': 0.0, 'presence': 0.0,
         'treble_hi': 0.0, 'brilho': 0.0, 'air': 0.0, 'spectrum': [], 'image': {}, 'bounce_busy': [],
         'audio_source': '', 'video': None, 'video_label': '', 'video_id': '', 'output': {},
         # canais por instrumento (ver tuning.CHANNELS) — controlam u_chan/u_chan_hit no shader
         'chan': [0.0] * MAX_CHANNELS, 'chan_hit': [0.0] * MAX_CHANNELS,
         # transicao de midia em andamento: None ou {'path','ms','from' (frame A),'t0'} — o
         # video_thread poe na troca, o loop GL roda o passe FBO e limpa quando progress>=1.
         'transition': None}
running = True


def get_screen_size():
    return plat.screen_size()


def get_monitors(virtual=True):
    """Nome, w, h, x, y, primario de cada saida conectada (ordem do xrandr) + o telao VIRTUAL do
    simulador (src/telao_sim.py aberto; virtual=True, a direita da tela — dash_data.virtual_outputs).
    virtual=False = so' as reais (captura de tela)."""
    monitors = plat.monitors()
    if virtual:
        right = max((m['x'] + m['w'] for m in monitors), default=0)   # o telao virtual comeca a direita
        monitors += [{k: v[k] for k in ('name', 'w', 'h', 'x', 'y', 'primary', 'virtual')}
                     for v in dash_data.virtual_outputs(right)]
    return monitors


def pick_monitor(name=None, virtual=False):
    monitors = get_monitors(virtual)
    if not monitors:
        return None
    if name:
        for m in monitors:
            if m['name'] == name:
                return m
        raise SystemExit(f'monitor "{name}" nao encontrado. Disponiveis: {[m["name"] for m in monitors]}')
    non_primary = [m for m in monitors if not m['primary']]
    return non_primary[0] if non_primary else monitors[0]


def resolve_output(cfg):
    """cfg: {'monitor': nome ou '', 'fullscreen': bool, 'w': int, 'h': int} -> (win_w, win_h,
    pos, flags, label). Unifica o que antes era so --monitor/--fullscreen/janela default no
    arranque — agora tambem serve pra reconfigurar ao vivo (barra "saida" no dash)."""
    flags = pygame.OPENGL | pygame.DOUBLEBUF
    if cfg.get('monitor') == dash_data.PIN_MON:   # POR CIMA DO PRISMA: sempre no topo, ancorada no dash (dash_data.pin_rect)
        x, y, win_w, win_h = dash_data.pin_rect(cfg.get('pin'))
        return win_w, win_h, (x, y), flags | pygame.NOFRAME, 'por cima do PRISMA'
    monitors = get_monitors()
    mon = next((m for m in monitors if m['name'] == cfg.get('monitor')), None) if cfg.get('monitor') else None
    if cfg.get('fullscreen') and not mon:
        win_w, win_h = get_screen_size()
        pos = (0, 0)
        flags |= pygame.FULLSCREEN | pygame.NOFRAME
        label = 'fullscreen (tela toda)'
    elif mon:
        pos = (mon['x'], mon['y'])
        flags |= pygame.NOFRAME  # sem WM decorando: a posicao (via env var) precisa bater certinho
        if cfg.get('fullscreen') and mon.get('virtual'):   # telao do simulador: so' o tamanho (o WM
            win_w, win_h = mon['w'], mon['h']             # puxa uma tira pra tela; o resto fica fora)
            label = f"telão virtual {mon['name']}"
        elif cfg.get('fullscreen'):
            win_w, win_h = mon['w'], mon['h']
            label = f"fullscreen {mon['name']}"
        else:
            win_w = max(160, int(cfg.get('w') or mon['w']))
            win_h = max(120, int(cfg.get('h') or mon['h']))
            label = f"janela {win_w}x{win_h} em {mon['name']}"
    else:
        win_w = max(160, int(cfg.get('w') or WIDTH))
        win_h = max(120, int(cfg.get('h') or HEIGHT))
        pos = (0, 0)
        label = f'janela {win_w}x{win_h}'
    return win_w, win_h, pos, flags, label


def _wm_fullscreen():
    """Pede tela cheia ao gerenciador de janelas (_NET_WM_STATE_FULLSCREEN): so' NOFRAME no
    tamanho do monitor fica ATRAS da barra de tarefas do Cinnamon; com o estado fullscreen a
    saida cobre a barra, como o --kiosk fazia no dash. Sem wmctrl: fica como antes."""
    wid = pygame.display.get_wm_info().get('window')
    if not wid:
        return
    pygame.event.pump()   # janela mapeada antes do pedido
    try:
        subprocess.run(['wmctrl', '-i', '-r', hex(wid), '-b', 'add,fullscreen'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        pass


# --- QUADRO O MAIS TARDE POSSIVEL (12/2026, atraso camera -> saida). Antes: o quadro comecava num prazo do relogio, sem
# relacao com o vblank, e a troca ia pra fila do driver (NVIDIA: ate' 2-3 quadros) -> a imagem da camera chegava na
# tela 1 a 3 quadros depois de ser pega. Agora: glFinish depois do flip (a troca acontece = o vblank; nada na fila) e o
# proximo quadro so' COMECA `lead` antes do proximo vblank (lead = o trabalho medido, p90, + LATE_MARGIN_S): pega o
# quadro mais novo da camera ~lead ms antes dele aparecer. Medido aqui (60 Hz, NVIDIA, Cinnamon): a espera na troca
# caiu de 14,5 ms pra 1,9 ms, sem quadro perdido. Sem vsync (janela escondida, driver sem) = o ritmo pelo relogio de antes.
# per = periodo do vblank medido ao abrir a janela; fw = espera media na troca (s); tv = a troca anterior; m = a folga de agora
VSYNC = {'per': None, 'fw': 0.002, 'tv': 0.0, 'm': 0.002}
LATE_MARGIN_S = 0.002                # folga MINIMA do quadro: o trabalho pode variar isso sem perder o vblank


def late_margin(m, dt, per, vb):
    """Folga (s) depois de uma troca que veio `dt` s depois da anterior. Com compositor (Cinnamon, DWM) o prazo de
    verdade e' o DELE, alguns ms antes do vblank e variando (medido: 6% dos quadros perdidos com 2 ms de folga, mesmo
    acabando 3 ms antes): perdeu um vblank = +1,5 ms; cada quadro sem perder = -0,002 ms (~1 perda a cada 8 s no maximo,
    se o prazo dele nao deixa menos). Fica entre LATE_MARGIN_S e 60% do quadro."""
    k = max(1, round(per / vb))
    if dt > 0.25:                     # janela reaberta, quadro com erro: nao diz nada do prazo
        return m
    m = m + 0.0015 if dt > (k + 0.5) * vb else m - 0.000002
    return min(max(m, LATE_MARGIN_S), 0.6 * k * vb)


def _vblank_period(n=14):
    """Periodo do vblank (s) medido com trocas seguidas (preto) | None se a troca nao espera (sem vsync)."""
    if os.environ.get('PRISMA_HIDDEN'):
        return None
    glClearColor(0.0, 0.0, 0.0, 1.0)
    ts = []
    for _ in range(n):
        glClear(GL_COLOR_BUFFER_BIT)
        pygame.display.flip()
        glFinish()
        ts.append(time.perf_counter())
    glClearColor(0.0, 0.0, 0.0, 0.0)
    d = sorted(b - a for a, b in zip(ts[3:], ts[4:]))   # as 3 primeiras: a janela ainda aparecendo
    med = d[len(d) // 2] if d else 0.0
    return med if 0.003 < med < 0.05 else None        # 20..330 Hz; abaixo de 3 ms = nao esperou o vblank


def late_start(t_v, per, vb, works, margin=LATE_MARGIN_S):
    """Hora (perf_counter) de COMECAR o proximo quadro. t_v = quando a troca deste aconteceu (vblank); per = 1/fps
    pedido; vb = periodo do vblank; works = trabalhos recentes (s, CPU + GPU). O fps pedido vira um numero INTEIRO de
    vblanks (60 Hz: 60 -> 1, 30 -> 2, 24 -> 2; 75 Hz com 60 -> 1 = 75 fps): o quadro so' pode aparecer num vblank."""
    k = max(1, round(per / vb))
    w = sorted(works)
    lead = (w[min(len(w) - 1, int(len(w) * 0.9))] if w else k * vb / 2) + margin
    lead = min(max(lead, margin + 0.001), k * vb - 0.001)
    return t_v + k * vb - lead


def open_window(cfg):
    """Abre (ou REABRE) a janela de saida a partir de resolve_output(cfg). pygame.display.quit()
    + init() de novo e o mesmo truque que o --monitor original usava no arranque (SDL so le
    SDL_VIDEO_WINDOW_POS na criacao da janela) — aqui repetido pra poder trocar de monitor/
    tamanho/fullscreen AO VIVO, sem reiniciar o processo. Devolve vbo/tex NOVOS de proposito:
    ponytail — o driver pode ou nao preservar o contexto GL numa troca dessas; em vez de tentar
    adivinhar, o chamador SEMPRE regera vbo/tex/program depois (ver main()). Se o contexto
    velho sobreviveu, os objetos antigos so ficam sem uso (vazamento pequeno, so quando o
    usuario troca a saida pelo dash — nao por frame; upgrade se um dia isso incomodar)."""
    win_w, win_h, pos, flags, label = resolve_output(cfg)
    os.environ.pop('SDL_VIDEO_WINDOW_POS', None)
    if flags & pygame.NOFRAME:
        os.environ['SDL_VIDEO_WINDOW_POS'] = f'{pos[0]},{pos[1]}'
    if pygame.display.get_init():
        pygame.display.quit()
    pygame.display.init()
    try:  # icone do PRISMA na barra (antes do set_mode; sem ele fica a cobra do pygame)
        pygame.display.set_icon(pygame.image.load(os.path.join(_ROOT, 'favicon.png')))
    except (pygame.error, FileNotFoundError):
        pass
    if os.environ.get('PRISMA_HIDDEN'):   # testes: renderiza igual, mas a janela nunca aparece na tela
        flags |= pygame.HIDDEN
    # VSYNC pedido (antes: o padrao do driver). Escondida (testes) sem: troca numa janela nao mapeada pode travar
    try:
        pygame.display.set_mode((win_w, win_h), flags, vsync=0 if os.environ.get('PRISMA_HIDDEN') else 1)
    except pygame.error:
        pygame.display.set_mode((win_w, win_h), flags)
    pygame.display.set_caption('PRISMA! · saída')
    if cfg.get('fullscreen') and not label.startswith('telão virtual') and cfg.get('monitor') != dash_data.PIN_MON:   # WM encolheria pro monitor real
        _wm_fullscreen()
    if cfg.get('monitor') == dash_data.PIN_MON and not os.environ.get('PRISMA_HIDDEN'):
        pygame.event.pump()   # mapeada antes do pedido ao WM
        plat.keep_on_top(pygame.display.get_wm_info().get('window'))
    glViewport(0, 0, win_w, win_h)

    vbo = glGenBuffers(1)
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, np.array([-1, -1, 3, -1, -1, 3], dtype=np.float32), GL_STATIC_DRAW)

    def _mktex(w, h, alloc=False, float_fmt=False):
        t = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, t)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        if float_fmt:
            # RGBA32F: velocidade/pressao/divergencia/vorticidade da sim precisam de valor
            # negativo + precisao pro Jacobi convergir sem serrilhar (8 bits nao da conta)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA32F, w, h, 0, GL_RGBA, GL_FLOAT, None)
        elif alloc:
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
        return t

    tex = _mktex(WIDTH, HEIGHT, alloc=True)     # mistura das fontes (CPU), glTexSubImage2D so' quando muda
    tex_prev = _mktex(WIDTH, HEIGHT, alloc=True)  # frame de 1 iteracao atras — detecta movimento (fumaca)

    # campos da SIMULACAO DE FUMACA (Stable Fluids — ver SIM_*_SRC): velocidade/pressao numa
    # grade menor (SIM_W x SIM_H), tudo ping-pong exceto vorticidade/divergencia (recalculadas
    # do zero a cada frame, nao precisam persistir). 1 FBO so, reaproveitado pelos 7 passes.
    sim_vel = [_mktex(SIM_W, SIM_H, float_fmt=True), _mktex(SIM_W, SIM_H, float_fmt=True)]
    sim_density = [_mktex(SIM_W, SIM_H, alloc=True), _mktex(SIM_W, SIM_H, alloc=True)]
    sim_pressure = [_mktex(SIM_W, SIM_H, float_fmt=True), _mktex(SIM_W, SIM_H, float_fmt=True)]
    sim_vort = _mktex(SIM_W, SIM_H, float_fmt=True)
    sim_div = _mktex(SIM_W, SIM_H, float_fmt=True)
    sim_fbo = glGenFramebuffers(1)

    # par ping-pong da FUMAÇA procedural (ver SMOKE_SRC) — resolucao do conteudo, 1 passe so'
    fumaca_tex = [_mktex(WIDTH, HEIGHT, alloc=True), _mktex(WIDTH, HEIGHT, alloc=True)]

    VSYNC['per'] = _vblank_period()
    VSYNC.update(fw=0.002, m=LATE_MARGIN_S)
    vb = VSYNC['per']
    print(f'saida: {label} ({win_w}x{win_h}+{pos[0]}+{pos[1]}), ' +
          (f'vsync {1 / vb:.2f} Hz: quadro comeca o mais tarde possivel' if vb else 'sem vsync: ritmo pelo relogio'))
    return (win_w, win_h, pos, label, vbo, tex, tex_prev,
            sim_vel, sim_density, sim_pressure, sim_vort, sim_div, sim_fbo, fumaca_tex)


def set_output(cfg):
    """cfg: {'monitor','fullscreen','w','h'} — o dash escreve aqui (aba Video, barra "saida");
    quem realmente reabre a janela e o main thread (dono do contexto GL), no proximo frame,
    quando ve state['output_req'] diferente do que esta aplicado agora (ver main())."""
    req = {
        'monitor': str(cfg.get('monitor') or ''),
        'fullscreen': bool(cfg.get('fullscreen')),
        'w': int(cfg.get('w') or 0) or WIDTH,
        'h': int(cfg.get('h') or 0) or HEIGHT,
    }
    if req['monitor'] == dash_data.PIN_MON:   # por cima do PRISMA: onde o dash mediu (painel PROGRAMA ou canto da janela dele)
        req['fullscreen'], req['pin'] = False, dash_data.norm_pin(cfg.get('pin'))
    state['output_req'] = req
    if cfg.get('again'):   # REABRIR mesmo com o pedido IGUAL (botao "reabrir" do dash): o HDMI caiu e voltou, o gerenciador de
        state['output_force'] = True   # janelas largou a saida em outro monitor e pedir o mesmo de novo nao fazia nada
    threading.Thread(target=_guarda_saida).start()   # disco fora do loop GL (Esc/F11 passam por aqui); nao daemon: fechar logo depois nao perde


_saida_lock = threading.Lock()


def _guarda_saida():
    """A saida volta como estava ao reabrir: tuning.SAIDA. Grava o pedido MAIS NOVO (duas trocas seguidas nao se invertem); a fixada que so'
    andou junto com o painel nao regrava (o dash mede o lugar de novo ao abrir)."""
    sem_lugar = lambda s: s and dict(s, pin=s.get('pin') and dict(s['pin'], box=0))   # noqa: E731
    with _saida_lock:
        s = dash_data.saida_guardada(state['output_req'])
        if s and sem_lugar(s) != sem_lugar(dash_data.saida_guardada(getattr(tuning, 'SAIDA', None))):
            try:
                dash_server._write_var('SAIDA', s, 'a janela de saida como ficou (monitor, tela cheia, tamanho): volta ao reabrir; --monitor/--fullscreen mandam')
            except (OSError, ValueError, SyntaxError) as e:
                print('saida: nao gravou o monitor escolhido:', e)


def pick_window(title=None):
    """Geometria + id X11 de uma janela agora (id serve pra captura via composite, que segue
    a janela mesmo coberta; a geometria e so o fallback pro x11grab por regiao de tela)."""
    if title:
        out = subprocess.check_output(['wmctrl', '-l', '-G']).decode()
        for line in out.splitlines():
            parts = line.split(None, 7)
            if len(parts) >= 8 and title.lower() in parts[7].lower():
                x, y, w, h = (int(v) for v in parts[2:6])
                return {'name': parts[7], 'w': w, 'h': h, 'x': x, 'y': y, 'id': parts[0]}
        raise SystemExit(f'nenhuma janela com titulo contendo "{title}"')
    print('clica na janela que quer usar como fonte...')
    out = subprocess.check_output(['xwininfo']).decode()
    x = int(re.search(r'Absolute upper-left X:\s+(-?\d+)', out).group(1))
    y = int(re.search(r'Absolute upper-left Y:\s+(-?\d+)', out).group(1))
    w = int(re.search(r'Width:\s+(\d+)', out).group(1))
    h = int(re.search(r'Height:\s+(\d+)', out).group(1))
    win_id = re.search(r'Window id:\s+(\S+)', out).group(1)
    name = re.search(r'"([^"]*)"', out)
    return {'name': name.group(1) if name else 'janela', 'w': w, 'h': h, 'x': x, 'y': y, 'id': win_id}


def pick_region():
    """Tira um print da area de trabalho toda e deixa arrastar um retangulo em cima pra recortar."""
    sw, sh = get_screen_size()
    shot = subprocess.run(
        ['ffmpeg', '-loglevel', 'error', '-f', 'x11grab', '-video_size', f'{sw}x{sh}',
         '-i', os.environ.get('DISPLAY', ':0'), '-frames:v', '1', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'],
        stdout=subprocess.PIPE, check=True,
    ).stdout
    pygame.display.init()   # so' a janela: o pygame.init() abre tambem uma saida de som que ninguem usa, e com a placa presa por outra sessao o pygame.quit() nunca voltava (A10)
    os.environ['SDL_VIDEO_WINDOW_POS'] = '0,0'
    pygame.display.set_mode((sw, sh), pygame.NOFRAME)
    pygame.display.set_caption('arrasta um retangulo e solta pra escolher a regiao — ESC cancela')
    bg = pygame.image.frombuffer(shot, (sw, sh), 'RGB')
    screen = pygame.display.get_surface()

    start = None
    rect = None
    cancelled = False
    picking = True
    while picking:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                cancelled = True
                picking = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                start = event.pos
            elif event.type == pygame.MOUSEMOTION and start:
                rect = pygame.Rect(start, (0, 0)).union(pygame.Rect(event.pos, (0, 0)))
            elif event.type == pygame.MOUSEBUTTONUP and start:
                picking = False
        screen.blit(bg, (0, 0))
        if rect:
            pygame.draw.rect(screen, (255, 60, 60), rect, width=3)
        pygame.display.flip()
    pygame.quit()
    del os.environ['SDL_VIDEO_WINDOW_POS']

    if cancelled or not rect or rect.width < 5 or rect.height < 5:
        print('selecao cancelada ou pequena demais')
        return None
    return {'name': 'regiao selecionada', 'w': rect.width, 'h': rect.height, 'x': rect.x, 'y': rect.y}


def clamp_region(region):
    """wmctrl/xwininfo as vezes reportam geometria que passa um pouco da borda da tela
    (decoracao/sombra da janela) — o x11grab rejeita isso de cara, entao encolhe pra caber."""
    sw, sh = get_screen_size()
    x = max(0, min(region['x'], sw - 2))
    y = max(0, min(region['y'], sh - 2))
    w = max(2, min(region['w'], sw - x))
    h = max(2, min(region['h'], sh - y))
    return {**region, 'x': x, 'y': y, 'w': w, 'h': h}


def fit(w, h, max_dim=1280):
    scale = min(1.0, max_dim / max(w, h))
    return max(2, int(w * scale) // 2 * 2), max(2, int(h * scale) // 2 * 2)


def read_exact(stream, n):
    buf = b''
    while len(buf) < n:
        chunk = stream.read(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


_dims_cache = {}
_fmt_cache = {}   # arquivo -> (codec, perfil, pixels, largura, altura): o teste da GPU (plat.hw_decode) vale por FORMATO


def _probe_dims(path):
    """(largura, altura) do 1o stream de video de `path` via ffprobe; None se falhar. Cacheado."""
    if path not in _dims_cache:
        try:
            out = subprocess.check_output(
                ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                 'stream=codec_name,profile,width,height,pix_fmt', '-of', 'default=nw=1', path],
                stderr=subprocess.DEVNULL, timeout=5).decode()
            d = dict(x.split('=', 1) for x in out.splitlines() if '=' in x)
            w, h = int(d['width']), int(d['height'])
            _dims_cache[path] = (w, h) if w and h else None
            _fmt_cache[path] = tuple(d.get(k, '') for k in ('codec_name', 'profile', 'pix_fmt', 'width', 'height'))
        except (subprocess.SubprocessError, ValueError, OSError):
            _dims_cache[path] = None
    return _dims_cache[path]


# --- REBATE (item de MEDIA com "bounce": true): o video passa inteiro pra frente, depois inteiro
# de tras pra frente, em loop — e desacelera perto de cada virada (fim da ida / comeco da volta,
# e o mesmo na volta->ida) pra quina nao ficar seca. Pre-renderiza UMA vez (ffmpeg: reverse +
# setpts com rampa + framerate blend pra suavizar a camera lenta) num cache fora de media/, e o
# resto do pipeline (loop -stream_loop, pool, _fit_vf) toca esse arquivo sem saber de nada.
# ponytail: o filtro reverse segura o clipe inteiro na RAM (reduzido a <=640px, ~0.35-0.46 MB
# por frame) -> teto BOUNCE_MAX_S; video mais longo toca normal. Upgrade: reverter em pedacos.
BOUNCE_RAMP_S = 0.8    # duracao (s de video original) da desaceleracao antes/depois de cada virada
BOUNCE_SLOW = 0.5      # velocidade na virada (1 = normal): 0.5 = 2x mais lento no ponto de rebate
BOUNCE_MAX_S = 60
BOUNCE_DIR = os.path.join(os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'),
                          'prisma', 'bounce')
_bounce_jobs = {}  # caminho do original -> 'busy' | 'fail'
_media_procs = {}  # caminho do original -> {Popen} tocando ele agora (pra trocar pro rebate pronto)


def _bounce_path(path):
    """arquivo de cache do rebate de `path` — muda se o original ou os parametros mudarem."""
    import hashlib
    st = os.stat(path)
    key = f'{os.path.abspath(path)}|{st.st_mtime_ns}|{st.st_size}|{BOUNCE_RAMP_S}|{BOUNCE_SLOW}|v1'
    return os.path.join(BOUNCE_DIR, hashlib.sha1(key.encode()).hexdigest()[:16] + '.mp4')


def _ease_pts(dur):
    """expressao do setpts: tempo de saida em funcao do tempo T do video. Rampa de R segundos em
    cada ponta; dentro dela o custo por segundo de video (1/velocidade) sobe linear de 1 ate
    1/BOUNCE_SLOW na virada -> tempo = integral = termo quadratico. Meio = velocidade normal."""
    r = min(BOUNCE_RAMP_S, dur / 3)
    c = 1 / BOUNCE_SLOW - 1
    a = r + c * r / 2                     # tempo gasto na rampa inicial
    e = dur - r                           # onde comeca a rampa final
    return (f"'if(lt(T,{r}),T+{c}*(T-T*T/(2*{r})),"
            f"if(lt(T,{e}),{a}+T-{r},"
            f"{a}+{e - r}+(T-{e})+{c}*(T-{e})*(T-{e})/(2*{r})))/TB'")


def _render_bounce(path, out):
    try:
        dur = float(subprocess.check_output(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
            stderr=subprocess.DEVNULL, timeout=10).decode().strip())
        if not 0.3 < dur <= BOUNCE_MAX_S:
            raise ValueError(f'duracao {dur:.1f}s fora de (0.3, {BOUNCE_MAX_S}]s')
        ease = _ease_pts(dur)
        graph = ('[0:v]fps=30,scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2,'
                 'setsar=1,split[a][b];'
                 f'[b]reverse,setpts=PTS-STARTPTS,setpts={ease}[rv];'
                 f'[a]setpts=PTS-STARTPTS,setpts={ease}[fw];'
                 '[fw][rv]concat=n=2:v=1:a=0,framerate=fps=30[out]')
        os.makedirs(BOUNCE_DIR, exist_ok=True)
        tmp = out + '.part.mp4'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-filter_complex', graph,
                        '-map', '[out]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                        '-pix_fmt', 'yuv420p', tmp], check=True, timeout=600)
        os.replace(tmp, out)
        _bounce_jobs.pop(path, None)
        print('rebate pronto:', os.path.basename(path))
        for p in list(_media_procs.get(path, ())):  # quem toca o original morre -> respawna no rebate
            p.terminate()
    except (subprocess.SubprocessError, ValueError, OSError) as ex:
        _bounce_jobs[path] = 'fail'
        print(f'rebate falhou ({os.path.basename(path)}): {ex} — tocando normal')
    finally:
        state['bounce_busy'] = [p for p, s in _bounce_jobs.items() if s == 'busy']


def _bounce_source(path):
    """caminho a tocar pra um item com rebate: o cache se pronto; senao dispara o render (1x, em
    thread) e devolve o original enquanto isso."""
    try:
        out = _bounce_path(path)
    except OSError:
        return path
    if os.path.isfile(out):
        return out
    if path not in _bounce_jobs:
        _bounce_jobs[path] = 'busy'
        state['bounce_busy'] = [p for p, s in _bounce_jobs.items() if s == 'busy']
        print('rebate: preparando', os.path.basename(path), '...')
        threading.Thread(target=_render_bounce, args=(path, out), daemon=True).start()
    return path


MAX_SCREENS = 16   # = tamanho dos u_sa[]/u_sb[] do LAYER_BLEND_SRC e das linhas de u_poly


def _shape_in(t, bounds):
    """Tela (x, y, w, h, rot, poly — dash_data.screen_axes) -> no canvas (0..1, origem em cima;
    bounds = (x0, y0, W, H) do canvas, nas mesmas unidades): (bbox, o, ex, ey, poly). Ponto da tela
    (u, v) = o + u*ex + v*ey; poly = [(u, v)] ou None. Erro de campo = ValueError/KeyError."""
    x0, y0, W, H = bounds
    b = dash_data.screen_bbox(t)
    o, ex, ey = dash_data.screen_axes(t)
    return (((b[0] - x0) / W, (b[1] - y0) / H, (b[2] - b[0]) / W, (b[3] - b[1]) / H),
            ((o[0] - x0) / W, (o[1] - y0) / H), (ex[0] / W, ex[1] / H), (ey[0] / W, ey[1] / H), dash_data.screen_poly(t))


def _raster(pm):
    """(w, h) do PIXEL_MAP ligado e valido, senao None."""
    try:
        if isinstance(pm, dict) and pm.get('on') and int(pm['w']) >= 16 and int(pm['h']) >= 16:
            return int(pm['w']), int(pm['h'])
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _valid_screens(screens):
    """tuning.SCREENS -> [(t, bbox, w, h, pw, ph)] das telas com x/y/w/h validos (ate MAX_SCREENS).
    A ORDEM daqui = a das shapes do _stage, dos blocos do _out_blocks e das linhas de u_poly."""
    scr = []
    for t in screens or []:
        try:
            x, y, w, h = (float(t[k]) for k in ('x', 'y', 'w', 'h'))
            pw, ph = int(t.get('pw') or 0), int(t.get('ph') or 0)
            if w > 0 and h > 0:
                scr.append((t, dash_data.screen_bbox(t), w, h, pw, ph))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return scr[:MAX_SCREENS]


MAX_CANVAS_PX = 3840 * 2160   # canvas MAPEADO (pixel map) = a mistura: acima disso a densidade cai junto


def _stage(screens, win_w, win_h, max_px=None):
    """Canvas e telas -> (cw, ch, shapes). shapes = cada tela no canvas (_shape_in); com telas, a
    camada so' aparece dentro delas (fora = preto). O canvas e' SEMPRE o palco fisico (tuning.SCREENS =
    [{name, x, y, w, h (metros, origem em cima a esquerda), pw, ph, rot, poly}]): o retangulo que
    envolve o contorno de todas, com os vaos entre elas, na MAIOR densidade (px/m) entre elas (ate
    8192; max_px = teto de area, a densidade cai por igual). Com o PIXEL MAP ligado esse canvas vira a
    mistura e cada tela e' copiada dele pro bloco dela no raster (_out_blocks, OUTPUT_MAP_SRC) — como o
    input map x output map do Resolume / stage x feed do disguise. Sem telas: o canvas e' a janela."""
    scr = _valid_screens(screens)
    if not scr:
        return win_w, win_h, []
    x0, y0 = min(t[1][0] for t in scr), min(t[1][1] for t in scr)
    W = max(t[1][2] for t in scr) - x0
    H = max(t[1][3] for t in scr) - y0
    dens = max(max(t[4] / t[2], t[5] / t[3]) for t in scr) or 100.0
    k = min(dens, 8192 / W, 8192 / H)
    if max_px:
        k = min(k, math.sqrt(max_px / (W * H)))
    return (max(16, int(round(W * k))), max(16, int(round(H * k))),
            [_shape_in(t[0], (x0, y0, W, H)) for t in scr])


def _out_blocks(screens, pm):
    """PIXEL MAP (tuning.PIXEL_MAP = {on, w, h}: o TELAO, que o computador ve como UMA resolucao — os
    gabinetes e o espaco entre eles estao na processadora) -> None (desligado/invalido/sem blocos) ou
    (rw, rh, blocos), blocos alinhados com as shapes do _stage: (ox, oy, fw, fh, q) em px do raster
    (origem em cima; fw x fh = o que o bloco ocupa, pw x ph deitado se q e' impar) ou None (tela fora
    do raster). q = orot / 90: o painel entra GIRADO no raster (gabinete deitado na processadora)."""
    rr = _raster(pm)
    if not rr:
        return None
    out = []
    for t, *_ in _valid_screens(screens):
        try:
            ox, oy, pw, ph = (int(t[k]) for k in ('ox', 'oy', 'pw', 'ph'))
            q = int(round(float(t.get('orot') or 0) / 90.0)) % 4
            out.append(((ox, oy, ph, pw, q) if q % 2 else (ox, oy, pw, ph, q)) if pw > 0 and ph > 0 else None)
        except (KeyError, TypeError, ValueError, AttributeError):
            out.append(None)
    return (rr[0], rr[1], out) if any(out) else None


def _map_uniforms(shapes, blocks):
    """Telas + blocos -> (u_ba, u_bb, u_bc) do OUTPUT_MAP_SRC, um vec4 por tela (fora do raster = zeros)."""
    ba, bb, bc = [], [], []
    for (_, o, ex, ey, poly), b in zip(shapes, blocks):
        ba.append(b[:4] if b else (0, 0, 0, 0))
        bb.append((o[0], o[1], ex[0], ex[1]))
        bc.append((ey[0], ey[1], b[4] if b else 0, len(poly or ())))
    return [np.array(x, np.float32).ravel() for x in (ba, bb, bc)]


POLY_TEX_W = dash_data.MAX_POLY   # textura dos poligonos: POLY_TEX_W x MAX_SCREENS, linha i = tela i


def _poly_tex(shapes):
    """Poligonos das telas -> RGBA8 (MAX_SCREENS, POLY_TEX_W, 4): u e v em 16 bits (alto, baixo)
    cada — a textura u_poly que inShape (POLY_GLSL) le. Tela sem poly = linha zerada (nao e' lida)."""
    a = np.zeros((MAX_SCREENS, POLY_TEX_W, 4), np.uint8)
    for i, sh in enumerate(shapes[:MAX_SCREENS]):
        for j, (u, v) in enumerate((sh[4] or [])[:POLY_TEX_W]):
            qu, qv = int(round(u * 65535)), int(round(v * 65535))
            a[i, j] = (qu >> 8, qu & 255, qv >> 8, qv & 255)
    return a


MV_OUT = {}   # id do movimento -> ultimo sinal 0..1 (dash: anel/forma ao vivo)
_MV = {}   # estado dos MOVIMENTOS (disparo: ultimo evento visto + instante; segue: valor) por id (ou pela receita)
SILENCE_AMP = 0.02   # abaixo disso a musica "parou": o kick nao detecta; kick~/golpe~ (substituto) caem pra batida depois de 2 compassos
KICK_FLOOR = 0.15    # o grave cru precisa passar disso x o pico de LONGO prazo dele pra contar como kick (tuning.KICK_FLOOR muda)
ATAQUE_FLOOR = 0.05  # caixa/chimbal/golpe (ritmo.Ataque): fluxo da faixa >= isso x o pico LONGO dele (tuning.ATAQUE_FLOOR muda)
PHRASE_BARS = 8      # frase padrao (tuning.PHRASE_BARS muda)


def _mv_key(m):
    return m.get('id') or repr([m.get(k) for k in ('b', 'modo', 'ev', 'env', 'seg', 'lfo')])


def _bpos_ciclo(levels, r):
    """o relogio de um ciclo de r batidas: ate' 1 batida = as batidas (o '1' nao importa); maior = contado do '1' do compasso, que
    desliza quando o detector o corrige (ritmo.Tempo.lfo_pos)"""
    return levels.get('bpos', 0.0) if float(r) <= 1 else levels.get('bpos1', levels.get('bpos', 0.0))


def _relogio_ciclo(levels, p, padrao):
    """(quanto dura o ciclo, a posicao do relogio dele, qual relogio) de um LFO/envelope p: com hz = segundos (now_t), livre da musica."""
    r = float(dash_data.periodo(p, padrao) or 0)
    return (r, levels.get('now_t', 0.0), 's') if p.get('hz') else (r, _bpos_ciclo(levels, r), 'b')


def _src_level(b, m, levels, trk):
    """Valor 0..1 de UMA fonte: 'lfo' (forma no relogio), rastreio ('mao.y': sinal da caixa), ou o state."""
    if b == 'lfo':   # fase continua: mudar a frequencia (lfo.r) nao quebra a onda (dash_data.fase_continua)
        L = m.get('lfo') or {}
        r, bp, rel = _relogio_ciclo(levels, L, 4)
        return dash_data.lfo(L, bp, dash_data.fase_continua(_MV.setdefault(_mv_key(m), {}), r, bp, rel))
    if '.' in b:
        return float(trk(b)) if trk else 0.0
    return float(levels.get(b, 0.0))


_MV_ENTRA = [False]   # uma cena esta' ENTRANDO: ADSR visto pela 1a vez com o gate ja' aberto nasce assentado (nao refaz a subida no ar)


def _mv_usa(mv=None):
    """Troca o estado dos movimentos (_MV, MV_OUT) pelo par `mv`; devolve o que estava. A cena que SAI numa transicao (e a previa da
    PROXIMA) anda com o DELA: cenas duplicadas tem os mesmos ids, e as duas mexiam no mesmo estado no mesmo quadro."""
    global _MV, MV_OUT
    antes = (_MV, MV_OUT)
    if mv is not None:
        _MV, MV_OUT = mv
    return antes


_CTL_IX = [None, {}]   # (a lista ~ctl vista, {id: receita}) — o indice so' refaz quando o servidor troca as bindings


def _ctl_recipe(levels, cid):
    """A RECEITA do alterador cid (pilha ~ctl de state['bindings']: mod.sinal) — o ADSR no fio le o sinal da entrada por aqui, mesmo
    que esse alterador nao mova knob nenhum."""
    sh = (((levels.get('bindings') or {}).get('~ctl') or {}).get('shaders')) or []
    if _CTL_IX[0] is not sh:
        _CTL_IX[0], _CTL_IX[1] = sh, {c.get('id'): (c.get('mod') or {}).get('sinal') for c in sh if isinstance(c, dict) and c.get('id')}
    r = _CTL_IX[1].get(cid) if cid else None
    return r if isinstance(r, dict) else None


def _mod_value(v, m, levels, trk=None):
    """MOVIMENTO num knob (dash_data: MOV_MODES; Claude Doc "PRISMA — sync com a musica"): sinal x 0..1 -> knob em
    lo + (hi - lo) * x (lo > hi inverte = ducking). Modos:
      loop / sem modo (formato velho): x = a fonte MAIS forte de b ('lfo' = forma no relogio, faixas, kick, macros...);
      segue: o mesmo x, com ataque/soltura (seg = {a, r} ms) — o Envelope Follower;
      disparo: o evento ev = {src, cond?} dispara o envelope env = {a, d} (batidas) — uma vez, como o ONE do Elektron.
    q = outra fonte que multiplica x (quantidade movida por um sinal: a 'energia' aprofunda a respiracao).
    levels = state (bpos, now_t, ev = contadores de evento, faixas...); trk(nome, ev=False) = rastreio da caixa.
    Sem lo/hi = do valor do knob `v` ate 1. Sem movimento = `v`."""
    if not m or not (m.get('b') or m.get('ev') or m.get('modo') in ('botao', 'adsr')):
        return v
    lo, hi = m.get('lo', v), m.get('hi', 1.0)
    if levels.get('mv_freeze'):                           # SOCORRO "congelar movimentos": cada um para onde estava
        return v if m.get('pausa') else lo + (hi - lo) * MV_OUT.get(m.get('id'), 0.0)
    modo = m.get('modo')
    if modo == 'adsr':                                    # ADSR NO FIO: o sinal do alterador de entrada (ent) abre o gate
        st = _MV.setdefault(_mv_key(m), {})
        up = _ctl_recipe(levels, m.get('ent'))
        if up and up.get('id') != m.get('id') and st.get('fundo', 0) < 4:   # (corrente de ADSRs: ate' 4; laco = gate fechado)
            st['fundo'] = st.get('fundo', 0) + 1
            try:
                xi = _mod_value(0.0, {k: w for k, w in up.items() if k not in ('lo', 'hi', 'pausa', 'mais')}, levels, trk)
            finally:
                st['fundo'] -= 1
        else:
            xi = 0.0
        if _MV_ENTRA[0] and 'g' not in st:
            for atras in (900.0, 600.0, 300.0):           # abre, sobe, assenta: tudo no passado
                dash_data.adsr_step(m.get('adsr') or {}, st, levels.get('now_t', 0.0) - atras, xi)
        x = dash_data.adsr_step(m.get('adsr') or {}, st, levels.get('now_t', 0.0), xi)
    elif modo == 'botao':                                 # ENVELOPE DE BOTAO: o aperto vem do dash (/btn -> state['btn'], state['btn_n'])
        mid = str(m.get('id') or '')
        x = dash_data.btn_step(m.get('btn') or {}, _MV.setdefault(_mv_key(m), {}), levels.get('now_t', 0.0),
                               bool((levels.get('btn') or {}).get(mid)), int((levels.get('btn_n') or {}).get(mid, 0)))
    elif modo == 'disparo' and isinstance(m.get('ev'), dict):
        e, key = m['ev'], _mv_key(m)
        if len(_MV) > 512:
            for k_ in [k_ for k_ in _MV if not isinstance(k_, tuple)]:   # (tupla = a volta somada do SEM FIM: zerar daria um salto)
                del _MV[k_]
        st = _MV.setdefault(key, {})
        src = str(e.get('src') or '')
        evs = levels.get('ev') or {}
        if e.get('rel') and src + '~' in evs:             # "sem som: segue o relogio" (opcao do alterador): o contador com substituto
            src += '~'
        c = (trk(src, True) if trk else 0) if src.endswith('.on') else evs.get(src, 0)
        bp = levels.get('bpos', 0.0)
        if 'c' not in st:                                 # 1a vez: nao dispara pelo que ja' passou
            st.update(c=c, k=0, t=-1e9)
        elif c != st['c']:                                # aconteceu (1x por quadro, mesmo que o contador pule)
            if c > st['c']:
                st['k'] += 1
                if dash_data.ev_ok(e.get('cond'), st['k'], salt=len(key)):
                    st['t'] = bp
            st['c'] = c
        en = m.get('env') or {}
        try:
            r, bc, rel = _relogio_ciclo(levels, en, 0)
            o = dash_data.fase_continua(st, r, bc, rel) if r > 0 else 0.0   # (a fase segue continua ao mudar r)
        except (TypeError, ValueError):
            o, bc = 0.0, bp
        x = dash_data.env_ciclo(en, src, bc, o)           # FREQUENCIA no envelope de relogio (env.r): repete sozinho, como LFO
        if x is None:
            x = dash_data.env(en.get('a', 0), en.get('d', 0.5), bp - st['t'], en.get('h', 0))
    else:
        x = min(1.0, max((_src_level(b, m, levels, trk) for b in m.get('b') or ()), default=0.0))
        if modo == 'segue' and isinstance(m.get('seg'), dict):
            st = _MV.setdefault(_mv_key(m), {})
            now = levels.get('now_t', 0.0)
            y = st.get('y', x)
            dt = max(0.0, now - st.get('t', now))
            tau = float(m['seg'].get('a', 10) if x > y else m['seg'].get('r', 200)) / 1000.0
            y = x if tau <= 0 else y + (x - y) * (1.0 - math.exp(-dt / tau))
            st['y'], st['t'] = y, now
            x = y
    if m.get('q'):
        x *= min(1.0, max(0.0, _src_level(m['q'], m, levels, trk)))
    if m.get('id'):
        MV_OUT[m['id']] = x                               # o dash mostra o sinal VIVO do motor (SSE 'mv')
    if m.get('pausa'):   # pausa = REC ARM: o knob manda — mas o sinal segue VIVO (12-06: "com o mute ligado a animacao do lfo para")
        return v
    return lo + (hi - lo) * x


def _mod_total(v, m, levels, trk=None, volta=None):
    """VARIOS ATIVADORES no mesmo knob (2026-11-16): m = o 1o movimento; m['mais'] = [outros movimentos] — cada um SOMA
    o empurrao dele, (hi - lo) * sinal, em cima do 1o (como CVs somando num modulo); o total fica em 0..1.
    SEM FIM (2026-12-18, pedido: "girar infinito, ao inves de no maximo -100 e 100"): na ligacao com gira = 1, esse mesmo empurrao e' a
    VELOCIDADE (faixa cheia = 1 volta/s; de > ate' = pro outro lado): soma quadro a quadro a partir do valor do knob e da' a volta.
    volta = (semente do no', knob) so' nos knobs do // volta: do atomo; None = a marca nao vale."""
    r = _mod_value(v, m, levels, trk)
    extra = (m or {}).get('mais') if isinstance(m, dict) else None
    sem_fim = lambda e: volta is not None and isinstance(e, dict) and e.get('gira') and not e.get('pausa')
    if sem_fim(m) or any(sem_fim(e) for e in extra or ()):
        vel = 0.0
        for e in [m] + list(extra or ()):
            if not isinstance(e, dict) or not (e.get('b') or e.get('ev') or e.get('modo') in ('botao', 'adsr')):
                continue
            d = (r if e is m else _mod_value(v, e, levels, trk)) - e.get('lo', v)
            if e is m:
                r = v if sem_fim(e) else r
            if sem_fim(e):
                vel += d
            elif e is not m and not e.get('pausa'):
                r += d
        st, now = _MV.setdefault(('volta',) + tuple(volta), {}), levels.get('now_t', 0.0)
        st['p'] = dash_data.gira_passo(st.get('p', 0.0), 0.0 if levels.get('mv_freeze') else vel, now - st.get('t', now))
        st['t'] = now                                     # (lido 2x no quadro: dt 0, anda uma vez so')
        r = (r + st['p']) % 1.0
        if m.get('id'):                                   # o ponteiro do knob no dash: '<movimento>@<knob>@<no>'
            MV_OUT[f"{m['id']}@{volta[1]}@{round(volta[0] * 1000003)}"] = r
        return r
    if not extra:
        return r
    for e in extra:
        if isinstance(e, dict) and (e.get('b') or e.get('ev') or e.get('modo') in ('botao', 'adsr')):
            y = _mod_value(v, e, levels, trk)             # (pausado: so' o sinal vivo anda)
            if not e.get('pausa'):
                r += y - e.get('lo', v)
    return min(1.0, max(0.0, r))


SEM_TEMPO_S = 1.0   # sem tempo em que confiar, o que espera a batida vai no proximo bumbo; sem bumbo nesse prazo, vai assim mesmo


def _espera_a_batida(p, tp, unit, bars, beats, now):
    """False = o pedido p (acao da GRADE ou troca de cena) ja' pode ir. Na 1a vez marca a hora dele: com tempo (ritmo.Tempo.tem), a
    proxima fronteira do relogio; sem, o proximo BUMBO (beats subiu) ou SEM_TEMPO_S (2026-12-17: antes obedecia a um relogio que
    podia estar chutando). unit '' = na hora."""
    if 'at' not in p:
        if not (tp and unit):
            p['at'] = None
        elif tp.tem:
            p['at'] = tp.next_boundary(now, unit, bars)
        else:
            p['at'], p['bumbo'] = now + SEM_TEMPO_S, beats
    return p['at'] is not None and now < p['at'] and not ('bumbo' in p and beats > p['bumbo'])


def _music_events(st, tp, mem, bars=PHRASE_BARS):
    """EVENTOS do quadro -> st['ev'] = contadores que sobem (o movimento dispara quando o seu muda): batida, compasso,
    frase (do relogio), kick/caixa/chimbal/golpe (do som), secao:<nome> (ritmo.Secao), pad:N e o que o dash disparou (ev_man).
    Os do SOM (dash_data.SOUND_EVENTS) = SO' do som (2026-11-19: "o envelope de kick toca mesmo sem som" — o substituto era
    escondido). O SUBSTITUTO do relogio fica em 'kick~', 'caixa~'...: sem som (amp < SILENCE_AMP por 2 compassos) eles sobem a cada batida; o alterador
    usa esse so' com ev.rel = 1 ("sem som: segue o relogio"). st['ev_sub'] = 1 enquanto o substituto esta' valendo (selo no
    dash). Tambem poe st['phrase'] (fase 0..1 da frase -> u_phrase)."""
    c, ph = ritmo.clock(st.get('bpos', 0.0), getattr(tp, 'p0', 0.0) if tp else 0.0, bars)
    st['phrase'] = ph
    if st.get('amp', 0.0) >= st.get('sil_amp', SILENCE_AMP):   # sil_amp = o calibrado (audio_thread), nunca abaixo do fixo
        mem['sil'] = None
    elif mem.get('sil') is None:
        mem['sil'] = st.get('bpos', 0.0)
    sub = mem.get('sil') is not None and st.get('bpos', 0.0) - mem['sil'] >= 8
    if sub and c['batida'] != mem.get('b'):
        mem['ks'] = mem.get('ks', 0) + 1
    mem['b'] = c['batida']
    ks = mem.get('ks', 0)
    st['ev_sub'] = int(sub)
    at = st.get('ataques') or {}                          # ritmo.Ataque por faixa (audio_thread): caixa, chimbal, golpe
    snd = {'kick': int(st.get('beats', 0)), **{k: int(at.get(k, 0)) for k in dash_data.SOUND_EVENTS if k != 'kick'}}
    ev = dict(c, **snd, **{k + '~': n + ks for k, n in snd.items()})
    sc = st.get('secao_obj')
    if sc is not None:
        ev.update({'secao:' + k: n for k, n in sc.n.items()})
    for k, n in (st.get('ev_man') or {}).items():
        ev[k] = ev.get(k, 0) + n
    cm = mem.setdefault('cmp', {})   # COMPARADOR (plano fase 3): cada movimento vira o evento 'cmp:<id>', que sobe quando o sinal dele PASSA
    for mid, x in list(MV_OUT.items()):   # de 0,5 pra cima (histerese: arma em 0,6, desarma em 0,4 — o som nao faz tremer)
        if '@' in str(mid):               # (o lugar de um knob SEM FIM, nao um sinal)
            continue
        q = cm.setdefault(mid, [0, False])
        if not q[1] and x >= 0.6:
            q[0], q[1] = q[0] + 1, True
        elif q[1] and x <= 0.4:
            q[1] = False
        ev['cmp:' + str(mid)] = q[0]
    st['ev'] = ev
    return ev


def _trk(bk, frame):
    """Rastreio da fonte base bk como FONTE de movimento: trk('mao.y') = sinal 0..1, trk('rosto.on', True) = quantas
    vezes apareceu (evento). Pedir liga a deteccao daquela fonte (como a mascara de rastreio ja' faz)."""
    def f(name, as_ev=False):
        pre, _, comp = name.partition('.')
        kind = dash_data.TRACK_KIND.get(pre)
        if not kind:
            return 0
        if frame is not None:
            track_want[(kind, bk)] = (time.time(), frame)
        d = track.get((kind, bk)) or {}
        if comp == 'on':
            return d.get('n', 0) if as_ev else float(d.get('on', 0.0))
        return dash_data.track_signals(kind, d).get(name, 0.0)
    return f


AUTO_LO, AUTO_HI = 0.04, 0.92   # auto-nivel: pra onde vao os percentis 2% e 98% da luminancia da fonte
AUTO_GAIN = (0.6, 3.0)          # teto do ganho (escuro demais nao vira ruido gritando; claro demais desce)


def _auto_levels(frame, w, h, prev=None, k=1.0):
    """AUTO-NIVEL de uma fonte crua (np.uint8 rgb24 w x h): (ganho, deslocamento) que leva os percentis
    2%/98% da luminancia pra AUTO_LO/AUTO_HI — camera trocada / luz do palco mudou = a imagem que entra
    nos efeitos continua na mesma faixa. k = quanto anda do anterior `prev` pro novo (suavizacao)."""
    a = np.asarray(frame, np.uint8).reshape(h, w, 3)[::16, ::16].astype(np.float32) / 255.0
    lum = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    lo, hi = np.percentile(lum, (2, 98))
    g = min(AUTO_GAIN[1], max(AUTO_GAIN[0], (AUTO_HI - AUTO_LO) / max(1e-3, hi - lo)))
    new = (g, AUTO_LO - lo * g)
    if prev is None:
        return new
    return tuple(p + (n - p) * k for p, n in zip(prev, new))


class Limiter:
    """PROTECAO DA SAIDA (tuning.LIMITS = {'on', 'flash', 'forca', 'limiar', 'bright'}). step(t, luma) a cada quadro com a
    luminancia MEDIA da MISTURA da cena (0..1) — medida ANTES da protecao, entao nada de dividir pelo ganho.
    ANTI-ESTROBO (WCAG 2.3.1): inversoes claro<->escuro de >= FLASH_STEP no ultimo segundo; mais de `limiar` flashes/s
    (2 inversoes = 1 flash) -> `suave` vai a 1 (rapido) e segura HOLD_S depois de parar, depois volta devagar. `suave`
    = quanto o FILTRO NO TEMPO age (o native mistura cada quadro com os anteriores, ANTIFLASH_SRC: o flash vira um pulso
    lento e a MEDIA fica). Antes (ate' 2026-12-03) baixava o MASTER pra 0,35: com kick + chimbal (> 3 piscadas/s) a
    saida inteira ficava a 35% quase o tempo todo — o "a tela escurece do nada" (revisao de design, fase 0B).
    FLASH NA LUMINANCIA LINEAR (`lin`, 2026-12-04): o WCAG mede luminancia RELATIVA (linear), nao o valor com gama do pixel —
    no escuro o sRGB exagera (+0,11 de chimbal sobre um fundo a 0,25 = so' +0,056 linear: nao e' flash). E so' conta o par em que
    o lado ESCURO esta' abaixo de DARK_MAX (0,80, a definicao do WCAG 2.x): tremer entre dois claros nao e' flash.
    TETO DE BRILHO (bright < 1): media acima do teto -> ganho g = teto/nivel no master (esse escurece, e' o pedido)."""
    FLASH_STEP, HOLD_S, ATTACK_S, RELEASE_S, DARK_MAX = 0.10, 1.0, 0.05, 1.0, 0.80
    TAU_MIN, TAU_MAX = 0.05, 0.5    # filtro no tempo: constante de tempo com forca 0 .. 1 (s)

    def __init__(self):
        self.g, self.suave, self.ext, self.dir, self.flips, self.flash_t, self.t = 1.0, 0.0, None, 0, collections.deque(), -1e9, None
        self.why = ''

    def piscadas(self):
        """flashes no ultimo segundo (2 inversoes = 1 flash)"""
        return len(self.flips) / 2.0

    def step(self, t, luma, bright=1.0, flash=True, limiar=3, lin=None):
        raw = luma                                         # teto de brilho: a media como sempre (o fader 'brilho maximo')
        x = luma if lin is None else lin                   # flash: a luminancia LINEAR (o native manda; sem ela, a media)
        if self.ext is None:
            self.ext = x
        d = x - self.ext
        if (self.dir >= 0 and d <= -self.FLASH_STEP) or (self.dir <= 0 and d >= self.FLASH_STEP):
            if self.dir != 0 and min(self.ext, x) < self.DARK_MAX:
                self.flips.append(t)                       # inverteu: mais meio flash
            self.dir, self.ext = (1 if d > 0 else -1), x
        elif (self.dir > 0 and x > self.ext) or (self.dir < 0 and x < self.ext):
            self.ext = x                                   # segue o extremo na mesma direcao
        while self.flips and t - self.flips[0] > 1.0:
            self.flips.popleft()
        if flash and len(self.flips) > 2 * max(1, int(limiar)):
            self.flash_t = t
        s_tgt = 1.0 if flash and t - self.flash_t < self.HOLD_S else 0.0
        g_tgt = bright / raw if bright < 1.0 and raw > bright else 1.0
        dt = 0.0 if self.t is None else max(0.0, t - self.t)
        self.t = t
        if dt:
            self.g += (g_tgt - self.g) * (1.0 - math.exp(-dt / (self.ATTACK_S if g_tgt < self.g else self.RELEASE_S)))
            self.suave += (s_tgt - self.suave) * (1.0 - math.exp(-dt / (self.ATTACK_S if s_tgt > self.suave else self.RELEASE_S)))
        self.why = 'flash' if self.suave > 0.05 else 'brilho' if self.g < 0.98 else ''
        return self.g


def _luma_lin(img):
    """Luminancia RELATIVA media (linear, a do WCAG) de uma imagem uint8 sRGB pequena (a leitura de 16 px do Limiter)."""
    v = img[..., :3].astype(np.float32) / 255.0
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return float((v[..., 0] * 0.2126 + v[..., 1] * 0.7152 + v[..., 2] * 0.0722).mean())


def _entrada_luma(frames):
    """Luminancia media das FONTES cruas da mistura (amostra ~1/200 dos pixels): a caixa-preta so' acusa escurecimento
    da SAIDA que a entrada nao explica. None = nenhuma fonte com quadro (ramos/geradores)."""
    vals = []
    for _, _, f in frames or ():
        if f is None or len(f) < 3:
            continue
        px = f.reshape(-1, 3)[::211]
        vals.append(float((px[:, 0] * 0.2126 + px[:, 1] * 0.7152 + px[:, 2] * 0.0722).mean()) / 255.0)
    return sum(vals) / len(vals) if vals else None


def _trans_dark(nome, p):
    """Quanto a transicao `nome` deixa passar no progresso p (1 = nada; dip_black no meio = 0)."""
    n = (nome or '').lower()
    return abs(1.0 - 2.0 * max(0.0, min(1.0, p))) if ('black' in n or 'preto' in n) else 1.0


def _cxp_mult(grade, g_lim, scene_tr, lay, stale, levels, suave=0.0):
    """Os multiplicadores que podem escurecer a saida AGORA (caixa_preta.CaixaPreta.push). antiestrobo: o filtro no tempo
    nao escurece a MEDIA, mas tira o pico do flash — entrando (suave 0 -> 1) conta como meia queda."""
    m = {'antiestrobo': 1.0 - 0.5 * max(0.0, min(1.0, suave)), 'protecao': float(g_lim), 'master': max(0.0, min(1.0, float(grade.get('master', 1.0)))),
         'efeitos': max(0.0, min(1.0, float(grade.get('fxamt', 1.0))))}
    if scene_tr:
        p = (time.perf_counter() - scene_tr['t0']) / max(0.001, scene_tr['ms'] / 1000.0)
        m['transicao'] = _trans_dark(scene_tr.get('nome'), p)
    else:
        m['transicao'] = 1.0
    for n, a in (lay or {}).items():
        m['camada:' + n] = round(float(a), 3)
    for n in stale or ():
        m['fonte:' + n] = 0.0
    for n, (g_, o_) in (levels or {}).items():
        m['nivel:' + n] = round(max(0.0, 0.5 * g_ + o_) / 0.5, 3)
    return m


def _cxp_info(lim, scene_tr, st, acao):
    i = {'protecao_why': lim.why, 'piscadas': lim.piscadas(), 'mv_freeze': int(st.get('mv_freeze') or 0),
         'cena': str(getattr(tuning, 'SCENE', '') or '')}
    if scene_tr:
        i['transicao'] = scene_tr.get('nome') or ''
    for n, ev in (acao or {}).items():
        i['acao:' + n] = ev
    return i


def antiflash_k(suave, forca, dt):
    """Quanto do quadro NOVO entra no filtro no tempo (1 = sem filtro): saida = mix(anterior, novo, k). suave 0..1 (o
    Limiter), forca 0..1 (tuning.LIMITS['forca']: mais = flash mais contido e mais rastro no que se mexe)."""
    tau = suave * (Limiter.TAU_MIN + max(0.0, min(1.0, forca)) * (Limiter.TAU_MAX - Limiter.TAU_MIN))
    if tau < 1e-3 or dt <= 0:
        return 1.0
    return 1.0 - math.exp(-dt / tau)


def _smooth(store, key, target, k, frame, start=None):
    """Valor que DESLIZA ate `target` (um polo: anda a fracao k por frame) — knob do MIDI (128 passos)
    e do dash (25 Hz) viram movimento continuo, sem degrau. store = {key: [valor, frame do ultimo uso]}.
    Chave nova comeca em `start` (opacidade: 0 = entra com fade) ou ja' no alvo."""
    e = store.get(key)
    if e is None:
        e = store[key] = [target if start is None else start, frame]
    elif e[1] == frame and len(e) > 2 and e[2] == target:   # a mesma chave lida 2x no quadro (ex.: previa isolada da SAIDA): anda UMA vez
        return e[0]
    v = target if k >= 1.0 else e[0] + (target - e[0]) * k
    if abs(target - v) < 1e-4:
        v = target
    e[0], e[1] = v, frame
    if len(e) > 2:
        e[2] = target
    else:
        e.append(target)
    return v


def _blend_scr(shapes):
    """Telas pro LAYER_BLEND_SRC: por tela (sa, sb) = a conta INVERSA (canvas -> painel): (u, v) =
    [[sa.z, sa.w], [sb.x, sb.y]] * (c - sa.xy); sb.z = pontos do poligono (0 = painel inteiro)."""
    out = []
    for _, o, ex, ey, poly in shapes:
        det = ex[0] * ey[1] - ey[0] * ex[1] or 1e-9
        out.append(((o[0], o[1], ey[1] / det, -ey[0] / det), (-ex[1] / det, ex[0] / det, len(poly or ()), 0.0)))
    return out


def _canvas_box(win_w, win_h, cw, ch):
    """Onde o canvas cw x ch cai na janela, ENCAIXADO (barras pretas no que sobra), em uv da
    janela com origem EMBAIXO (gl_FragCoord / u_res): (x, y, w, h)."""
    if not (win_w and win_h and cw and ch):
        return (0.0, 0.0, 1.0, 1.0)
    k = (cw / ch) / (win_w / win_h)
    return ((1 - k) / 2, 0.0, k, 1.0) if k < 1 else (0.0, (1 - 1 / k) / 2, 1.0, 1 / k)


def _rect_uv(rect, box):
    """rect de um canal (OVERLAYS[i]['rect'] = [x, y, w, h] no canvas, 0..1, origem EM CIMA como
    no dash; ausente = canvas inteiro) -> uv da janela (origem embaixo) dentro de `box`."""
    x, y, w, h = rect if rect and len(rect) == 4 else (0.0, 0.0, 1.0, 1.0)
    bx, by, bw, bh = box
    return (bx + x * bw, by + (1 - y - h) * bh, max(1e-4, w * bw), max(1e-4, h * bh))


def _fit_vf(fit, src_w=0, src_h=0, pad='black'):
    """-vf de uma fonte (camera, tela ou midia) no OUTPUT: 'fill' (preencher) = ESTICA pra
    cobrir a saida inteira (pode distorcer); 'fit' = ENCAIXA inteira sem distorcer, com margens
    pretas. O 'fit' corrige o aspecto do CANVAS (FIT_W:FIT_H; sem canvas = a janela), nao so o da
    textura WIDTHxHEIGHT: a saida depois estica a textura pro canvas, entao a correcao antecipa
    esse esticao (objeto redimensionado fora do aspecto do canvas estica junto). Sem as
    dims da fonte (src_w/h=0) cai no estica."""
    if fit != 'fit' or not (src_w and src_h and FIT_W and FIT_H):
        return f'scale={WIDTH}:{HEIGHT},setsar=1'
    ta = WIDTH / HEIGHT
    r = (src_w / src_h) * ta / (FIT_W / FIT_H)   # aspecto alvo DENTRO da textura
    tw, th = (WIDTH, WIDTH / r) if r >= ta else (HEIGHT * r, HEIGHT)
    tw, th = int(round(tw)), int(round(th))
    return f'scale={tw}:{th},pad={WIDTH}:{HEIGHT}:({WIDTH}-{tw})/2:({HEIGHT}-{th})/2:{pad},setsar=1'


# opcao 2: -fflags nobuffer corta a fila interna do ffmpeg (menos latencia ate o 1o frame no
# pipe). Nao mexe em -probesize/-analyzeduration: zerar faz o h264 comecar a decodificar sem
# frame de referencia -> "co located POCs unavailable" e uns frames corrompidos na entrada.
_FAST_IN = list(plat.FFMPEG_SIG)   # tambem a assinatura que plat.reap_orphans reconhece


def _spawn_ffmpeg(v, paced=False, ss=0.0, rev=False):
    """v = state['video'] = {'mode':'webcam'|'screen'|'media', ...}. Sempre escala pra WIDTH x
    HEIGHT fixos (nao mexe nos globais ao vivo — trocar de fonte pelo dash mantem a resolucao
    de saida; pra aspect certo de tela, reinicie com --screen). stderr descartado: 'fonte
    morta' a gente detecta por poll/timeout, e o teardown do pool cospe broken-pipe a toa.
    paced=True (video SEM audio no _pool_reader): sem -re — quem marca o ritmo e' o leitor, na VELOCIDADE
    da fonte; o ffmpeg espera no pipe cheio. ss/rev (TOCAR DO PONTO / INVERTER, so' paced): comeca em ss s do arquivo (sem -stream_loop:
    com os dois o laco volta pra lugares errados — o leitor recomeca do 0 no fim) | toca o video INVERTIDO (_rev_pick: a lista dos pedacos; nao pronto = pra frente)."""
    if v['mode'] == 'screen':
        r = v['region']
        cmd = ['ffmpeg', '-loglevel', 'error', *_FAST_IN, *plat.screen_input_args(r),
               '-vf', _fit_vf(v.get('fit', 'fill'), r['w'], r['h']), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    elif v['mode'] == 'media':
        vf = _fit_vf(v.get('fit', 'fill'), *(_probe_dims(v['path']) or (0, 0)))
        if v.get('media_kind') == 'video':  # loop infinito, em tempo real
            src = _bounce_source(v['path']) if v.get('bounce') else v['path']
            inp, part = None, False
            if rev and paced and not v.get('bounce'):   # (12-08) com 🔊 tambem: o invertido leva o som de tras pra frente
                pk = _rev_pick(v['path'], ss)   # (12-09) a LISTA dos pedacos invertidos; ss vira o ponto DENTRO dela
                if pk:
                    src, ss, part = pk
                    inp = ['-f', 'concat', '-safe', '0', '-i', src]
            inp = inp or ['-i', src]
            loop = [] if (paced and ss > 0.04) or part else ['-stream_loop', '-1']   # (lista parcial: sem laco, o leitor pede a continuacao)
            pz = paced and not v.get('audio')   # (12-08, medido) sem -ss o 1o laco pulava ~0,5 s (o fps=30 + o atraso do B-frame); -ss 0 + laco = do
            seek = ['-ss', f'{ss:.3f}' if ss > 0.04 else '0'] if pz else ['-ss', f'{ss:.3f}'] if paced and ss > 0.04 else []   # quadro 0, voltando
            # no 0. -ss T + laco volta pra lugar errado: a busca vai SEM laco. Com 🔊 (12-08): so' a BUSCA (o -ss vale pro video E o som)
            hw, vf = ([], vf) if src.lower().endswith(('.gif', '.txt')) else plat.hw_decode(src, vf, _fmt_cache.get(src))   # GPU decodifica (+ escala, com VAAPI) quando da (GIF e os pedacos invertidos .txt, 720p: CPU)
            if vf.startswith('scale='):        # escala na CPU: 'area' = media de caixa (reduz sem serrilhar, mais barata que o bicubico)
                head, _, rest = vf.partition(',')
                vf = head + ':flags=area' + (',' + rest if rest else '')
            vf = 'fps=30,' + vf                # 30 fps ANTES de escalar: video de 60 escalava o dobro e o -r jogava metade fora
            cmd = ['ffmpeg', '-loglevel', 'error', *_FAST_IN, *loop, *seek, *([] if paced and not v.get('audio') else ['-re']), *hw,
                   *inp, '-map', '0:v:0', '-vf', vf, '-r', '30', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
            if v.get('audio') and plat.IS_WIN:   # sem pass_fds no Windows: 2o ffmpeg so' pro audio
                p = subprocess.Popen(plat.child_cmd(cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                p.audio_proc = subprocess.Popen(plat.child_cmd(
                    ['ffmpeg', '-loglevel', 'error', *loop, *seek, '-re', *inp, '-map', '0:a:0',
                     '-ac', '1', '-ar', '44100', '-f', 's16le', '-']), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                p.audio = p.audio_proc.stdout
                p.rev_part = part
                return p
            if v.get('audio'):  # fonte de audio (🔊 na mesa): 2a saida, PCM no pipe p.audio
                rfd, wfd = os.pipe()
                cmd += ['-map', '0:a:0', '-ac', '1', '-ar', '44100', '-f', 's16le', f'pipe:{wfd}']
                p = subprocess.Popen(plat.child_cmd(cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, pass_fds=(wfd,))
                os.close(wfd)
                p.audio = os.fdopen(rfd, 'rb')
                p.rev_part = part
                return p
            p = subprocess.Popen(plat.child_cmd(cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            p.rev_part = part
            if src == v['path'] and v.get('bounce'):  # rebate ainda renderizando: lembra do proc
                procs = _media_procs.setdefault(v['path'], set())
                procs.difference_update({q for q in procs if q.poll() is not None})
                procs.add(p)
                if _bounce_jobs.get(v['path']) != 'busy':  # ficou pronto nesse meio-tempo
                    p.terminate()
            return p
        else:                               # imagem parada: repete o mesmo frame a 30 fps
            cmd = ['ffmpeg', '-loglevel', 'error', '-loop', '1', '-framerate', '30',
                   '-i', v['path'], '-vf', vf, '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    else:
        dev = _cam_device(v['device'])   # a cada abertura: depois de uma queda do USB a camera volta com outro numero
        threading.Thread(target=_cam_preset, args=(dev, True), daemon=True).start()
        cmd = ['ffmpeg', '-loglevel', 'error', *_FAST_IN, *plat.cam_input_args(dev, WIDTH, HEIGHT),
               '-vf', _fit_vf(v.get('fit', 'fill'), WIDTH, HEIGHT), '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-']
    return subprocess.Popen(plat.child_cmd(cmd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


_cam_at = {}   # id da fonte -> onde a camera dela (CAM_NAME) foi achada da ultima vez (so' pro log nao repetir)


def _cam_nome(device):
    m = getattr(tuning, 'CAM_NAME', None) or CAM_NAME
    return m.get(device) if isinstance(m, dict) else (m if device == plat.default_cam() else None)


def _cam_device(device):
    """O device que o ffmpeg abre pra fonte `device` (o que vem depois de 'webcam:' na cena). Sem CAM_NAME pra ela = o
    proprio. Com: o no' ONDE A CAMERA COM ESSE NOME ESTA' AGORA. Camera ausente = um caminho que nao abre, de proposito:
    o ffmpeg morre na hora e o leitor tenta de novo com backoff ate' ela voltar — cair no caminho da cena abriria OUTRA
    camera (a do notebook no telao) e, como ela entrega frame, a certa nunca mais seria procurada."""
    name = _cam_nome(device)
    if not name:
        return device
    dev = plat.find_cam(name)
    if _cam_at.get(device) != dev:
        _cam_at[device] = dev
        print(f'camera {name!r} (fonte {device}): ' + (f'em {dev}' if dev else 'NAO ENCONTRADA — esperando ela aparecer'))
    return dev or f'camera {name} ausente'


_cam_preset_on = {}   # device -> preset aplicado (o reload do tuning so' reaplica o que mudou)


def _cam_preset(device, fresh=False):
    """Trava os controles de `device` com o CAM_PRESET que casa com o nome dela. Thread propria (v4l2-ctl);
    `fresh` = camera abrindo agora: espera o ffmpeg ligar o stream (tem camera que volta pro auto ao ligar)."""
    name = plat.cam_name(device)
    hit = [(k, c) for k, c in getattr(tuning, 'CAM_PRESET', CAM_PRESET).items() if k.lower() in name.lower()]
    if not hit or (not fresh and _cam_preset_on.get(device) == hit[0][1]):
        return
    _cam_preset_on[device] = hit[0][1]
    if fresh:
        time.sleep(1.0)
    bad = plat.cam_controls(device, hit[0][1])
    print(f'camera {name} ({device}): preset {hit[0][0]}' + (f' — NAO pegou: {", ".join(bad)}' if bad else ' ok'))


def _kill(proc):
    """Mata o ffmpeg E ESPERA sair — v4l2 e exclusivo, sem isso o proximo ffmpeg pega
    'Device or resource busy' e a webcam nao volta."""
    proc.terminate()
    try:
        proc.wait(timeout=1.5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    ap = getattr(proc, 'audio_proc', None)   # Windows: o ffmpeg separado do audio
    if ap:
        ap.kill()
    a = getattr(proc, 'audio', None)   # pipe de audio do video-fonte-de-audio
    if a:
        try:
            a.close()
        except OSError:
            pass


def _video_label(v):
    if not v:
        return ''
    if v['mode'] == 'media':
        return f"mídia: {v.get('name', '')}"
    return v['device'] if v['mode'] == 'webcam' else f"tela: {(v.get('region') or {}).get('name', '')}"


# --- imagens paradas: decodifica UMA vez pro buffer RGB e guarda. Trocar entre imagens ja
# vistas vira uma troca de ponteiro (~0ms) em vez de matar+respawnar o ffmpeg (~200-500ms), e
# nao deixa um ffmpeg rodando a 30 fps so pra repetir o mesmo frame.
# ponytail: cache sem teto — vive so enquanto o processo vive; ~0.9 MB por (arquivo, fit,
# tamanho de janela). Dezenas de imagens x 2-3 tamanhos = poucos MB. Poe um LRU se crescer.
_still_cache = {}
_still_alpha = {}   # mesma chave -> alpha (np.uint8[FRAME_SIZE], replicado em RGB); ausente = opaca
_still_fundo = {}   # mesma chave -> {'escuro' | 'claro': a imagem sobre preto | branco, opaca}; ausente = sem transparencia


def _still_rgba(v, pre=''):
    """a imagem encaixada no quadro, np.uint8[HEIGHT*WIDTH, 4] (None se falhar). pre = filtro ANTES de reduzir."""
    vf = 'format=rgba,' + pre + _fit_vf(v.get('fit', 'fill'), *(_probe_dims(v['path']) or (0, 0)), pad='black@0')
    try:
        out = subprocess.run(
            ['ffmpeg', '-loglevel', 'error', '-i', v['path'], '-vf', vf, '-frames:v', '1',
             '-pix_fmt', 'rgba', '-f', 'rawvideo', '-'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    n = WIDTH * HEIGHT * 4
    return np.frombuffer(out[:n], dtype=np.uint8).reshape(-1, 4) if len(out) >= n else None


def _fundos(v):
    """FUNDO da imagem transparente (OVERLAYS[].fundo, 2026-12-17): {'escuro': sobre preto, 'claro': sobre branco}. A cor e' multiplicada
    pelo alfa ANTES de reduzir: o pixel vazio de um PNG e' preto, e reduzido junto deixaria um contorno escuro em volta do logo no branco."""
    px = _still_rgba(v, pre='premultiply=inplace=1,')
    if px is None:
        return None
    esc = np.ascontiguousarray(px[:, :3]).reshape(-1)
    vazio = np.repeat(255 - px[:, 3], 3)
    return {'escuro': esc, 'claro': np.minimum(esc.astype(np.uint16) + vazio, 255).astype(np.uint8)}


def _decode_still(v):
    """v = state['video'] de uma imagem -> np.uint8[FRAME_SIZE] rgb (None se falhar). Cacheado por
    (arquivo, fit, tamanho da janela): o -vf depende do aspecto da janela (ver _fit_vf). Decodifica
    em RGBA: se a imagem tem transparencia (PNG/WebP/GIF), o alpha vai pro _still_alpha e a saida
    mistura por pixel (as margens do 'fit' tambem ficam transparentes)."""
    key = (v['path'], v.get('fit', 'fill'), FIT_W, FIT_H)
    arr = _still_cache.get(key)
    if arr is None:
        px = _still_rgba(v)
        if px is not None:
            arr = np.ascontiguousarray(px[:, :3]).reshape(-1)
            fd = _fundos(v) if px[:, 3].min() < 255 else None   # (ja' prontos: trocar o fundo ao vivo e' so' trocar de quadro)
            if fd:
                _still_fundo[key] = fd
            else:
                _still_fundo.pop(key, None)
            if px[:, 3].min() < 255:
                _still_alpha[key] = np.repeat(px[:, 3], 3)
            else:
                _still_alpha.pop(key, None)
            _still_cache[key] = arr
    return arr


def _is_still(v):
    return bool(v) and v.get('mode') == 'media' and v.get('media_kind') != 'video'


def _apply_still(v):
    arr = _decode_still(v)
    if arr is not None:
        state['frame'] = arr


def prewarm_media():
    """Thread daemon no start: decodifica toda imagem da galeria pro _still_cache (1a troca ja
    instantanea) e aquece _probe_dims dos videos — senao o 1o _sync_overlays trava o video_thread
    num ffprobe frio por video, e o 1o video da sessao congela ate esquentar."""
    for m in dash_server.media_items(MEDIA_DIR):
        p = os.path.join(MEDIA_DIR, m.get('file', ''))
        if not os.path.isfile(p):
            continue
        if m.get('kind') == 'video':
            if _probe_dims(p) and not p.lower().endswith('.gif'):   # (12-16) e o teste da GPU, por formato: a 1a troca nao paga ele
                plat.hw_decode(p, _fit_vf('fill', *_probe_dims(p)), _fmt_cache.get(p))
        else:
            _decode_still({'path': p, 'fit': 'fit' if m.get('fit') == 'fit' else 'fill'})


# (2026-12-16) O POOL de videos quentes SAIU com a bandeja das fontes: ate' 4 videos que ninguem via decodificavam o tempo todo (medido:
# ~120% de CPU de ffmpeg com SO' a camera no ar). Agora so' decodifica o que a cena usa (_ovl); trocar a fonte = a PONTE (_ponte) segura
# o ultimo quadro da antiga ate' o 1o da nova. VIDEO_POOL/VIDEO_POOL_MAX de um tuning.py antigo nao sao mais lidos.

READER_STALL_S = 8.0   # ffmpeg vivo sem frame por isso = travado (camera em pane): mata e reabre


def _reader_backoff(e):
    """Espera antes de reabrir uma fonte que falhou: 0.3 s, dobrando ate' 5 s (camera em pane nao
    leva centenas de aberturas por minuto — cada uma e' um probe USB que ela nao responde)."""
    e['fails'] = e.get('fails', 0) + 1
    end = time.monotonic() + min(5.0, 0.3 * 2 ** (e['fails'] - 1))
    while e['run'] and running and time.monotonic() < end:
        time.sleep(0.1)


VEL_FPS = 30.0   # o -r dos videos: 30 quadros por segundo de relogio (o leitor marca o ritmo)


def _paced(v):
    """o leitor marca o ritmo: video de arquivo sem audio (o com 🔊 vai no -re: o relogio e' o do som)"""
    return v.get('mode') == 'media' and v.get('media_kind') == 'video' and not v.get('audio')


def _playable(v):
    """marca / ▶ / inverter / pausa (12-08: com 🔊 tambem — o -ss e o invertido levam o som junto); o REBATER nao (ja' vai e volta)"""
    return v.get('mode') == 'media' and v.get('media_kind') == 'video' and not v.get('bounce')


def _vid_t(e):
    """onde o video do leitor `e` esta' (s, no sentido NORMAL) | None sem duracao. Conta os quadros lidos (30/s) desde a busca."""
    d = e.get('dur')
    if not d:
        return None
    t = (e.get('ss', 0.0) + e.get('n', 0) / VEL_FPS) % d
    return d - t if e.get('rev') else t


def _reopen(e):
    """Reabre a fonte de `e` (depois do backoff). Abrir pode LEVANTAR (sem memoria pro fork, ffmpeg sumiu): a thread do
    leitor morria ali e a fonte nunca mais voltava. Agora o processo velho fica — morto: o leitor ve o fim do pipe,
    espera mais (o backoff cresce) e tenta de novo."""
    try:
        _reader_spawn(e, e.get('rev', False), 0.0)
        e.pop('err', None)
    except Exception as ex:
        if e.get('err') != str(ex):   # sem repetir no log a cada tentativa
            e['err'] = str(ex)
            print(f'fonte {_video_label(e["v"])}: nao abriu ({type(ex).__name__}: {ex}) — tentando de novo')


_readers = []   # entradas com leitor vivo (o vigia olha todas, tambem as que ja' sairam do _ovl)


def _watch_readers():
    """VIGIA do leitor preso DENTRO de um frame: o ffmpeg entregou meio frame e travou -> o read do _pool_reader bloqueia
    pra sempre (a deteccao de travada dele so' roda ENTRE frames): a fonte nunca reabre e, fechada, o ffmpeg preso
    segue segurando a camera. Leitura parada ha' mais que READER_STALL_S = mata o ffmpeg: o read volta com o fim do pipe
    e o caminho normal (backoff + reabrir) assume. Roda a cada volta do video_thread (matar ESPERA o processo sair:
    nunca do loop GL)."""
    now = time.monotonic()
    for e in list(_readers):
        if e['v'].get('mode') == 'webcam':   # trocaram a camera desta fonte (tuning.CAM_NAME, Equipamento > Camera): fecha, e o leitor reabre na nova
            nome, era = _cam_nome(e['v'].get('device')), e.get('cam_nome')
            e['cam_nome'] = (nome,)
            if era and era != (nome,):
                print(f'fonte {_video_label(e["v"])}: agora e\' {nome or "a que estiver no lugar dela"} — reabrindo')
                threading.Thread(target=_kill, args=(e['proc'],), daemon=True).start()   # (_kill espera ate' 1,5 s: fora desta thread)
        t = e.get('reading')
        if t and now - t > READER_STALL_S:
            e['reading'] = None
            print(f'fonte {_video_label(e["v"])}: travou no meio de um frame — reabrindo')
            _kill(e['proc'])


def _reader_spawn(e, rev, ss):
    """ffmpeg novo do leitor no ponto `ss` (no sentido `rev`). Invertido sem o pedaco desse ponto pronto (12-09): toca PRA FRENTE do
    mesmo lugar (e['rev'] falso: o _apply_play pede o invertido de novo quando o pedaco fica pronto)"""
    d = e.get('dur') or 0
    if rev and d and not _rev_pick(e['v']['path'], ss):
        rev, ss = False, max(0.0, d - ss)
    e['proc'] = _spawn_ffmpeg(e['v'], paced=True, ss=ss, rev=rev)
    e['rev'], e['ss'], e['n'] = rev, ss, 0
    e['spawn_t'] = time.monotonic()


def _play_prep(e, key):
    """(12-09, pedido: "ao dar play no video ele da' uma pequena travada, quero play lisinho") PRONTIDAO: um 2o ffmpeg ja' parado no
    ponto do proximo ▶ (`key` = (invertido, ss) = a marca no sentido de agora), com o 1o quadro LIDO (na mao) e o 2o esperando no pipe.
    O ▶ so' troca de leitor (_pool_reader) — sem ela, a imagem congelava a busca + a abertura do decodificador (~0,4 s em 1080p; medido:
    tests/medir_play.py). So' video sem 🔊 (o -re do com som correria pra alcancar o tempo parado). key None = sem prontidao.
    Aqui so' o PEDIDO: quem cria o ffmpeg e' o leitor (_prep_spawn), thread LONGA — o --pdeathsig mata o filho quando a THREAD que o
    criou termina (nascido numa thread curta, ele morria logo depois do 1o quadro)."""
    pr = e.get('prep')
    if (pr and pr['key'] == key) or e.get('prep_want', 0) == key:
        return
    e['prep'] = None
    if pr and pr.get('proc'):
        threading.Thread(target=_kill, args=(pr['proc'],), daemon=True).start()
    if key is None or not _paced(e['v']):
        e.pop('prep_want', None)
        return
    if key[0] and not _rev_pick(e['v']['path'], key[1]):   # (o invertido desse ponto ainda nao existe)
        e.pop('prep_want', None)
        return
    e['prep_want'] = key


def _prep_spawn(e):
    """(no leitor) nasce a prontidao pedida; o 1o quadro e' lido numa thread curta (ler pode; criar nao)"""
    key = e.pop('prep_want', None)
    if key is None:
        return
    try:
        p = _spawn_ffmpeg(e['v'], paced=True, ss=key[1], rev=key[0])
    except OSError:
        return
    pr = {'key': key, 'proc': p, 'frame': None}
    e['prep'] = pr

    def le():
        f = read_exact(p.stdout, FRAME_SIZE)
        if f is None or e.get('prep') is not pr or not e['run']:
            pr['dead'] = 1
            _kill(p)
            return
        pr['frame'] = np.frombuffer(f, dtype=np.uint8)   # (por ultimo: o leitor so' usa com o quadro na mao)
    threading.Thread(target=le, daemon=True).start()


def _pool_reader(e):
    last = time.monotonic()
    pos, tp = 1.0, last   # pos = quadros devidos (anda 30 por segundo); 1 quadro lido = 1 a menos
    _readers.append(e)
    while e['run'] and running:
        if e.get('prep_want') is not None and 'req' not in e:
            _prep_spawn(e)
        req = e.get('req')
        if req is not None and not e.get('n') and time.monotonic() - e.get('spawn_t', 0) < 0.5:
            req = None   # (12-09) a busca anterior ainda nao deu quadro: espera ela (arrastando, uma busca por passo = nenhum quadro nunca)
        elif req is not None:
            e.pop('req', None)
        if req is not None:   # TOCAR DO PONTO / INVERTER: ffmpeg novo no ponto (o quadro velho fica na tela ate' o 1o novo)
            rev, ss = req
            old = e['proc']
            pr = e.get('prep')
            if pr and pr['key'] == (rev, ss) and pr['frame'] is not None and pr['proc'].poll() is None:   # a PRONTIDAO: troca, sem esperar
                e['prep'] = None
                e['proc'], e['rev'], e['ss'], e['n'] = pr['proc'], rev, ss, 1
                e['frame'] = pr['frame']
                e['t'] = time.monotonic()
                pr['proc'].nframes = 1
                pos = 0.0   # (o quadro da marca acabou de entrar: o proximo daqui a 1/30 s)
                peek = 0
            else:
                _reader_spawn(e, rev, ss)
                pos, peek = 1.0, 1
            threading.Thread(target=_kill, args=(old,), daemon=True).start()   # (_kill espera ate' 1,5 s: fora do leitor)
            tp = last = time.monotonic()
            if e.get('pausa'):   # pausado: vai pro ponto e MOSTRA esse quadro (um so'), segue pausado
                e['hold'], e['peek'] = (rev, ss), peek
                if not peek:
                    e.pop('peek', None)
                e.pop('parado', None)
            continue
        if e.get('espera') and e.get('n') and 'req' not in e:   # PROXIMA cena: o 1o quadro esta' na mao; o ffmpeg dorme no pipe cheio ate' o GO
            time.sleep(0.02)
            e['t'] = tp = last = time.monotonic()   # (esperar de proposito nao e' travar)
            pos = 1.0
            continue
        if e.get('pausa') and not e.get('peek'):   # PAUSA (12-08): congela no quadro de agora
            if e.get('hold') is None:
                d_ = e.get('dur') or 0
                e['hold'] = (bool(e.get('rev')), (e.get('ss', 0.0) + e.get('n', 0) / VEL_FPS) % d_ if d_ else 0.0)
                if not _paced(e['v']):   # com 🔊 (-re): o ffmpeg MORRE (o som para limpo; parado no pipe, o -re correria depois pra alcancar)
                    threading.Thread(target=_kill, args=(e['proc'],), daemon=True).start()
                    e['parado'] = 1
            time.sleep(0.05)
            e['t'] = tp = last = time.monotonic()   # (pausado nao e' travado: _stale_sources)
            pos = 1.0
            continue
        if e.get('hold') is not None and not e.get('pausa'):   # saiu da pausa
            hold = e.pop('hold')
            if e.pop('parado', None):   # o ffmpeg morreu na pausa: renasce no ponto
                e['req'] = hold
                continue
        p = e['proc']
        if _paced(e['v']):
            t = time.monotonic()
            pos = min(pos + (t - tp) * VEL_FPS, 4.0)   # atrasou (troca, travada): nao corre pra alcancar
            tp = t
            if pos < 1.0:
                time.sleep(min(0.05, (1.0 - pos) / VEL_FPS))
                last = time.monotonic()   # esperar de proposito nao e' travar
                continue
        try:
            ready = plat.readable(p.stdout, 0.2)
        except (ValueError, OSError):
            break
        if not ready:
            dead = p.poll() is not None
            if (dead or time.monotonic() - last > READER_STALL_S) and e['run'] and running:
                if not dead:
                    _kill(p)                      # travado: sem isso segura o device pra sempre
                _reader_backoff(e)
                if e['run'] and running:
                    _reopen(e)
                last = time.monotonic()
            continue
        e['reading'] = time.monotonic()       # pro vigia (_watch_readers): o read que nao volta
        f = read_exact(p.stdout, FRAME_SIZE)
        e['reading'] = None
        if f is not None:
            pos -= 1.0
            e['t'] = last = time.monotonic()   # saude (_stale_sources): fonte parada = frame velho. ANTES do frame: quem ve o frame novo le a hora dele (lat_thread)
            e['frame'] = np.frombuffer(f, dtype=np.uint8)
            e['fails'] = 0
            e['n'] = e.get('n', 0) + 1
            p.nframes = getattr(p, 'nframes', 0) + 1   # relogio do video (-r 30) pro audio_thread alinhar
            if e.pop('peek', None) and not _paced(e['v']):   # o quadro da marca, pausado com 🔊: o ffmpeg morre de novo
                threading.Thread(target=_kill, args=(p,), daemon=True).start()
                e['parado'] = 1
        elif e['run'] and running:
            _kill(p)
            if getattr(p, 'rev_part', False) and e.get('n') and e.get('dur'):   # (12-09) fim da lista PARCIAL do invertido: continua dali
                nxt = e.get('ss', 0.0) + e['n'] / VEL_FPS                        # (com os pedacos que ficaram prontos; no fim, do comeco)
                _reader_spawn(e, True, nxt if nxt < e['dur'] - 0.05 else 0.0)
                last = time.monotonic()
                continue
            if e.get('ss', 0.0) > 0.04 and e.get('n'):   # a BUSCA (sem laco) chegou no fim: recomeca do 0, agora em laco, sem esperar
                _reader_spawn(e, e.get('rev', False), 0.0)
                last = time.monotonic()
                continue
            _reader_backoff(e)
            if e['run'] and running:
                _reopen(e)
            last = time.monotonic()
    _readers.remove(e)
    pr = e.pop('prep', None) or {}
    for p, meu in ((e['proc'], True), (pr.get('proc'), pr.get('frame') is not None)):
        if p:
            if meu:   # (12-21) so' esta thread lia: FECHA o pipe antes. Preso escrevendo num pipe cheio o ffmpeg nao ve o SIGTERM, e cada um
                p.stdout.close()   # levava 1,5 s pra sair (leitor + prontidao = 3 s): a LISTA da fonte trocando no kick empilhava processos
            _kill(p)


# --- MEDIDOR DE ATRASO (PRISMA_LAT=N, N medidas): a camera APONTADA pra tela de saida. A saida pisca preto -> branco
# (loop GL, logo antes do flip) e esta thread ve o brilho subir no quadro que o leitor da camera entrega. Duas partes:
#   ida   = flip do branco -> quadro claro chega no leitor   (tela/telao + camera + USB + ffmpeg + pipe)
#   volta = quadro chega no leitor -> flip do quadro GL que o usou   (espera do ritmo + render)
# ida + volta = da luz real ate' o pixel. A cena segue renderizando por baixo (o custo dela conta). Sai ao terminar.
LAT = {'c': None, 'shown': None, 'tc': 0.0, 'snap': 0.0, 't1': None, 't2': None}   # c = cor forcada (None = desligado)


def lat_stats(rows):
    """[(ida, volta)] em ms -> {'ida'|'volta'|'total': (media, menor, pior)}."""
    cols = {'ida': [a for a, _ in rows], 'volta': [b for _, b in rows], 'total': [a + b for a, b in rows]}
    return {k: (sum(v) / len(v), min(v), max(v)) for k, v in cols.items()}


def lat_thread(n):
    global running


    def fim(msg):
        global running
        print('latencia:', msg, flush=True)
        LAT['c'] = None
        running = False

    def cam():
        return next((e for k, e in list(_ovl.items()) if k.startswith('webcam:') and e.get('frame') is not None), None)
    end = time.monotonic() + 30
    while running and not cam() and time.monotonic() < end:
        time.sleep(0.1)
    e = cam()
    if not e:
        return fim('nenhuma camera viva na mesa (a cena precisa de uma fonte webcam)')
    seen = [None]

    def nxt(timeout):
        """espera o PROXIMO quadro da camera -> (brilho 0..255, hora em que chegou no leitor) | None"""
        end = time.monotonic() + timeout
        while running and time.monotonic() < end:
            f = e['frame']
            if f is not seen[0]:
                seen[0] = f
                return float(f[::997].mean()), e['t']   # ~2800 amostras espalhadas: barato, fora do loop GL
            time.sleep(0.0005)

    def cor(c):
        """poe a cor na saida -> hora do 1o flip com ela"""
        LAT['c'] = c
        end = time.monotonic() + 2
        while running and LAT['shown'] != c and time.monotonic() < end:
            time.sleep(0.0005)
        return LAT['tc']

    def nivel(c, secs):
        cor(c)
        time.sleep(secs)
        v = [x[0] for x in (nxt(0.5) for _ in range(8)) if x]
        return sum(v) / len(v) if v else 0.0

    def volta(t1):
        """quadro que chegou no leitor em t1 -> ms ate' o flip do quadro GL que o usou | None"""
        LAT['t2'] = None
        LAT['t1'] = t1
        end = time.monotonic() + 1
        while running and LAT['t2'] is None and time.monotonic() < end:
            time.sleep(0.0005)
        t2, LAT['t1'] = LAT['t2'], None
        return (t2 - t1) * 1000.0 if t2 is not None else None
    preto = nivel(0.0, 3.0)                          # preset da camera (1 s depois de abrir) + exposicao assentar
    cor(1.0)                                         # branco = o PICO logo depois da virada (auto-exposicao compensa em ~1 s)
    end = time.monotonic() + 0.6
    branco = max([x[0] for x in iter(lambda: nxt(0.2) if time.monotonic() < end else None, None)] or [0.0])
    rows = []
    if branco - preto < 6:
        print(f'latencia: a camera nao ve a tela piscar (preto {preto:.0f}, branco {branco:.0f} de 255): aponte ela pra saida. '
              'Medindo so\' a VOLTA (quadro no leitor -> flip).', flush=True)
        cor(0.0)
        for _ in range(n):
            time.sleep(0.05 + float(np.random.random()) * 0.1)
            seen[0] = e['frame']   # (12-15) espera um quadro NOVO: o que ja' estava no leitor chegou ate' 1 quadro da camera atras
            r = nxt(1.0)           # e a espera dele entrava na "volta" (media +20 ms, pior +47 com a camera a 20 fps)
            v = volta(r[1]) if r else None
            if v is not None:
                rows.append(v)
        if not rows:
            return fim('nenhuma medida valeu')
        return fim(f'{len(rows)} medidas, saida a {state["output"].get("fps", "?")} fps (alvo {getattr(tuning, "OUTPUT_FPS", 60)}, '
                   f'trabalho {state["output"].get("ms", "?")} ms/quadro)\n  volta  media {sum(rows) / len(rows):6.1f}  menor {min(rows):6.1f}  pior {max(rows):6.1f} ms')
    for _ in range(n):
        cor(0.0)
        time.sleep(0.5 + float(np.random.random()) * 0.4)      # fase ao acaso contra os quadros da camera e da tela
        r = nxt(1.0)
        while r and r[0] > preto + 0.15 * (branco - preto):   # ainda claro da piscada anterior (auto-exposicao)
            r = nxt(1.0)
        t0 = cor(1.0)
        r = nxt(1.5)
        while r and not (r[0] >= preto + 0.3 * (branco - preto) and r[1] > t0):
            r = nxt(1.5) if time.monotonic() - t0 < 1.5 else None
        if not r:
            print('latencia: medida perdida (o brilho nao subiu em 1,5 s)', flush=True)
            continue
        v = volta(r[1])
        if v is not None:
            rows.append(((r[1] - t0) * 1000.0, v))
            print(f'latencia {len(rows):2d}: ida {rows[-1][0]:6.1f}  volta {rows[-1][1]:5.1f}  total {sum(rows[-1]):6.1f} ms', flush=True)
    if not rows:
        return fim('nenhuma medida valeu')
    st = lat_stats(rows)
    print(f'latencia: {len(rows)} medidas, saida a {state["output"].get("fps", "?")} fps (alvo {getattr(tuning, "OUTPUT_FPS", 60)}, trabalho {state["output"].get("ms", "?")} ms/quadro), '
          f'contraste {branco - preto:.0f}/255\n'
          + '\n'.join(f'  {k:6s} media {a:6.1f}  menor {b:6.1f}  pior {c:6.1f} ms' for k, (a, b, c) in st.items()), flush=True)
    fim('fim')


_dur_cache = {}


def _probe_dur(path):
    """duracao (s) do arquivo via ffprobe; None se falhar. Cacheado por mtime."""
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    hit = _dur_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    try:
        d = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                                          stderr=subprocess.DEVNULL, timeout=5).decode().strip())
        d = d if d > 0.1 else None
    except (subprocess.SubprocessError, ValueError, OSError):
        d = None
    _dur_cache[path] = (mt, d)
    return d


# --- TOCAR DO PONTO / INVERTER (2026-12-08, pedido: "o botao da play no video a partir do momento que foi setado — uma barra de progresso
# pra marcar; ao lado um botao de inverter o sentido, toggle, o video inverte da parte que esta'"; a VELOCIDADE saiu). Por ARQUIVO (o
# leitor e' por arquivo: a mesma fonte 2x segue o 1o canal). OVERLAYS[].ini = a marca (0..1 da duracao), .rev = de tras pra frente;
# POST /vid {file} -> state['vgo'][file] += 1 = recomeca na marca, no sentido de agora. INVERTER = tocar o video INVERTIDO pre-renderizado
# (cache) a partir do ponto espelhado.
# (12-09, pedido: "o botao de reverse nao funciona" — os videos de 3, 5 e 27 min passavam do limite de 120 s e a recusa era so' um print)
# EM PEDACOS: o `reverse` do ffmpeg segura na RAM todos os quadros do que inverte, entao cada PEDACO de REV_PIECE_S s vira um arquivo
# invertido (p00012.mkv, ate' 1280x720: as texturas do motor nao passam disso; som em FLAC, sem o buraco de inicio do AAC entre pedacos),
# REV_JOBS de cada vez, A PARTIR DO PEDACO DO PONTO ATUAL e descendo (e' o que o invertido toca primeiro). O video invertido = uma LISTA
# do concat do ffmpeg com os pedacos de tras pra frente: o 1o pedaco pronto ja' toca (lista parcial; no fim dela o leitor pede a
# continuacao) e com todos prontos a lista inteira (todos.txt) entra em laco. Falha (disco, ffmpeg) -> vpos[5] = o motivo (o dash avisa e
# apaga o ◀). Enquanto o pedaco do ponto nao fica pronto, toca pra frente (vpos[3] = % pronto).
REV_PIECE_S = 5.0     # 150 quadros 720p = ~210 MB de quadros na RAM do reverse (medido: ~0,5 GB por ffmpeg com o x264)
REV_JOBS = 3          # pedacos ao mesmo tempo (12 nucleos: ~2,5 s por 10 s de 1080p, cada)
REV_MAX_WH = (1280, 720)
REV_CACHE_GB = 12.0   # o cache dos invertidos (~0,6 GB por 10 min de video) apaga os mais velhos ao passar disso
REV_DIR = os.path.join(os.path.dirname(BOUNCE_DIR), 'reverso')
_rev_jobs = {}  # caminho -> {'st': 'busy'|'fail', 'why', 'n', 'ok': set, 'doing': set, 'want': pedaco, 'dir', 'dur', 'wh'}
_rev_lock = threading.Lock()


def _rev_path(path):
    """a PASTA do invertido de `path` (pedacos + todos.txt)"""
    import hashlib
    st = os.stat(path)
    key = f'{os.path.abspath(path)}|{st.st_mtime_ns}|{st.st_size}|{REV_PIECE_S}|{REV_MAX_WH}|rev3'   # rev3 (12-09): em pedacos
    return os.path.join(REV_DIR, hashlib.sha1(key.encode()).hexdigest()[:16])


def _rev_size(w0, h0):
    """(w, h) do invertido: <= REV_MAX_WH e <= o original, aspecto mantido, par"""
    k = min(1.0, REV_MAX_WH[0] / max(w0, h0) if w0 >= h0 else REV_MAX_WH[0] / h0, REV_MAX_WH[1] / min(w0, h0))
    return max(2, int(w0 * k) // 2 * 2), max(2, int(h0 * k) // 2 * 2)


def _rev_piece_name(d, k):
    return os.path.join(d, f'p{k:05d}.mkv')


def _rev_trim_cache(keep):
    """cache > REV_CACHE_GB: apaga as pastas mais velhas (menos `keep`)"""
    try:
        ds = [os.path.join(REV_DIR, x) for x in os.listdir(REV_DIR)]
    except OSError:
        return
    def size(d):
        try:
            return sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) if os.path.isdir(d) else os.path.getsize(d)
        except OSError:
            return 0
    ds = sorted(((os.path.getmtime(d), d, size(d)) for d in ds if os.path.exists(d)))
    tot = sum(s for _, _, s in ds)
    for _, d, s in ds:
        if tot <= REV_CACHE_GB * 1e9:
            break
        if d != keep:
            shutil.rmtree(d, ignore_errors=True) if os.path.isdir(d) else os.unlink(d)
            tot -= s


def _rev_render_piece(path, j, k):
    """inverte o pedaco k (o arquivo de [k*P, (k+1)*P)) em p{k}.mkv; True = pronto"""
    a = k * REV_PIECE_S
    ln = min(REV_PIECE_S, j['dur'] - a)
    nq = max(1, int(round(ln * VEL_FPS)))   # quadros EXATOS (sem o trim saia 1 a mais: 164 pedacos = 5 s de desalinho)
    w, h = j['wh']
    out = _rev_piece_name(j['dir'], k)
    tmp = out + '.part.mkv'
    aud = ['-map', '0:a:0', '-af', f'apad=whole_dur={ln:.3f},atrim=end={ln:.3f},areverse', '-c:a', 'flac', '-sample_fmt', 's16'] if j['audio'] else ['-an']
    r = subprocess.run(plat.child_cmd(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{a:.3f}', '-t', f'{ln:.3f}', '-i', path, '-map', '0:v:0',
                                       '-vf', f'fps=30,trim=end_frame={nq},scale={w}:{h}:flags=area,setsar=1,reverse', *aud,
                                       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-g', '15', '-pix_fmt', 'yuv420p', tmp]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)
    if r.returncode or not os.path.isfile(tmp) or os.path.getsize(tmp) < 1000:
        raise OSError((r.stderr or b'').decode('utf-8', 'replace').strip().splitlines()[-1:] and
                      (r.stderr or b'').decode('utf-8', 'replace').strip().splitlines()[-1] or f'ffmpeg saiu com {r.returncode}')
    os.replace(tmp, out)


def _rev_next(j):
    """o proximo pedaco a fazer: do `want` descendo ate' o 0, depois do ultimo descendo ate' o want (o que o invertido toca primeiro)"""
    n, w = j['n'], min(j['n'] - 1, max(0, j['want']))
    for k in list(range(w, -1, -1)) + list(range(n - 1, w, -1)):
        if k not in j['ok'] and k not in j['doing']:
            return k
    return None


def _rev_finish(path, j):
    lst = os.path.join(j['dir'], 'todos.txt')
    with open(lst + '.part', 'w', encoding='utf-8') as f:
        f.writelines(f"file '{os.path.basename(_rev_piece_name(j['dir'], i))}'\n" for i in range(j['n'] - 1, -1, -1))
    os.replace(lst + '.part', lst)
    with _rev_lock:
        _rev_jobs.pop(path, None)
    print(f'invertido pronto: {os.path.basename(path)} ({j["n"]} pedaços, {time.monotonic() - j["t0"]:.0f} s)')


def _rev_worker(path, j):
    while running:
        fin = False
        with _rev_lock:
            if j['st'] != 'busy':
                return
            if len(j['ok']) >= j['n']:
                if j.get('fin'):
                    return
                j['fin'] = fin = True
            else:
                k = _rev_next(j)
                if k is None:
                    return
                j['doing'].add(k)
        if fin:
            try:
                _rev_finish(path, j)
            except OSError as ex:
                with _rev_lock:
                    j['st'], j['why'] = 'fail', f'cache: {ex}'[:200]
            return
        try:
            _rev_render_piece(path, j, k)
        except (subprocess.SubprocessError, OSError) as ex:
            with _rev_lock:
                j['doing'].discard(k)
                j['tries'] = j.get('tries', 0) + 1
                if j['tries'] > 2:   # (3 falhas: desiste, com o motivo — o dash avisa)
                    j['st'], j['why'] = 'fail', f'o ffmpeg falhou no pedaço {k} ({ex})'[:200]
                    print(f'inverter falhou ({os.path.basename(path)}): {j["why"]}')
            continue
        with _rev_lock:
            j['doing'].discard(k)
            j['ok'].add(k)


def _rev_job(path, want_t=None):
    """o trabalho de inverter `path` (comeca se preciso; want_t = o ponto, s no sentido normal, que deve ficar pronto primeiro) |
    None = ja' pronto (todos.txt). Falha fica no job (st 'fail') ate' _rev_forget."""
    d = _rev_path(path)
    if os.path.isfile(os.path.join(d, 'todos.txt')):
        return None
    with _rev_lock:
        j = _rev_jobs.get(path)
        if j is None:
            dur = _probe_dur(path)
            j = {'st': 'busy', 'why': '', 'dir': d, 'dur': dur or 0, 'ok': set(), 'doing': set(), 'want': 0, 't0': time.monotonic()}
            _rev_jobs[path] = j
            if not dur:
                j['st'], j['why'] = 'fail', 'não deu pra ler a duração do vídeo'
                return j
            j['n'] = max(1, int(math.ceil(dur / REV_PIECE_S - 1e-6)))
            j['wh'] = _rev_size(*(_probe_dims(path) or (1280, 720)))
            j['audio'] = _has_audio(path)
            need = dur * 0.06e6 * (1 + 2 * bool(j['audio']))   # ~0,06 MB/s de video 720p crf 21 (+ o FLAC)
            try:
                os.makedirs(d, exist_ok=True)
                for f in os.listdir(d):   # o que ja' ficou pronto antes (o app fechou no meio) vale
                    if f.startswith('p') and f.endswith('.mkv') and not f.endswith('.part.mkv'):
                        j['ok'].add(int(f[1:6]))
                _rev_trim_cache(d)
                free = shutil.disk_usage(d).free
            except (OSError, ValueError) as ex:
                j['st'], j['why'] = 'fail', f'cache: {ex}'[:200]
                return j
            if free < need * 1.5:
                j['st'], j['why'] = 'fail', f'pouco disco ({free / 1e9:.1f} GB livres; precisa ~{need / 1e9:.1f} GB)'
                return j
            print(f'inverter: preparando {os.path.basename(path)} ({j["n"]} pedaços de {REV_PIECE_S:g} s, {j["wh"][0]}x{j["wh"][1]})...')
        if want_t is not None and j['st'] == 'busy':
            j['want'] = min(j['n'] - 1, max(0, int(want_t / REV_PIECE_S)))
        if j['st'] == 'busy' and j.get('workers', 0) < REV_JOBS and len(j['ok']) + len(j['doing']) < j['n']:
            for _ in range(REV_JOBS - j.get('workers', 0)):
                j['workers'] = j.get('workers', 0) + 1
                def run(j=j):
                    try:
                        _rev_worker(path, j)
                    finally:
                        with _rev_lock:
                            j['workers'] -= 1
                threading.Thread(target=run, daemon=True).start()
    if j['st'] == 'busy' and len(j['ok']) >= j['n'] and not j.get('fin'):   # (pedacos todos de antes: so' falta a lista)
        threading.Thread(target=_rev_worker, args=(path, j), daemon=True).start()
    return j


def _rev_forget(path):
    """o ◀ apagou: esquece a FALHA (apertar de novo tenta de novo); o que esta' renderizando segue"""
    with _rev_lock:
        if (_rev_jobs.get(path) or {}).get('st') == 'fail':
            _rev_jobs.pop(path, None)


def _rev_pick(path, ss):
    """de onde tocar o invertido no ponto `ss` (s no tempo INVERTIDO): (lista do concat, -ss nela, parcial?) | None = o pedaco desse
    ponto ainda nao esta' pronto. Parcial = os pedacos prontos seguidos a partir do ponto (o leitor pede a continuacao no fim)."""
    d = _rev_path(path)
    full = os.path.join(d, 'todos.txt')
    if os.path.isfile(full):
        return full, ss, False
    j = _rev_job(path, None)
    if j is None:
        return (full, ss, False) if os.path.isfile(full) else None
    if j['st'] != 'busy' or not j.get('n'):
        return None
    dur = j['dur']
    T = max(0.0, min(dur, dur - ss))   # o ponto no sentido normal
    k = min(j['n'] - 1, int(T / REV_PIECE_S - 1e-9) if T > 0 else 0)
    with _rev_lock:
        j['want'] = k
        ok = set(j['ok'])
    if k not in ok:
        return None
    ks = []
    i = k
    while i >= 0 and i in ok:
        ks.append(i)
        i -= 1
    lst = os.path.join(d, f'parcial{k}.txt')
    with open(lst + '.part', 'w', encoding='utf-8') as f:
        f.writelines(f"file '{os.path.basename(_rev_piece_name(d, i))}'\n" for i in ks)
    os.replace(lst + '.part', lst)
    b = min(dur, (k + 1) * REV_PIECE_S)   # o fim (normal) do pedaco k = o comeco dele no invertido
    return lst, max(0.0, b - T), True


def _rev_state(path, t_now):
    """(o ◀ pode tocar agora no ponto t_now (normal)?, % pronto, motivo da falha | '')"""
    full = os.path.join(_rev_path(path), 'todos.txt')
    if os.path.isfile(full):
        return True, 0, ''
    j = _rev_job(path, t_now)
    if j is None:
        return True, 0, ''
    if j['st'] == 'fail':
        return False, 0, j['why'] or 'falhou'
    k = min(j['n'] - 1, max(0, int(t_now / REV_PIECE_S - 1e-9) if t_now > 0 else 0))
    return k in j['ok'], max(1, int(100 * len(j['ok']) / j['n'])), ''


def _apply_play():
    """(laco do video_thread) a marca, o disparo (/vid) e o inverter de cada fonte -> pedidos pros leitores (e['req']); a posicao
    de cada video -> state['vpos'] (o dash desenha a barra)"""
    ovs = [o for o in state.get('overlays') or () if isinstance(o, dict)]
    go, vpos, sks = state.get('vgo') or {}, {}, state.get('vseek') or {}
    for path, e in list(_ovl.items()):
        v = e.get('v') or {}
        if not _playable(v):
            continue
        rel = os.path.relpath(path, MEDIA_DIR).replace(os.sep, '/')
        if rel in vpos:
            continue
        o = next((x for x in ovs if x.get('file') == rel), None) or {}
        if 'dur' not in e:
            e['dur'] = _probe_dur(path)
        dur = e['dur']
        if not dur:
            continue
        e['pausa'] = bool(o.get('pausa'))
        want = bool(o.get('rev'))
        n = int(go.get(rel, 0))
        e.setdefault('go', n)   # leitor novo: nao dispara o que ja' foi
        pct, why = 0, ''
        if want:   # (12-09) o pedaco do ponto (a marca, se o ▶ veio agora) pronto? senao toca pra frente e mostra o % / o motivo
            Tq = max(0.0, min(dur - 0.05, float(o.get('ini') or 0) * dur)) if n != e['go'] else (_vid_t(e) or 0.0)
            ok, pct, why = _rev_state(path, Tq)
            if not ok and (why or not e.get('rev')):   # (ja' tocando invertido: segue — a lista parcial pede a continuacao sozinha)
                want = False
            if ok:
                pct = 0
        else:
            _rev_forget(path)   # (◀ apagado: a falha some; apertar de novo tenta de novo)
        sk = sks.get(rel) or [0, 0.0]
        e.setdefault('seek', sk[0])
        if sk[0] != e['seek']:   # (12-09, pedido: "o controle do ponto atual manipulavel, arrastando") o LUGAR ATUAL: vai pra la' no
            e['seek'] = sk[0]    # sentido de agora e SEGUE TOCANDO dali (decisao do usuario; pausado: mostra o quadro e segue pausado)
            Ts = max(0.0, min(dur - 0.05, float(sk[1]) * dur))
            rv = bool(e.get('rev'))
            e['req'] = (rv, round(dur - Ts if rv else Ts, 3))
        Tm = max(0.0, min(dur - 0.05, float(o.get('ini') or 0) * dur))
        mk = (want, round(dur - Tm if want else Tm, 3))   # o pedido do ▶ (a marca no sentido de agora)
        if 'req' not in e:
            if n != e['go']:
                e['go'] = n
                e['req'] = mk
            elif want != bool(e.get('rev')):
                T = _vid_t(e) or 0.0
                e['req'] = (want, max(0.0, dur - T) if want else T)
        if o and 'req' not in e:   # (12-09) a PRONTIDAO no ponto do proximo ▶ (marca parada 0,3 s: arrastando nao nasce um ffmpeg por passo)
            if e.get('prep_k') != mk:
                e['prep_k'], e['prep_t'] = mk, time.monotonic()
            elif time.monotonic() - e['prep_t'] > 0.3:
                _play_prep(e, mk)
        vpos[rel] = [round(_vid_t(e) or 0.0, 2), round(dur, 2), int(bool(e.get('rev'))), int(pct), int(e['pausa']), why]
        # [t, dur, invertido, preparando o inverso = % pronto (0 = nao), pausado (a agulha para), motivo de o inverter ter falhado]
    state['vpos'] = vpos


# --- CAMADAS (overlay): state['overlays'] = [{file, opacity}] de baixo pra cima (dash grava;
# ver dash_server.set_overlays). Cada camada precisa de um frame vivo: video ganha um ffmpeg
# proprio aqui (_ovl, lido pelo _pool_reader); imagem usa o
# _still_cache (aquecido aqui, fora do loop GL). _composite mistura tudo por cima da fonte
# atual no loop GL, antes do shader/transicao/analise — nenhum deles sabe que ha camadas.
# Camada tambem pode ser uma FONTE VIVA (id 'webcam:/dev/videoN' | 'screen:<monitor>', marcada
# na lista "Fonte de imagem"): ganha um ffmpeg proprio em _ovl (chave = o id), SEMPRE — a saida
# nunca le state['frame'] (esse segue a fonte SELECIONADA, que troca a cada clique na mesa). Se a
# selecionada e' uma camada viva, o video_thread copia o frame do _ovl em vez de abrir o device
# de novo (v4l2 e' exclusivo: abrir 2x da "busy").
_ovl = {}  # path (ou id de fonte viva) -> {'v', 'proc', 'thr', 'frame', 'win', 'run'}


def _is_live(key):
    return isinstance(key, str) and key.startswith(('webcam:', 'screen:'))


def _chkey(o):
    """chave do CANAL (igual dash_server._chkey): 'file', ou 'file#N' pra 2a+ vez da mesma fonte; staging/saida = '+<id>'."""
    return dash_data.node_key(o)


_GRAPH = {}   # GRAFO (dash_data): id(lista) -> (lista, migrada); id(bindings) -> (dict, espelhos resolvidos)


def _graph(overlays, bindings=None):
    """Cena -> (nos, bindings) do grafo novo: cena sem SAIDA migrada (dash_data.migrate_graph: cada caixa no ar vira
    camada da 'saida 1') e ESPELHOS resolvidos (dash_data.resolve_mirrors). Guardado pela IDENTIDADE (o dash_server
    troca a lista inteira a cada mudanca): o mesmo objeto = sem refazer."""
    def memo(slot, obj, fn):
        e = _GRAPH.get(slot)
        if e is None or e[0] is not obj:
            if len(_GRAPH) > 64:
                _GRAPH.clear()
            e = _GRAPH[slot] = (obj, fn(obj))
        return e[1]
    return (memo(('o', id(overlays)), overlays, lambda x: dash_data.migrate_graph(x or [])),
            memo(('b', id(bindings)), bindings, lambda x: dash_data.resolve_mirrors(x or {})))


def _out_alpha(overlays):
    """Opacidade de cada fileira NA SAIDA (camada ligada direto numa saida; a maior entre as saidas) -> {chave: a}."""
    ix = {o['id']: _chkey(o) for o in overlays if o.get('id') and not o.get('kind')}
    out = {}
    for o in overlays:
        if o.get('kind') == 'out':
            for L in o.get('layers') or ():
                k = ix.get(str(L.get('from') or '')[1:])
                if k and not L.get('off'):
                    out[k] = max(out.get(k, 0.0), float(L.get('opacity', 1.0)))
    return out


def _ins_tex(r, key, lane_out, tap_tex, dflt):
    """Textura de uma entrada B/C: '@id' = saida do modulo id (tap), 'fb' = a propria raia 1 frame atras,
    outra raia = a saida dela; sem ligacao / ainda sem saida guardada = dflt (a fonte)."""
    if r and r.startswith('@'):
        return tap_tex.get(r[1:], dflt)
    return lane_out.get(key if r == 'fb' else r, dflt)


def _atom_seed(o, key, oj):
    """u_seed (ATOMO v2 §5): 0..1 estavel por no' (id; sem id = canal + posicao) — dois Ruidos iguais nao ficam
    gemeos e a cena chamada de novo volta igual."""
    h = 2166136261
    for ch in str(o.get('_seed') or o.get('id') or f'{key}|{oj}|{o.get("file")}'):   # espelho: o acaso do ORIGINAL
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return (h % 1000003) / 1000003.0


def _state_steps(acc, dt, passos):
    """PASSO FIXO do atomo com estado (Gaffer, "Fix your timestep"): `passos` a cada 1/60 s de relogio, a sobra
    fica pro proximo quadro; no maximo STATE_MAX_STEPS x por quadro (queda de fps nao espirala: o atraso e' largado).
    -> (passos a rodar agora, sobra)."""
    acc += max(0.0, dt) * 60.0 * passos
    n = int(acc + 1e-9)
    if n > STATE_MAX_STEPS * passos:
        return STATE_MAX_STEPS * passos, 0.0
    return n, acc - n


def _no_wants(sc):
    """Ids lidos como SINAL de movimento 'no:<id>' (ATOMO v2 §8) em algum knob/opacidade da cena."""
    out = set()
    rows = list((sc.get('bindings') or {}).values())
    for b in rows:
        for o in (b.get('shaders') or []) + ((b.get('matte') or {}).get('items') or []):
            for m0 in (o.get('mod') or {}).values():
                for m in [m0, *(m0.get('mais') or ())]:   # + os OUTROS ativadores do mesmo knob
                    out.update(x[3:] for x in [*(m.get('b') or ()), m.get('q')] if str(x).startswith('no:'))
    for o in sc.get('overlays') or []:
        for L in [o] + list(o.get('layers') or ()):   # opacidade da caixa (cena antiga) e de cada CAMADA de staging/saida
            for m in (L.get('mod') or {}).values():
                out.update(x[3:] for x in (m.get('b') or ()) if str(x).startswith('no:'))
    return out


def _post_items(o, bindings):
    """MODIFICADORES PARALELOS da peca o: ids em o['post'] -> itens da pilha dash_server.POST_KEY, na ordem,
    so' os ligados. O mesmo id em varias pecas = UM modificador (mesmos knobs) atendendo todas."""
    store = {x.get('id'): x for x in ((bindings or {}).get(dash_server.POST_KEY) or {}).get('shaders') or () if x.get('id')}
    return [store[i] for i in o.get('post') or () if i in store and not store[i].get('off')]


def _pre_on():
    """uma aba esta' no PRE (editando a PROXIMA): pede a previa dela sem parar (/frame?which=cue&src=pre)"""
    return time.time() - state.get('pre_want', 0) < 1.5


def _preview_ids(overlays, pre=''):
    """Nos cuja PREVIA o dash esta' pedindo agora (/frame?which=fx, ~1.5 s): rodam mesmo sem chegar numa saida — como o
    viewer do TouchDesigner, que cozinha o no' que mostra (a corrente sendo montada aparece antes de ir pro ar).
    pre = 'pre~': os da PROXIMA, no PRE (cenas duplicadas tem as mesmas chaves)."""
    fw, t, aw = state.get('fx_want') or {}, time.time(), state.get('atlas_want')
    keys = {k for k, v in list(fw.items()) if t - v < 1.5} | (set(aw[0]) if aw and t - aw[1] < 1.5 else set())   # + o atlas do mapa
    return [o['id'] for o in overlays or () if o.get('id') and pre + _chkey(o) in keys]


def _graph_wants(bindings, overlays, preview=None):
    """O que precisa RODAR ou ficar GUARDADO (grafo v5: so' o que chega numa SAIDA, como o cook do TouchDesigner).
    -> (lanes, taps, need): lanes = canais cuja SAIDA alguem le ('ins' = outra raia, v3; 'fb' = a propria) -> lane_out;
    taps = ids cuja saida um SHADER le (fileira '@id', 'ins' '@id'; staging lido por um atomo; camada que le um atomo do
    meio) -> tap_tex; need = chaves dos nos puxados por uma saida (camada ligada) ou lidos como SINAL (no:<id>)."""
    overlays, bindings = _graph(overlays, bindings)
    ix = dash_data.graph_index(overlays, bindings)
    extra = list(_no_wants({'bindings': bindings, 'overlays': overlays})) + ([] if preview is None else _preview_ids(overlays, preview))
    need = dash_data.graph_pull(overlays, bindings, extra=extra)
    lanes, taps = set(), set()
    for o in overlays:
        k = _chkey(o)
        if k not in need:
            continue
        if o.get('kind'):
            for L in o.get('layers') or ():   # camada lendo um ATOMO do meio (nao o FIM de uma fileira): o tap dele
                r = str(L.get('from') or '')[1:]
                if r in ix and not L.get('off') and not any(x.get('id') == r for x in overlays):
                    taps.add(r)
        elif str(o.get('file') or '').startswith('@'):
            taps.add(o['file'][1:])
        b = bindings.get(k) or {}
        for it in (b.get('shaders') or []) + ((b.get('matte') or {}).get('items') or []):   # mascara tambem le B (Luma)
            if it.get('off'):
                continue
            for r in it.get('ins') or ():
                if r == 'fb':
                    lanes.add(k)
                elif r.startswith('@'):
                    taps.add(r[1:])
                elif r != 'src':
                    lanes.add(r)
                    need.add(r)
    return lanes, taps, need


def _overlay_items(chans=False, scene=None):
    """[(item de MEDIA | id de fonte viva, opacidade)] das camadas validas, de baixo pra cima.
    chans=True acrescenta a chave do canal (a mesma fonte pode vir 2x, cada canal com a sua pilha).
    scene = {overlays, bindings} de OUTRA cena (a que sai numa transicao); None = a ativa."""
    ms = getattr(tuning, 'MEDIA_SET', 'default')
    by_file = {m.get('file', ''): m for m in dash_server.media_items(MEDIA_DIR)}
    sc = scene if scene is not None else state
    need = _graph_wants(sc.get('bindings'), sc.get('overlays'), preview='' if scene is None else 'pre~' if 'lv' in scene else None)[2]
    ovl = _graph(sc.get('overlays'))[0]
    oa = _out_alpha(ovl)
    out = []
    for o in ovl:
        if o.get('kind'):                      # staging/saida: nao e' fonte (o loop GL mistura)
            continue
        f = o.get('file') or ''
        on = _chkey(o) in oa
        if not on and _chkey(o) not in need:   # fora da saida mas lida por outra (ramo/entrada B/staging): roda a 0%
            continue
        a = oa[_chkey(o)] if on else 0.0
        ck = (_chkey(o),) if chans else ()
        if _is_live(f) or f.startswith('@'):   # '@id' = fileira que nasce da saida do modulo id (dash v4)
            out.append((f, a) + ck)
            continue
        m = by_file.get(f)
        if m and _media_set_of(m.get('file', '')) == ms and \
                os.path.isfile(os.path.join(MEDIA_DIR, m.get('file', ''))):
            out.append((m, a) + ck)
    return out


PROX_S = 0.25   # a PROXIMA tem que ficar marcada isso pra os videos dela abrirem (BANK passando por 5 cenas nao abre 5 ffmpeg)
SOLTA_S = 0.5   # video que ninguem mais usa fecha depois disso (o GO solta a PROXIMA um instante antes de a cena nova entrar na mesa)


def _cena_chegando():
    """(chave, cena) da que vai entrar: a troca pedida que espera a batida, ou a PROXIMA marcada ha' PROX_S; (None, None) sem nenhuma."""
    pend = state.get('scene_pending') or {}
    if pend.get('sc'):
        return ('vai', pend.get('name')), pend['sc']
    cu = state.get('scene_cue_sc')
    if cu and time.monotonic() - state.get('scene_cue_t', 0.0) >= PROX_S:
        return ('prox', state.get('scene_cue'), state.get('scene_cue_t')), cu
    return None, None


def _cena_do_pre():
    """a PROXIMA que o PRE edita (ou a que ja' espera a batida do GO), com os botoes e pads dela (state['pre_lv']); None fora do PRE"""
    sc = state.get('scene_cue_sc') or (state.get('scene_pending') or {}).get('sc') if _pre_on() else None
    return dict(sc, lv=state.get('pre_lv') or {}) if sc else None


def _abre_antes():
    """[fonte] da cena que vai entrar que ja' abre: imagens e videos sem 🔊 (com 🔊 o ffmpeg e' outro, com o pipe do som: abriria duas
    vezes). No PRE, tudo: ele edita olhando a previa, e a camera da PROXIMA aparece nela."""
    pre = _cena_do_pre()
    cu = pre or _cena_chegando()[1]
    som = {o.get('file') for o in (cu or {}).get('overlays') or () if o.get('audio')}
    return [m for m, _ in (_overlay_items(scene=cu) if cu else ())
            if (pre and _is_live(m) if isinstance(m, str) else pre or m.get('file') not in som)]


def _sync_overlays():
    """Alinha _ovl com as camadas atuais (idempotente) e aquece o cache das imagens. A cena que vai entrar (_cena_chegando): so' os
    VIDEOS dela abrem, e param no 1o quadro (e['espera']) sem gastar CPU; camera e video com 🔊 so' no ar. Devolve True se ficou algo
    por fechar (SOLTA_S): chamar de novo."""
    win = (FIT_W, FIT_H)
    want = {}
    apath = _audio_media()
    fr = state.get('scene_from')          # cena que SAI numa transicao: as fontes dela seguem abertas
    for m, _ in _overlay_items() + (_overlay_items(scene=fr) if fr else []):
        if isinstance(m, str) and m.startswith('@'):   # ramo: le um modulo, nao abre nada
            continue
        if _is_live(m):
            want[m] = _ovl[m]['v'] if m in _ovl and _ovl[m]['v'].get('fit') == _live_fit(m) \
                else _video_from_id(m)
            continue
        v = _media_v(m)
        if v['media_kind'] == 'video':
            if v['path'] == apath:          # fonte de audio: ffmpeg proprio (com o pipe de audio)
                want[v['path']] = dict(v, audio=True)
            else:
                want[v['path']] = v
        else:
            _decode_still(v)                  # ~100ms na 1a vez; depois e' cache
    no_ar = set(want) | {(state.get('video') or {}).get('path')}   # (a fonte SELECIONADA tambem anda: a previa dela le daqui)
    so_pre = set()
    for m in _abre_antes():               # a PROXIMA: os videos dela ja' abrem
        if isinstance(m, str):
            if m not in want:
                so_pre.add(m)
            want.setdefault(m, _ovl[m]['v'] if m in _ovl and _ovl[m]['v'].get('fit') == _live_fit(m) else _video_from_id(m))
            no_ar.add(m)                  # (camera no PRE: anda)
            continue
        v = _media_v(m)
        if v['media_kind'] != 'video':
            _decode_still(v)
        else:
            want.setdefault(v['path'], v)
    falta, agora = False, time.monotonic()
    for path, e in list(_ovl.items()):
        if path in want and e['win'] == win and e['v'] == want[path]:
            e.pop('solta', None)
            continue
        if path not in want and e['win'] == win and (_paced(e['v']) or e.get('pre')) and agora - e.setdefault('solta', agora) < SOLTA_S:
            falta = True
            continue
        e['run'] = False
        _ovl.pop(path, None)
    for path, v in want.items():
        if path in _ovl:
            _ovl[path]['espera'] = path not in no_ar
        else:
            e = {'v': v, 'proc': _spawn_ffmpeg(v, paced=True), 'frame': None, 'win': win, 'run': True, 't': time.monotonic(),
                 'espera': path not in no_ar}
            e['thr'] = threading.Thread(target=_pool_reader, args=(e,), daemon=True)
            e['thr'].start()
            _ovl[path] = e
            print('camada +', _video_label(v))
        _ovl[path]['pre'] = path in so_pre   # camera aberta so' pelo PRE: espera o SOLTA_S como os videos (o GO nao a fecha pra reabrir)
    state['audio_media'] = apath if apath in _ovl else None   # audio_thread troca de fonte ao ver isso
    return falta


FALTA_S = 0.1       # de quanto em quanto tempo o video_thread confere se toda fonte da mesa tem leitor
_morto_t = [0.0]


def _falta_leitor():
    """(2026-12-18, "bugou um video") Alguma fonte que a cena no ar USA esta' sem leitor vivo? Quem decide o que roda e' o GRAFO (cabos,
    entrada do mixer ligada), e o video_thread so' conferia quando mudava a LISTA de fontes: entrada religada = video parado ate' trocar de
    cena. Aqui so' ABRE o que falta: desligar a entrada ao vivo nao fecha o video (religar volta na hora, sem recomecar). Leitor cuja thread
    ACABOU com a fonte na mesa (um erro) sai daqui, e o _sync_overlays poe outro."""
    now = time.monotonic()
    for path, e in list(_ovl.items()):
        if e.get('run') and e.get('thr') and not e['thr'].is_alive() and now - _morto_t[0] > 1.0:   # (1 s: erro que se repete nao vira rajada)
            _morto_t[0] = now
            print(f'fonte {_video_label(e["v"])}: o leitor parou com erro — abrindo outro')
            e['run'] = False
            _ovl.pop(path, None)
            if e in _readers:
                _readers.remove(e)
            for p in (e.get('proc'), (e.get('prep') or {}).get('proc')):
                if p:
                    _kill(p)   # (espera sair: a camera e' exclusiva)
    for m in [m for m, _ in _overlay_items()] + (_abre_antes() if _pre_on() else []):
        if isinstance(m, str):
            if _is_live(m) and m not in _ovl:
                return True
        else:
            v = _media_v(m)
            if v['media_kind'] == 'video' and v['path'] not in _ovl:
                return True
    return False


SRC_STALE_S = 2.0   # fonte da mistura sem frame novo por isso = parada (saude no dash)
_no_reader = {}     # fonte da mistura sem entrada no _ovl -> desde quando (troca de cena deixa sem por um instante)


def _stale_sources():
    """Rotulos das fontes de video NA MISTURA (camera/tela/video) sem frame novo ha SRC_STALE_S —
    camera desplugada, ffmpeg morto — ou SEM LEITOR ha' esse tempo (o video_thread nao conseguiu abrir: antes a
    fonte sumia da saida e a saude dizia "tudo bem"). Imagem parada nao entra (nao tem leitor)."""
    now, out, missing = time.monotonic(), [], set()
    for m, a, _ in _overlay_items(chans=True):
        if a <= 0 or (isinstance(m, str) and m.startswith('@')):
            continue
        if _is_live(m):
            k, e = m, _ovl.get(m)
        elif _media_v(m)['media_kind'] == 'video':
            k = _media_v(m)['path']
            e = _ovl.get(k)
        else:
            continue
        if e is None:
            lab = m if _is_live(m) else m.get('name', '')
            old = now - _no_reader.setdefault(k, now) > SRC_STALE_S
            missing.add(k)
        else:
            lab = _video_label(e.get('v')) or str(m)
            old = now - e.get('t', now) > SRC_STALE_S
        if old and lab not in out:
            out.append(lab)
    for k in [k for k in _no_reader if k not in missing]:   # ganhou leitor ou saiu da mistura: o relogio zera
        del _no_reader[k]
    return out


_alpha_now = {}   # chave do canal -> alpha do frame atual (np.uint8[FRAME_SIZE], replicado em RGB) | None


PONTE_S = 3.0       # no maximo isso segurando o quadro da fonte antiga (video que nao abre nao congela a saida pra sempre)
_ponte = {}         # id do no' -> (quadro, alpha, quando): o ultimo quadro BOM de cada fonte da cena no ar


def _ponte_frame(nid, f, al, now):
    """(quadro, alpha) que a fonte `nid` mostra agora: o dela; sem quadro ainda (trocou de arquivo, o ffmpeg novo esta' abrindo) = o
    ULTIMO que ela mostrou, ate' PONTE_S — trocar de video nao passa pelo preto."""
    if not nid:
        return f, al
    if f is not None:
        _ponte[nid] = (f, al, now)
        return f, al
    p = _ponte.get(nid)
    return (p[0], p[1]) if p and now - p[2] < PONTE_S and len(p[0]) == FRAME_SIZE else (None, None)


def _source_frames(scene=None, alpha=None):
    """[(chave, opacidade, frame)] das fontes MARCADAS com frame pronto, de baixo pra cima.
    chave = a do CANAL (OVERLAYS/BINDINGS: id da fonte viva ou file da midia, '#N' se repetida).
    Deixa em _alpha_now (ou no dict `alpha`) a transparencia de cada canal (imagem com alpha; None =
    opaca). scene = outra cena ({overlays, bindings}: a que sai numa transicao)."""
    out = []
    alpha = _alpha_now if alpha is None else alpha
    alpha.clear()
    sc = scene if scene is not None else state
    need = _graph_wants(sc.get('bindings'), sc.get('overlays'), preview='' if scene is None else 'pre~' if 'lv' in scene else None)[2]
    now = time.monotonic()
    fundo = {_chkey(o): o['fundo'] for o in sc.get('overlays') or () if o.get('fundo')}
    ids = {_chkey(o): o.get('id') for o in sc.get('overlays') or () if not o.get('kind')} if scene is None else {}   # (a ponte e' so' da cena no ar)
    for m, a, ck in _overlay_items(chans=True, scene=scene):
        if a <= 0 and ck not in need:          # a 0% so' roda quem outro le (ramo, entrada B)
            continue
        if isinstance(m, str) and m.startswith('@'):   # ramo: o "frame" e' a textura do tap (loop GL)
            out.append((ck, a, None))
            continue
        if _is_live(m):
            e = _ovl.get(m)
            f, al = e['frame'] if e else None, None
            if f is not None and len(f) != FRAME_SIZE:
                f = None
        else:
            f, al = _overlay_frame(m), _overlay_alpha(m)
            if ck in fundo and al is not None:      # FUNDO claro/escuro: a imagem ja' pronta sobre a cor, opaca daqui pra frente
                cheio = _overlay_fundo(m, fundo[ck])
                if cheio is not None:
                    f, al = cheio, None
        f, al = _ponte_frame(ids.get(ck), f, al, now)
        if f is not None:
            out.append((ck, a, f))
            if al is not None:
                alpha[ck] = al
    if len(_ponte) > len(ids):             # no' que saiu da cena: solta o quadro dele
        for k in [k for k, p in _ponte.items() if now - p[2] > PONTE_S]:
            del _ponte[k]
    return out


TRANS_ESPERA_S = 1.5   # no maximo isso esperando a 1a imagem das fontes da cena nova antes de a transicao comecar a andar


def _falta_fonte(frames):
    """alguma fonte que a cena no ar USA ainda nao tem quadro"""
    need = _graph_wants(state.get('bindings'), state.get('overlays'))[2]
    tem = {x[0] for x in frames}
    return any(ck in need and ck not in tem and not (isinstance(m, str) and m.startswith('@')) for m, _, ck in _overlay_items(chans=True))


def _preview_frame(which, key='', max_w=320):
    """Pixels crus REDUZIDOS pro dash v2 desenhar num canvas (GET /frame) — sem JPEG/ffmpeg,
    por isso da pra atualizar a ~15 fps. which: 'cv' = o canvas do palco (idem, state['cv_want']), 'out' = a saida (lida pequena na GPU pelo loop GL,
    so' enquanto alguem pede — ver state['out_want']), 'sel' = a fonte selecionada (state['frame']),
    'src' = um canal da mesa (key: fonte viva ou arquivo de midia, '#N' ignorado).
    Devolve (bytes rgb24, w, h) | None."""
    if which == 'atlas':                       # (PROMPT 3) o MAPA NOVO: as caixas key = 'k1|k2|...' (ate' 25, 'pre~' = da PROXIMA) numa
        ks = tuple(k for k in (key or '').split('|') if k)[:25]   # imagem so': celulas de 192x108, 5 por linha, na ordem pedida
        state['atlas_want'] = (ks, time.time())
        a = state.get('atlas_small')
        return a[1:] if a and a[0] == ks else None   # outra lista = nada ate' o atlas dela chegar (~2 ciclos)
    if which == 'steps':                       # dash v4: o sinal DEPOIS de cada modulo do canal key (empilhadas)
        state['steps_want'] = (key, time.time())
        st = state.get('steps_small') or {}
        if st.get('key') != key or not st.get('img'):
            return None
        w, h = next(iter(st['img'].values()))[1:]
        blank = bytes(w * h * 3)
        return b''.join(x[0] if x and x[1:] == (w, h) else blank for x in (st['img'].get(j) for j in range(st['n']))), w, h * st['n']
    if which == 'try':                         # dash v4: previa FORA DO AR da versao key (0..3) de um canal
        tr = state.get('try')
        if not tr:
            return None
        tr['t'] = time.time()                  # quem le mantem a previa viva
        try:
            return (state.get('try_small') or {}).get(int(key or 0))
        except ValueError:
            return None
    if which == 'cue':                         # PREVIEW da proxima cena (loop GL, so' enquanto pedida)
        state['cue_want'] = time.time()
        if key == 'pre':                       # uma aba no PRE: a previa anda com os botoes dela, e a camera dela abre
            state['pre_want'] = time.time()
        return state.get('cue_small') if state.get('scene_cue_sc') or _cena_do_pre() else None
    if which == 'lightmap':                    # foto base do mapeamento das luzes (light_scan_thread)
        return state.get('light_map')
    if which == 'out':
        velho = time.time() - state.get('out_want', 0) > 1.5   # ninguem olhava: o ultimo guardado e' de antes disso (o loop GL so' le enquanto pedem) —
        state['out_want'] = time.time()                        # sem quadro agora, e o de verdade chega em ~0,15 s
        return None if velho else state.get('out_small')
    if which == 'cv':                          # o CANVAS do palco pronto (com telao: antes do raster)
        state['cv_want'] = time.time()
        return state.get('cv_small')
    if which == 'fx':                          # canal da mesa DEPOIS da pilha de efeitos (key = chave do canal)
        fw = state.setdefault('fx_want', {})   # 'pre~<chave>' = o no' da PROXIMA, no PRE
        velho = key.startswith('pre~') and time.time() - fw.get(key, 0) > 1.5   # (ninguem olhava: o guardado pode ser de outra cena)
        fw[key] = time.time()
        return None if velho else (state.get('fx_small') or {}).get(key)
    if which == 'mask':                        # ASSUNTO do canal: magenta (--subj) no preto (dash: mix-blend screen)
        state.setdefault('mask_want', {})[key] = time.time()
        m = subject_mask.get(re.sub(r'#\d+$', '', key or ''))
        if m is None:
            return None
        lo, hi = _subject_params((state.get('bindings') or {}).get(key))
        s = np.clip((m / 255.0 - lo) / (hi - lo), 0, 1)
        s = s * s * (3 - 2 * s)                    # = smoothstep do shader
        a = (s[..., None] * np.array([228, 108, 255])).astype(np.uint8)
        return np.ascontiguousarray(a).tobytes(), SUBJECT_DET, SUBJECT_DET
    if which == 'comp':                        # mistura crua das fontes NO AR (so' opacidade/alpha, sem efeitos)
        state['comp_want'] = time.time()       # painel Imagem aberto: a analise completa da entrada roda
        f = state.get('frame_comp')
        if f is None:
            f = state.get('frame')
    elif which == 'sel':
        f = state.get('frame')
    else:
        base = re.sub(r'#\d+$', '', key or '')
        if _is_live(base):
            e = _ovl.get(base)
            f = e['frame'] if e else (state.get('frame') if base == state.get('video_id') else None)
        else:
            m = next((x for x in dash_server.media_items(MEDIA_DIR) if x.get('file') == base), None)
            try:
                f = _overlay_frame(m) if m else None
            except (KeyError, TypeError, ValueError):
                f = None
    if f is None or len(f) != FRAME_SIZE:
        return None
    s = max(1, -(-WIDTH // max_w))                 # stride inteiro: barato, sem interpolar
    a = np.asarray(f, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3)[::s, ::s]
    return np.ascontiguousarray(a).tobytes(), a.shape[1], a.shape[0]


def _thumb_frame(key):
    """Frame atual de uma fonte viva (rgb24, WIDTH x HEIGHT) pra miniatura do dash; None se ela
    nao esta sendo capturada agora (desligada / ffmpeg ainda subindo)."""
    e = _ovl.get(key)
    f = e['frame'] if e else (state.get('frame') if key == state.get('video_id') else None)
    return (bytes(f), WIDTH, HEIGHT) if f is not None and len(f) == FRAME_SIZE else None


def _composite(frames):
    """Mistura na CPU das fontes marcadas (preto + cada uma por cima com a opacidade dela) — so'
    pra analise de imagem / fumaca / cor dominante. A SAIDA e' feita na GPU (ver main).
    A ULTIMA fonte opaca (opacidade 1, sem alpha) cobre as de baixo: comeca dela — com 1 fonte so'
    devolve o proprio frame (era ~3 ms por frame novo pra dar o mesmo resultado)."""
    frames = [x for x in frames if x[2] is not None]   # ramo ('@id') so' existe na GPU
    base, rest = None, frames
    for i, (k, a, f) in enumerate(frames):
        if a >= 1.0 and _alpha_now.get(k) is None:
            base, rest = f, frames[i + 1:]
    if base is not None and not rest:
        return base
    # cv2 (uint8, solta o GIL): em 720p com 4 fontes a conta uint16 do numpy era ~90 ms, 15x/s no loop GL = 3 fps
    import cv2
    out = np.zeros(FRAME_SIZE, np.uint8) if base is None else base
    for k, a, f in rest:
        a = min(1.0, a)
        al = _alpha_now.get(k)
        if al is not None:                           # imagem com transparencia: peso por pixel (raro: numpy)
            a8 = (al.astype(np.uint16) * int(round(a * 256))) // 255
            out = ((out.astype(np.uint16) * (256 - a8) + f * np.uint16(1) * a8) >> 8).astype(np.uint8)
        else:
            out = cv2.addWeighted(out, 1.0 - a, f, a, 0).reshape(-1)
    return out


def _overlay_alpha(m):
    """alpha de uma camada de MIDIA (so imagem com transparencia; None = opaca)."""
    v = _media_v(m)
    return None if v['media_kind'] == 'video' else _still_alpha.get((v['path'], v['fit'], FIT_W, FIT_H))


def _overlay_fundo(m, cor):
    """a imagem transparente sobre o fundo 'claro' | 'escuro' (opaca) | None = nao tem (video, imagem opaca)."""
    v = _media_v(m)
    f = (_still_fundo.get((v['path'], v['fit'], FIT_W, FIT_H)) or {}).get(cor) if v['media_kind'] != 'video' else None
    return f if f is not None and len(f) == FRAME_SIZE else None


def _overlay_frame(m):
    """frame atual de uma camada de MIDIA (None = ainda esquentando: pula esse frame)."""
    v = _media_v(m)
    if v['media_kind'] == 'video':
        e = _ovl.get(v['path'])
        f = e['frame'] if e else None
    else:
        f = _still_cache.get((v['path'], v['fit'], FIT_W, FIT_H))
    return f if f is not None and len(f) == FRAME_SIZE else None


def _await_first(proc, timeout=2.0):
    """Espera o 1o frame completo de `proc` (ate timeout s). np.uint8[FRAME_SIZE] ou None."""
    end = time.monotonic() + timeout
    while running and time.monotonic() < end:
        if plat.readable(proc.stdout, 0.1):
            f = read_exact(proc.stdout, FRAME_SIZE)
            return np.frombuffer(f, dtype=np.uint8) if f is not None else None
        if proc.poll() is not None:
            return None
    return None


def video_thread(mode, region=None, device=None):
    device = device or plat.default_cam()
    state['video'] = {'mode': mode, 'device': device, 'region': region}  # fonte da verdade
    state['video_label'] = _video_label(state['video'])
    state['video_id'] = _video_id(state['video'])
    cur = dict(state['video'])
    cur_win = (FIT_W, FIT_H)
    ovl_sig = None
    falta_t = 0.0
    proc = None

    def _feed(v):
        """entry que ja decodifica `v` (uma camada no _ovl) | None."""
        if not v:
            return None
        if v.get('mode') in ('webcam', 'screen'):
            return _ovl.get(_video_id(v))
        if v.get('media_kind') != 'video':
            return None
        return _ovl.get(v.get('path'))

    def _pooled(v):
        return _feed(v) is not None

    def _labels(v):
        state['video_label'] = _video_label(v)
        state['video_id'] = _video_id(v)

    if _is_still(cur):
        _apply_still(cur)
    elif not _pooled(cur):
        proc = _spawn_ffmpeg(cur)

    err = None
    try:
        while running:
            # uma volta que LEVANTA (abrir o ffmpeg sem memoria pro fork, cena estranha) nao pode acabar com a thread: o
            # `finally` la' embaixo fecha TODAS as fontes e a saida ficava sem nenhuma ate' reabrir o app. Avisa (1x por
            # erro), espera e tenta de novo — inclusive a sincronia que falhou no meio.
            try:
                _watch_readers()
                sig = (getattr(tuning, 'MEDIA_SET', 'default'), (FIT_W, FIT_H),
                       tuple((m.get('file', ''), m.get('fit'), bool(m.get('bounce')))
                             for m in dash_server.media_items(MEDIA_DIR) if m.get('kind') == 'video'))
                osig = (sig, state.get('video_id'), tuple((o.get('file', ''), o.get('off', 0), o.get('audio', 0)) for o in state.get('overlays') or []),
                        tuple(sorted((getattr(tuning, 'SOURCE_FIT', None) or {}).items())),
                        _cena_chegando()[0], _pre_on(), bool(state.get('scene_from')))   # (sem estes dois: a PROXIMA nunca abria antes do GO, e a
                _apply_play()                                                 # cena que saiu numa transicao seguia decodificando)
                if osig == ovl_sig and time.monotonic() - falta_t > FALTA_S:
                    falta_t = time.monotonic()
                    if _falta_leitor():
                        ovl_sig = None
                if osig != ovl_sig:
                    ovl_sig = osig
                    # a selecionada virou camada viva: solta o device antes de o _ovl abrir (v4l2 busy)
                    if proc and cur.get('mode') == 'webcam' and \
                            _video_id(cur) in {m for m in [m for m, _ in _overlay_items()] + _abre_antes() if _is_live(m)}:
                        _kill(proc)
                        proc = None
                    if _sync_overlays():
                        ovl_sig = None   # video saindo: volta pra fechar

                win_moved = (cur.get('mode') == 'media' or cur.get('fit') == 'fit') and (FIT_W, FIT_H) != cur_win

                if state['video'] != cur:
                    newcur = dict(state['video'])
                    if _is_still(newcur):                         # imagem: buffer do cache, ~0ms
                        if proc:
                            _kill(proc)
                            proc = None
                        _apply_still(newcur)
                    elif _pooled(newcur):                         # video no pool / camada viva
                        e = _feed(newcur)
                        if e is not None and e['frame'] is not None and proc:
                            _kill(proc)                           # pool ja quente: troca seca ~0ms
                            proc = None
                        # pool ainda frio (1o video da sessao): mantem `proc` (fonte antiga) vivo
                        # como ponte pra tela nao congelar ate o pool_reader entregar o 1o frame
                    else:                                         # opcao 1: sobe o novo, espera 1 frame,
                        newproc = _spawn_ffmpeg(newcur)           # so entao mata o antigo (sem piscar)
                        first = _await_first(newproc)
                        if proc:
                            _kill(proc)
                        proc = newproc
                        if first is not None:
                            state['frame'] = first
                    cur = newcur
                    cur_win = (FIT_W, FIT_H)
                    _labels(cur)
                    print('video: fonte ->', _video_label(cur))
                    continue

                if win_moved:                                     # so o -vf mudou (aspecto da janela)
                    cur_win = (FIT_W, FIT_H)
                    if _is_still(cur):
                        _apply_still(cur)
                    elif _pooled(cur):
                        pass                                     # _sync_overlays ja respawnou com o -vf novo
                    elif proc:
                        newproc = _spawn_ffmpeg(cur)
                        first = _await_first(newproc)
                        _kill(proc)
                        proc = newproc
                        if first is not None:
                            state['frame'] = first
                    continue

                if _pooled(cur):                                  # le o frame quente do pool/_ovl
                    e = _feed(cur)
                    if e is not None and e['frame'] is not None:
                        state['frame'] = e['frame']
                        if proc:                                  # pool esquentou -> larga a fonte-ponte
                            _kill(proc)
                            proc = None
                        time.sleep(0.02)
                    elif proc is not None:                        # pool ainda frio: mostra a ponte ao vivo
                        if plat.readable(proc.stdout, 0.05):
                            f = read_exact(proc.stdout, FRAME_SIZE)
                            if f is not None:
                                state['frame'] = np.frombuffer(f, dtype=np.uint8)
                        elif proc.poll() is not None:
                            _kill(proc)
                            proc = None
                    else:
                        time.sleep(0.02)
                    continue

                if proc is None:
                    if _is_still(cur):                            # imagem parada: nada a ler
                        time.sleep(0.03)
                        continue
                    proc = _spawn_ffmpeg(cur)                     # ex.: pool desligado com video ativo
                    continue

                # select com timeout curto: re-checa a troca de fonte a cada 50ms e nao trava se o
                # ffmpeg atual parar de produzir frame (fonte ruim, ex. /dev/video1 que nao e camera).
                if not plat.readable(proc.stdout, 0.05):
                    if proc.poll() is not None:                   # ffmpeg saiu — respawna a mesma fonte
                        time.sleep(0.3)
                        proc = _spawn_ffmpeg(cur)
                    continue
                frame = read_exact(proc.stdout, FRAME_SIZE)
                if frame is None:
                    if not running:
                        break
                    time.sleep(0.3)  # fonte caiu — tenta de novo, sem matar a thread
                    _kill(proc)
                    proc = _spawn_ffmpeg(cur)
                    continue
                state['frame'] = np.frombuffer(frame, dtype=np.uint8)
            except Exception as ex:
                if err != repr(ex):
                    err = repr(ex)
                    print('video_thread: volta com erro, tentando de novo:')
                    traceback.print_exc()
                ovl_sig = None
                time.sleep(0.5)
    finally:
        if proc:
            _kill(proc)
        for e in list(_ovl.values()):
            e['run'] = False
        _ovl.clear()


def window_capture_thread(win_id):
    """Le o pixmap composto da janela direto (via ImageMagick 'import'), em vez de um
    retangulo fixo de tela — por isso segue a janela mesmo com outra coisa por cima.
    Mais lento que x11grab (uns 2-5 fps: cada frame e um processo novo + round-trip X)."""
    cmd = ['import', '-window', win_id, '-depth', '8', 'rgb:-']
    warned = False
    while running:
        try:
            out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=2).stdout
        except FileNotFoundError:
            print('sem "import" (pacote imagemagick)')
            return
        except subprocess.TimeoutExpired:
            if not warned:
                print(f'captura da janela {win_id}: travou (janela deve ter sido fechada/recriada)')
                warned = True
            continue
        if len(out) == FRAME_SIZE:
            state['frame'] = np.frombuffer(out, dtype=np.uint8)
        elif not warned:
            print(f'captura da janela: tamanho inesperado ({len(out)} bytes, esperava {FRAME_SIZE}) '
                  '— a janela deve ter sido fechada ou redimensionada')
            warned = True


# nomes das 8 faixas de mixagem finas, grave->agudo. As cores vivem em dash_data.FREQ_BAND_RGB
# (so o lado web usa cor); aqui so precisamos de nome + os cortes em Hz.
FREQ_BAND_NAMES = ['Sub-bass', 'Low-mid', 'Midrange', 'High-mid',
                   'Presence', 'Treble', 'Brilliance', 'Air']

# nome de exibicao -> chave de uniform valida no GLSL (sem hifen/maiuscula; "Treble" vira
# "treble_hi" pra nao colidir com o u_treble do bass/mid/treble classico)
FREQ_BAND_UNIFORM = {
    'Sub-bass': 'subbass', 'Low-mid': 'lowmid', 'Midrange': 'midrange',
    'High-mid': 'highmid', 'Presence': 'presence', 'Treble': 'treble_hi',
    'Brilliance': 'brilho', 'Air': 'air',
}
FINE_BAND_KEYS = set(FREQ_BAND_UNIFORM.values())  # pro gate do tuning.BANDS_ENABLED

def chan_cfg(slot):
    """tuning.CHANNELS[slot] com fallback a {} pra slot fora do tamanho atual da lista
    (lista e de tamanho livre agora — add/remove pelo dash, sem slot fixo pre-definido)."""
    chs = tuning.CHANNELS
    return chs[slot] if slot < len(chs) else {}


def freq_bands():
    """[(nome, lo_hz, hi_hz)] das 8 faixas, direto de tuning.FREQ_BAND_HZ (range por faixa).
    Reconstruido a cada reload do tuning.py — e como a secao "Ranges das faixas" do dash mexe
    nas faixas ao vivo. As faixas podem se sobrepor ou deixar buraco (tuning.HZ_OVERLAP);
    named_band_levels lida com qualquer (lo, hi), inclusive sobreposto/vazio."""
    return [(name, float(lo), float(hi))
            for name, (lo, hi) in zip(FREQ_BAND_NAMES, tuning.FREQ_BAND_HZ)]


def band_tweak_maps():
    """3 dicts pro loop de suavizacao, lidos das listas por-faixa do tuning.py (popup da
    faixa no dash). Recalcula toda vez — chamar de novo apos reload do tuning.py.
      release, attack: {chave de suavizacao -> valor}. As 8 faixas finas (chave = uniform
        GLSL) usam tuning.BAND_SMOOTHING / BAND_ATTACK (uma entrada por faixa); 'amp' usa
        tuning.AMP_SMOOTHING / AMP_ATTACK_RATIO; 'bass'/'mid'/'treble' caem no SMOOTHING /
        ATTACK_RATIO global (via .get() no chamador).
      peakdecay: {NOME DE EXIBICAO -> tuning.BAND_PEAK_DECAY[i]} — named_band_levels indexa
        band_peaks por nome de exibicao, nao por uniform."""
    release = {'amp': tuning.AMP_SMOOTHING}
    attack = {'amp': tuning.AMP_ATTACK_RATIO}
    peakdecay = {}
    for i, name in enumerate(FREQ_BAND_NAMES):
        release[FREQ_BAND_UNIFORM[name]] = tuning.BAND_SMOOTHING[i]
        attack[FREQ_BAND_UNIFORM[name]] = tuning.BAND_ATTACK[i]
        peakdecay[name] = tuning.BAND_PEAK_DECAY[i]
    return release, attack, peakdecay


BAND_LONG_DECAY = 0.99995   # pico de LONGO prazo por faixa (~5 min de meia-vida a ~43 chunks/s)


GRAVE_N = 4096      # ANALISE LONGA DO GRAVE (2026-11-19, "quase nao tem sub mas o espectrograma mostra"): FFT de 4096 amostras
GRAVE_HZ = 350.0    # (~93 ms, fatias de 10,8 Hz) abaixo de GRAVE_HZ; a de 1024 (43 Hz: o Sub-bass inteiro cabia em ~1 fatia, com o
                    # baixo de 86 Hz vazando nela) fica acima. So' pros NIVEIS (faixas, espectrograma, calibrar); kick/ataques/
                    # tempo seguem na curta (precisam do instante, nao da nota).


class GraveLongo:
    """Espectro COMBINADO: as ultimas GRAVE_N amostras (anel) -> FFT longa abaixo de GRAVE_HZ + a curta acima. A longa e' escalada
    pela soma das janelas: um seno no centro de uma fatia da' a mesma magnitude nas duas (as faixas/calibracao nao mudam de escala)."""

    def __init__(self, freqs, window, rate, n=GRAVE_N, cut=GRAVE_HZ):
        self.n, self.buf = n, np.zeros(n, np.float32)
        self.win = np.hanning(n)
        self.k = float(window.sum() / self.win.sum())
        fl = np.fft.rfftfreq(n, 1 / rate)
        self.lo, self.hi = fl < cut, freqs >= cut
        self.freqs = np.concatenate([fl[self.lo], freqs[self.hi]])

    def push(self, samples):
        s = np.asarray(samples, np.float32)
        self.buf = np.concatenate([self.buf[len(s):], s]) if len(s) < self.n else s[-self.n:].copy()

    def reset(self):
        self.buf[:] = 0.0

    def mix(self, spectrum, novo=()):
        """espectro curto do chunk -> o combinado (nos self.freqs). novo = amostras depois do anel (a espiada), sem guardar."""
        buf = np.concatenate([self.buf[len(novo):], novo]) if len(novo) else self.buf
        longo = np.abs(np.fft.rfft(buf * self.win)) * self.k
        return np.concatenate([longo[self.lo], np.asarray(spectrum)[self.hi]])


def named_band_levels(spectrum, freqs, bands, band_peaks, peak_decay, band_long=None, noise=None):
    """Pra cada (nome, lo, hi) em `bands` (de freq_bands()): magnitude bruta (fallback de bin
    mais proximo pra faixa mais estreita que a resolucao da FFT) e nivel relativo ao PICO
    RECENTE DA PROPRIA banda — nao ao pico entre as bandas. Isso importa porque uma banda
    estruturalmente mais forte (ex. Sub-bass) ficaria travada perto de 1.0 so por ser mais
    alta que as demais. `band_peaks` (dict {nome: pico}) e mantido pelo chamador entre
    chunks: sobe na hora com um pico novo, decai devagar por `peak_decay[nome]` (fator por
    faixa, tuning.BAND_PEAK_DECAY) — auto-gain sem escala manual. noise = {nome: magnitude} do CALIBRAR SILENCIO (tuning.SILENCIO
    bands): o nivel sai da magnitude MENOS o ruido x SIL_MARGEM (faixa so' com chiado = 0); a magnitude devolvida e' a crua."""
    out = []
    for name, lo, hi in bands:
        mask = (freqs >= lo) & (freqs < hi)
        if mask.any():
            mag = spectrum[mask].mean()
        else:
            mid = (lo + min(hi, freqs[-1])) / 2  # `hi` pode ser infinito (ultima banda)
            mag = spectrum[np.argmin(np.abs(freqs - mid))]
        crua = mag
        if noise and noise.get(name):
            mag = max(0.0, mag - noise[name] * dash_data.SIL_MARGEM)
        band_peaks[name] = max(mag, band_peaks[name] * peak_decay[name], 1e-6)
        ceil = band_peaks[name]
        if band_long is not None:   # PISO: o teto nunca cai abaixo de BAND_FLOOR do pico de longo prazo — senao,
            # minutos sem agudo e o teto do Air desce ate o CHIADO dele, que passa a acender como se tocasse
            band_long[name] = max(mag, band_long.get(name, 1e-6) * BAND_LONG_DECAY, 1e-6)
            ceil = max(ceil, getattr(tuning, 'BAND_FLOOR', 0.25) * band_long[name])
        out.append((name, crua, min(1.0, mag / ceil)))
    return out


_RADIAL_MASK_CACHE = {}


def frame_downsample(frame, w, h, max_side=96):
    """Reduz o frame a no maximo `max_side` px no lado maior, por STRIDE (pula pixel, sem
    interpolar) — rapido, e o suficiente pra qualquer medida GLOBAL da imagem (espectro,
    histograma, brilho medio...) que nao precisa de resolucao cheia. None se o frame ainda
    nao bate com w*h (acontece bem no instante de um resize/troca de fonte de video)."""
    try:
        arr = frame.reshape(h, w, 3)
    except ValueError:
        return None
    stride = max(1, max(w, h) // max_side)
    return arr[::stride, ::stride].astype(np.float32)   # pula pixel ANTES de converter (o frame cheio em float = 15/16 jogado fora)


def frame_color_spectrum(frame, w, h, bars=20, max_side=96):
    """Equivalente do espectrograma de audio, so que pra imagem: FFT 2D de cada canal RGB
    do frame de video, reduzida a um espectro RADIAL 1D (media da magnitude por faixa de
    distancia do centro da FFT) — exatamente a mesma ideia de "bucketar por faixa" que o
    audio faz por Hz, so que aqui a "frequencia" e ESPACIAL: perto do centro = variacao
    lenta no espaco (areas lisas/embacadas), longe do centro = variacao rapida (textura
    fina, ruido, bordas). Pula o bin central (DC, r=0 — e so o brilho medio, nao textura).
    Devolve [(raio, nivel_R, nivel_G, nivel_B), ...] agudo(borda)->grave(centro) ja
    invertido, nivel 0..1 relativo ao pico entre canais e faixas (auto-calibrado).

    ponytail: FFT2 no frame em resolucao cheia (640x480) leva uns 200ms — tempo demais
    rodando dentro do audio_thread, atrasa a leitura do proximo chunk de audio. Por isso usa
    `frame_downsample` antes (so pegando 1 a cada N pixels — nao precisa de qualidade, e so
    um espectro grosso de poucas faixas)."""
    arr = frame_downsample(frame, w, h, max_side)
    if arr is None:
        return []
    stride = max(1, max(w, h) // max_side)
    h, w = arr.shape[:2]
    key = (w, h, bars)
    if key not in _RADIAL_MASK_CACHE:
        cy, cx = h / 2, w / 2
        yy, xx = np.indices((h, w))
        r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        max_r = min(cx, cy)
        edges = np.linspace(1.0, max_r, bars + 1)  # comeca em 1 (pula o DC em r=0)
        # anel de cada pixel (bars = fora de todos) -> um bincount por canal no lugar de 20 mascaras
        ring = np.where((r >= edges[0]) & (r < edges[-1]), np.searchsorted(edges, r, side='right') - 1, bars).ravel()
        cnt = np.bincount(ring, minlength=bars + 1)[:bars].astype(np.float64)
        _RADIAL_MASK_CACHE[key] = (edges, ring, cnt)
    edges, ring, cnt = _RADIAL_MASK_CACHE[key]

    spec = np.abs(np.fft.fftshift(np.fft.fft2(arr, axes=(0, 1)), axes=(0, 1)))   # os 3 canais numa FFT so'
    mags = np.zeros((3, bars))
    for c in range(3):
        sm = np.bincount(ring, weights=spec[:, :, c].ravel(), minlength=bars + 1)[:bars]
        mags[c] = np.divide(sm, cnt, out=np.zeros(bars), where=cnt > 0)

    peak_db = 20 * np.log10(mags.max() + 1e-6)
    db = 20 * np.log10(mags + 1e-6)
    levels = np.clip((db - peak_db + 40.0) / 40.0, 0.0, 1.0)

    out = []
    for i in reversed(range(bars)):  # borda (textura fina) em cima, centro (liso) embaixo
        out.append((edges[i + 1] * stride, levels[0, i], levels[1, i], levels[2, i]))
    return out


def rgb_to_hsv_np(arr):
    """Mesma formula do colorsys.rgb_to_hsv, vetorizada (arr HxWx3, 0..255) — um loop por
    pixel em Python seria lento demais pra rodar a cada ~230ms dentro do audio_thread.
    Devolve (hue, sat, val), cada um 0..1, mesma shape HxW."""
    r, g, b = arr[..., 0] / 255.0, arr[..., 1] / 255.0, arr[..., 2] / 255.0
    maxc = np.maximum(np.maximum(r, g), b)
    minc = np.minimum(np.minimum(r, g), b)
    delta = maxc - minc
    sat = np.where(maxc > 1e-6, delta / np.where(maxc > 1e-6, maxc, 1.0), 0.0)
    safe_delta = np.where(delta > 1e-6, delta, 1.0)
    rc = (maxc - r) / safe_delta
    gc = (maxc - g) / safe_delta
    bc = (maxc - b) / safe_delta
    hue = np.where(maxc == r, bc - gc, np.where(maxc == g, 2.0 + rc - bc, 4.0 + gc - rc))
    hue = np.where(delta <= 1e-6, 0.0, (hue / 6.0) % 1.0)
    return hue, sat, maxc


def gradient(val):
    """Gradiente espacial simples (diferenca finita, NAO um kernel de Sobel de verdade —
    ponytail: rapido e da o suficiente pra um nivel/histograma, sem convolucao) do canal V.
    Calculado uma vez so no throttle e reaproveitado em 3 lugares (energia de borda,
    orientacao de borda, densidade de borda por regiao) pra nao repetir o np.diff."""
    gx = np.diff(val, axis=1)[:-1, :]
    gy = np.diff(val, axis=0)[:, :-1]
    return gx, gy


def laplacian_variance(val):
    """Variancia do Laplaciano (2a derivada espacial, por diferenca finita — sem kernel
    cv2, mesmo espirito do `gradient()`) — medida classica de nitidez: imagem em foco tem
    bastante variacao de alta frequencia (variancia alta), desfocada/borrada fica lisa
    (variancia baixa)."""
    center = val[1:-1, 1:-1]
    lap = val[:-2, 1:-1] + val[2:, 1:-1] + val[1:-1, :-2] + val[1:-1, 2:] - 4 * center
    return float(lap.var())


def brightness_entropy(val, bins=32):
    """Entropia de Shannon do histograma de brilho, normalizada 0..1 pelo maximo teorico
    (log2(bins)) — 0 = imagem lisa/uniforme (um valor so, zero informacao), perto de 1 =
    brilho espalhado por todas as faixas por igual (o mais "cheio de informacao" possivel).
    Diferente de nitidez: uma imagem borrada mas com MUITOS tons de cinza ainda tem entropia
    alta — sao medidas de coisas diferentes (foco vs. variedade tonal)."""
    v = val.ravel()
    v = v[(v >= 0.0) & (v <= 1.0)]                    # = o range do np.histogram (1.0 cai no ultimo)
    counts = np.bincount(np.minimum((v * bins).astype(np.int64), bins - 1), minlength=bins)
    total = counts.sum()
    if total == 0:
        return 0.0
    p = counts[counts > 0] / total
    return float(-(p * np.log2(p)).sum()) / np.log2(bins)


def colorfulness(arr):
    """Metrica classica (Hasler & Susstrunk, 2003) de "quao colorida" a imagem e — mais
    rigorosa que so a saturacao media, usa a dispersao dos canais opostos rg (R-G) e yb
    (amarelo-azul, aproximado). Sem teto natural, precisa de auto-gain (igual bordas/
    nitidez/movimento)."""
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    rg = r - g
    yb = 0.5 * (r + g) - b
    return float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))


def unique_colors(arr):
    """Conta cores distintas depois de quantizar pra 5 bits por canal (mesmo esquema do
    `dominant_color`) — mede complexidade da paleta sem precisar de k-means."""
    quant = arr.astype(np.uint32) >> 3
    packed = (quant[..., 0] << 10) | (quant[..., 1] << 5) | quant[..., 2]
    return int(np.count_nonzero(np.bincount(packed.ravel(), minlength=1 << 15)))


def hue_range_fraction(hue, sat, lo_deg=0.0, hi_deg=50.0, sat_min=0.15):
    """Fracao de pixels "coloridos de verdade" (saturacao > sat_min — senao o matiz nao
    quer dizer nada, pixel cinza tem hue matematico mas sem sentido) cujo matiz cai no
    intervalo [lo_deg, hi_deg) graus. Default cobre tons quentes/pele (vermelho-laranja)."""
    colored = sat > sat_min
    if not colored.any():
        return 0.0
    deg = hue[colored] * 360.0
    return float(((deg >= lo_deg) & (deg < hi_deg)).mean())


def cell_reduce(fn, h, w, grid=3):
    """Aplica `fn(y0,y1,x0,x1)` numa area HxW dividida num grid `grid`x`grid` (ultima
    celula de cada eixo pega o resto, pra cobrir a imagem toda mesmo quando o tamanho nao
    divide exato) — devolve um array (grid,grid) com o resultado de cada celula. Base de
    todos os grids espaciais abaixo, pra nao repetir o particionamento em cada um."""
    out = np.zeros((grid, grid))
    for i in range(grid):
        y0, y1 = i * h // grid, h if i == grid - 1 else (i + 1) * h // grid
        for j in range(grid):
            x0, x1 = j * w // grid, w if j == grid - 1 else (j + 1) * w // grid
            out[i, j] = fn(y0, y1, x0, x1)
    return out


def _grid(name, cells, bipolar=False):
    total = (float(np.clip(cells.mean(), -1.0, 1.0)) if bipolar
             else float(np.clip(np.abs(cells).mean(), 0.0, 1.0)))
    return {'name': name, 'bipolar': bipolar, 'total': round(total, 3),
            'cells': [[round(float(v), 3) for v in row] for row in cells]}


def _light_cells(val, peaks, prev_val, grid=3):
    """BRILHO e MOVIMENTO por celula (os dois que movem knob: dash_data.img_mod_levels). Anda o estado
    do movimento (pico + frame anterior) — a analise completa e a leve passam por aqui, igual."""
    vh, vw = val.shape
    prev = prev_val[0] if prev_val[0] is not None and prev_val[0].shape == val.shape else None
    motion_raw = float(np.abs(val - prev).mean()) if prev is not None else 0.0
    peaks['motion'] = max(motion_raw, peaks['motion'] * tuning.PEAK_DECAY, 1e-6)
    prev_val[0] = val
    brilho = cell_reduce(lambda y0, y1, x0, x1: val[y0:y1, x0:x1].mean(), vh, vw, grid)
    if prev is None:
        return brilho, np.zeros((grid, grid))
    return brilho, np.minimum(1.0, cell_reduce(lambda y0, y1, x0, x1: float(np.abs(
        val[y0:y1, x0:x1] - prev[y0:y1, x0:x1]).mean()), vh, vw, grid) / peaks['motion'])


def image_levels_lite(arr, peaks, prev_val, grid=3):
    """So' o que a IMAGEM manda pros knobs (luz/mov) — o painel Imagem fechado nao paga FFT, histogramas,
    nitidez/entropia por celula etc. (era ~14x/s no audio e 10x/s DENTRO do loop de render, a da saida)."""
    val = arr.max(axis=2) / 255.0                     # = o V do rgb_to_hsv_np
    brilho, motion_c = _light_cells(val, peaks, prev_val, grid)
    return {'grids': [_grid('BRILHO', brilho), _grid('MOVIMENTO', motion_c)], 'lite': 1}


def image_dash_data(arr, hue, sat, val, gx, gy, frame, w, h, dominant, peaks, prev_val, prev_mean, grid=3):
    """Fonte unica de verdade do dash de imagem: dict de numeros (resumo escalar + grid 3x3
    por metrica + 4 histogramas). `peaks` (auto-gain), `prev_val` e `prev_mean` (deltas de
    movimento/cor) sao estado mutavel entre chamadas."""
    # --- resumo escalar ---
    hw = val.shape[1] // 2
    sym_diff = float(np.abs(val[:, :hw] - val[:, val.shape[1] - hw:][:, ::-1]).mean())
    symmetry = max(0.0, 1.0 - sym_diff * 4.0)

    peaks['sharpness'] = max(laplacian_variance(val), peaks['sharpness'] * tuning.PEAK_DECAY, 1e-6)
    peaks['edge'] = max(float(np.sqrt(gx ** 2 + gy ** 2).mean()), peaks['edge'] * tuning.PEAK_DECAY, 1e-6)
    brilho, motion_c = _light_cells(val, peaks, prev_val, grid)

    over = float((val > 0.95).mean())
    under = float((val < 0.05).mean())
    rr, gg, bb = arr[..., 0].ravel(), arr[..., 1].ravel(), arr[..., 2].ravel()
    with np.errstate(invalid='ignore'):
        corr_rg = float(np.nan_to_num(np.corrcoef(rr, gg)[0, 1]))
        corr_rb = float(np.nan_to_num(np.corrcoef(rr, bb)[0, 1]))
        corr_gb = float(np.nan_to_num(np.corrcoef(gg, bb)[0, 1]))
    yy, xx = np.indices(val.shape)
    tot = float(val.sum()) + 1e-9
    cx = float((xx * val).sum()) / tot / max(1, val.shape[1] - 1)
    cy = float((yy * val).sum()) / tot / max(1, val.shape[0] - 1)

    cf_raw = colorfulness(arr)
    peaks['colorfulness'] = max(cf_raw, peaks['colorfulness'] * tuning.PEAK_DECAY, 1e-6)
    cf_level = min(1.0, cf_raw / peaks['colorfulness'])
    mr, mg, mb = (int(round(c)) for c in arr.mean(axis=(0, 1)))
    total_px = arr.shape[0] * arr.shape[1]
    n_uni = unique_colors(arr)
    cur_mean = np.array([mr, mg, mb], dtype=np.float32)
    color_change = (min(1.0, float(np.linalg.norm(cur_mean - prev_mean[0])) / (255.0 * np.sqrt(3)))
                    if prev_mean[0] is not None else 0.0)
    prev_mean[0] = cur_mean
    warm = hue_range_fraction(hue, sat)

    # --- grids 3x3 por metrica (brilho/saturacao/temp/contraste/nitidez/entropia/bordas/movimento) ---
    vh, vw = val.shape
    gh, gw = gx.shape
    sat_c = cell_reduce(lambda y0, y1, x0, x1: sat[y0:y1, x0:x1].mean(), vh, vw, grid)
    temp_c = cell_reduce(lambda y0, y1, x0, x1: (arr[y0:y1, x0:x1, 0].mean()
                                                  - arr[y0:y1, x0:x1, 2].mean()) / 255.0, vh, vw, grid)
    contrast_c = cell_reduce(lambda y0, y1, x0, x1: min(1.0, float(val[y0:y1, x0:x1].std()) * 2.5), vh, vw, grid)
    sharp_c = np.minimum(1.0, cell_reduce(lambda y0, y1, x0, x1: laplacian_variance(val[y0:y1, x0:x1]),
                                          vh, vw, grid) / peaks['sharpness'])
    entropy_c = cell_reduce(lambda y0, y1, x0, x1: brightness_entropy(val[y0:y1, x0:x1]), vh, vw, grid)
    edge_c = np.minimum(1.0, cell_reduce(lambda y0, y1, x0, x1: np.sqrt(
        gx[y0:y1, x0:x1] ** 2 + gy[y0:y1, x0:x1] ** 2).mean(), gh, gw, grid) / peaks['edge'])
    grids = [_grid('BRILHO', brilho), _grid('SATURAÇÃO', sat_c), _grid('TEMP.', temp_c, True),
             _grid('CONTRASTE', contrast_c), _grid('NITIDEZ', sharp_c), _grid('ENTROPIA', entropy_c),
             _grid('BORDAS', edge_c), _grid('MOVIMENTO', motion_c)]

    # --- histogramas ---
    hc, he = np.histogram(hue.ravel(), bins=12, range=(0.0, 1.0), weights=sat.ravel())
    hcent = (he[:-1] + he[1:]) / 2
    hue_hist = [{'deg': int(round(cn * 360)), 'level': round(float(c / (hc.max() + 1e-9)), 3),
                 'rgb': [int(v * 255) for v in colorsys.hsv_to_rgb(cn, 1.0, 1.0)]}
                for c, cn in zip(hc, hcent)]

    bc, be = np.histogram(val.ravel(), bins=16, range=(0.0, 1.0))
    bcent = (be[:-1] + be[1:]) / 2
    bright_hist = [{'gray': int(cn * 255), 'level': round(float(c / (bc.max() + 1e-9)), 3)}
                   for c, cn in reversed(list(zip(bc, bcent)))]  # claro em cima

    color_spectrum = [{'radius': int(rad), 'r': round(float(lr), 3), 'g': round(float(lg), 3),
                       'b': round(float(lb), 3)}
                      for rad, lr, lg, lb in frame_color_spectrum(frame, w, h)]

    ang = np.degrees(np.arctan2(gy, gx)) % 180.0
    oc, oe = np.histogram(ang.ravel(), bins=9, range=(0.0, 180.0),
                          weights=np.sqrt(gx ** 2 + gy ** 2).ravel())
    ocent = (oe[:-1] + oe[1:]) / 2
    edge_orient = [{'deg': int(round(cn)), 'level': round(float(c / (oc.max() + 1e-9)), 3),
                    'rgb': [int(v * 255) for v in colorsys.hsv_to_rgb(cn / 180.0, 0.8, 1.0)]}
                   for c, cn in zip(oc, ocent)]

    return {
        'dominant': [int(dominant[0] * 255), int(dominant[1] * 255), int(dominant[2] * 255)],
        'summary': {
            'symmetry': round(symmetry, 3), 'overexposed': round(over, 3), 'underexposed': round(under, 3),
            'corr_rg': round(corr_rg, 3), 'corr_rb': round(corr_rb, 3), 'corr_gb': round(corr_gb, 3),
            'cx': round(cx, 3), 'cy': round(cy, 3), 'mean_rgb': [mr, mg, mb],
            'colorfulness': round(cf_level, 3), 'palette_unique': n_uni, 'palette_total': total_px,
            'palette_level': round(min(1.0, n_uni / total_px), 3),
            'color_change': round(color_change, 3), 'warm': round(warm, 3),
        },
        'grids': grids, 'hue_hist': hue_hist, 'bright_hist': bright_hist,
        'color_spectrum': color_spectrum, 'edge_orient': edge_orient,
    }


def pick_audio_source(name=None):
    """--audio > a entrada escolhida no painel (tuning.SOM_ENTRADA), se estiver ligada > o som do sistema"""
    if name:
        return name
    g = str(getattr(tuning, 'SOM_ENTRADA', '') or '')
    if g:
        if g in [a['id'] for a in _list_audio_sources()]:
            return g
        print('audio: a entrada guardada nao esta ligada, usando o som do sistema:', g)
    return plat.default_audio()


# --- troca de entrada pelo dashboard: enumerar + aplicar (dash_server chama via callbacks) ---

def _list_audio_sources():
    if plat.IS_WIN:
        try:
            return plat.list_audio()
        except (FileNotFoundError, OSError):
            return []
    try:
        out = subprocess.check_output(['pactl', 'list', 'short', 'sources'], text=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return []
    res = []
    for line in out.splitlines():
        parts = line.split('\t')
        if len(parts) >= 2:
            name = parts[1]
            short = (name.replace('alsa_output.', '').replace('alsa_input.', '')
                     .replace('.monitor', ' (monitor)'))
            res.append({'id': name, 'name': short})
    return res


def _list_video_inputs():
    res = [{'kind': 'webcam', 'id': f'webcam:{d}', 'name': d} for d in plat.list_cams()]
    try:
        for m in get_monitors(virtual=False):
            res.append({'kind': 'screen', 'id': f"screen:{m['name']}",
                        'name': f"tela {m['name']} {m['w']}x{m['h']}" + (' *' if m['primary'] else '')})
    except Exception:
        pass
    if dash_server.media_items(MEDIA_DIR):   # UMA fonte generica; qual item toca sai da aba Visuals
        res.append({'kind': 'media', 'id': 'media', 'name': 'Media'})
    return res


def _media_set_of(file):
    """set de um item de MEDIA vem do caminho em 'file' ('<set>/x.png' -> <set>; 'x.png' -> default)."""
    head = os.path.dirname(str(file).replace('\\', '/'))
    return head.split('/')[0] if head else 'default'


def _media_v(m):
    """item de MEDIA -> dict state['video'] (mesmo formato pra fonte principal, pool e camadas)."""
    video = m.get('kind') == 'video'
    return {'mode': 'media', 'device': None, 'region': None, 'name': m.get('name', ''),
            'path': os.path.join(MEDIA_DIR, m.get('file', '')),
            'media_kind': 'video' if video else 'image',
            'fit': 'fit' if m.get('fit') == 'fit' else 'fill',
            'bounce': video and bool(m.get('bounce'))}


_has_audio_cache = {}


def _has_audio(path):
    """o arquivo tem trilha de audio? (ffprobe, cache por mtime)"""
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return False
    hit = _has_audio_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries',
                              'stream=index', '-of', 'csv=p=0', path],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ''
    _has_audio_cache[path] = (mt, bool(out.strip()))
    return bool(out.strip())


def _audio_media():
    """path do video marcado 🔊 na mesa (`audio: 1` na entrada de OVERLAYS) — ele SUBSTITUI a
    fonte do PulseAudio enquanto estiver na saida. None = sem (ou canal desligado /
    rebate / sem trilha de audio): volta pro PulseAudio. TESTE: o audio vem de uma 2a saida do
    mesmo ffmpeg do video (p.audio) e o audio_thread alinha pelos frames (p.nframes)."""
    need = _graph_wants(state.get('bindings'), state.get('overlays'))[2]   # chega numa SAIDA (direto ou por atomos/staging)
    for o in _graph(state.get('overlays'))[0]:
        if not o.get('audio'):
            continue
        if _chkey(o) not in need:
            return None
        m = next((x for x in dash_server.media_items(MEDIA_DIR) if x.get('file') == o.get('file')), None)
        if not m or m.get('kind') != 'video' or m.get('bounce'):
            return None
        p = os.path.join(MEDIA_DIR, m.get('file', ''))
        return p if os.path.isfile(p) and _has_audio(p) else None
    return None


def _media_entry(name):
    """item de MEDIA por nome — prefere o do set ativo (nomes so sao unicos DENTRO do set)."""
    items = dash_server.media_items(MEDIA_DIR)
    ms = getattr(tuning, 'MEDIA_SET', 'default')
    return (next((m for m in items if m.get('name') == name and _media_set_of(m.get('file', '')) == ms), None)
            or next((m for m in items if m.get('name') == name), None))


def _live_fit(ident):
    """'fill' (estica, padrao) | 'fit' (encaixa com margens) de uma camera/tela: tuning.SOURCE_FIT
    (o dash grava; midia guarda o dela no proprio item de MEDIA)."""
    return 'fit' if (getattr(tuning, 'SOURCE_FIT', None) or {}).get(ident) == 'fit' else 'fill'


def _video_from_id(ident):
    """'webcam:/dev/videoN' | 'screen:<monitor>' | 'media' (item ativo/1o) | 'media:<nome>'
    (item especifico, vindo da aba Visuals / atalho) -> dict state['video']. Sempre escala pra
    WIDTH x HEIGHT atuais (nao muda a resolucao de saida ao vivo)."""
    kind, _, rest = ident.partition(':')
    if kind == 'webcam':
        dev = rest or plat.default_cam()
        return {'mode': 'webcam', 'device': dev, 'region': None, 'fit': _live_fit('webcam:' + dev)}
    if kind == 'media':
        media = dash_server.media_items(MEDIA_DIR)
        if rest:
            m = _media_entry(rest)
        else:  # generico: mantem o item de midia atual, senao o 1o da galeria
            cur = state.get('video') or {}
            m = (_media_entry(cur.get('name')) if cur.get('mode') == 'media' else None) \
                or (media[0] if media else None)
        if m:
            return _media_v(m)
        return {'mode': 'webcam', 'device': plat.default_cam(), 'region': None}  # sem midia -> webcam
    try:
        m = pick_monitor(rest or None)
    except SystemExit:
        m = None
    if m:
        r = {'name': m['name'], 'w': m['w'], 'h': m['h'], 'x': m['x'], 'y': m['y']}
    else:
        sw, sh = get_screen_size()
        r = {'name': 'tela toda', 'w': sw, 'h': sh, 'x': 0, 'y': 0}
    return {'mode': 'screen', 'device': None, 'region': r, 'fit': _live_fit(ident)}


def _video_id(v):
    """dict state['video'] -> id da opcao do dropdown ('webcam:..' | 'screen:..' | 'media').
    Midia colapsa pra 'media' generico — qual item toca e' escolha da aba Visuals, nao do
    dropdown; state['video']['name'] guarda qual e'."""
    if not v:
        return ''
    if v.get('mode') == 'media':
        return 'media'
    return (f"webcam:{v['device']}" if v.get('mode') == 'webcam'
            else f"screen:{(v.get('region') or {}).get('name', '')}")


def list_inputs():
    return {'audio': _list_audio_sources(), 'video': _list_video_inputs(),
            'current': {'audio': state.get('audio_source', ''),
                        'video': state.get('video_id') or _video_id(state.get('video'))}}


def set_input(kind, ident):
    if kind == 'audio':
        state['audio_source'] = ident
        if ident and ident != getattr(tuning, 'SOM_ENTRADA', ''):
            dash_server._write_var('SOM_ENTRADA', str(ident), 'a entrada de som escolhida no painel: volta ao reabrir (desligada = o som do sistema)')
    elif kind == 'video':
        state['video'] = _video_from_id(ident)  # video_thread ve o dict novo e re-spawna o ffmpeg
        state['video_id'] = _video_id(state['video'])  # canonico p/ o dropdown ('media:foo' -> 'media')
    else:
        raise ValueError(f'kind desconhecido: {kind}')


def _spawn_parec(device):
    return plat.spawn_audio(device)   # parec (Linux) | loopback WASAPI (Windows) — ver plat.py


def _parec_err(p):
    try:
        p.errf.seek(0)
        return p.errf.read()[-400:].decode(errors='ignore').strip()
    except (AttributeError, OSError, ValueError):
        return ''


PAREC_STALL_S = 2.0   # parec vivo mas sem mandar nada por isso = travado -> reinicia (sink suspenso, soluco do PipeWire)


def _spawn_pacat():
    """toca o audio do video-fonte-de-audio (o mesmo trecho ja alinhado que a analise ve)."""
    return plat.spawn_player()


def audio_thread(device):
    state['audio_source'] = device  # fonte da verdade a partir daqui (o dash troca via set_input)
    try:
        proc = _spawn_parec(device)
    except FileNotFoundError:
        print('sem audio: ' + ('PyAudioWPatch nao instalado' if plat.IS_WIN else '"parec" nao encontrado (pacote pulseaudio-utils)'))
        return
    cur_src = device
    stall_t = 0.0                    # desde quando o parec nao manda nada (vigia, ver PAREC_STALL_S)
    cur_media, listen = None, None   # video-fonte-de-audio (path) e o pacat que o toca
    mstream, mbuf, mread = None, collections.deque(), 0
    print('audio: capturando', device)
    chunk_samples = 1024
    chunk_bytes = chunk_samples * 2
    rate = 44100
    window = np.hanning(chunk_samples)
    freqs = np.fft.rfftfreq(chunk_samples, d=1 / rate)

    def recompute_bins():
        # bass_bins/mid_bins/treble_bins dependem de tuning.BASS_MID_HZ/MID_TREBLE_HZ e as 8
        # faixas finas dos cortes tuning.HZ_* — recalcula tudo quando o tuning.py recarrega
        return ((freqs < tuning.BASS_MID_HZ,
                 (freqs >= tuning.BASS_MID_HZ) & (freqs < tuning.MID_TREBLE_HZ),
                 freqs >= tuning.MID_TREBLE_HZ), freq_bands())

    (bass_bins, mid_bins, treble_bins), fine_bands = recompute_bins()
    band_release, band_attack, band_peakdecay = band_tweak_maps()  # dinamica por faixa (BAND_*)
    tuning_mtime = os.path.getmtime(TUNING_PATH)
    dash_server.tuning_e_meu(TUNING_PATH)
    dash_server_mtime = os.path.getmtime(DASH_SERVER_PATH)
    dash_data_mtime = os.path.getmtime(DASH_DATA_PATH)
    smooth = {'amp': 0.0, 'bass': 0.0, 'mid': 0.0, 'treble': 0.0, **{k: 0.0 for k in FREQ_BAND_UNIFORM.values()}}
    alto = {}                      # o nivel que a ESPIADA adiantou: sem ele, o bloco seguinte podia cair de uma vez (tremia o agudo)
    smoothing_used = dict(smooth)  # ultimo smoothing (attack ou release) aplicado em cada chave
    band_peaks = {name: 1e-6 for name, _, _ in fine_bands}  # auto-gain: teto recente de cada banda
    band_long = {}   # pico de longo prazo (piso do teto: faixa vazia nao amplifica o proprio ruido)
    cal = None         # CALIBRAR SILENCIO em andamento (o maior de cada medida ate' t1)
    kick = ritmo.Kick(tuning.KICK_DECAY)   # batida no grave (ritmo.py): um update por bloco + a espiada entre eles
    abuf, abuf_de = bytearray(), None      # o que ja' chegou do parec e ainda nao fechou um bloco (abuf_de = de qual processo)
    samples = np.zeros(chunk_samples, np.float32)
    amp_slow = 0.0   # media do amp nos ultimos ~10 s (referencia do crescendo, u_build)
    monitor_frame = [0]
    # estado entre throttles pro image_dash_data (auto-gain de pico + deltas de movimento/cor)
    html_img = {'peaks': {'edge': 1e-6, 'motion': 1e-6, 'sharpness': 1e-6, 'colorfulness': 1e-6},
                'prev_val': [None], 'prev_mean': [None]}
    grave = GraveLongo(freqs, window, rate)   # ANALISE LONGA DO GRAVE: o espectro combinado (niveis, espectrograma, calibrar)
    smooth_spectrum = np.zeros(len(grave.freqs))  # espectrograma piscava: era FFT crua, sem suavizar
    tempo, key = ritmo.Tempo(rate / chunk_samples), ritmo.Key(rate)   # BPM/fase e tom (ritmo.py)
    state['tempo_obj'] = tempo              # o render le a fase daqui (tempo.phase) a cada frame
    secao = ritmo.Secao(rate / chunk_samples)   # SECAO da musica (intro/sobe/drop/pausa) por regra
    state['secao_obj'] = secao

    def ataque_hz(nome):   # Hz do ATAQUE (dash_data.ATAQUE_FAIXAS): da 1a a' ultima faixa fina do grupo (segue os cortes do dash)
        a, b = dash_data.ATAQUE_FAIXAS[nome]
        hz = {n: (lo, hi) for n, lo, hi in fine_bands}
        return hz[a][0], hz[b][1]
    ataques = {n: ritmo.Ataque(*ataque_hz(n), refr={'chimbal': 0.05}.get(n, 0.08),
                               piso=getattr(tuning, 'ATAQUE_FLOOR', ATAQUE_FLOOR)) for n in dash_data.ATAQUE_FAIXAS}
    state['ataques'] = {n: 0 for n in ataques}

    def piso_silencio():
        # CALIBRAR SILENCIO (tuning.SILENCIO, dash_data.norm_silencio): o piso de ruido medido; sem ele valem os fixos
        sil = getattr(tuning, 'SILENCIO', None) or {}
        fonte = state.get('audio_media') or state.get('audio_source') or ''
        return ({} if sil.get('fonte') and sil['fonte'] != fonte else sil), fonte   # calibrado em OUTRA fonte de audio: o ruido dela nao vale aqui

    def faixas_crus(x, spectrum, mix, peaks, longs, sil):
        """as medidas CRUAS (0..1) de uma janela: {amp, bass, mid, treble, subbass..air} + os named_levels (peaks/longs = o auto-ganho)"""
        raw = {'amp': min(1.0, float(np.sqrt(np.mean(x ** 2))) * tuning.AMP_SCALE),   # RMS do sinal (-1..1)
               'bass': min(1.0, float(spectrum[bass_bins].mean()) * tuning.BASS_SCALE),
               'mid': min(1.0, float(spectrum[mid_bins].mean()) * tuning.MID_SCALE),
               'treble': min(1.0, float(spectrum[treble_bins].mean()) * tuning.TREBLE_SCALE)}
        # faixas finas (Sub-bass..Air): ja' vem 0..1, relativas ao pico DA PROPRIA faixa (auto-ganho) — so' falta suavizar
        named = named_band_levels(mix, grave.freqs, fine_bands, peaks, band_peakdecay, longs, sil.get('bands'))
        raw.update((FREQ_BAND_UNIFORM[name], level) for name, _, level in named)
        return raw, named

    def anda(k, v, q=1.0):
        """o nivel `k` suavizado um passo na direcao de v (q = a fracao de um bloco que passou) -> (novo, o fator usado).
        release/attack POR FAIXA: cada fina tem o seu (popup da faixa), 'amp' tem o AMP_*, bass/mid/treble caem no global.
        attack (subindo) = release x ratio, sempre mais rapido."""
        release = band_release.get(k, tuning.SMOOTHING)
        fator = release * band_attack.get(k, tuning.ATTACK_RATIO) if v > smooth[k] else release
        c = fator if q == 1.0 else max(0.0, fator) ** q
        return smooth[k] * c + v * (1 - c), fator

    def no_ar(k, v, off, gate):
        """o que o shader/♪ le: com o botao da faixa (off) e o LIMIAR dela (gate). BANDS_ENABLED=0 so' cala aqui (o smooth segue)"""
        return dash_data.band_gate(v, gate.get(k)) if (k not in FINE_BAND_KEYS or tuning.BANDS_ENABLED) and k not in off else 0.0

    def off_gate():
        # faixas DESLIGADAS no dash (botao na coluna, tuning.BANDS_OFF: nomes + 'kick') = 0 pro shader/♪
        # LIMIAR por faixa (coluna do mixer, tuning.BAND_GATE[nome] = {th, m}): ativa = gate, teto = limite (dash_data.band_gate)
        return ({FREQ_BAND_UNIFORM.get(n, n) for n in getattr(tuning, 'BANDS_OFF', None) or ()},
                {FREQ_BAND_UNIFORM.get(n, n): g for n, g in (getattr(tuning, 'BAND_GATE', None) or {}).items()})

    def grupos():
        # GRUPOS de faixas (dash_data.SOUND_GROUPS): grave/medio/agudo = a MAIS FORTE das finas de cada um (ja' com gate/off)
        for g_, ks_ in dash_data.SOUND_GROUPS.items():
            state[g_] = max(state.get(k_, 0.0) for k_ in ks_)

    def espiada(resto):
        """o bloco de 1024 ainda nao fechou: olha a janela que termina na amostra MAIS NOVA (2026-12-16). So' ADIANTA: o kick
        (Kick.espia), os ataques (Ataque.espia) e os niveis que SOBEM (nada do que o bloco acumula muda: o proximo bloco refaz a conta
        inteira dele). BPM, tom, secao e calibrar seguem so' nos blocos inteiros."""
        novo = np.frombuffer(bytes(resto[:len(resto) // 2 * 2]), dtype=np.int16).astype(np.float32) / 32768.0
        x = np.concatenate([samples[len(novo):], novo])
        sp = np.abs(np.fft.rfft(x * window))
        sil, _ = piso_silencio()
        off, gate = off_gate()
        canal = {c.get('output') for c in tuning.CHANNELS[:MAX_CHANNELS] if c.get('output') and c.get('src')}   # (canal no lugar da variavel: manda ele)
        raw, _ = faixas_crus(x, sp, grave.mix(sp, novo), dict(band_peaks), dict(band_long), sil)
        for k, v in raw.items():
            if k not in canal and v > smooth[k]:
                alto[k] = max(alto.get(k, 0.0), anda(k, v, len(novo) / chunk_samples)[0])
                state[k] = no_ar(k, max(smooth[k], alto[k]), off, gate)
        grupos()
        ok, t = raw['amp'] >= max(SILENCE_AMP, float(sil.get('amp', 0.0)) * dash_data.SIL_MARGEM), time.monotonic()
        if any([a_.espia(t, sp, freqs, ok) for a_ in ataques.values()]):   # (lista: todos espiam, mesmo depois do 1o que bateu)
            state['ataques'] = {n_: a_.n for n_, a_ in ataques.items()}
        bateu, nova = kick.espia(float(sp[bass_bins].mean()), ok, tuning, getattr(tuning, 'KICK_FLOOR', KICK_FLOOR),
                                 float(sil.get('bass', 0.0)) * dash_data.SIL_MARGEM)
        if bateu and 'kick' not in off:
            state['beats'] += nova
            if 'kick' not in canal:
                state['kick'] = 1.0
    try:
        while running:
            # hot-reload do tuning.py — mesmo esquema do image.frag, so que pro lado Python:
            # olha o mtime, recarrega o modulo, recalcula o que depende dos limiares de Hz
            try:
                m = os.path.getmtime(TUNING_PATH)
                if m != tuning_mtime:
                    tuning_mtime = m
                    try:   # tuning.py que nao executa (edicao a mao errada) matava esta thread: som, tempo e hot-reload ate' fechar
                        releu = dash_server.le_tuning(TUNING_PATH, lambda: importlib.reload(tuning))   # (o que o proprio app gravou ja' esta' no modulo)
                        (bass_bins, mid_bins, treble_bins), fine_bands = recompute_bins()
                        for n_, a_ in ataques.items():
                            a_.faixa(*ataque_hz(n_))
                            a_.piso = getattr(tuning, 'ATAQUE_FLOOR', ATAQUE_FLOOR)
                        band_release, band_attack, band_peakdecay = band_tweak_maps()
                        threading.Thread(target=lambda: [_cam_preset(d) for d in plat.list_cams()], daemon=True).start()
                        if releu:
                            print('tuning.py recarregado')
                    except Exception as e:
                        print(f'tuning.py com erro, mantendo o anterior:\n{e}')
                m = os.path.getmtime(DASH_SERVER_PATH)
                if m != dash_server_mtime:
                    dash_server_mtime = m
                    vm, old_srv = dash_server._cfg.get('video_mode', ''), dash_server._cfg.get('srv')
                    try:
                        importlib.reload(dash_server)
                    except Exception as e:
                        print(f'dash_server.py com erro, mantendo o anterior:\n{e}')
                    else:
                        if old_srv is not None:
                            old_srv.shutdown()
                            old_srv.server_close()
                        dash_server.start(state, tuning, TUNING_PATH, lambda: running,
                                          audio_source=device, video_mode=vm, open_browser=False,
                                          on_inputs=list_inputs, on_set_input=set_input,
                                          on_set_output=set_output, on_thumb=_thumb_frame,
                                          on_frame=_preview_frame)
                        print('dash_server.py recarregado')
                m = os.path.getmtime(DASH_DATA_PATH)
                if m != dash_data_mtime:
                    dash_data_mtime = m
                    try:
                        importlib.reload(dash_data)
                        print('dash_data.py recarregado')
                    except Exception as e:
                        print(f'dash_data.py com erro:\n{e}')
            except FileNotFoundError:
                pass
            media = state.get('audio_media')
            extra = []                       # chunks ANTERIORES do mesmo lote (video): so' pro ritmo/tom
            if media != cur_media:  # video 🔊 na mesa substitui o PulseAudio (e volta quando sai)
                cur_media = media
                for k in band_peaks:  # auto-gain nao herda o teto da fonte anterior
                    band_peaks[k] = 1e-6
                band_long.clear()
                kick.reset()
                grave.reset()
                for a_ in ataques.values():   # pico longo/limiar da fonte velha nao valem pra nova (o contador continua)
                    a_.prev, a_.thr, a_.long = None, 0.0, 1e-6
                if media:
                    if proc:
                        _kill(proc)
                        proc = None
                    mstream, mbuf = None, collections.deque()
                    print('audio: fonte -> midia', os.path.basename(media))
                else:
                    if listen:
                        _kill(listen)
                        listen = None
                    cur_src = state['audio_source']
                    proc = _spawn_parec(cur_src)
                    print('audio: fonte ->', cur_src)
                continue
            if media:
                data = None
                e = _ovl.get(media)
                vp = e['proc'] if e else None
                st = getattr(vp, 'audio', None)
                if st is None:
                    time.sleep(0.02)
                    continue
                if st is not mstream:          # ffmpeg (re)nasceu: relogios zerados
                    mstream, mbuf, mread = st, collections.deque(), 0
                try:
                    chunk = read_exact(st, chunk_bytes)
                except (ValueError, OSError):
                    chunk = None
                if chunk is None:
                    time.sleep(0.05)
                    continue
                mbuf.append((mread, chunk))
                mread += chunk_samples
                # o audio sai do ffmpeg ~1 s antes do frame correspondente (decode de video demora
                # pra arrancar): so analisa/toca o trecho que o video (frames/30) ja alcancou
                vt = getattr(vp, 'nframes', 0) * rate / 30
                ready = []
                while mbuf and (mbuf[0][0] + chunk_samples <= vt or len(mbuf) > 400):
                    ready.append(mbuf.popleft()[1])
                if not ready:
                    continue
                if getattr(tuning, 'MEDIA_AUDIO_LISTEN', 1):
                    if listen is None or listen.poll() is not None:
                        listen = _spawn_pacat()
                    if listen:
                        try:
                            listen.stdin.write(b''.join(ready))
                            listen.stdin.flush()
                        except (BrokenPipeError, OSError, ValueError):
                            _kill(listen)
                            listen = None
                elif listen:
                    _kill(listen)
                    listen = None
                data = ready[-1]                   # niveis: o mais novo basta
                extra = ready[:-1]                 # ritmo/tom: TODOS (pular chunk = pular batida: 120 lia 90)
                state['audio_t'] = time.monotonic()
            else:
                if state['audio_source'] != cur_src:  # troca pedida pelo dash
                    _kill(proc)
                    cur_src = state['audio_source']
                    proc = _spawn_parec(cur_src)
                    print('audio: fonte ->', cur_src)
                    continue
                # VIGIA: le so' quando ha dado (select). Sem nada por PAREC_STALL_S = travado:
                # reinicia. Enquanto espera, o loop volta pro topo (reload do tuning.py segue vivo)
                # e os medidores caem pra zero em vez de congelar no ultimo valor.
                # O som chega em pedacos de ~941 amostras (um por quantum do PipeWire): guarda (abuf) ate' fechar o bloco de
                # 1024 e, enquanto nao fecha, a ESPIADA. Le direto do fd: o buffer do Python esconderia dados do select.
                if abuf_de is not proc:                # parec novo: o resto do velho nao cola no dele
                    abuf_de = proc
                    abuf.clear()
                if len(abuf) >= chunk_bytes:           # chegou mais de um bloco de uma vez
                    data = bytes(abuf[:chunk_bytes])
                    del abuf[:chunk_bytes]
                elif not plat.readable(proc.stdout, 0.25):
                    stall_t = stall_t or time.monotonic()
                    if time.monotonic() - stall_t >= PAREC_STALL_S:
                        print(f'audio: sem dados ha {PAREC_STALL_S:.0f}s — reiniciando o parec ({cur_src})')
                        _kill(proc)
                        proc = _spawn_parec(cur_src)
                        stall_t = time.monotonic()
                    data = bytes(chunk_bytes)          # silencio: os medidores descem em vez de travar
                else:
                    stall_t = 0.0
                    try:
                        veio = os.read(proc.stdout.fileno(), 65536)
                    except (OSError, ValueError):
                        veio = b''
                    state['audio_t'] = time.monotonic()   # saude do dash: audio_age
                    if veio:
                        state.pop('audio_err', None)
                        abuf += veio
                        if len(abuf) < chunk_bytes:
                            espiada(abuf)
                            continue
                        data = bytes(abuf[:chunk_bytes])
                        del abuf[:chunk_bytes]
                    else:
                        data = None
                if data is None:
                    if not running:
                        break
                    err = _parec_err(proc)
                    print('audio parou' + (': ' + err if err else '') + ' — retomando ' + cur_src)
                    state['audio_err'] = err or 'a captura fechou sem dizer o motivo'   # dash: saude > audio (Windows nao tem terminal)
                    time.sleep(0.5)
                    _kill(proc)
                    proc = _spawn_parec(cur_src)
                    continue
            samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
            spectrum = np.abs(np.fft.rfft(samples * window))
            now_m = time.monotonic()
            for tt in state.pop('tap_q', None) or ():      # TAP do dash/MIDI (dash_server /tap)
                tempo.tap(tt)
            if state.pop('tempo_auto', False):
                tempo.auto()
            pb_ = int(getattr(tuning, 'PHRASE_BARS', PHRASE_BARS) or PHRASE_BARS)
            for cmd, arg, tt in state.pop('tempo_cmd', None) or ():   # bloco da musica do dash (dash_server /tempo-cmd)
                if cmd == 'x2':
                    tempo.scale(2.0)
                elif cmd == 'd2':
                    tempo.scale(0.5)
                elif cmd == 'one':
                    tempo.one(tt)
                elif cmd == 'nudge':
                    tempo.nudge(float(arg))
                elif cmd == 'frase1':
                    tempo.phrase_one(tt)
                elif cmd == 'secao':
                    p_ = tempo.pos(tt)
                    secao.force(str(arg), math.floor((p_ - tempo.p0 if p_ is not None else tt * 2.0) / 4.0), pb_)
            dt_c = chunk_samples / rate
            for j, ch in enumerate(extra):     # lote do video: cada chunk no instante dele, em ordem
                xs = np.frombuffer(ch, dtype=np.int16).astype(np.float32) / 32768.0
                tempo.update(now_m - (len(extra) - j) * dt_c, np.abs(np.fft.rfft(xs * window)))
                key.push(xs)
                grave.push(xs)
            tempo.update(now_m, spectrum)
            key.push(samples)
            grave.push(samples)
            spec_mix = grave.mix(spectrum)   # grave em fatias de 10,8 Hz + o resto da curta (GRAVE_HZ)
            state['bpm'] = round(tempo.bpm, 2)
            km = str(getattr(tuning, 'KEY_COLORS', 'quintas') or 'quintas')
            if key.tonic >= 0:
                state['key_hue'], state['key_minor'], state['key_conf'] = ritmo.key_hue(key.tonic, key.minor, km), float(key.minor), key.conf
            state['tempo'] = {'bpm': round(tempo.bpm, 1), 'conf': round(tempo.conf, 2), 'tem': int(tempo.tem), 'manual': int(tempo.manual),
                              'key': key.name(), 'key_conf': round(key.conf, 2), 'key_rgb': list(ritmo.key_rgb(key.tonic, key.minor, km)), 'conf1': round(tempo.conf1, 2)}
            smooth_spectrum = smooth_spectrum * tuning.SMOOTHING + spec_mix * (1 - tuning.SMOOTHING)
            bass_raw = float(spectrum[bass_bins].mean())
            amp_raw = float(np.sqrt(np.mean(samples ** 2)))  # RMS do sinal normalizado (-1..1), sem escala
            sil, fonte_ = piso_silencio()
            sil_amp = max(SILENCE_AMP, float(sil.get('amp', 0.0)) * dash_data.SIL_MARGEM)
            state['sil_amp'] = sil_amp
            raw, named_levels = faixas_crus(samples, spectrum, spec_mix, band_peaks, band_long, sil)
            off, gate = off_gate()
            for k in smooth:
                smooth[k], smoothing_used[k] = anda(k, raw[k])
                alto[k] = alto.get(k, 0.0) * band_release.get(k, tuning.SMOOTHING)   # (o que a espiada adiantou desce no ritmo da faixa)
                state[k] = no_ar(k, max(smooth[k], alto[k]), off, gate)

            # bass_raw (sem teto), nao raw['bass'] (preso em 1.0): com o teto, um grave forte por uns segundos levava a media a um
            # limiar impossivel de bater. PISO (2026-11-19): so' o "X vezes a media recente" nao basta — em silencio a media desce
            # ate' o CHIADO e qualquer ruido passa de 2.1x. O kick tambem precisa (a) ter som (amp >= SILENCE_AMP, o mesmo "a musica
            # parou" dos eventos) e (b) passar de KICK_FLOOR do pico de LONGO prazo do grave (~5 min de memoria, como o BAND_FLOOR).
            kick_hit_now, kick_novo = kick.update(bass_raw, raw['amp'] >= sil_amp, tuning, getattr(tuning, 'KICK_FLOOR', KICK_FLOOR),
                                                  float(sil.get('bass', 0.0)) * dash_data.SIL_MARGEM, BAND_LONG_DECAY)
            if kick_novo and 'kick' not in off:
                state['beats'] += 1.0   # u_beats: contador de batidas, 1 por bumbo (shader da 1 passo por batida)
            state['kick'] = 0.0 if 'kick' in off else kick.env
            # ATAQUES por faixa (ritmo.Ataque): caixa, chimbal, golpe — eventos dos alteradores; com som + ATAQUE_FLOOR
            snd_ok = raw['amp'] >= sil_amp
            for n_, a_ in ataques.items():
                a_.ruido = float((sil.get('flux') or {}).get(n_, 0.0)) * dash_data.SIL_MARGEM
                a_.update(now_m, spectrum, freqs, snd_ok)
            state['ataques'] = {n_: a_.n for n_, a_ in ataques.items()}
            # MEDINDO o silencio (POST /silencio -> state['cal_req']): SIL_SEGUNDOS guardando o MAIOR valor de cada medida crua;
            # no fim grava (dash_server.save_silencio, numa thread: disco fora do loop de audio). Musica tocando = recusa.
            if state.pop('cal_req', None):
                cal = {'t1': now_m + dash_data.SIL_SEGUNDOS, 'amp': 0.0, 'bass': 0.0, 'bands': {}, 'flux': {}}
            if cal is not None:
                cal['amp'] = max(cal['amp'], raw['amp'])
                cal['bass'] = max(cal['bass'], bass_raw)
                for nm_, mag_, _ in named_levels:
                    cal['bands'][nm_] = max(cal['bands'].get(nm_, 0.0), float(mag_))
                for n_, a_ in ataques.items():
                    cal['flux'][n_] = max(cal['flux'].get(n_, 0.0), a_.flux)
                state['cal'] = {'on': 1, 'left': round(max(0.0, cal['t1'] - now_m), 1)}
                if now_m >= cal['t1']:
                    res, cal = cal, None
                    res.pop('t1')
                    if res['amp'] > dash_data.SIL_MAX_AMP:
                        state['cal'] = {'on': 0, 'ok': 0, 'msg': 'tinha som demais (volume %.2f) — pare a música e calibre de novo' % res['amp']}
                    else:
                        res['quando'], res['fonte'] = time.strftime('%Y-%m-%d %H:%M'), fonte_
                        threading.Thread(target=dash_server.save_silencio, args=(res,), daemon=True).start()
                        state['cal'] = {'on': 0, 'ok': 1, 'msg': 'calibrado: ruído %.3f' % res['amp']}
            grupos()
            # u_build (0..1) = CRESCENDO, a memoria que o shader nao tem: sobe devagar (~20 s ate 1)
            # enquanto o som segura perto da media dos ultimos ~10 s e cai rapido (~1.5 s) quando a
            # musica baixa (break/silencio). Efeito que "vai crescendo" le daqui.
            amp_slow = amp_slow * 0.998 + state['amp'] * 0.002
            if state['amp'] > max(0.03, amp_slow * 0.9):
                state['build'] = min(1.0, state['build'] + 1 / 900)
            else:
                state['build'] = max(0.0, state['build'] - 1 / 65)
            p_ = tempo.pos(now_m)                      # SECAO: decide no '1' de cada compasso (sem tempo: 120 BPM)
            secao.update(state['amp'], kick_hit_now, state['build'], math.floor((p_ - tempo.p0 if p_ is not None else now_m * 2.0) / 4.0))
            state['energia'] = secao.energia
            state['tempo'] = dict(state.get('tempo') or {}, secao=secao.nome, energia=round(secao.energia, 2),
                                  forced=int(bool(secao.forced)), sil=int(state['amp'] < sil_amp), p0=tempo.p0,
                                  bars=int(getattr(tuning, 'PHRASE_BARS', PHRASE_BARS) or PHRASE_BARS))

            # canal com "output" escolhido E "src" bound SUBSTITUI a variavel (kick = onset,
            # o resto = nivel) por cima do que acabou de ser calculado acima. Sem src, a
            # variavel original fica como esta — nao ha fallback implicito por nome mais.
            for slot, ch in enumerate(tuning.CHANNELS[:MAX_CHANNELS]):
                out = ch.get('output')
                if out and ch.get('src'):
                    state[out] = state['chan_hit'][slot] if out == 'kick' else state['chan'][slot]

            # audio do dash a CADA chunk (~43 Hz, barato — o dash anima a 60 fps em cima disso);
            # a analise de imagem (cara) so a cada DASH_EVERY_N_CHUNKS (~14 Hz). O resto do loop
            # e a leitura crua do parec, que nao pode atrasar.
            monitor_frame[0] += 1
            if True:
                # audio_dash_data() / image_dash_data() montam os dicts de numeros que o
                # dash HTML (dash_server -> /events) renderiza. Nao ha mais dash de terminal.
                bands_raw = [(name, mag, lvl, state[FREQ_BAND_UNIFORM[name]],
                              smoothing_used[FREQ_BAND_UNIFORM[name]])
                             for name, mag, lvl in named_levels]  # grave->agudo (ordem freq_bands())
                state['audio_dash'] = dash_data.audio_dash_data(
                    bands_raw, amp_raw, raw['amp'], state['amp'], smoothing_used['amp'],
                    state['kick'], kick.decay, smooth_spectrum, grave.freqs,
                    band_lohi=[(lo, hi) for _, lo, hi in fine_bands])  # tint + cinza nos buracos

                arr_s = frame_downsample(state.get('frame_comp', state['frame']), WIDTH, HEIGHT) \
                    if monitor_frame[0] % DASH_EVERY_N_CHUNKS == 0 else None
                if arr_s is not None and time.time() - state.get('comp_want', 0) >= 1.5:
                    state['image'] = image_levels_lite(arr_s, html_img['peaks'], html_img['prev_val'])
                elif arr_s is not None:
                    hue_s, sat_s, val_s = rgb_to_hsv_np(arr_s)
                    gx_s, gy_s = gradient(val_s)
                    state['image'] = image_dash_data(arr_s, hue_s, sat_s, val_s, gx_s, gy_s,
                                                     state.get('frame_comp', state['frame']), WIDTH, HEIGHT, state['dominant'],
                                                     html_img['peaks'], html_img['prev_val'],
                                                     html_img['prev_mean'])
                if arr_s is not None:
                    for k_, v_ in dash_data.img_mod_levels(state['image']).items():   # knob modulado pela IMAGEM
                        state[k_] = state.get(k_, 0.0) * 0.5 + v_ * 0.5          # ponytail: ~14 Hz, meia suavizacao
            if not media and 1 < len(abuf) < chunk_bytes and not stall_t:   # sobrou um pedaco do bloco seguinte: ja' olha ele
                espiada(abuf)
    finally:
        for q in (proc, listen):
            if q:
                _kill(q)


def channel_thread(slot):
    """Um canal por INSTRUMENTO (stem isolado), nao por Hz — ver tuning.CHANNELS (lista de
    tamanho livre, add/remove pelo dash; slot alem do tamanho atual = so nao existe ainda,
    thread fica ociosa). Sem "src", sem parec/CPU: state['chan'][slot] fica 0 e a variavel de
    "output" (se houver) NAO e mexida — o calculo original continua valendo. So liga quando
    uma source e escolhida no dash (aba Audio -> Canais); troca ou volta a "" com o mesmo
    esquema de respawn ao vivo do audio_thread principal. Analise leve de proposito (nao e FFT
    de 8 faixas por stem, so faz sentido pra 1 instrumento): RMS suavizado (SMOOTHING) + o
    mesmo detector de batida baseline/limiar do kick (KICK_THRESHOLD/KICK_DECAY), agora sobre
    o RMS full-band em vez do grave — um stem isolado ja e "so" aquele instrumento."""
    chunk_samples = 1024
    chunk_bytes = chunk_samples * 2
    proc, cur_src = None, None
    baseline = env = smooth = 0.0
    while running:
        src = chan_cfg(slot).get('src') or ''
        if src != cur_src:
            if proc:
                _kill(proc)
            proc = _spawn_parec(src) if src else None
            cur_src = src
            baseline = env = smooth = 0.0
            if not src:
                state['chan'][slot] = state['chan_hit'][slot] = 0.0  # audio_thread assume nesse frame
        if not proc:
            time.sleep(0.2)
            continue
        data = read_exact(proc.stdout, chunk_bytes)
        if data is None:
            if not running:
                break
            time.sleep(0.3)
            _kill(proc)
            proc = _spawn_parec(cur_src) if cur_src else None
            continue
        samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
        amp_raw = float(np.sqrt(np.mean(samples ** 2)))
        smooth = smooth * tuning.SMOOTHING + min(1.0, amp_raw * tuning.AMP_SCALE) * (1 - tuning.SMOOTHING)
        state['chan'][slot] = smooth
        baseline = baseline * 0.95 + amp_raw * 0.05
        env = 1.0 if amp_raw > baseline * tuning.KICK_THRESHOLD else env * tuning.KICK_DECAY
        state['chan_hit'][slot] = env
    if proc:
        _kill(proc)


def dominant_color(frame, w, h):
    """Cor mais frequente do frame — quantiza cada canal pra 32 niveis (5 bits) e conta
    qual combinacao aparece mais. Rapido: e so um unique/count num array de inteiros."""
    arr = frame.reshape(h, w, 3)
    if max(w, h) > 160:                   # moda de cor: 1 pixel em 4x4 da' a mesma resposta, 16x menos conta
        arr = arr[::4, ::4]
    quant = (arr >> 3).astype(np.uint32)  # 0..255 -> 0..31 por canal
    packed = (quant[..., 0] << 10) | (quant[..., 1] << 5) | quant[..., 2]
    top = int(np.argmax(np.bincount(packed.ravel(), minlength=1 << 15)))   # bincount: O(n), sem ordenar
    r = ((top >> 10) & 31) << 3
    g = ((top >> 5) & 31) << 3
    b = (top & 31) << 3
    return r / 255.0, g / 255.0, b / 255.0


def dominant_color_thread():
    # roda em thread separada, nao no loop de render: um frame 720p pode levar mais de
    # 100ms nesse calculo, o que travaria o fps se rodasse ali. cor dominante muda devagar
    # mesmo, nao precisa recalcular 30x/segundo — um sleep pequeno ja poupa CPU.
    while running:
        try:
            state['dominant'] = dominant_color(state.get('frame_comp', state['frame']), WIDTH, HEIGHT)
        except ValueError:
            pass  # frame ainda no tamanho antigo bem no instante de um resize/troca de fonte
        time.sleep(0.1)


# RASTREIO por IA (src/rastreio.py: rosto + olhos YuNet, corpo BlazePose, objetos NanoDet), uma thread por
# tipo, como o Assunto. So' roda pras fontes com um shader que le o uniform do tipo (atomos de mascara Rosto,
# Olhos, Corpo, Maos, Objeto; o preset Olhos le u_eyes): o loop GL poe track_want[(tipo, fonte base)] =
# (instante, frame). Resultado em track[(tipo, fonte base)] = {uniform: array float32 pronto pro glUniform*fv,
# 'on': 0..1} (on cai em ~0.5 s quando perde). Posicoes em uv 0..1 da FONTE, origem EM CIMA (o `st` dos atomos).
# Sem cv2/modelo = on fica 0 e a mascara fica vazia.
TRACK_SMOOTH = 0.5      # 0..1, quanto a posicao nova pesa por deteccao (menos = mais liso, mais atraso)
TRACK_U = {             # uniform -> (tipo, componentes); escalar = 1
    'u_rosto': ('rosto', 4), 'u_olhos': ('rosto', 4), 'u_rosto_on': ('rosto', 1),
    'u_eyes': ('rosto', 4), 'u_eyes_on': ('rosto', 1),          # preset Olhos (antigo): so' o maior rosto
    'u_corpo': ('corpo', 3), 'u_corpo_on': ('corpo', 1),
    'u_obj': ('obj', 4), 'u_obj_p': ('obj', 1), 'u_obj_on': ('obj', 1),
    'u_olho': ('olho', 4), 'u_olho_on': ('olho', 1)}           # CONTORNO dos olhos: vec4 = 2 pontos do contorno
track_want, track = {}, {}


def _track_pack(kind, r):
    """Saida do rastreio.* -> {uniform: float32 achatado} (arrays de tamanho fixo, vazio = zeros)."""
    import rastreio
    if kind == 'rosto':
        a = np.zeros((rastreio.MAX_FACES, 9), np.float32)
        if r:
            a[:len(r)] = r
        return {'u_rosto': a[:, :4].ravel(), 'u_olhos': a[:, 4:8].ravel(), 'u_eyes': a[0, 4:8].copy()}
    if kind == 'corpo':
        return {'u_corpo': (np.zeros((33, 3)) if r is None else r).astype(np.float32).ravel()}
    if kind == 'olho':                       # rosto i, olho e, ponto p -> u_olho[(i*2+e)*8 + p/2]
        a = np.zeros((rastreio.MAX_FACES, 2, rastreio.OLHO_PTS, 2), np.float32)
        if r:
            a[:len(r)] = r[:rastreio.MAX_FACES]
        return {'u_olho': a.ravel()}
    r = [o for o in r if o[5] != rastreio.PESSOA][:rastreio.MAX_OBJS]   # pessoa = Corpo/Assunto
    a = np.zeros((rastreio.MAX_OBJS, 5), np.float32)
    if r:
        a[:len(r)] = [o[:5] for o in r]
    return {'u_obj': a[:, :4].ravel(), 'u_obj_p': a[:, 4].copy()}


def _track_smooth(kind, prev, new):
    """Suaviza a deteccao nova com a anterior: cada linha casa com a mais perto (rosto/objeto mudam de ordem)."""
    out = {}
    for u, v in new.items():
        p = prev.get(u)
        if p is None or p.shape != v.shape or u == 'u_obj_p':
            out[u] = v
            continue
        if u == 'u_corpo':                       # cada ponto do corpo e' sempre o mesmo (indice fixo)
            out[u] = p + (v - p) * TRACK_SMOOTH
            continue
        n = 64 if u == 'u_olho' else 4             # olho: o bloco e' o rosto inteiro (2 olhos x 16 pontos)
        pv, nv = p.reshape(-1, n), v.reshape(-1, n).copy()
        for row in nv:
            if not row[:2].any():
                continue
            j = int(np.argmin(np.abs(pv[:, :2] - row[:2]).sum(1)))
            if pv[j, :2].any() and np.abs(pv[j, :2] - row[:2]).sum() < 0.2:
                row[:] = pv[j] + (row - pv[j]) * TRACK_SMOOTH
        out[u] = nv.ravel()
    return out


def track_thread(kind):
    try:
        import rastreio
        det = {'rosto': rastreio.Rosto, 'obj': rastreio.Objetos, 'olho': rastreio.Contorno,
               'corpo': lambda: rastreio.Corpo(objetos=rastreio.Objetos())}[kind]()
    except Exception as e:
        print(f'rastreio {kind}: desligado ->', e)
        return
    corpos = {}                                  # corpo: o rastreio guarda onde olhar POR fonte
    while running:
        now = time.time()
        want = {bk: f for (k, bk), (t, f) in list(track_want.items()) if k == kind and now - t < 1.0}
        for key in [key for key in track if key[0] == kind and key[1] not in want]:
            track.pop(key, None)
        if not want:
            time.sleep(0.2)
            continue
        for bk, f in want.items():
            if len(f) != FRAME_SIZE:
                continue
            rgb = np.asarray(f, np.uint8).reshape(HEIGHT, WIDTH, 3)
            if kind == 'corpo':
                det.roi = corpos.get(bk)
            try:
                r = det(rgb)
            except Exception as e:                   # quadro estranho (troca de tamanho no meio): tenta o proximo
                print(f'rastreio {kind}:', e)
                continue
            if kind == 'corpo':
                corpos[bk] = det.roi
            prev = track.get((kind, bk)) or {}
            hit = r is not None and len(r) > 0
            if hit:
                d = _track_smooth(kind, prev, _track_pack(kind, r)) if prev.get('on', 0) > 0 else _track_pack(kind, r)
                d['n'] = prev.get('n', 0) + (1 if prev.get('on', 0.0) < 0.3 else 0)   # EVENTO 'rosto.on': apareceu (Schmitt 0.3)
                d['on'] = 1.0
            else:                                    # perdeu: fica no ultimo lugar e some em ~0.5 s
                d = dict(prev) or _track_pack(kind, r)
                d['on'] = max(0.0, prev.get('on', 0.0) - 0.15)
            track[(kind, bk)] = d
        time.sleep(0.03)


def _track_root(key, frame, src_id, bindings, frames, depth=0):
    """(fonte base, frame) que o RASTREIO/ASSUNTO de uma caixa usa. Caixa que le OUTRA ('@id' = fim de uma caixa
    ou um modulo dela) nao tem frame proprio: segue a corrente ate' a fonte de verdade — sem isso a mascara de
    rastreio ficava vazia (e invertida = a imagem toda). frames = [(chave, a, frame)] da mistura."""
    bk = re.sub(r'#\d+$', '', key)
    if frame is not None or not bk.startswith('@') or depth > 8:
        return bk, frame
    i = bk[1:]
    k = next((ck for ck, rid in src_id.items() if rid == i), None) or \
        next((ck for ck, b in bindings.items() for s in (b.get('shaders') or ()) if s.get('id') == i), None)
    if not k:
        return bk, None
    f = next((x[2] for x in frames if x[0] == k), None)
    return _track_root(k, f, src_id, bindings, frames, depth + 1)


def _bind_track(u, bk, frame):
    """Shader da pilha/mascara que le o rastreio: pede a deteccao dessa fonte e sobe o ultimo resultado."""
    for name, (loc, kind, n) in u['track'].items():
        if frame is not None:
            track_want[(kind, bk)] = (time.time(), frame)
        d = track.get((kind, bk)) or {}
        if name.endswith('_on'):
            glUniform1f(loc, d.get('on', 0.0))
            continue
        v = d.get(name)
        if v is None:
            v = _track_pack(kind, [] if kind != 'corpo' else None)[name]
        if n == 4:
            glUniform4fv(loc, len(v) // 4, v)
        elif n == 3:
            glUniform3fv(loc, len(v) // 3, v)
        else:
            glUniform1fv(loc, len(v), v)


# ASSUNTO ("selecionar assunto" do Lightroom): mascara do objeto saliente (U^2-Net-p, cv2.dnn)
# numa thread, como os olhos. So' roda pras fontes com item da pilha em region assunto/fundo (ou
# com a previa da mascara aberta): o loop GL poe subject_want[fonte base] = (instante, frame).
# Resultado em subject_mask[fonte base] = uint8 SUBJECT_DET x SUBJECT_DET, origem em cima, 0..255
# = chance de ser assunto (quadrada: a uv estica de volta). Limiar/borda (BINDINGS[canal]['mask'])
# ficam no shader de mistura. Sem cv2/modelo = sem mascara: efeito no assunto nao aparece.
# WEBCAM VIRTUAL (tuning.VCAM, dash_data.vcam_cfg): o loop GL le o palco pronto 16:9 (PBO, assincrono) e
# deixa o ultimo quadro em vcam_q; esta thread (LONGA: o ffmpeg nasce dela, pdeathsig) escreve no
# plat.VCam. Sem o v4l2loopback/OBS: o erro vai pro dash (state['vcam']) e tenta de novo com espera crescente.
vcam_q = {'frame': None, 'ev': threading.Event()}


def vcam_thread():
    cam, key, wait, t_err = None, None, 1.0, 0.0
    while running:
        cfg = dash_data.vcam_cfg(getattr(tuning, 'VCAM', None))
        k = (cfg['w'], cfg['h'], cfg['fps']) if cfg['on'] else None
        if cam is not None and k != key:
            cam.close()
            cam, key = None, None
            state['vcam'] = {}
        if k is None:
            time.sleep(0.3)
            wait = 1.0
            continue
        if cam is None:
            if time.monotonic() - t_err < wait:
                time.sleep(0.2)
                continue
            try:
                cam, key = plat.VCam(*k), k
                state['vcam'] = {'dev': cam.dev}
                print('webcam virtual ->', cam.dev, f'{k[0]}x{k[1]}@{k[2]}')
            except (RuntimeError, OSError) as e:
                if (state.get('vcam') or {}).get('err') != str(e):
                    print(e)
                state['vcam'] = {'err': str(e)}
                t_err, wait = time.monotonic(), min(10.0, wait * 2)
                continue
        if not vcam_q['ev'].wait(0.5):
            continue
        vcam_q['ev'].clear()
        f = vcam_q['frame']
        if f is None or f.shape[:2] != (key[1], key[0]):
            continue
        try:
            cam.send(np.ascontiguousarray(f).tobytes())
            wait = 1.0
        except (RuntimeError, OSError, ValueError) as e:   # leitor/ffmpeg caiu: fecha e reabre
            print('webcam virtual ->', e)
            state['vcam'] = {'err': str(e)}
            cam.close()
            cam, key, t_err = None, None, time.monotonic()
    if cam is not None:
        cam.close()


SUBJECT_MODEL = os.path.join(_ROOT, 'models', 'u2netp.onnx')
SUBJECT_DET = 192       # lado da entrada da rede: 192 ~110 ms, 320 ~380 ms (12 nucleos)
SUBJECT_SMOOTH = 0.6    # 0..1, peso da mascara nova (menos = treme menos, mais atraso)
SUBJECT_TH, SUBJECT_SOFT = 0.5, 0.15   # padrao do limiar / meia-largura da borda (dash: ajustar mascara)
subject_want, subject_mask = {}, {}


def subject_thread():
    try:
        import cv2
        net = cv2.dnn.readNetFromONNX(SUBJECT_MODEL)
    except Exception as e:
        print('assunto: deteccao desligada ->', e)
        return
    while running:
        now = time.time()
        want = {k: f for k, (t, f) in list(subject_want.items()) if now - t < 1.0}
        for k in [k for k in subject_mask if k not in want]:
            subject_mask.pop(k, None)
        if not want:
            time.sleep(0.2)
            continue
        for k, f in want.items():
            if len(f) != FRAME_SIZE:
                continue
            # normalizacao do U^2-Net (ImageNet); std dos 3 canais ~igual -> 1 escala so'
            blob = cv2.dnn.blobFromImage(np.asarray(f, np.uint8).reshape(HEIGHT, WIDTH, 3), 1 / (255 * 0.226),
                                         (SUBJECT_DET, SUBJECT_DET), (123.7, 116.3, 103.5))
            net.setInput(blob)
            m = net.forward()[0, 0]
            prev = subject_mask.get(k)
            if prev is not None:
                m = prev / 255.0 + (m - prev / 255.0) * SUBJECT_SMOOTH
            subject_mask[k] = (np.clip(m, 0, 1) * 255).astype(np.uint8)
        time.sleep(0.01)


# MAPEAMENTO DAS LUZES pela camera (sem rider; dash > Luzes > mapear): luzes.scan acende canal a canal
# por Art-Net e compara fotos de uma fonte VIVA. Enquanto roda o telao fica preto (g_dim no loop GL) e o
# envio normal das luzes para. Resultado em state['light_scan']['result'] + a foto base em state['light_map'].
LIGHT_SCAN_W = 160     # largura da foto analisada (manchas de luz nao precisam de mais)


def light_scan_thread(req):
    key = req.get('src') or next((k for k in _ovl if _is_live(k)), '')
    host = str(req.get('host') or (getattr(tuning, 'LIGHTS', None) or {}).get('host') or '255.255.255.255')
    settle = min(2.0, max(0.05, float(req.get('settle', 0.25))))
    st = state['light_scan']
    tx = luzes.Sender()

    def cam():
        e = _ovl.get(key)
        return e['frame'] if e else state.get('frame')

    def grab():
        time.sleep(settle)               # o aparelho acender + a camera expor
        for _ in range(2):               # 2 frames NOVOS depois disso (o 1o pode ter comecado antes)
            f0, end = cam(), time.monotonic() + 1.0
            while cam() is f0 and time.monotonic() < end and running:
                time.sleep(0.005)
        f = cam()
        if f is None or len(f) != FRAME_SIZE:
            raise RuntimeError('a camera parou de mandar imagem')
        s_ = max(1, WIDTH // LIGHT_SCAN_W)
        return np.asarray(f, np.uint8).reshape(HEIGHT, WIDTH, 3)[::s_, ::s_]

    def prog(fr, txt):
        st.update(prog=round(fr, 3), txt=txt)
    try:
        if cam() is None:
            raise RuntimeError('nenhuma câmera no ar: ponha uma câmera na mesa')
        unis = [int(u) for u in (req.get('unis') or [0])][:8]
        res = luzes.scan(lambda u, d: tx.send({(host, u): d}), grab, unis=unis,
                         n=min(512, max(1, int(req.get('n', 128)))), progress=prog,
                         stop=lambda: bool(state.pop('light_scan_stop', False)) or not running)
        if res is None:
            st.update(run=0, txt='parado')
            return
        for f in res['fixtures']:
            if host != '255.255.255.255':
                f['host'] = host
        b = np.ascontiguousarray(res['base'])
        state['light_map'] = (b.tobytes(), b.shape[1], b.shape[0])
        st.update(run=0, prog=1.0, txt=f"{len(res['fixtures'])} aparelho(s)", result=res['fixtures'], src=key)
    except Exception as e:
        st.update(run=0, txt='erro', err=str(e))
        print('luzes: mapeamento ->', e)


def _subject_params(b):
    """(limiar - borda, limiar + borda) do smoothstep da mascara; b = BINDINGS[canal]."""
    mk = (b or {}).get('mask') or {}
    th, soft = float(mk.get('th', SUBJECT_TH)), max(0.01, float(mk.get('soft', SUBJECT_SOFT)))
    return th - soft, th + soft


def compile_shader(src, kind):
    s = glCreateShader(kind)
    glShaderSource(s, src)
    glCompileShader(s)
    if not glGetShaderiv(s, GL_COMPILE_STATUS):
        raise RuntimeError(glGetShaderInfoLog(s).decode())
    return s


def build_program(frag_src):
    prog = glCreateProgram()
    glAttachShader(prog, compile_shader(VERT_SRC, GL_VERTEX_SHADER))
    glAttachShader(prog, compile_shader(frag_src, GL_FRAGMENT_SHADER))
    glBindAttribLocation(prog, 0, 'a_pos')   # a_pos sempre no 0: _use_basic nao pergunta por frame
    glLinkProgram(prog)
    if not glGetProgramiv(prog, GL_LINK_STATUS):
        raise RuntimeError(glGetProgramInfoLog(prog).decode())
    return prog


def _use_basic(prog):
    """glUseProgram + liga o unico atributo (a_pos) ao vbo do triangulo cheio de tela — todo
    programa da simulacao de fumaca usa o mesmo VERT_SRC, entao a_pos cai sempre no location 0
    (mesma logica do use_program/use_trans_program, so' que sem uniforms de conteudo pra ler)."""
    glUseProgram(prog)
    glEnableVertexAttribArray(0)   # build_program fixa a_pos no 0
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, None)


def _locs(prog, *names):
    return {n: glGetUniformLocation(prog, n) for n in names}


_STATE_U = ('amp', 'bass', 'mid', 'treble', 'kick', 'build', 'bpm', 'beat', 'bar', 'phrase', 'key_hue', 'key_minor',
            'key_conf') + tuple(FREQ_BAND_UNIFORM.values())


def _prog_locs(prog, manifest):
    """Locations de um programa da pilha, perguntadas UMA vez (eram ~45 glGetUniformLocation por
    camada por frame). Uniform que o shader nao declara fica fora das listas (nem chama glUniform).
    Fixa tambem as unidades de textura (estado do programa: basta 1x)."""
    g = lambda n: glGetUniformLocation(prog, n)
    u = {k: g(n) for k, n in (('res', 'u_resolution'), ('time', 'u_time'), ('beats', 'u_beats'),
                              ('dominant', 'u_dominant'),
                              ('test', 'u_test'), ('dim', 'u_dim'))}
    u['state'] = [(l, k) for k in _STATE_U if (l := g('u_' + k)) >= 0]
    u['chan'] = [(l, k, i) for k in ('chan', 'chan_hit') for i in range(MAX_CHANNELS) if (l := g(f'u_{k}[{i}]')) >= 0]
    # potenciometros: u_fx_<nome> do manifest {nome: padrao} -> [(nome, loc, padrao)]
    u['fx'] = [(n, l, d) for n, d in manifest.items() if (l := g('u_fx_' + n)) >= 0]
    smoke, fumaca = g('u_texture_smoke'), g('u_texture_fumaca')
    u['sim'] = smoke >= 0 or fumaca >= 0     # so' quem le roda a sim de fluido/fumaca (main)
    # ENTRADAS do modulo (item com in: 'chain'): u_texture_0 = a corrente; u_texture_1/2 = outras raias
    # (item 'ins'); u_texture_src = a fonte crua do canal, sempre
    u['ins'] = [g(f'u_texture_{i + 1}') for i in range(len(INS_UNITS))]
    u['src'] = g('u_texture_src')
    u['subject'], u['subject_on'] = g('u_subject'), g('u_subject_on')   # atomo de mascara Assunto (U2-Net)
    for k in ('dt', 'seed', 'vista', 'fase', 'semear', 'agl'):         # ATOMO v2 (preludio): passo, semente, estado
        u[k] = g('u_' + k)
    u['ustate'] = g('u_state')
    u['volta'] = ()                                                     # layer_program poe o // volta: do arquivo
    u['anda'], u['anda_u'] = (), g('u_anda')                            # layer_program poe o // anda: do arquivo
    u['estado'] = None                                                  # layer_program poe o // estado: do arquivo
    u['track'] = {}                                                     # RASTREIO (rosto/corpo/objeto): so' quem le
    for n, (k, c) in TRACK_U.items():
        l = g(n) if g(n) >= 0 else g(n + '[0]')
        if l >= 0:
            u['track'][n] = (l, k, c)
    glUseProgram(prog)
    for l, unit in ((g('u_texture_0'), 0), (smoke, 3), (fumaca, 4), (u['src'], SRC_UNIT), (u['subject'], SUBJ_UNIT), (u['ustate'], STATE_UNIT),
                    *zip(u['ins'], INS_UNITS)):
        if l >= 0:
            glUniform1i(l, unit)
    return u


def build_sim_programs():
    """Compila os 7 programas da simulacao de fumaca (ver SIM_*_SRC) e fixa o mapeamento de
    texture units de cada um (glUniform1i so precisa ser setado 1x por programa). Chamada no
    arranque E toda vez que a janela reabre (contexto GL novo invalida os programas velhos —
    mesma razao que o 'program' do preset e' reconstruido em open_window/main())."""
    p = build_program(SIM_ADVECT_VEL_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_dt', 'u_vel', 'u_density', 'u_texture_0', 'u_texture_prev')
    glUniform1i(u['u_vel'], 0); glUniform1i(u['u_density'], 1)
    glUniform1i(u['u_texture_0'], 2); glUniform1i(u['u_texture_prev'], 3)
    adv = (p, u)

    p = build_program(SIM_VORTICITY_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_vel')
    glUniform1i(u['u_vel'], 0)
    vort = (p, u)

    p = build_program(SIM_CONFINEMENT_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_dt', 'u_vel', 'u_vorticity')
    glUniform1i(u['u_vel'], 0); glUniform1i(u['u_vorticity'], 1)
    conf = (p, u)

    p = build_program(SIM_DIVERGENCE_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_vel')
    glUniform1i(u['u_vel'], 0)
    div = (p, u)

    p = build_program(SIM_PRESSURE_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_pressure', 'u_divergence')
    glUniform1i(u['u_pressure'], 0); glUniform1i(u['u_divergence'], 1)
    pres = (p, u)

    p = build_program(SIM_PROJECT_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_vel', 'u_pressure')
    glUniform1i(u['u_vel'], 0); glUniform1i(u['u_pressure'], 1)
    proj = (p, u)

    p = build_program(SIM_ADVECT_DENS_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_dt', 'u_vel', 'u_density', 'u_texture_0', 'u_texture_prev')
    glUniform1i(u['u_vel'], 0); glUniform1i(u['u_density'], 1)
    glUniform1i(u['u_texture_0'], 2); glUniform1i(u['u_texture_prev'], 3)
    dens = (p, u)

    return {'adv': adv, 'vort': vort, 'conf': conf, 'div': div, 'pres': pres, 'proj': proj, 'dens': dens}


# TELA COM FORMA LIVRE (dash_data.screen_axes): o painel (l = u, v 0..1, origem em cima) esta' aceso
# dentro do retangulo e, se a tela tem poligono (n >= 3 pontos, linha `row` de u_poly; _poly_tex),
# dentro dele (par-impar). Entra no LAYER_BLEND_SRC.
POLY_GLSL = """
uniform sampler2D u_poly;
vec2 polyPt(float row, int j) {
    vec4 t = texture2D(u_poly, vec2((float(j) + 0.5) / %(W)d.0, (row + 0.5) / %(H)d.0));
    return vec2(dot(t.rg, vec2(65280.0, 255.0)), dot(t.ba, vec2(65280.0, 255.0))) / 65535.0;
}
bool inShape(float row, float n, vec2 l) {
    if (any(lessThan(l, vec2(0.0))) || any(greaterThan(l, vec2(1.0)))) return false;
    if (n < 3.0) return true;
    bool ins = false;
    vec2 b = polyPt(row, int(n) - 1);
    for (int j = 0; j < %(W)d; j++) {
        if (float(j) >= n) break;
        vec2 a = polyPt(row, j);
        if ((a.y > l.y) != (b.y > l.y) && l.x < (b.x - a.x) * (l.y - a.y) / (b.y - a.y) + a.x) ins = !ins;
        b = a;
    }
    return ins;
}
""" % {'W': POLY_TEX_W, 'H': MAX_SCREENS}


# --- MISTURA DAS CAMADAS DE SHADER (ver layer_program no main): cada camada e' desenhada numa
# textura propria e misturada com o acumulado (base) aqui, com opacidade u_a e modo u_mode —
# indice de dash_server.LAYER_BLENDS: 0 normal, 1 soma, 2 tela, 3 multiplicar, 4 clarear.
# Modo 0 com a=1 = copia simples de u_layer (blit final na tela; com u_flip, a fonte crua).
# u_rect/u_clip/u_sa/u_sb: so' a entrada da FONTE na saida usa (objeto no canvas, recortado nas
# telas, _blend_scr); o resto passa FULL_UV e u_nscr = 0.
LAYER_BLEND_SRC = """
#ifdef GL_ES
precision mediump float;
#endif
uniform vec2 u_res;
uniform sampler2D u_base;
uniform sampler2D u_layer;
uniform float u_a;
uniform int u_mode;
uniform int u_flip;   // 1 = u_layer e' a fonte CRUA (textura topo->baixo, como os presets leem)
uniform sampler2D u_mask;   // alpha da fonte (imagem com transparencia), topo->baixo como a crua
uniform int u_use_mask;     // 1 = alpha da fonte; 2 = so' no ASSUNTO, 3 = so' no FUNDO (u_mask = subject_mask)
uniform vec2 u_mth;         // assunto: smoothstep(x, y) da mascara (limiar -/+ borda)
uniform vec4 u_rect;   // onde u_layer entra na tela (uv da janela, origem embaixo): x, y, w, h
uniform vec4 u_clip;   // o CANVAS na janela: fora dele a camada nao aparece (barras ficam na base)
uniform int u_nscr;    // telas do palco: com telas, a camada so' aparece DENTRO delas (forma livre)
uniform vec4 u_sa[16];
uniform vec4 u_sb[16];
uniform vec2 u_lv;     // AUTO-NIVEL da fonte crua (u_flip = 1): l * ganho + deslocamento (padrao 1, 0)
uniform float u_dither;   // 1 = u_layer e' 16F (a camada da peca): ruido triangular de +-1 nivel ao cair pra 8 bits (sem degrau)
uniform int u_pre;     // 1 = u_layer e' PRE-MULTIPLICADA (staging/saida, cobertura no alfa): desfaz antes de misturar
uniform int u_aout;    // alfa escrito: 0 = opaco; 1 = cobertura somada (dentro de um staging, base PRE-multiplicada); 2 = copia (cor, alfa);
                       // 3 = POR CIMA com alfa DIRETO (quem DESENHA, na corrente: o fio leva a transparencia, ATOMO §1);
                       // 4 = copia PRE-multiplicada (cor x alfa, alfa); 5 = TROCA (FILTRO na corrente: a saida dele substitui a entrada)
uniform int u_snap;    // 1 = FIM de fileira (u_layer linear): cor no texel mais perto (= NEAREST, como a lt['src']), alfa linear (= a mascara de antes)
uniform vec2 u_lsize;  // tamanho de u_layer (u_snap)
float dh(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
""" + POLY_GLSL + """
void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec2 lu = (uv - u_rect.xy) / u_rect.zw;
    float a = u_a;
    if (any(lessThan(lu, vec2(0.0))) || any(greaterThan(lu, vec2(1.0))) ||
        any(lessThan(uv, u_clip.xy)) || any(greaterThan(uv, u_clip.xy + u_clip.zw))) a = 0.0;
    if (u_nscr > 0) {
        vec2 cu = (uv - u_clip.xy) / u_clip.zw;
        vec2 c = vec2(cu.x, 1.0 - cu.y);   // no canvas, origem em cima
        float in_ = 0.0;
        for (int i = 0; i < 16; i++) {
            if (i >= u_nscr) break;
            vec4 sa = u_sa[i], sb = u_sb[i];
            vec2 d = c - sa.xy;
            if (inShape(float(i), sb.z, vec2(dot(sa.zw, d), dot(sb.xy, d)))) in_ = 1.0;
        }
        a *= in_;
    }
    if (u_use_mask == 1) a *= texture2D(u_mask, vec2(lu.x, 1.0 - lu.y)).r;
    else if (u_use_mask >= 2) {
        float s = smoothstep(u_mth.x, u_mth.y, texture2D(u_mask, vec2(lu.x, 1.0 - lu.y)).r);
        a *= u_use_mask == 2 ? s : 1.0 - s;
    }
    vec4 bt = texture2D(u_base, uv);
    vec3 b = bt.rgb;
    vec2 lc = u_flip == 1 ? vec2(lu.x, 1.0 - lu.y) : lu;
    vec4 lt = texture2D(u_layer, lc);
    if (u_snap == 1) lt.rgb = texture2D(u_layer, (floor(lc * u_lsize) + 0.5) / u_lsize).rgb;
    vec3 l = lt.rgb;
    if (u_pre == 1) l = lt.a > 0.0 ? lt.rgb / lt.a : vec3(0.0);
    if (u_flip == 1) l = clamp(l * u_lv.x + u_lv.y, 0.0, 1.0);
    float ka = a;   // o "quanto" (opacidade x mascaras) sem a cobertura da camada: a TROCA usa os dois separados
    if (u_flip == 0 || u_aout >= 2) a *= lt.a;   // peca que desenha so' uma parte (alfa = cobertura): o resto deixa passar o de baixo
    vec3 m = l;
    if (u_mode == 1) m = min(b + l, 1.0);
    else if (u_mode == 2) m = 1.0 - (1.0 - b) * (1.0 - l);
    else if (u_mode == 3) m = b * l;
    else if (u_mode == 4) m = max(b, l);
    vec3 o = mix(b, m, a);
    float oa = u_aout == 1 ? mix(bt.a, 1.0, a) : 1.0;
    if (u_aout == 3) {   // POR CIMA (alfa direto): o modo so' vale onde ha' base (W3C compositing); base opaca = o mix de sempre
        oa = a + bt.a * (1.0 - a);
        o = oa > 0.0 ? (mix(l, m, bt.a) * a + b * bt.a * (1.0 - a)) / oa : vec3(0.0);
    } else if (u_aout == 5) {   // TROCA (o "blend with original" do After Effects), em pre-multiplicado: o filtro devolve o alfa
        oa = mix(bt.a, lt.a, ka);   // que leu (ou o move, se e' de espaco) e esse alfa vale; base opaca = o mix de sempre
        o = oa > 0.0 ? mix(b * bt.a, mix(l, m, bt.a) * lt.a, ka) / oa : vec3(0.0);
    }
    if (u_dither > 0.5) o += (dh(gl_FragCoord.xy) + dh(gl_FragCoord.yx + 71.3) - 1.0) / 255.0;
    if (u_aout == 2) gl_FragColor = vec4(l, a);
    else if (u_aout == 4) gl_FragColor = vec4(l * a, a);
    else gl_FragColor = vec4(o, oa);
}
"""
LAYER_BLEND_UNIT_BASE, LAYER_BLEND_UNIT_LAYER, LAYER_BLEND_UNIT_MASK = 5, 6, 7   # fora das do preset (0..4)

# EM CIMA (historico/PLANO_CONVERSA.md §2): o atomo solto EM CIMA de outro age so' na MARCA dele = o que ele fez. Tudo em orientacao
# GL (como lt['layer'] e lt['src']), alfa DIRETO. op 0 = MARCA de um FILTRO: a saida dele onde ela difere da entrada (quem
# desenha ja' tem a marca no alfa); op 1 = DENTRO (quem desenha em cima: alpha lock, a cobertura nao cresce); op 2 = TROCA
# com opacidade (cor, espaco, memoria: a saida do de cima vale u_a). Junta de volta POR CIMA da entrada (u_aout 3).
STACK_SRC = """
#ifdef GL_ES
precision mediump float;
#endif
uniform vec2 u_res;
uniform sampler2D u_in;    // op 0: a ENTRADA do de baixo
uniform sampler2D u_lay;   // a marca (op 0: a saida do de baixo)
uniform sampler2D u_top;   // a saida do de cima
uniform int u_op;
uniform float u_a;
uniform vec2 u_mk;         // dash_data.MARCA_LO, MARCA_HI
void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    vec4 L = texture2D(u_lay, uv);
    if (u_op == 0) {
        vec4 I = texture2D(u_in, uv);
        vec4 d = abs(vec4(L.rgb * L.a, L.a) - vec4(I.rgb * I.a, I.a));
        gl_FragColor = vec4(L.rgb, L.a * smoothstep(u_mk.x, u_mk.y, max(max(d.r, d.g), max(d.b, d.a))));
        return;
    }
    vec4 T = texture2D(u_top, uv);
    if (u_op == 3) {   // CORRENTE (2026-11-16): quem desenha cria a marca NOVA = o desenho dele, dentro da marca de baixo
        gl_FragColor = vec4(T.rgb, clamp(T.a * L.a * u_a, 0.0, 1.0));
        return;
    }
    if (u_op == 1) {
        gl_FragColor = vec4(mix(L.rgb, T.rgb, clamp(T.a * u_a, 0.0, 1.0)), L.a);
        return;
    }
    float oa = mix(L.a, T.a, u_a);
    vec3 c = L.rgb * L.a * (1.0 - u_a) + T.rgb * T.a * u_a;
    gl_FragColor = vec4(oa > 0.0 ? c / oa : vec3(0.0), oa);
}
"""
STACK_UNITS = (5, 6, 7)   # u_in, u_lay, u_top (programa proprio: as mesmas do blend, religadas a cada uso)


def build_stack_program():
    p = build_program(STACK_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_in', 'u_lay', 'u_top', 'u_op', 'u_a', 'u_mk')
    for n, unit in zip(('u_in', 'u_lay', 'u_top'), STACK_UNITS):
        glUniform1i(u[n], unit)
    glUniform2f(u['u_mk'], dash_data.MARCA_LO, dash_data.MARCA_HI)
    return p, u
POLY_UNIT = 8   # u_poly (_poly_tex) do LAYER_BLEND_SRC
FULL_UV = (0.0, 0.0, 1.0, 1.0)


def build_layer_blend_program():
    p = build_program(LAYER_BLEND_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_base', 'u_layer', 'u_a', 'u_mode', 'u_flip', 'u_mask', 'u_use_mask', 'u_mth', 'u_rect', 'u_clip', 'u_nscr', 'u_sa', 'u_sb', 'u_poly', 'u_lv', 'u_dither', 'u_pre', 'u_aout', 'u_snap', 'u_lsize')
    glUniform2f(u['u_lv'], 1.0, 0.0)
    glUniform1i(u['u_base'], LAYER_BLEND_UNIT_BASE)
    glUniform1i(u['u_poly'], POLY_UNIT)
    glUniform1i(u['u_layer'], LAYER_BLEND_UNIT_LAYER)
    glUniform1i(u['u_mask'], LAYER_BLEND_UNIT_MASK)
    glUniform1i(u['u_use_mask'], 0)
    glUniform4f(u['u_rect'], *FULL_UV)
    glUniform4f(u['u_clip'], *FULL_UV)
    glUniform1i(u['u_nscr'], 0)
    return p, u


# --- PIXEL MAP / OUTPUT MAP (ultimo passe, so' com telao: _out_blocks): a janela E' o raster da
# processadora (u_box: o raster u_rast encaixado na janela; janela = raster -> 1:1); cada pixel dentro de um bloco (u_ba: ox, oy, fw, fh em px, origem em cima) vira o (u, v)
# do painel (girado u_bc.z quartos de volta: gabinete deitado), cai fora se sai do poligono (inShape) e
# busca a cor no CANVAS do palco em o + u*ex + v*ey (u_bb, u_bc.xy). Fora dos blocos = preto.
OUTPUT_MAP_SRC = """
#ifdef GL_ES
precision mediump float;
#endif
uniform vec2 u_res;
uniform vec4 u_box;
uniform vec2 u_rast;
uniform sampler2D u_canvas;
uniform int u_nblk;
uniform vec4 u_ba[16];
uniform vec4 u_bb[16];
uniform vec4 u_bc[16];
uniform float u_test, u_ident, u_time;   // PADRAO DE TESTE POR BLOCO (revisao geral P2) | o bloco que PISCA (identificar) | relogio
""" + POLY_GLSL + """
float bar_(vec2 p, vec2 a, vec2 b, float t) { vec2 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0); return step(length(pa - ba * h), t); }
float bit_(float c, float s) { return mod(floor(c / pow(2.0, s)), 2.0); }
float glyph(vec2 p, float n) {   // um algarismo em 7 SEGMENTOS; p 0..1 na caixa dele (y pra baixo)
    if (any(lessThan(p, vec2(0.0))) || any(greaterThan(p, vec2(1.0)))) return 0.0;
    float c = n < 0.5 ? 63.0 : n < 1.5 ? 6.0 : n < 2.5 ? 91.0 : n < 3.5 ? 79.0 : n < 4.5 ? 102.0 : n < 5.5 ? 109.0 : n < 6.5 ? 125.0 : n < 7.5 ? 7.0 : n < 8.5 ? 127.0 : 111.0;
    vec2 A = vec2(0.2, 0.1), B = vec2(0.8, 0.1), C = vec2(0.8, 0.5), D = vec2(0.8, 0.9), E = vec2(0.2, 0.9), F = vec2(0.2, 0.5);
    float t = 0.09, r = 0.0;
    r = max(r, bit_(c, 0.0) * bar_(p, A, B, t)); r = max(r, bit_(c, 1.0) * bar_(p, B, C, t)); r = max(r, bit_(c, 2.0) * bar_(p, C, D, t));
    r = max(r, bit_(c, 3.0) * bar_(p, E, D, t)); r = max(r, bit_(c, 4.0) * bar_(p, F, E, t)); r = max(r, bit_(c, 5.0) * bar_(p, A, F, t));
    r = max(r, bit_(c, 6.0) * bar_(p, F, C, t));
    return r;
}
vec3 hue_(float h) { return clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); }
vec3 testCard(float i, vec2 l, vec2 sz) {   // o bloco i: fundo na cor dele, grade 8x8, as 2 diagonais, a diagonal que ANDA, o NUMERO e a borda de 1 px
    vec2 px = l * sz;
    vec3 col = hue_(i / 7.0) * 0.28;
    vec2 g = abs(fract(l * 8.0 + 0.5) - 0.5) * sz / 8.0;
    if (min(g.x, g.y) < 0.5) col = vec3(0.35);
    float m = min(sz.x, sz.y), d1 = abs(l.x - l.y) * m, d2 = abs(l.x + l.y - 1.0) * m;
    if (min(d1, d2) < 0.7) col = vec3(0.55);
    if (fract(l.x + l.y - u_time * 0.25) < 0.012) col = vec3(1.0, 0.62, 0.32);   // parada = quadro travado (Test Card do Resolume)
    float n = i + 1.0, gh = 0.32 * m, gw = gh * 0.6;
    vec2 c0 = sz * 0.5;
    float dig = n < 9.5 ? glyph((px - c0 + vec2(gw * 0.5, gh * 0.5)) / vec2(gw, gh), n)
        : max(glyph((px - c0 + vec2(gw * 1.05, gh * 0.5)) / vec2(gw, gh), floor(n / 10.0)), glyph((px - c0 + vec2(-0.05 * gw, gh * 0.5)) / vec2(gw, gh), mod(n, 10.0)));
    if (dig > 0.5) col = vec3(1.0);
    if (min(min(px.x, px.y), min(sz.x - px.x, sz.y - px.y)) < 1.0) col = vec3(1.0);   // a BORDA: o limite exato do bloco (pixel deslocado aparece)
    return col;
}
void main() {
    vec2 r = (gl_FragCoord.xy / u_res - u_box.xy) / u_box.zw;
    vec2 p = vec2(r.x, 1.0 - r.y) * u_rast;   // px do raster, origem em cima
    vec3 col = vec3(0.0);
    for (int i = 0; i < 16; i++) {
        if (i >= u_nblk) break;
        vec4 a = u_ba[i], b = u_bb[i], c = u_bc[i];
        if (a.z <= 0.0) continue;
        vec2 l = (p - a.xy) / a.zw;
        if (any(lessThan(l, vec2(0.0))) || any(greaterThan(l, vec2(1.0)))) continue;
        if (u_test > 0.5) {
            col = testCard(float(i), l, a.zw);
        } else {
        vec2 uv = l;
        if (c.z > 2.5) uv = vec2(1.0 - l.y, l.x);
        else if (c.z > 1.5) uv = 1.0 - l;
        else if (c.z > 0.5) uv = vec2(l.y, 1.0 - l.x);
        if (!inShape(float(i), c.w, uv)) continue;
        vec2 q = b.xy + uv.x * b.zw + uv.y * c.xy;
        col = texture2D(u_canvas, vec2(q.x, 1.0 - q.y)).rgb;
        }
        if (abs(u_ident - float(i)) < 0.5 && fract(u_time * 2.0) < 0.5) col = mix(col, vec3(1.0), 0.85);   // IDENTIFICAR: o bloco pisca
    }
    gl_FragColor = vec4(col, 1.0);
}
"""
OUTPUT_MAP_UNIT = 9   # u_canvas (a textura `canvas` dos layer targets)
INS_UNITS, SRC_UNIT = (10, 11), 12   # u_texture_1/2 (outras raias) e u_texture_src (fonte crua) dos modulos
SUBJ_UNIT = 13   # u_subject: mascara do ASSUNTO da fonte (atomo de mascara Assunto, dash v5)
STATE_UNIT = 14  # u_state: o ESTADO do atomo (ATOMO v2 §6: buffer duplo 16F proprio, o passo anterior)
STATE_MAX_STEPS = 2   # passo fixo: no maximo 2x os passos de 1/60 s num quadro (queda de fps nao espirala)


# ANTI-ESTROBO (Limiter.suave > 0; fase 0B 2026-12-03): filtro NO TEMPO na mistura — saida = mix(anterior, novo, k).
# O flash vira um pulso lento e o nivel medio FICA (antes o master ia a 0,35 e a saida inteira escurecia).
ANTIFLASH_SRC = """
#ifdef GL_ES
precision highp float;
#endif
uniform sampler2D u_prev;
uniform sampler2D u_cur;
uniform vec2 u_res;
uniform float u_k;
void main() {
    vec2 uv = gl_FragCoord.xy / u_res;
    gl_FragColor = vec4(mix(texture2D(u_prev, uv).rgb, texture2D(u_cur, uv).rgb, u_k), 1.0);
}
"""


def build_antiflash_program():
    p = build_program(ANTIFLASH_SRC)
    _use_basic(p)
    u = _locs(p, 'u_prev', 'u_cur', 'u_res', 'u_k')
    glUniform1i(u['u_prev'], LAYER_BLEND_UNIT_BASE)
    glUniform1i(u['u_cur'], LAYER_BLEND_UNIT_LAYER)
    return p, u


def build_output_map_program():
    p = build_program(OUTPUT_MAP_SRC)
    _use_basic(p)
    u = _locs(p, 'u_res', 'u_box', 'u_rast', 'u_canvas', 'u_nblk', 'u_ba', 'u_bb', 'u_bc', 'u_poly', 'u_test', 'u_ident', 'u_time')
    glUniform1i(u['u_canvas'], OUTPUT_MAP_UNIT)
    glUniform1i(u['u_poly'], POLY_UNIT)
    return p, u


def make_layer_targets(w, h):
    """1 FBO + 11 texturas do tamanho da MISTURA (a janela; com telao, o canvas do palco): out[0]/out[1]
    (a saida acumulada, ping-pong), src[0]/src[1] (o resultado da fonte da vez, ping-pong), layer (o
    shader da vez), canvas (a imagem final do palco antes do OUTPUT_MAP; linear: o bloco reamostra) e
    old[0]/old[1] (a mistura da cena que SAI, desenhada viva durante a transicao) e cue[0]/cue[1] (a
    PROXIMA cena, so' quando a previa dela e' pedida). Recriado quando o
    tamanho muda (main)."""
    texs = glGenTextures(14)
    for t in texs:
        glBindTexture(GL_TEXTURE_2D, t)
        filt = GL_LINEAR if t in (texs[7], texs[11]) else GL_NEAREST
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filt)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filt)
        if t in (texs[2], texs[3], texs[11]):   # a CORRENTE (src, chain) e' RGBA: o fio leva a transparencia (ATOMO §1)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)
        elif t in (texs[4], texs[12], texs[13]):   # 'layer' = saida da peca: ALFA = cobertura (ATOMO: traco/gerador) e 16F (ATOMO v2:
            # a vista de um estado, um degrade do Ruido, nao viram degrau antes do blend — que cai pra 8 bits com dither)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA16F, w, h, 0, GL_RGBA, GL_FLOAT, None)
        else:
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, w, h, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
    return {'size': (w, h), 'fbo': glGenFramebuffers(1), 'out': [texs[0], texs[1]],
            'src': [texs[2], texs[3]], 'layer': texs[4], 'old': [texs[5], texs[8]], 'cue': [texs[9], texs[10]],
            'mask': texs[6],   # alpha da fonte da vez (WIDTH x HEIGHT, re-upado quando ela tem)
            'canvas': texs[7],
            'chain': texs[11],   # a CORRENTE virada topo->baixo (como os presets leem u_texture_0)
            'layer2': texs[12],  # par da 'layer' pros atomos EM CIMA (_post_items): a MARCA vai e volta entre as duas
            'layer3': texs[13]}  # a saida do atomo EM CIMA (antes de juntar na marca: STACK_SRC)


def build_fumaca_program():
    """Programa da FUMAÇA procedural (ver SMOKE_SRC) — 1 programa so', sem sub-passes."""
    p = build_program(SMOKE_SRC)
    _use_basic(p)
    u = _locs(p, 'u_resolution', 'u_time', 'u_texture_0', 'u_texture_prev', 'u_smoke_prev')
    glUniform1i(u['u_texture_0'], 0)
    glUniform1i(u['u_texture_prev'], 1)
    glUniform1i(u['u_smoke_prev'], 2)
    return p, u


def main():
    global running, WIDTH, HEIGHT, WIN_W, WIN_H, FIT_W, FIT_H, CMP_W, CMP_H, FRAME_SIZE, SIM_W, SIM_H

    def handle_sigterm(signum, frame):
        # SIGTERM (ex. o watch_synth.sh reiniciando o processo) nao roda blocos "finally"
        # do Python — sem isso, o audio_thread morre no meio da tela alternada e o
        # terminal fica travado nela. So sinaliza; quem limpa e o "while running" de cada
        # thread, no fluxo normal de saida.
        global running
        running = False

    signal.signal(signal.SIGTERM, handle_sigterm)

    parser = argparse.ArgumentParser()
    parser.add_argument('--screen', action='store_true', help='captura a tela em vez da webcam')
    parser.add_argument('--fullscreen', action='store_true', help='janela sem borda, tamanho da tela')
    parser.add_argument('--monitor', metavar='NOME', nargs='?', const='',
                         help='sem borda, fixa num monitor especifico (ex. HDMI-1); implica --fullscreen. '
                              'Sem valor = auto-detecta o monitor secundario')
    parser.add_argument('--source', metavar='NOME', nargs='?', const='',
                         help='no modo --screen, qual monitor capturar (ex. eDP-1) em vez da tela toda. '
                              'Sem valor = auto-detecta o monitor secundario')
    parser.add_argument('--window', metavar='TITULO', nargs='?', const='',
                         help='no modo --screen, captura so uma janela em vez da tela toda. '
                              'Sem valor = clica na janela pra escolher; com titulo, acha por substring (wmctrl)')
    parser.add_argument('--region', action='store_true',
                         help='no modo --screen, arrasta um retangulo pra recortar a regiao exata (mais preciso '
                              'que --window/--source)')
    parser.add_argument('--audio', metavar='SOURCE',
                         help='source de audio do PulseAudio/PipeWire (ver "pactl list short sources"). '
                              'Default = monitor da saida padrao (o som geral do sistema)')
    parser.add_argument('--device', metavar='PATH', default=None,
                         help='no modo webcam (sem --screen), qual device v4l2 usar. Default /dev/video0. '
                              'Use uma camera virtual (ex. v4l2loopback + OBS Virtual Camera) pra capturar '
                              'uma janela em fps cheio em vez de --window')
    args = parser.parse_args()
    for _pid in plat.reap_orphans():   # ffmpeg de um prisma que morreu sem fechar: solta a camera
        print('ffmpeg orfao encerrado:', _pid)
    mode = 'screen' if args.screen else 'webcam'
    if plat.IS_WIN and (args.region or args.window is not None):
        raise SystemExit('--region/--window ainda so no Linux; use --source NOME (DISPLAY1...) ou a mesa do dash')

    screen_size = get_screen_size() if args.fullscreen else None

    capture_region = None
    if mode == 'screen':
        if args.region:
            capture_region = pick_region()
            if capture_region is None:
                return
        elif args.window is not None:
            capture_region = pick_window(args.window if args.window != '' else None)
        elif args.source is not None:
            capture_region = pick_monitor(args.source if args.source != '' else None)
        else:
            sw, sh = screen_size or get_screen_size()
            capture_region = {'name': 'tela toda', 'w': sw, 'h': sh, 'x': 0, 'y': 0}
        if 'id' in capture_region:
            # captura via composite: tamanho tem que bater exato com o que o "import" devolve,
            # sem downscale (ele nao redimensiona) nem clamp de tela (nao usa x,y)
            WIDTH, HEIGHT = capture_region['w'], capture_region['h']
            print(f"fonte: {capture_region['name']} (janela {capture_region['id']}, "
                  f"{WIDTH}x{HEIGHT}, segue mesmo coberta)")
        else:
            capture_region = clamp_region(capture_region)
            WIDTH, HEIGHT = fit(capture_region['w'], capture_region['h'])
            print(f"fonte: {capture_region['name']} "
                  f"({capture_region['w']}x{capture_region['h']}+{capture_region['x']}+{capture_region['y']})")
    elif args.device and not plat.IS_WIN and not plat.cam_modes(args.device):
        # camera virtual (v4l2loopback/OBS, sem MJPEG) pode estar numa resolucao diferente do default —
        # pergunta pro device em vez de chutar
        out = subprocess.check_output(['v4l2-ctl', '--device=' + args.device, '--get-fmt-video']).decode()
        w, h = re.search(r'Width/Height\s*:\s*(\d+)/(\d+)', out).groups()
        WIDTH, HEIGHT = int(w), int(h)
        print(f"fonte: {args.device} ({WIDTH}x{HEIGHT})")
    FRAME_SIZE = WIDTH * HEIGHT * 3
    SIM_W, SIM_H = max(64, WIDTH // 4), max(48, HEIGHT // 4)
    state['frame'] = np.zeros(FRAME_SIZE, dtype=np.uint8)

    # config inicial da saida a partir dos argumentos de linha de comando — mesma forma que
    # set_output()/o dash usam pra pedir uma troca ao vivo (ver resolve_output/open_window)
    out_cfg = {'monitor': '', 'fullscreen': False, 'w': WIDTH, 'h': HEIGHT}
    if args.monitor is not None:
        mon = pick_monitor(args.monitor if args.monitor != '' else None, virtual=True)
        out_cfg = {'monitor': mon['name'], 'fullscreen': True, 'w': mon['w'], 'h': mon['h']}
    elif args.fullscreen:
        out_cfg = {'monitor': '', 'fullscreen': True, 'w': 0, 'h': 0}
    elif getattr(tuning, 'SAIDA', None):   # sem pedido na linha de comando: como estava ao fechar
        try:
            ligados = [m['name'] for m in get_monitors()]
        except Exception:
            ligados = []
        volta = dash_data.saida_ao_abrir(tuning.SAIDA, ligados)
        out_cfg = volta or out_cfg
        if not volta:
            print('saida: o monitor guardado nao esta ligado, abrindo numa janela:', tuning.SAIDA)

    pygame.display.init()   # so' a janela: o pygame.init() abre tambem uma saida de som que ninguem usa, e com a placa presa por outra sessao o pygame.quit() nunca voltava (A10)
    (WIN_W, WIN_H, out_pos, out_mode, vbo, tex, tex_prev,
     sim_vel, sim_density, sim_pressure, sim_vort, sim_div, sim_fbo, fumaca_tex) = open_window(out_cfg)
    state['output_req'] = dict(out_cfg)  # o que o dash pode reescrever; comeca igual ao que abriu

    # detalhes da SAIDA pro dashboard (onde/tamanho a imagem sintetizada aparece)
    try:
        monitors = get_monitors()
    except Exception:
        monitors = []
    state['output'] = {
        'content_w': WIDTH, 'content_h': HEIGHT,   # resolucao do render (textura)
        'window_w': WIN_W, 'window_h': WIN_H,      # resolucao da janela de saida
        'mode': out_mode, 'pos': list(out_pos),
        'monitor': out_cfg['monitor'], 'fullscreen': out_cfg['fullscreen'],
        'fps_target': int(getattr(tuning, 'OUTPUT_FPS', 60) or 60), 'fps': 0.0,
        'shader': os.path.basename(FRAG_PATH), 'shader_status': 'ok',
        'monitors': monitors,
    }

    # SAIDA = fontes marcadas (OVERLAYS) + a pilha de shaders de cada uma (BINDINGS) — gravadas
    # pelo dash (aba Visuals > Sets); depois o dash e' quem mexe no vivo
    if 'overlays' not in state:
        state['overlays'] = dash_server._norm_overlays(getattr(tuning, 'OVERLAYS', []))
    if 'bindings' not in state:
        state['bindings'] = dash_server._norm_bindings(getattr(tuning, 'BINDINGS', {}))
    for i, x in enumerate((list(getattr(tuning, 'MACROS', None) or []) + [0.0] * 4)[:4]):   # faders M1..M4
        state[f'm{i + 1}'] = float(x)

    uniforms = {}
    sim_want = [False]   # algum shader no ar le u_texture_smoke/_fumaca (frame anterior) -> roda a sim

    def use_program(h):
        """h = prog_cache[...]: liga o programa e aponta `uniforms` pras locations dele (_prog_locs)."""
        _use_basic(h[1])
        uniforms.clear()
        uniforms.update(h[4])
        if h[4]['sim']:
            sim_want[0] = True

    # cache de programa por arquivo de shader: compila 1x, voltar num shader ja usado e' so
    # glUseProgram. Invalidado por mtime (editou o .frag = hot-reload) e por troca de janela
    # (contexto GL novo). (mtime, program, src, manifest, locations) por caminho absoluto.
    prog_cache = {}

    # --- programa de um shader da pilha de uma fonte (state['bindings'][fonte]['shaders']):
    # prog_cache (compila 1x, hot-reload por mtime); erro de compilacao = shader pulado (lembra o
    # mtime, nao insiste) e aparece em state['output']['shader_status'].
    layer_bad = {}

    def layer_program(rel):
        lp = os.path.join(SHADERS_DIR, rel)
        try:
            mt = os.path.getmtime(lp)
        except OSError:
            return None
        hit = prog_cache.get(lp)
        if hit and hit[0] == mt:
            return hit
        if layer_bad.get(lp) == mt:
            return None
        try:
            with open(lp, encoding='utf-8') as lf:
                src = lf.read()
            prog = build_program(dash_data.atom_source(rel, src))   # atomo: + PRELUDIO (ATOMO v2 §3)
        except (RuntimeError, OSError) as e:
            print('erro no shader', rel, '->\n', e)
            # ERRO POR ARQUIVO (revisao geral F3): antes o proximo shader que compilava APAGAVA o aviso do quebrado (que seguia fora do ar)
            state['output'].setdefault('shader_errors', {})[rel] = str(e)[:1500]
            _shader_health()
            layer_bad[lp] = mt
            return None
        if hit:
            glDeleteProgram(hit[1])
        manifest = dash_data.parse_fx_defaults(src)
        locs = _prog_locs(prog, manifest)
        locs['estado'] = dash_data.parse_estado(src) if dash_data.is_atom_path(rel) else None
        locs['troca'] = dash_data.atom_replaces(rel, src)   # FILTRO: substitui a entrada (TROCA); quem desenha vai POR CIMA
        locs['anda'] = tuple(k for k in dash_data.parse_anda(src) if k in manifest)   # knobs (rapidez, angulo) do caminho que o motor soma (u_anda)
        locs['volta'] = dash_data.parse_volta(src)          # knobs que fecham a volta: a ligacao pode girar SEM FIM (_mod_total)
        locs['fx'] += [(k, -1, manifest[k]) for k in locs['anda'] if k not in {n for n, _, _ in locs['fx']}]   # o atomo nao le esses knobs: sem isso nao tinham movimento
        locs['marca'] = dash_data.atom_marca(rel, src)       # EM CIMA: 'mudanca' (filtro) = extrai a marca; 'alfa' = a saida como esta'
        prog_cache[lp] = (mt, prog, src, manifest, locs)
        (state['output'].get('shader_errors') or {}).pop(rel, None)
        _shader_health()
        return prog_cache[lp]

    def _shader_health():   # a SAUDE do shader = os erros de AGORA, por arquivo; arquivo que saiu de todas as pilhas deixa de contar
        errs = state['output'].setdefault('shader_errors', {})
        usados = {it.get('file') for b in (state.get('bindings') or {}).values() if isinstance(b, dict) for it in (b.get('shaders') or []) if isinstance(it, dict)}
        for k in [k for k in errs if usados and k not in usados]:
            errs.pop(k, None)
        if errs:
            first = next(iter(errs))
            state['output']['shader_status'] = f'erro em {os.path.basename(first)}' + (f' (+{len(errs) - 1})' if len(errs) > 1 else '')
            state['output']['shader_error'] = '\n\n'.join(f'{k}\n{v}' for k, v in errs.items())[:4000]   # detalhe no clique da saude
        else:
            state['output']['shader_status'] = 'ok'
            state['output'].pop('shader_error', None)

    blend_prog, blend_u = build_layer_blend_program()
    stack_prog, stack_u = build_stack_program()
    map_prog, map_u = build_output_map_program()
    af_prog, af_u = build_antiflash_program()
    af_st = {'i': 0, 'ok': False}   # anti-estrobo: qual das 2 texturas (own 'af0'/'af1') tem o quadro anterior filtrado
    ltargets = [None]   # make_layer_targets(...) sob demanda (camada ativa ou transicao de set)
    poly_tex = [None, None]   # textura dos poligonos das telas (_poly_tex) + o que ela tem
    lane_out = {}   # canal -> saida da raia (topo->baixo), so' das que algum modulo le ('ins'; 'fb' = a propria)
    tap_tex = {}    # id do modulo -> saida dele (topo->baixo), so' dos que alguem le (ramo '@id', 'ins' '@id'; dash v4)
    # CORRENTE = UM SOBRE O OUTRO (2026-11-16, decisao do usuario): cada no' de atomo guarda a MARCA (o que ele fez, topo->baixo)
    # e o FUNDO (textura do que fica por baixo; None = nada). O no' seguinte age SO' na marca: filtro transforma a marca (o fundo
    # segue); quem desenha cria marca nova = o desenho dentro da marca (o fundo vira a saida inteira do de antes). Saida = marca
    # POR CIMA do fundo. Fonte (e mistura) = marca e' a imagem inteira, sem fundo. Ex.: fonte -> Contornar -> Vinheta = a vinheta
    # SO' nas linhas, a camera intacta por baixo.
    mark_tex = {}   # id do no' (e do atomo dele) -> marca (topo->baixo)
    mark_fundo = {}   # id -> textura do fundo (topo->baixo) | None
    mark_ok = set()   # ids com marca VALIDA (o no' rodou como atomo neste quadro; no' que virou outra coisa sai)
    node_tex = {}   # GRAFO: textura da mistura (pair[0]) -> {id do staging/saida: [3 x RGBA pre-multiplicada, a pronta]}
    lay_tex = {}    # GRAFO: textura da mistura -> {chave da fileira: FIM dela em RGBA} (so' das que uma camada le)
    grafo_vivo = (tap_tex, mark_tex, mark_fundo, mark_ok, lane_out)
    grafo_fora = {}   # o mesmo, de uma cena FORA do ar: textura da mistura (lt['old'][0] = a que sai | lt['cue'][0] = a previa) -> a 5-upla.
    # (2026-12-18: "so' fica tudo preto") so' a cena no ar guardava as saidas dos modulos; a que saia perdia a fonte de todo no' '@id'
    mv_st = [state]   # os niveis que os MOVIMENTOS leem: o state, ou (cena fora do ar) ele com as bindings DELA (o ADSR acha o gatilho)

    def grafo_solta(k):
        G = grafo_fora.pop(k, None)
        if G:
            glDeleteTextures([t for d in (G[0], G[1], G[4]) for t in d.values()] or [0])

    def grafo_passa(lt):
        """A cena no ar vai SAIR numa transicao: leva as texturas dos modulos dela (lacos e marcas continuam); a nova comeca limpa."""
        novo, velho = lt['out'][0], lt['old'][0]
        grafo_solta(velho)
        grafo_fora[velho] = tuple(type(d)(d) for d in grafo_vivo)
        for d in grafo_vivo:
            d.clear()
        for d in (node_tex, lay_tex):
            d[novo], d[velho] = d.get(velho, {}), d.get(novo, {})

    live_taps = [set()]   # taps que a cena AO VIVO pede (o resto e' apagado no fim do frame)
    own = {}        # texturas de trabalho da MASCARA DA CAIXA (dash v5): m_in = entrada, m_a/m_b = soma, m = final
    andou = {}      # ATOMO QUE ANDA (// anda:): semente do no' -> (quadro, (x, y)) = o caminho somado
    st_bufs = {}    # ATOMO COM ESTADO (v2 §6): id do item -> {size, tex [2 x RGBA16F], cur, acc (passo fixo), ev, f, used}
    no_pv = {}      # SINAL DE UM NO' (no:<id>): id -> previa minuscula (pv_grab) da saida dele

    def layer_targets():
        if not ltargets[0] or ltargets[0]['size'] != (CMP_W, CMP_H):
            if ltargets[0]:
                glDeleteFramebuffers(1, [ltargets[0]['fbo']])
                glDeleteTextures([t for k in ('out', 'src', 'old', 'cue') for t in ltargets[0][k]] +
                                 [ltargets[0][k] for k in ('layer', 'layer2', 'layer3', 'mask', 'canvas', 'chain')])
            if lane_out:
                glDeleteTextures(list(lane_out.values()))
                lane_out.clear()
            if tap_tex:
                glDeleteTextures(list(tap_tex.values()))
                tap_tex.clear()
            for k_ in list(grafo_fora):
                grafo_solta(k_)
            if own:
                glDeleteTextures(list(own.values()))
                own.clear()
            for st_ in node_tex.values():
                glDeleteTextures([t for e in st_.values() for t in e[:3]])
            for st_ in lay_tex.values():
                glDeleteTextures(list(st_.values()))
            node_tex.clear()
            lay_tex.clear()
            ltargets[0] = make_layer_targets(CMP_W, CMP_H)
        return ltargets[0]

    # troca de SET (dash_server.request_scene / tecla -> state['scene_pending']): aplicada no FIM
    # de um frame. Durante a transicao (scene_tr) as DUAS cenas sao desenhadas vivas (render_mix: a
    # nova em lt['out'], a que sai em lt['old'] com os dados guardados em scene_tr['old']) e o ultimo
    # passe mistura as duas com o .glsl de entrada do set. Transicao 'none'/sumida = corte seco.
    scene_tr = None

    # --- passe de TRANSIÇÃO: programa proprio por arquivo transitions/*.glsl (cache por mtime;
    # None = compilou com erro, nao insiste). uso: troca de SET (bloco "scene_pending" no loop).
    tuni = {}
    trans_cache = {}

    def use_trans_program(prog):
        _use_basic(prog)
        tuni['res'] = glGetUniformLocation(prog, 'u_resolution')
        tuni['progress'] = glGetUniformLocation(prog, 'u_progress')
        tuni['from'] = glGetUniformLocation(prog, 'u_from')
        tuni['to'] = glGetUniformLocation(prog, 'u_to')

    def trans_program(tpath):
        try:
            mt = os.path.getmtime(tpath)
        except OSError:
            return None
        hit = trans_cache.get(tpath)
        if hit and hit[0] == mt:
            return hit[1]
        try:
            with open(tpath, encoding='utf-8') as tf:
                prog = build_program(_wrap_transition(tf.read()))
        except (RuntimeError, OSError) as e:
            print('erro na transicao', os.path.basename(tpath), '->\n', e)
            trans_cache[tpath] = (mt, None)
            return None
        old = trans_cache.pop(tpath, None)
        if old and old[1]:
            glDeleteProgram(old[1])
        trans_cache[tpath] = (mt, prog)
        return prog

    def trans_prontas():
        """compila todas ja' na abertura: compilar custa 4 a 40 ms, e na hora da troca isso era quadro perdido bem no comeco dela"""
        for tp in sorted(glob.glob(os.path.join(TRANS_DIR, '*.glsl'))):
            trans_program(tp)
    trans_prontas()

    # --- passe da SILHUETA (sim de fluido, 7 programas fixos — ver build_sim_programs()/SIM_*_SRC)
    # e da FUMAÇA (procedural, 1 programa — ver build_fumaca_program()/SMOKE_SRC). Infra interna,
    # nao presets do usuario, sem hot-reload.
    sim_progs = build_sim_programs()
    p_fumaca, u_fumaca = build_fumaca_program()
    sim_idx = 0  # ping-pong: sim_vel[sim_idx]/sim_density[sim_idx] = "atual", [1-sim_idx] = escrita
    sim_last_t = [time.perf_counter()]  # p/ calcular o dt real da simulacao (frame a frame)
    fumaca_idx = 0  # ping-pong: fumaca_tex[fumaca_idx] = "atual", [1-fumaca_idx] = escrita
    prev_frame_buf = [state['frame'].copy()]  # frame de 1 iteracao atras, pra detectar movimento
    tex_fresh = [False]   # `tex`/`tex_prev` tem a mistura atual (a sim parada nao as atualiza)
    cue_mv = ({}, {})   # os movimentos da previa da PROXIMA (nao mexem nos da cena no ar)
    sm_entra = [-1e9]   # ate' quando a cena que acabou de entrar SEM transicao nasce no lugar (ver `entra`)
    sm_store, sm_last = {}, [0.0]   # suavizacao dos parametros (_smooth): valores atuais + relogio
    ev_mem = {}                     # _music_events: silencio -> kick/golpe caem pra batida
    acao_mem = {}                   # (fileira, liga|desliga) -> contador do evento visto (acao da caixa por evento)
    auto_lv = {}                    # auto-nivel por canal: [(ganho, deslocamento), frame que gerou]

    if capture_region and 'id' in capture_region:
        threading.Thread(target=window_capture_thread, args=(capture_region['id'],), daemon=True).start()
    else:
        threading.Thread(target=video_thread, args=(mode, capture_region, args.device), daemon=True).start()
    threading.Thread(target=prewarm_media, daemon=True).start()  # aquece _still_cache + _probe_dims dos videos
    audio_src = pick_audio_source(args.audio)
    threading.Thread(target=audio_thread, args=(audio_src,), daemon=True).start()
    for slot in range(MAX_CHANNELS):
        threading.Thread(target=channel_thread, args=(slot,), daemon=True).start()
    threading.Thread(target=dominant_color_thread, daemon=True).start()
    for kind in ('rosto', 'corpo', 'obj', 'olho'):
        threading.Thread(target=track_thread, args=(kind,), daemon=True).start()
    threading.Thread(target=subject_thread, daemon=True).start()
    threading.Thread(target=vcam_thread, daemon=True).start()
    if os.environ.get('PRISMA_LAT'):   # medidor de atraso camera -> saida (camera apontada pra tela); sai ao terminar
        threading.Thread(target=lat_thread, args=(max(1, int(os.environ['PRISMA_LAT'])),), daemon=True).start()
    dash_server.start(state, tuning, TUNING_PATH, lambda: running,
                      audio_source=audio_src, video_mode='screen' if args.screen else 'webcam',
                      on_inputs=list_inputs, on_set_input=set_input, on_set_output=set_output,
                      on_thumb=_thumb_frame, on_frame=_preview_frame)
    state['gl_running'] = True   # dash_server.request_scene passa a deixar a troca pro loop (fim do frame)
    if getattr(tuning, 'SCENE', None):   # abre no set ativo (sem transicao)
        state['scene_pending'] = {'name': tuning.SCENE, 'transition': False}

    t0 = time.perf_counter()
    clock = pygame.time.Clock()
    frame_n = 0
    # SAIDA pro dash: a imagem final e' reduzida NA GPU (blit pra um FBO de OUT_PV_W px) e so' essa
    # versao pequena e' lida (glReadPixels trava esperando a GPU — lendo 320 px em vez da janela
    # inteira o custo cai ~20x). Le a OUT_PREVIEW_HZ so' enquanto alguem pede (/frame?which=out), por
    # TEMPO (o fps da saida muda ao vivo, tuning.OUTPUT_FPS). A ANALISE dela saiu em 2026-12-17: nada na tela nem nos
    # knobs usava, e ela rodava com o PROGRAMA aberto (OUT_ANALYSIS_ENABLED num tuning.py velho e' ignorado).
    CV_PV_MAX = 480       # previa do canvas: o lado maior (canvas do palco costuma ser bem largo)
    OUT_PREVIEW_HZ = 15
    OUT_PV_W = int(os.environ.get('PRISMA_PV_W') or 320)   # testes: prints maiores do /frame?which=out
    out_pv_t = [0.0]
    out_pv = {'fbo': None, 'tex': None, 'wh': None}
    cv_pv = {'fbo': None, 'tex': None, 'wh': None, 't': 0.0}   # previa do CANVAS do palco (/frame?which=cv)
    LIGHT_PV_W = 64   # LUZES: o canvas pronto lido nesse tamanho (a cor de uma zona nao precisa de mais)
    lt_pv = {'fbo': None, 'tex': None, 'wh': None, 't': 0.0, 'prev': {}, 'tx': None}
    lim_pv = {'fbo': None, 'tex': None, 'wh': None}   # PROTECAO: leitura minuscula da saida (Limiter)
    vc_pv = {'fbo': None, 'tex': None, 'wh': None, 't': 0.0}   # WEBCAM VIRTUAL (vcam_thread)
    cue_pv = {'fbo': None, 'tex': None, 'wh': None}   # PREVIEW da proxima cena (/frame?which=cue)
    step_pv = {'fbo': None, 'tex': None, 'wh': None, 't': 0.0}   # dash v4: miniatura de cada modulo do canal pedido
    try_pv = {'fbo': None, 'tex': None, 'wh': None, 'i': 0}      # dash v4: previa FORA DO AR (versoes de um canal)
    STEP_PV_HZ, STEP_PV_W = 8, 160
    limiter, lim_g = Limiter(), [1.0]
    luma_mix, luma_out = [0.0], [0.0]   # luminancia da MISTURA (protecao) e da SAIDA pronta (caixa-preta)
    out_acc = [0.0, 0]                  # caixa-preta: soma/quantos quadros desde a ultima amostra (a amostra = a MEDIA deles:
                                        # 1 quadro a cada 0,1 s de um pulso no kick 'bate' com o BPM e inventa queda lenta)
    out_lpv = {'fbo': None, 'tex': None, 'wh': None}   # CAIXA-PRETA: leitura minuscula da saida pronta
    cxp, cxp_snap = caixa_preta.CaixaPreta(), [None]   # cxp_snap = (quadro, entrada, mult, info) a casar com a leitura do quadro seguinte
    bb_lay, bb_acao = {}, {}           # opacidade EFETIVA de cada camada neste quadro (+ a que um evento desligou)
    # previa de cada FONTE JA COM OS EFEITOS (canvas do Palco v2: GET /frame?which=fx): a textura
    # da fonte depois da pilha (lt['src']) reduzida por blit, so' das pedidas (state['fx_want'])
    FX_PV_HZ, FX_PV_W = 10, 360   # 360 (era 240): a tela da mini TV do dash5 aparece grande no zoom
    fx_pv = {'fbo': None, 'tex': None, 'wh': None, 't': {}}
    # (PROMPT 3, rodada 3, 2026-12-22) ATLAS do MAPA NOVO (/frame?which=atlas): a imagem de ATE' 25 caixas numa leitura so'. No quadro da vez
    # (ATLAS_HZ) cada caixa pedida e' reduzida por blit pra celula dela (so' GPU) e o atlas e' lido UMA vez — uma leitura e um pedido HTTP por
    # ciclo, nao um por caixa (25 previas x 8/s = 200 leituras e 200 pedidos por segundo: o fx_pv por caixa custava 5-13 ms por quadro com 9).
    ATLAS_HZ, ATLAS_C, ATLAS_CW, ATLAS_CH, ATLAS_N = 8, 5, 192, 108, 25
    atlas = {'fbo': None, 'tex': None, 't': 0.0, 'due': False, 'cel': {}, 'ks': (), 'lido': None, 'R': 1}
    # leitura ASSINCRONA das previas: glReadPixels pra um PBO (volta na hora, a copia corre na GPU) e
    # o resultado e' pego na PROXIMA leitura do mesmo key (~1/HZ depois, ja pronto). O glReadPixels
    # direto parava a CPU ate a GPU acabar o frame inteiro, a cada previa (CPU e GPU em fila, nao juntas).
    pbos = {}   # key -> [2 PBOs, qual recebe agora, [(w, h) que cada um tem]]

    def read_async(key, pw, ph):
        """READ framebuffer ligado (pw x ph) -> PBO; devolve a leitura ANTERIOR desse key como
        np.uint8 (h, w, 3) topo->baixo, ou None na 1a."""
        e = pbos.get(key)
        if e is None:
            e = pbos[key] = [glGenBuffers(2), 0, [None, None]]
        b, i, wh = e
        out = None
        try:
            glBindBuffer(GL_PIXEL_PACK_BUFFER, int(b[i]))
            if wh[i] != (pw, ph):
                glBufferData(GL_PIXEL_PACK_BUFFER, pw * ph * 3, None, GL_STREAM_READ)
            glPixelStorei(GL_PACK_ALIGNMENT, 1)
            glReadPixels(0, 0, pw, ph, GL_RGB, GL_UNSIGNED_BYTE, ctypes.c_void_p(0))
            wh[i] = (pw, ph)
            if wh[1 - i]:
                w2, h2 = wh[1 - i]
                glBindBuffer(GL_PIXEL_PACK_BUFFER, int(b[1 - i]))
                p = glMapBuffer(GL_PIXEL_PACK_BUFFER, GL_READ_ONLY)
                if p:
                    out = np.frombuffer(ctypes.string_at(p, w2 * h2 * 3), np.uint8).reshape(h2, w2, 3)[::-1]
                glUnmapBuffer(GL_PIXEL_PACK_BUFFER)
            e[1] = 1 - i
        finally:
            glBindBuffer(GL_PIXEL_PACK_BUFFER, 0)   # senao um glReadPixels comum depois escreve no PBO
        return out

    def pv_grab(pv, key, sr, pw, ph):
        """Previa pequena pro dash: blit da regiao sr (x0, y0, x1, y1) do READ framebuffer JA ligado ->
        FBO pw x ph da previa `pv` (reduz na GPU) -> read_async(key)."""
        if pv['wh'] != (pw, ph):
            if pv['fbo'] is None:
                pv['fbo'], pv['tex'] = glGenFramebuffers(1), glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, pv['tex'])
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, pw, ph, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER, pv['fbo'])   # DRAW: nao solta o READ que o chamador ligou
            glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, pv['tex'], 0)
            pv['wh'] = (pw, ph)
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, pv['fbo'])
        glBlitFramebuffer(*sr, 0, 0, pw, ph, GL_COLOR_BUFFER_BIT, GL_LINEAR)
        glBindFramebuffer(GL_READ_FRAMEBUFFER, pv['fbo'])
        return read_async(key, pw, ph)

    def atlas_tick():
        """o MAPA pede o atlas (~1.5 s) e deu a hora: neste quadro cada caixa pedida vai pra celula dela (fx_preview)"""
        aw = state.get('atlas_want')
        atlas['due'] = bool(aw and aw[0]) and time.time() - aw[1] < 1.5 and time.perf_counter() - atlas['t'] >= 1.0 / ATLAS_HZ
        if not atlas['due']:
            return
        atlas['t'] = time.perf_counter()
        if aw[0] != atlas['ks']:
            atlas.update(ks=aw[0], cel={k: i for i, k in enumerate(aw[0])}, R=-(-len(aw[0]) // ATLAS_C))
        if atlas['fbo'] is None:
            atlas['fbo'], atlas['tex'] = glGenFramebuffers(1), glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, atlas['tex'])
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, ATLAS_C * ATLAS_CW, -(-ATLAS_N // ATLAS_C) * ATLAS_CH, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER, atlas['fbo'])
            glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, atlas['tex'], 0)

    def atlas_blit(i):
        """o READ framebuffer (ja' ligado na textura da caixa) -> a celula i. O atlas e' lido virado: a linha 0 das celulas fica em cima."""
        x0, y0 = (i % ATLAS_C) * ATLAS_CW, (atlas['R'] - 1 - i // ATLAS_C) * ATLAS_CH
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, atlas['fbo'])
        glBlitFramebuffer(0, 0, CMP_W, CMP_H, x0, y0, x0 + ATLAS_CW, y0 + ATLAS_CH, GL_COLOR_BUFFER_BIT, GL_LINEAR)

    def atlas_read():
        """depois da mistura do ar: le o atlas (a leitura volta no ciclo seguinte, com as chaves DAQUELA leitura)"""
        if not atlas['due']:
            return
        glBindFramebuffer(GL_READ_FRAMEBUFFER, atlas['fbo'])
        a = read_async('atlas', ATLAS_C * ATLAS_CW, atlas['R'] * ATLAS_CH)
        if a is not None and atlas['lido'] is not None:
            state['atlas_small'] = (atlas['lido'], a.tobytes(), a.shape[1], a.shape[0])
        atlas['lido'] = atlas['ks']
        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
    # textura POR FONTE: so' sobe (glTexSubImage2D) quando o frame da fonte e' OUTRO objeto —
    # camera/video chegam a ~30 fps, a saida roda a 60: sem isso metade dos uploads e' repetida.
    # Guarda o proprio frame (nao id()) pra o endereco nao ser reusado por outro array.
    src_tex = {}          # chave do canal -> [textura, frame subido]
    subj_tex = {}         # fonte base -> [textura, mascara subida] (subject_thread)
    comp_last = [None, None]   # [assinatura das fontes da mistura na CPU, frame_in]
    pace_t = [time.perf_counter()]   # prazo do ultimo quadro (ritmo da saida, fim do loop)
    work_ms = [0.0]   # (revisao geral R5) ms de trabalho por quadro, media movel -> state.output.ms (HUD do canvas)
    work_hist = collections.deque(maxlen=60)   # trabalho (s) dos ultimos quadros: o p90 decide quando comecar (late_start)
    comp_t = [0.0]             # quando a mistura da CPU foi refeita (sem a sim: no maximo 15x/s)
    esc_down = None   # (plano fase 4, 2026-11-26) SEGURAR Esc 2 s fecha o app — 3x Esc tambem cancelava coisas e fechava junto
    ESC_HOLD_S = 2.0   # (12-06) fecha NA HORA: as luzes do MIDI se despedem depois, sozinhas (dash_server.luzes_fim no finally)
    # (2026-12-05, bug: "segurar Esc na tela de saida buga o dash, nao fecha tudo junto") Esc TOCADO sai da tela cheia ao SOLTAR.
    # Antes saia no APERTO: a janela era reaberta no meio do segurar, perdia o foco, o SDL mandava o Esc SOLTO (zerava a conta) e o
    # resto do Esc segurado caia no dash (que so' conta aperto novo: nada fechava e o dash levava uma rajada de Esc).
    # REDE DO LACO: uma excecao em UM quadro fechava o app (o telao mostrava a area de trabalho ate' o show.sh reabrir).
    # Agora o quadro que falha e' largado: avisa (1x por erro), espera um quadro e tenta o seguinte — a tela fica no ultimo
    # quadro bom. O estado GL que ele larga no meio nao vaza: cada passe do quadro seguinte religa o proprio framebuffer,
    # viewport, programa e texturas. Falhando SEGUIDO por FRAME_FAIL_S, relanca: o show.sh reabre com contexto limpo.
    FRAME_FAIL_S = 2.0
    fail_t, fail_msg, fail_log = None, None, 0.0   # quando a sequencia de quadros com erro comecou; o ultimo erro avisado e quando
    while running:
        try:
            if esc_down is not None:
                held = time.monotonic() - esc_down
                state['output']['esc'] = round(min(1.0, held / ESC_HOLD_S), 2)   # o ANEL no dash (a saida e' do publico: nada aparece la')
                if held >= ESC_HOLD_S:
                    print('saida: Esc segurado 2 s -> fecha o PRISMA', flush=True)
                    running = False
                    break
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYUP and event.key == pygame.K_ESCAPE:
                    tapped, esc_down = esc_down is not None, None
                    state['output']['esc'] = 0
                    # o "solto" que o SDL manda quando a janela PERDE O FOCO nao e' toque (o foco ja' e' outro quando ele chega)
                    if tapped and out_cfg.get('fullscreen') and pygame.key.get_focused():
                        set_output({**out_cfg, 'fullscreen': False, 'w': 0, 'h': 0})   # 1 Esc so' sai da tela cheia (nao derruba o show)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    if esc_down is None:   # (a repeticao da tecla segurada nao recomeca a conta)
                        esc_down = time.monotonic()
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:   # F11 alterna (mesmo caminho do dash: output_req)
                    fs = not out_cfg.get('fullscreen')
                    set_output({**out_cfg, 'fullscreen': fs, **({} if fs else {'w': 0, 'h': 0})})   # janela = tamanho padrao
                elif event.type == pygame.KEYDOWN:
                    # atalho de SET (campo 'key' de tuning.SCENES): pede a troca; ela e' aplicada
                    # no fim deste frame (bloco "scene_pending" antes do flip), com transicao
                    kname = pygame.key.name(event.key)
                    hit = next((sc['name'] for sc in getattr(tuning, 'SCENES', None) or []
                                if sc.get('key') and sc.get('key') == kname), None)
                    if hit:
                        state['scene_pending'] = {'name': hit, 'transition': True}
                        print(f'tecla {kname!r} -> set {hit}')

            # troca de saida pedida pelo dash (monitor/tela cheia/dimensao, barra "saida" no topo)
            # — reabre a janela e regera vbo/tex/program (contexto GL pode ter sumido -> prog_cache
            # todo invalido, limpa)
            req_ = state['output_req']
            if req_ != out_cfg and req_.get('monitor') == out_cfg.get('monitor') == dash_data.PIN_MON:
                # FIXADA que so' mudou de LUGAR (o dash andou, painel mudou de posicao): move a janela, sem reabrir o contexto GL
                nx, ny, nw, nh = dash_data.pin_rect(req_.get('pin'))
                if (nw, nh) == (WIN_W, WIN_H):
                    try:
                        from pygame._sdl2.video import Window as _SdlWin
                        _SdlWin.from_display_module().position = (nx, ny)
                        out_cfg, out_pos = dict(req_), (nx, ny)
                        state['output'].update(pos=[nx, ny])
                    except (ImportError, pygame.error, AttributeError):
                        pass
            force_ = state.pop('output_force', False)   # set_output(again): reabre com o pedido igual
            if state['output_req'] != out_cfg or force_:
                out_cfg = dict(state['output_req'])
                (WIN_W, WIN_H, out_pos, out_mode, vbo, tex, tex_prev,
                 sim_vel, sim_density, sim_pressure, sim_vort, sim_div, sim_fbo, fumaca_tex) = open_window(out_cfg)
                sim_progs = build_sim_programs()  # contexto GL novo -> os programas velhos tambem ja eram
                p_fumaca, u_fumaca = build_fumaca_program()
                prog_cache.clear()
                trans_cache.clear()          # contexto GL novo -> programas de transicao invalidos
                trans_prontas()
                layer_bad.clear()            # camadas de shader recompilam no proximo frame
                blend_prog, blend_u = build_layer_blend_program()
                stack_prog, stack_u = build_stack_program()
                map_prog, map_u = build_output_map_program()
                af_prog, af_u = build_antiflash_program()
                af_st['ok'] = False
                ltargets[0] = None           # FBO/texturas das camadas eram do contexto velho
                poly_tex[:] = [None, None]   # idem a dos poligonos
                src_tex.clear()              # texturas por fonte idem (sem glDelete: o contexto ja foi)
                lane_out.clear()
                tap_tex.clear()
                mark_tex.clear()             # MARCAS da corrente 'um sobre o outro' idem: com o nome velho o atomo seguinte lia a
                mark_fundo.clear()           # textura errada (a Vinheta so' nas linhas passava a cobrir a imagem inteira)
                mark_ok.clear()
                grafo_fora.clear()
                subj_tex.clear()             # mascara do ASSUNTO por fonte idem
                st_bufs.clear()              # ESTADOS dos atomos (ATOMO v2) idem
                no_pv.clear()
                out_pv.update(fbo=None, tex=None, wh=None)   # FBO da previa da saida idem (nome velho = textura de outro)
                cv_pv.update(fbo=None, tex=None, wh=None)
                fx_pv.update(fbo=None, tex=None, wh=None)
                lt_pv.update(fbo=None, tex=None, wh=None)
                lim_pv.update(fbo=None, tex=None, wh=None)
                out_lpv.update(fbo=None, tex=None, wh=None)   # leitura da CAIXA-PRETA idem
                vc_pv.update(fbo=None, tex=None, wh=None)   # webcam virtual idem
                cue_pv.update(fbo=None, tex=None, wh=None)
                step_pv.update(fbo=None, tex=None, wh=None)
                try_pv.update(fbo=None, tex=None, wh=None)
                pbos.clear()                 # PBOs das previas idem
                comp_last[0] = None          # forca re-subir a mistura na `tex` nova
                scene_tr = None              # as texturas da transicao eram do contexto velho
                state.pop('scene_from', None)
                state['output'].update(mode=out_mode, window_w=WIN_W, window_h=WIN_H, pos=list(out_pos),
                                        monitor=out_cfg['monitor'], fullscreen=out_cfg['fullscreen'])

            # CANVAS = o palco (telas em metros, com os vaos). Sem telao: encaixado na janela (barras).
            # Com telao (pixel map com blocos): a mistura E' o canvas, no tamanho dele, e o ultimo passe
            # (OUTPUT_MAP_SRC) copia cada tela pro bloco dela no raster = a janela.
            scr_ = getattr(tuning, 'SCREENS', None)
            omap = _out_blocks(scr_, getattr(tuning, 'PIXEL_MAP', None))
            FIT_W, FIT_H, scr_rects = _stage(scr_, WIN_W, WIN_H, MAX_CANVAS_PX if omap else None)   # o 'fit' mira o canvas
            CMP_W, CMP_H = (FIT_W, FIT_H) if omap else (WIN_W, WIN_H)
            state['output']['canvas'] = [FIT_W, FIT_H]
            state['output']['comp'] = [CMP_W, CMP_H]
            state['output']['map'] = [omap[0], omap[1], sum(1 for b in omap[2] if b)] if omap else None   # telao: raster + blocos
            src_frames = _source_frames()             # fontes MARCADAS com frame pronto (a saida)
            LAT['snap'] = time.monotonic()            # medidor de atraso: quando este quadro GL pegou os frames das fontes
            # mistura na CPU (so' pra fumaca / analise / cor dominante): refeita so' se alguma fonte
            # trouxe frame novo (ou mudou opacidade/alpha/ordem). Igual = mesma tex/tex_prev de antes,
            # e o "frame anterior" da deteccao de movimento nao anda (senao a 60 fps com fonte a 30
            # o movimento zeraria em frames alternados).
            comp_sig = [(k, a, f, _alpha_now.get(k)) for k, a, f in src_frames]
            prev_sig = comp_last[0]
            comp_changed = prev_sig is None or len(prev_sig) != len(comp_sig) or any(
                x[0] != y[0] or x[1] != y[1] or x[2] is not y[2] or x[3] is not y[3] for x, y in zip(prev_sig, comp_sig))
            # SIM DE FLUIDO + FUMACA so' com algum shader no ar que le u_texture_smoke/_fumaca (sim_want,
            # visto no frame anterior): sao ~27 passes + 1 na resolucao do conteudo por frame. Parada, a
            # sim congela onde estava; `tex`/`tex_prev` re-sobem quando ela volta (tex_fresh).
            run_sim, sim_want[0] = sim_want[0], False
            # sem a sim, quem le a mistura da CPU (analise, cor dominante, previa 'comp') anda a <=14 Hz: refazer
            # a cada frame novo (2 videos a 30 fps fora de fase = ate' 60x/s, uint16 640x480) era CPU no loop GL.
            # Adiada = comp_last fica velho -> o proximo frame ainda ve "mudou" e refaz.
            comp_due = run_sim or comp_last[0] is None or time.perf_counter() - comp_t[0] >= 1.0 / 15
            if comp_changed and comp_due:
                frame_in = _composite(src_frames)
                comp_last[0], comp_last[1] = comp_sig, frame_in
                comp_t[0] = time.perf_counter()
            else:
                frame_in = comp_last[1]
            state['frame_comp'] = frame_in
            if not run_sim and comp_changed:
                tex_fresh[0] = False
            if run_sim:
                up = comp_changed or not tex_fresh[0]
                tex_fresh[0] = True
                glActiveTexture(GL_TEXTURE0)
                glBindTexture(GL_TEXTURE_2D, tex)
                if up:
                    glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, WIDTH, HEIGHT, GL_RGB, GL_UNSIGNED_BYTE, frame_in)

                # --- passe da FUMACA (Stable Fluids — ver SIM_*_SRC / Caos.frag EFEITO 6): 7 sub-passes
                # numa grade menor (SIM_W x SIM_H).
                glActiveTexture(GL_TEXTURE2)
                glBindTexture(GL_TEXTURE_2D, tex_prev)
                if up:
                    glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, WIDTH, HEIGHT, GL_RGB, GL_UNSIGNED_BYTE, prev_frame_buf[0])

                sim_now = time.perf_counter()
                sim_dt = min(0.05, max(0.0, sim_now - sim_last_t[0]))
                sim_last_t[0] = sim_now

                glBindFramebuffer(GL_FRAMEBUFFER, sim_fbo)
                glViewport(0, 0, SIM_W, SIM_H)

                vr, vw = sim_vel[sim_idx], sim_vel[1 - sim_idx]
                dr, dw = sim_density[sim_idx], sim_density[1 - sim_idx]

                # 1) ADVECT_VEL: velocidade se advecta por si mesma + empuxo (dr) + impulso do movimento
                prog, u = sim_progs['adv']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, vw, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glUniform1f(u['u_dt'], sim_dt)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vr)
                glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, dr)
                glActiveTexture(GL_TEXTURE2); glBindTexture(GL_TEXTURE_2D, tex)
                glActiveTexture(GL_TEXTURE3); glBindTexture(GL_TEXTURE_2D, tex_prev)
                glDrawArrays(GL_TRIANGLES, 0, 3)

                # 2) VORTICITY: rotacional de vw
                prog, u = sim_progs['vort']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, sim_vort, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vw)
                glDrawArrays(GL_TRIANGLES, 0, 3)

                # 3) CONFINEMENT: soma a forca de confinamento em vw -> escreve no OUTRO slot (vr, ja
                # consumido no passo 1, vira scratch) e troca os apelidos: vw passa a ser o resultado
                prog, u = sim_progs['conf']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, vr, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glUniform1f(u['u_dt'], sim_dt)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vw)
                glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, sim_vort)
                glDrawArrays(GL_TRIANGLES, 0, 3)
                vw, vr = vr, vw

                # 4) DIVERGENCE de vw
                prog, u = sim_progs['div']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, sim_div, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vw)
                glDrawArrays(GL_TRIANGLES, 0, 3)

                # 5) PRESSURE: Jacobi, PRESSURE_ITERS vezes, p^(0) = 0 (nao herda do frame anterior —
                # mais previsivel). ping-pong local entre os 2 slots de sim_pressure.
                prog, u = sim_progs['pres']
                pr, pw = sim_pressure[0], sim_pressure[1]
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, pr, 0)
                glClear(GL_COLOR_BUFFER_BIT)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                for _ in range(PRESSURE_ITERS):
                    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, pw, 0)
                    glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, pr)
                    glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, sim_div)
                    glDrawArrays(GL_TRIANGLES, 0, 3)
                    pr, pw = pw, pr

                # 6) PROJECT: tira o gradiente de pressao de vw -> campo sem divergencia
                prog, u = sim_progs['proj']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, vr, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vw)
                glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, pr)
                glDrawArrays(GL_TRIANGLES, 0, 3)
                vw, vr = vr, vw  # vw = velocidade final (sem divergencia) deste frame

                # 7) ADVECT_DENS: densidade se advecta pelo campo final + injecao de movimento + decaimento
                prog, u = sim_progs['dens']
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, dw, 0)
                glUseProgram(prog)
                glUniform2f(u['u_res'], SIM_W, SIM_H)
                glUniform1f(u['u_dt'], sim_dt)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, vw)
                glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, dr)
                glActiveTexture(GL_TEXTURE2); glBindTexture(GL_TEXTURE_2D, tex)
                glActiveTexture(GL_TEXTURE3); glBindTexture(GL_TEXTURE_2D, tex_prev)
                glDrawArrays(GL_TRIANGLES, 0, 3)

                # --- passe da FUMAÇA procedural (ver SMOKE_SRC): 1 passe so', na resolucao do
                # conteudo (nao da grade da sim de fluido acima). Roda no mesmo FBO reaproveitado.
                fr, fw = fumaca_tex[fumaca_idx], fumaca_tex[1 - fumaca_idx]
                glViewport(0, 0, WIDTH, HEIGHT)
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, fw, 0)
                glUseProgram(p_fumaca)
                glUniform2f(u_fumaca['u_resolution'], WIDTH, HEIGHT)
                glUniform1f(u_fumaca['u_time'], time.perf_counter() - t0)
                glActiveTexture(GL_TEXTURE0); glBindTexture(GL_TEXTURE_2D, tex)
                glActiveTexture(GL_TEXTURE1); glBindTexture(GL_TEXTURE_2D, tex_prev)
                glActiveTexture(GL_TEXTURE2); glBindTexture(GL_TEXTURE_2D, fr)
                glDrawArrays(GL_TRIANGLES, 0, 3)

                glBindFramebuffer(GL_FRAMEBUFFER, 0)
                sim_idx = 1 - sim_idx      # o resultado (vw/dw, fisicamente no slot 1-sim_idx) vira o "atual"
                fumaca_idx = 1 - fumaca_idx
            glViewport(0, 0, CMP_W, CMP_H)             # a mistura; o que desenha na janela volta pra WIN_W x WIN_H
            glActiveTexture(GL_TEXTURE3)
            glBindTexture(GL_TEXTURE_2D, sim_density[sim_idx])   # silhueta (sim de fluido) deste frame -> u_texture_smoke
            glActiveTexture(GL_TEXTURE4)
            glBindTexture(GL_TEXTURE_2D, fumaca_tex[fumaca_idx])  # fumaca (procedural) deste frame -> u_texture_fumaca
            if comp_changed:
                prev_frame_buf[0] = frame_in.copy()

            now_t = time.perf_counter() - t0
            tp_ = state.get('tempo_obj')            # posicao na batida/compasso NESTE frame (lisa, sem degrau do audio)
            if tp_:
                state['beat'], state['bar'] = tp_.phase(time.monotonic())
            bp_ = tp_.pos(time.monotonic()) if tp_ else None
            state['bpos'] = bp_ if bp_ is not None else now_t * 2.0   # relogio dos LFOs: sem tempo detectado, 120 BPM
            state['bpos1'] = tp_.lfo_pos(time.monotonic()) if bp_ is not None else state['bpos']   # idem, contado do '1' do compasso
            state['now_t'] = now_t
            _music_events(state, tp_, ev_mem, int(getattr(tuning, 'PHRASE_BARS', PHRASE_BARS) or PHRASE_BARS))
            state['mv'] = MV_OUT
            # SUAVIZACAO (tuning.PARAM_SMOOTH_MS, ~80 ms): knobs, opacidades, liga/desliga e intensidade
            # deslizam ate o valor novo em vez de pular. O som (♪/kick) NAO passa por aqui (ja' tem attack/
            # release proprio; suavizar de novo so' atrasaria a reacao). Master/blackout tambem nao (seguranca).
            sm_dt = now_t - sm_last[0]
            sm_last[0] = now_t
            # (2026-12-16) PARAM_SMOOTH_MS = o tempo ate' CHEGAR (95% = 3 constantes), como diz o tuning.py; ate' aqui era a propria
            # constante: 80 ms viravam 240 e o knob parecia de borracha (medido: 193 ms ate' 90%).
            tau = max(0.0, float(getattr(tuning, 'PARAM_SMOOTH_MS', 80) or 0)) / 3000.0
            # A CENA QUE ENTRA NASCE NO LUGAR (2026-12-18: "as coisas estao erradas e se ajeitam"): sem partir do zero nem dos valores da que
            # sai. Antes (MORPH, 22/10) as camadas subiam de 0% e os knobs vinham da outra cena durante a transicao inteira.
            _MV_ENTRA[0] = entra = scene_tr is not None or now_t < sm_entra[0]
            k_sm = 1.0 if tau <= 0 else 1.0 - math.exp(-max(0.0, sm_dt) / tau)
            if frame_n % 300 == 0:   # chave que sumiu (efeito tirado, cena trocada) nao fica pra sempre
                for k_ in [k_ for k_, e_ in sm_store.items() if frame_n - e_[1] > 300]:
                    del sm_store[k_]
            smv = lambda key, v, start=None: _smooth(sm_store, key, v, k_sm, frame_n, None if entra else start)
            # INTENSIDADE DOS EFEITOS (fader EFEITOS no topo do dash = OUTPUT_GRADE.fxamt): multiplica a
            # opacidade de TODO efeito da pilha; 0 = so' as fontes cruas (a mistura/telas/calibracao seguem)
            fx_amt = min(1.0, max(0.0, float((getattr(tuning, 'OUTPUT_GRADE', None) or {}).get('fxamt', 1.0))))

            def set_uniforms(fx, mod=None, sk=None, trk=None, seed=0.0, dt=None, res=None, agl=0.0, vals=None):
                """Uniforms do programa ligado (use_program). Devolve {knob: valor} ja' suavizado/movido: o atomo com
                ESTADO roda varios passes no quadro e passa `vals` de volta (suavizar 2x no mesmo quadro andaria 2x)."""
                glUniform2f(uniforms['res'], *(res or (CMP_W, CMP_H)))
                glUniform1f(uniforms['time'], now_t)
                glUniform1f(uniforms['beats'], state['beats'] % 4096.0)   # float32 do GL: nao deixa crescer sem fim
                glUniform3f(uniforms['dominant'], *state['dominant'])
                for loc, k in uniforms['state']:          # amp/bass/.../kick/build + as 8 faixas (as que o shader le)
                    glUniform1f(loc, state[k])
                for loc, k, i in uniforms['chan']:        # u_chan[i] / u_chan_hit[i]
                    glUniform1f(loc, state[k][i])
                if uniforms.get('seed', -1) >= 0:         # ATOMO v2: semente do no' / passo / loop retorno
                    glUniform1f(uniforms['seed'], seed)
                if uniforms.get('dt', -1) >= 0:
                    glUniform1f(uniforms['dt'], sm_dt if dt is None else dt)
                if uniforms.get('agl', -1) >= 0:
                    glUniform1f(uniforms['agl'], agl)
                if vals is None:
                    mod = mod or {}
                    vals = {}
                    for n, loc, d in uniforms['fx']:   # sk = chave da suavizacao (None = valor cru)
                        v = fx.get(n, d)
                        vals[n] = _mod_total(smv(sk + (n,), v) if sk else v, mod.get(n), mv_st[0], trk, (seed, n) if n in uniforms['volta'] else None)
                for n, loc, d in uniforms['fx']:
                    glUniform1f(loc, vals.get(n, d))
                if len(uniforms.get('anda') or ()) == 2:                  # ANDA: o caminho somado, 1x por quadro por no' (a semente = o id dele)
                    pre_ = mv_st[0].get('pre')                                # (a previa do PRE roda 1 quadro em 3, e o caminho e' dela)
                    seed = ('pre', seed) if pre_ else seed
                    f_, p_ = andou.get(seed, (-9, (0.0, 0.0)))
                    if f_ != frame_n:
                        v_, a_ = (vals.get(k, 0.0) for k in uniforms['anda'])
                        p_ = dash_data.anda_passo(p_ if frame_n - f_ < 30 else (0.0, 0.0), v_, a_, sm_dt * (3 if pre_ else 1), CMP_W / max(1, CMP_H))   # ficou fora do ar: recomeca
                        andou[seed] = (frame_n, p_)
                        if len(andou) > 400:
                            for k_ in [k_ for k_, (f2, _) in andou.items() if frame_n - f2 > 30]:
                                del andou[k_]
                    glUniform2f(uniforms['anda_u'], *p_)
                return vals

            # --- SAIDA: so' as fontes MARCADAS (src_frames, de baixo pra cima), cada uma pela SUA
            # pilha (state['bindings'][fonte]): a fonte crua -> cada shader marcado desenha com ela de
            # u_texture_0 (forcas u_fx_* daquele par fonte/shader) e mistura por cima (opacidade +
            # modo, LAYER_BLEND_SRC) -> o resultado entra na saida com a opacidade + modo da fonte. Saida
            # comeca preta. No fim: saida -> tela (copia, ou transicao de set misturando com a que sai).
            if scene_tr and time.perf_counter() - scene_tr['t0'] >= scene_tr['ms'] / 1000.0:
                scene_tr = None
                state.pop('scene_from', None)               # fontes so' da cena que saiu podem fechar
            if scene_tr and scene_tr['limite']:             # a nova ainda sem imagem (video abrindo): a velha segue no ar, inteira
                if time.perf_counter() < scene_tr['limite'] and _falta_fonte(src_frames):
                    scene_tr['t0'] = time.perf_counter()
                else:
                    scene_tr['limite'] = 0
            lt = layer_targets()

            def blend_into(dst, base, layer, a, mode, flip=0, mask=0, rect=FULL_UV, clip=FULL_UV, scr=(), mth=(0.0, 1.0), lv=(1.0, 0.0), dith=0, pre=0, aout=0, snap=0):
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, dst, 0)
                _use_basic(blend_prog)
                glUniform1i(blend_u['u_pre'], pre)
                glUniform1i(blend_u['u_aout'], aout)
                glUniform1i(blend_u['u_snap'], snap)
                if snap:
                    glUniform2f(blend_u['u_lsize'], CMP_W, CMP_H)
                glUniform1f(blend_u['u_dither'], float(dith))
                glUniform2f(blend_u['u_lv'], *lv)
                glUniform2f(blend_u['u_mth'], *mth)
                glUniform2f(blend_u['u_res'], CMP_W, CMP_H)
                glUniform4f(blend_u['u_rect'], *rect)
                glUniform4f(blend_u['u_clip'], *clip)
                glUniform1i(blend_u['u_nscr'], len(scr))
                if scr:
                    glUniform4fv(blend_u['u_sa'], len(scr), np.array([q[0] for q in scr], np.float32).ravel())
                    glUniform4fv(blend_u['u_sb'], len(scr), np.array([q[1] for q in scr], np.float32).ravel())
                glUniform1f(blend_u['u_a'], a)
                glUniform1i(blend_u['u_mode'], mode)
                glUniform1i(blend_u['u_flip'], flip)
                glUniform1i(blend_u['u_use_mask'], mask)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_BASE)
                glBindTexture(GL_TEXTURE_2D, base)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_LAYER)
                glBindTexture(GL_TEXTURE_2D, layer)
                glDrawArrays(GL_TRIANGLES, 0, 3)

            def stack_into(dst, op, lay, inp=0, top=0, a=1.0):
                """EM CIMA (STACK_SRC): op 0 = marca de um filtro (lay = saida, inp = entrada); 1 = dentro; 2 = troca (top, a)."""
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, dst, 0)
                _use_basic(stack_prog)
                glUniform2f(stack_u['u_res'], CMP_W, CMP_H)
                glUniform1i(stack_u['u_op'], op)
                glUniform1f(stack_u['u_a'], a)
                for unit, t in zip(STACK_UNITS, (inp, lay, top)):
                    glActiveTexture(GL_TEXTURE0 + unit)
                    glBindTexture(GL_TEXTURE_2D, t)
                glActiveTexture(GL_TEXTURE0)
                glDrawArrays(GL_TRIANGLES, 0, 3)

            cbox = FULL_UV if omap else _canvas_box(WIN_W, WIN_H, FIT_W, FIT_H)   # canvas encaixado na janela (barras fora; telao: a mistura e' o canvas)
            scr_uv = _blend_scr(scr_rects)                  # telas (forma livre): fora delas fica preto
            poly_sig = [sh[4] for sh in scr_rects]          # poligonos -> u_poly (so' re-sobe se mudou)
            if poly_tex[0] is None or poly_tex[1] != poly_sig:
                if poly_tex[0] is None:
                    poly_tex[0] = glGenTextures(1)
                glActiveTexture(GL_TEXTURE0 + POLY_UNIT)
                glBindTexture(GL_TEXTURE_2D, poly_tex[0])
                for pn, pv in ((GL_TEXTURE_MIN_FILTER, GL_NEAREST), (GL_TEXTURE_MAG_FILTER, GL_NEAREST),
                               (GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)):
                    glTexParameteri(GL_TEXTURE_2D, pn, pv)
                glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
                glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, POLY_TEX_W, MAX_SCREENS, 0, GL_RGBA, GL_UNSIGNED_BYTE, _poly_tex(scr_rects))
                poly_tex[1] = poly_sig
            glActiveTexture(GL_TEXTURE0 + POLY_UNIT)
            glBindTexture(GL_TEXTURE_2D, poly_tex[0])
            # TRANSICAO VIVA: a cena que SAI (scene_tr['old'] = overlays/bindings/grade dela) continua
            # sendo desenhada, com as fontes dela ainda abertas (state['scene_from'] -> _sync_overlays) —
            # a transicao mistura DUAS imagens em movimento, nao uma foto congelada.
            old = scene_tr.get('old') if scene_tr else None
            old_alpha = {}
            old_frames = _source_frames(old, old_alpha) if old else []
            # PREVIEW da PROXIMA cena (state['scene_cue_sc']): so' enquanto o dash pede (/frame?which=cue), a cada
            # 3 frames (~20 Hz basta pra uma previa) — custa uma mistura extra so' nesses frames
            cue = (_cena_do_pre() or state.get('scene_cue_sc')) if time.time() - state.get('cue_want', 0) < 1.5 and frame_n % 3 == 0 else None
            cue_alpha = {}
            cue_frames = _source_frames(cue, cue_alpha) if cue else []
            keep = {x[0] for x in src_frames} | {x[0] for x in old_frames} | {x[0] for x in cue_frames}
            for k in [k for k in src_tex if k not in keep]:
                glDeleteTextures([src_tex.pop(k)[0]])       # canal saiu da saida: libera a textura
                for pk in ('fx:' + k, 'fx:pre~' + k):        # e os PBOs da previa com efeitos dele
                    e = pbos.pop(pk, None)
                    if e:
                        glDeleteBuffers(2, e[0])
            for k in [k for k in lane_out if k not in keep]:
                glDeleteTextures([lane_out.pop(k)])

            def src_texture(key, frame):
                """textura da fonte crua do canal (1 por chave; so' re-sobe se o frame e' OUTRO objeto)."""
                glActiveTexture(GL_TEXTURE0)                 # a fonte crua -> u_texture_0 dos shaders
                st_ = src_tex.get(key)
                if st_ is None:
                    st_ = src_tex[key] = [glGenTextures(1), None]
                    glBindTexture(GL_TEXTURE_2D, st_[0])
                    for pn, pv in ((GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE),
                                   (GL_TEXTURE_MIN_FILTER, GL_LINEAR), (GL_TEXTURE_MAG_FILTER, GL_LINEAR)):
                        glTexParameteri(GL_TEXTURE_2D, pn, pv)
                    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, WIDTH, HEIGHT, 0, GL_RGB, GL_UNSIGNED_BYTE, frame)
                    st_[1] = frame
                else:
                    glBindTexture(GL_TEXTURE_2D, st_[0])
                    if st_[1] is not frame:
                        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, WIDTH, HEIGHT, GL_RGB, GL_UNSIGNED_BYTE, frame)
                        st_[1] = frame
                return st_[0]

            def own_tex(k, store=None, rgba=False, near=False):
                """textura RGB do tamanho da mistura em store[k] (padrao: own, as de trabalho da mascara), criada 1x.
                rgba = no' do GRAFO (FIM de fileira, staging, saida); near = NEAREST como lt['src'] (staging: linear amolecia
                a imagem ao encaixar no palco; o FIM fica linear e le a cor encaixada, u_snap)."""
                store = own if store is None else store
                if k not in store:
                    store[k] = t = glGenTextures(1)
                    glBindTexture(GL_TEXTURE_2D, t)
                    filt = GL_NEAREST if near else GL_LINEAR
                    for pn, pv in ((GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE),
                                   (GL_TEXTURE_MIN_FILTER, filt), (GL_TEXTURE_MAG_FILTER, filt)):
                        glTexParameteri(GL_TEXTURE_2D, pn, pv)
                    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8 if rgba else GL_RGB, CMP_W, CMP_H, 0, GL_RGBA if rgba else GL_RGB, GL_UNSIGNED_BYTE, None)
                return store[k]

            def copy_flip(store, k, tex, pre=0):
                """saida (orientacao GL) -> store[k] RGBA (cor + ALFA direto: o fio leva a transparencia), virada topo->baixo
                como a fonte crua (quem le e' um shader). pre = tex e' PRE-multiplicada (staging/saida)."""
                blend_into(own_tex(k, store, rgba=True), tex, tex, 1.0, 0, flip=1, pre=pre, aout=2)

            def render_mix(pair, sc, frames, alpha, live):
                """MISTURA de uma cena -> uma das texturas de `pair` (ping-pong), que e' devolvida: cada fonte
                pela pilha dela, a imagem da cena e a calibracao por tela. sc = {overlays, bindings,
                grade}. live=False = a cena que SAI numa transicao: valores crus (sem suavizacao), sem previas."""
                sv = smv if live else (lambda key, v, start=None: v)
                tap_tex, mark_tex, mark_fundo, mark_ok, lane_out = grafo_vivo if live else \
                    grafo_fora.setdefault(pair[0], ({}, {}, {}, set(), {}))
                mv_st[0] = state if live else dict(state, bindings=sc.get('bindings') or {})
                lv = sc.get('lv')                            # PRE: a PROXIMA com os botoes e pads DELA (os do ar nao se mexem)
                pv = '' if live else None if lv is None else 'pre~'   # prefixo das miniaturas pedidas (None = esta mistura nao tem)
                if lv is not None:
                    mv_st[0].update(btn=lv.get('btn') or {}, btn_n=lv.get('btn_n') or {}, pre=1,
                                    ev={**(state.get('ev') or {}), **{k: (state.get('ev') or {}).get(k, 0) + n for k, n in dict(lv.get('ev_man') or {}).items()}})
                glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, pair[0], 0)
                glClear(GL_COLOR_BUFFER_BIT)
                oi = 0
                ovl, bindings = _graph(sc.get('overlays'), sc.get('bindings') or {})   # cena antiga = migrada; espelhos resolvidos
                src_auto = {_chkey(o) for o in ovl if o.get('auto')}
                src_id = {_chkey(o): o.get('id') for o in ovl if o.get('id') and not o.get('kind')}
                # raias que algum modulo le (ins): a saida delas fica guardada (lane_out); modulos que alguem le (ramo
                # '@id', ins '@id'): a saida deles fica em tap_tex. Lido antes de rodar (LACO, ou mais acima na mesa) / 'fb'
                # (a propria) = a do frame anterior — o atraso de 1 frame do feedback (LocalIn/LocalOut)
                lane_w, tap_w, need = _graph_wants(sc.get('bindings'), sc.get('overlays'), preview=pv)
                lane_want, tap_want = lane_w, tap_w
                if live:
                    live_taps[0] = tap_want
                sw = state.get('steps_want')            # dash v4: miniatura de cada modulo desse canal (so' enquanto pedida)
                step_key = sw[0] if live and sw and time.time() - sw[1] < 1.5 and \
                    time.perf_counter() - step_pv['t'] >= 1.0 / STEP_PV_HZ else None

                no_want = _no_wants(sc) if live else set()

                def grab_no(nid, tex):
                    """SINAL DO NO' (no:<id>): brilho medio da saida dele, 0..1 -> state['no:<id>'] (~20 Hz, leitura assincrona)."""
                    pv = no_pv.setdefault(nid, {'fbo': None, 'tex': None, 'wh': None, 't': 0.0})
                    if time.perf_counter() - pv['t'] < 0.05:
                        return
                    pv['t'] = time.perf_counter()
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0)
                    a_ = pv_grab(pv, 'no:' + nid, (0, 0, CMP_W, CMP_H), 32, 18)
                    if a_ is not None:
                        state['no:' + nid] = float((a_.astype(np.float32) @ np.float32([0.2126, 0.7152, 0.0722])).mean() / 255.0)
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])

                def bind_inputs(o, a_tex, key, bk, tframe, ftex):
                    """Entradas do item no programa ligado: rastreio, B/C (ins), a crua e A (u_texture_0 = a_tex)."""
                    if uniforms['track']:                   # shader le o rastreio (olhos, rosto...) -> pede essa fonte
                        _bind_track(uniforms, bk, tframe)
                    ins = o.get('ins') or ()
                    for i, (unit, loc) in enumerate(zip(INS_UNITS, uniforms['ins'])):
                        if loc >= 0:                        # sem ligacao / raia sem saida guardada ainda = a fonte
                            r = ins[i] if i < len(ins) else None
                            glActiveTexture(GL_TEXTURE0 + unit)
                            glBindTexture(GL_TEXTURE_2D, _ins_tex(r, key, lane_out, tap_tex, ftex))
                    if uniforms['src'] >= 0:
                        glActiveTexture(GL_TEXTURE0 + SRC_UNIT)
                        glBindTexture(GL_TEXTURE_2D, ftex)
                    glActiveTexture(GL_TEXTURE0)
                    glBindTexture(GL_TEXTURE_2D, a_tex)

                def bind_subject(bk, tframe, sjt):
                    """ASSUNTO (U2-Net) em QUALQUER atomo que le u_subject (PLANO_CONVERSA §9.3: declarar, nao proibir): liga e pede."""
                    if uniforms['subject_on'] < 0:
                        return
                    if tframe is not None:
                        subject_want[bk] = (time.time(), tframe)
                    glUniform1f(uniforms['subject_on'], 1.0 if sjt is not None else 0.0)
                    glActiveTexture(GL_TEXTURE0 + SUBJ_UNIT)
                    glBindTexture(GL_TEXTURE_2D, sjt[0] if sjt is not None else 0)
                    glActiveTexture(GL_TEXTURE0)

                def state_tex(w, h):
                    t = glGenTextures(1)
                    glBindTexture(GL_TEXTURE_2D, t)
                    for pn, pv in ((GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE),
                                   (GL_TEXTURE_MIN_FILTER, GL_LINEAR), (GL_TEXTURE_MAG_FILTER, GL_LINEAR)):
                        glTexParameteri(GL_TEXTURE_2D, pn, pv)
                    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA16F, w, h, 0, GL_RGBA, GL_FLOAT, None)
                    return t

                def clear_state(S):
                    """limpar (ATOMO v2 §6): o motor zera o buffer — estado zerado = vazio (regra do atomo)."""
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    for t in S['tex']:
                        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t, 0)
                        glClear(GL_COLOR_BUFFER_BIT)

                def run_state(h, o, key, oj, fxv, sk, trk_, a_tex, seed, rets, live, bk, tframe, ftex):
                    """ATOMO COM ESTADO (v2 §6): buffer duplo 16F proprio; PASSO FIXO (passos a cada 1/60 s de relogio,
                    acumulando a sobra, no maximo STATE_MAX_STEPS x por quadro); em cada passo o loop RETORNO (rets) age
                    no que recircula e depois as fases do atomo (u_vista 0, u_fase 0..F-1). Eventos semear/limpar =
                    contadores (o['estado'] = {semear: evento, limpar: evento} + /state-cmd). Devolve (knobs, textura)."""
                    est = h[4]['estado']
                    sid = (pv or '') + (o.get('id') or f'{key}|{oj}|{o["file"]}')
                    sh_ = max(8, int(round(1080 * est['escala'])))   # linhas / 1080: a MESMA forma em qualquer saida
                    sw_ = max(8, int(round(sh_ * CMP_W / max(1, CMP_H))))
                    S = st_bufs.get(sid)
                    if S is None or S['size'] != (sw_, sh_):
                        if S:
                            glDeleteTextures(S['tex'])
                        S = st_bufs[sid] = {'size': (sw_, sh_), 'tex': [state_tex(sw_, sh_), state_tex(sw_, sh_)],
                                            'cur': 0, 'acc': 1.0, 'ev': {}, 'f': -1, 'sem': False}
                        clear_state(S)
                    S['used'] = frame_n
                    use_program(h)
                    vals = set_uniforms(fxv, o.get('mod'), sk, trk_, seed=seed)
                    if (pv is None and pair is not lt['old']) or S['f'] == frame_n:   # previa / 2a vez no quadro: so' mostra (no PRE ela anda)
                        return vals, S['tex'][S['cur']]
                    S['f'] = frame_n
                    evs, man = mv_st[0].get('ev') or {}, (state.get('st_cmd') or {}).get(o.get('_seed') or o.get('id')) or {}   # botao do original vale nos espelhos
                    for op in ('semear', 'limpar'):
                        src_ = (o.get('estado') or {}).get(op)
                        c = (evs.get(src_, 0) if src_ else 0) + man.get(op, 0)
                        if op not in S['ev']:
                            S['ev'][op] = c                 # 1a vez: nao dispara pelo que ja' passou
                        elif c != S['ev'][op]:
                            S['ev'][op] = c
                            if op == 'limpar':
                                clear_state(S)
                            else:
                                S['sem'] = True
                    P = est['passos']
                    n, S['acc'] = _state_steps(S['acc'], sm_dt * (3 if pv else 1), P)   # (a previa roda 1 quadro em 3)
                    if not n:
                        return vals, S['tex'][S['cur']]
                    sdt = 1.0 / (60.0 * P)
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    glViewport(0, 0, sw_, sh_)
                    rprogs = [(r, rh) for r in rets if (rh := layer_program(r['file'])) and not rh[4]['estado']]
                    rvals = {}
                    for i in range(n):
                        for j, (r, rh) in enumerate(rprogs):   # LOOP RETORNO: o que recircula passa por ele antes do passo
                            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, S['tex'][1 - S['cur']], 0)
                            use_program(rh)
                            rvals[j] = set_uniforms(r.get('fx') or {}, r.get('mod'), ('ret', sid, r.get('id')) if sk else None, trk_,
                                                    seed=_atom_seed(r, key, 100 + j), dt=sdt, res=(sw_, sh_), agl=1.0, vals=rvals.get(j))
                            bind_inputs(r, S['tex'][S['cur']], key, bk, tframe, ftex)
                            glClear(GL_COLOR_BUFFER_BIT)
                            glDrawArrays(GL_TRIANGLES, 0, 3)
                            S['cur'] = 1 - S['cur']
                        use_program(h)
                        set_uniforms(fxv, seed=seed, trk=trk_, dt=sdt, res=(sw_, sh_), vals=vals)
                        bind_inputs(o, a_tex, key, bk, tframe, ftex)
                        if uniforms['semear'] >= 0:
                            glUniform1f(uniforms['semear'], 1.0 if S['sem'] else 0.0)
                        S['sem'] = False
                        for f in range(est['fases']):
                            if uniforms['fase'] >= 0:
                                glUniform1f(uniforms['fase'], float(f))
                            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, S['tex'][1 - S['cur']], 0)
                            glActiveTexture(GL_TEXTURE0 + STATE_UNIT)
                            glBindTexture(GL_TEXTURE_2D, S['tex'][S['cur']])
                            glActiveTexture(GL_TEXTURE0)
                            glClear(GL_COLOR_BUFFER_BIT)
                            glDrawArrays(GL_TRIANGLES, 0, 3)
                            S['cur'] = 1 - S['cur']
                    if uniforms['semear'] >= 0:
                        glUniform1f(uniforms['semear'], 0.0)
                    glViewport(0, 0, CMP_W, CMP_H)
                    return vals, S['tex'][S['cur']]

                def after_module(key, oj, o, tex):
                    """depois de cada modulo (rodou ou nao): guarda o tap (ramo) e a miniatura do passo (dash v4)."""
                    if live and o.get('id') in no_want:
                        grab_no(o['id'], tex)
                    if o.get('id') in tap_want:
                        copy_flip(tap_tex, o['id'], tex)
                    if key == step_key:
                        pw = min(STEP_PV_W, CMP_W)
                        glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                        glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0)
                        a_ = pv_grab(step_pv, f'st:{oj}', (0, 0, CMP_W, CMP_H), pw, max(2, int(round(pw * CMP_H / max(1, CMP_W)))))
                        if a_ is not None:
                            steps_img[oj] = (a_.tobytes(), a_.shape[1], a_.shape[0])
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])

                def fx_preview(key, tex, straight=False):
                    """miniatura do no' DEPOIS da pilha (/frame?which=fx), so' enquanto o dash pede. straight = tex tem alfa
                    DIRETO (corrente): a miniatura e' ela sobre preto (o transparente aparece vazio, como na saida)."""
                    if pv is None:
                        return
                    key = pv + key
                    quer = time.time() - (state.get('fx_want') or {}).get(key, 0) < 1.5 and time.perf_counter() - fx_pv['t'].get(key, 0) >= 1.0 / FX_PV_HZ
                    cel = atlas['cel'].get(key) if atlas['due'] else None   # o MAPA NOVO: a celula desta caixa no atlas
                    if not quer and cel is None:
                        return
                    if straight:
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                        blend_into(own_tex('pv', rgba=True), tex, tex, 1.0, 0, aout=4)
                        tex = own['pv']
                    if cel is not None:
                        try:
                            glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                            glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0)
                            atlas_blit(cel)
                        except Exception as e:
                            if not atlas.get('warned'):
                                print('atlas das previas indisponivel ->', e)
                                atlas['warned'] = True
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    if quer:
                        fx_pv['t'][key] = time.perf_counter()
                        try:
                            pw = min(FX_PV_W, CMP_W)
                            ph = max(2, int(round(pw * CMP_H / max(1, CMP_W))))
                            glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                            glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0)
                            a = pv_grab(fx_pv, 'fx:' + key, (0, 0, CMP_W, CMP_H), pw, ph)
                            if a is not None:
                                state.setdefault('fx_small', {})[key] = (a.tobytes(), a.shape[1], a.shape[0])
                        except Exception as e:                  # sem blit: fica sem previa com efeito (o dash cai na crua)
                            if not fx_pv.get('warned'):
                                print('previa com efeitos indisponivel ->', e)
                                fx_pv['warned'] = True
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])

                row_trk = {}

                def run_row(key, src_a, frame, ftex=None):
                    """Um no' de FONTE/ATOMO (ou os atomos DEPOIS da mistura de um staging/saida, com ftex = a mistura virada):
                    a pilha, a mascara da caixa e os taps. -> textura do resultado (RGBA, alfa DIRETO: a transparencia da fonte
                    e o recorte da mascara ja' estao no alfa e seguem pelo fio) | None."""
                    given = ftex is not None             # (os atomos DEPOIS da mistura: a crua deles e' a mistura)
                    if ftex is not None:
                        pass
                    elif frame is None:                     # RAMO (fileira '@id'): a fonte e' a saida do modulo id
                        ftex = tap_tex.get(re.sub(r'#\d+$', '', key)[1:])
                        if not ftex:                        # o modulo ainda nao rodou (ou sumiu): fica de fora
                            return None
                    else:
                        ftex = src_texture(key, frame)
                    pid = re.sub(r'#\d+$', '', key)[1:] if (not given and frame is None) else None
                    rb = bindings.get(key) or {}
                    mk_on = pid is not None and len(rb.get('shaders') or ()) == 1   # no' de 1 atomo lendo outro no': UM SOBRE O OUTRO
                    for i in (src_id.get(key), ((rb.get('shaders') or [{}])[0]).get('id')):
                        mark_ok.discard(i)                  # (refeita abaixo se este no' e' de atomo)
                    if mk_on:
                        p_full = ftex                       # a saida inteira do de antes (o fundo de quem desenha)
                        has_mk = pid in mark_ok
                        p_fundo = mark_fundo.get(pid) if has_mk else None
                        ftex = mark_tex[pid] if has_mk else ftex   # o atomo le SO' a marca do de antes (fonte/mistura: a imagem inteira)
                    drew = False
                    si = 0
                    lv = (1.0, 0.0)
                    steps_img = dict((state.get('steps_small') or {}).get('img') or {}) \
                        if key == step_key and (state.get('steps_small') or {}).get('key') == key else {}
                    if key in src_auto and frame is not None:   # AUTO-NIVEL: recalcula so' com frame NOVO (~30 Hz), ~1.5 s de suavizacao
                        e = auto_lv.get(key)
                        if e is None or e[1] is not frame:
                            auto_lv[key] = e = [_auto_levels(frame, WIDTH, HEIGHT, e[0] if e else None, 0.03), frame]
                        lv = e[0]
                    al = alpha.get(key) if frame is not None else None   # imagem com transparencia (PNG): o alfa ENTRA na corrente
                    if al is not None:
                        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_MASK)
                        glBindTexture(GL_TEXTURE_2D, lt['mask'])
                        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
                        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
                        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, WIDTH, HEIGHT, 0, GL_RGB, GL_UNSIGNED_BYTE, al)
                    blend_into(lt['src'][0], ftex, ftex, 1.0, 0, flip=1, lv=lv, mask=1 if al is not None else 0, aout=2)
                    b = bindings.get(key) or {}
                    mt = b.get('matte') or {}
                    mt_items = [x for x in mt.get('items') or () if not x.get('off')]
                    if mt_items:                            # MASCARA DA CAIXA: guarda a ENTRADA (passa fora da mascara)
                        blend_into(own_tex('m_in', rgba=True), lt['src'][0], lt['src'][0], 1.0, 0, aout=2)
                    # ASSUNTO: pilha com region (ou previa da mascara aberta) -> pede a mascara dessa fonte
                    bk, tframe = _track_root(key, frame, src_id, bindings, frames)   # caixa que le outra: rastreia a FONTE de origem
                    # A FONTE CRUA de um no' no meio da corrente = a fonte de VERDADE la' do comeco (antes era a entrada do proprio no':
                    # Misturar/Deslocar/Mascara sem fio no B misturavam a imagem com ela mesma = nao faziam nada). A ENTRADA continua ftex.
                    raw = src_texture(bk, tframe) if (not given and frame is None and tframe is not None) else ftex
                    trk_ = row_trk[key] = _trk(bk, tframe)
                    if tframe is not None and (any(o.get('region') for o in b.get('shaders') or []) or
                                              time.time() - (state.get('mask_want') or {}).get(key, 0) < 1.5):
                        subject_want[bk] = (time.time(), tframe)
                    sjm, sjt = subject_mask.get(bk), subj_tex.get(bk)
                    if sjm is not None and (sjt is None or sjt[1] is not sjm):
                        if sjt is None:
                            sjt = subj_tex[bk] = [glGenTextures(1), None]
                        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_MASK)
                        glBindTexture(GL_TEXTURE_2D, sjt[0])
                        for pn, pv in ((GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE),
                                       (GL_TEXTURE_MIN_FILTER, GL_LINEAR), (GL_TEXTURE_MAG_FILTER, GL_LINEAR)):
                            glTexParameteri(GL_TEXTURE_2D, pn, pv)
                        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
                        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, SUBJECT_DET, SUBJECT_DET, 0, GL_RGB, GL_UNSIGNED_BYTE,
                                     np.repeat(sjm[..., None], 3, axis=2))
                        sjt[1] = sjm
                    elif sjm is None:
                        sjt = None
                    for oj, o in enumerate(b.get('shaders') or []):
                        a = min(1.0, float(o.get('opacity', 0)))
                        if o.get('off'):
                            a = 0
                        rg = o.get('region')
                        if rg == 'subject' and sjt is None:     # sem mascara (ainda): assunto vazio
                            a = 0
                        sk = ('fx', key, oj, o['file']) if live else None   # suavizacao: liga/desliga/opacidade viram fade
                        a = sv(sk, a * fx_amt, 0.0)
                        if o.get('kick'):                       # kick no efeito: opacidade x kick (batida = 1, decai ate 0)
                            a *= state['kick']
                        om = (o.get('mod') or {}).get('opacity')
                        if om and a > 0.002:                    # MOVIMENTO na opacidade do atomo (pulsa, abaixa no kick...)
                            a = _mod_total(a / max(fx_amt, 1e-3), om, mv_st[0], trk_) * fx_amt
                        h = layer_program(o['file']) if a > 0.002 else None
                        if not h:                               # nao desenha: a corrente passa direto (o tap tambem)
                            after_module(key, oj, o, lt['src'][si])
                            continue
                        chain = o.get('in') != 'src'           # le o resultado dos de antes; so' 'src' le a fonte crua (antes: sem 'in' = crua,
                                                                # e a ultima peca cobria todas)
                        if chain:                               # (sem 'in' = pilha antiga: le a fonte crua)
                            blend_into(lt['chain'], lt['src'][si], lt['src'][si], 1.0, 0, flip=1, aout=2)   # A(st).a = a cobertura do fio
                        fxv = o['fx'] if isinstance(o.get('fx'), dict) else (b.get('fx') or {}).get(o['file']) or {}   # forcas da ENTRADA
                        a_tex = lt['chain'] if chain else raw
                        seed = _atom_seed(o, key, oj)
                        posts = _post_items(o, bindings)
                        est = h[4]['estado']
                        vals = None
                        if est:                                 # ATOMO COM ESTADO: passos fixos no buffer 16F dele; o loop
                            vals, stex = run_state(h, o, key, oj, fxv, sk, trk_, a_tex, seed, posts, live, bk, tframe, raw)
                            posts = ()                          # (post) dele e' RETORNO, ja' rodou dentro de cada passo
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['layer'], 0)
                        use_program(h)
                        set_uniforms(fxv, o.get('mod'), sk, trk_, seed=seed, vals=vals)
                        bind_inputs(o, a_tex, key, bk, tframe, raw)
                        bind_subject(bk, tframe, sjt)
                        if est:                                 # VISTA do estado (u_vista = 1): o que vai pro fio
                            glUniform1f(uniforms['vista'], 1.0)
                            glActiveTexture(GL_TEXTURE0 + STATE_UNIT)
                            glBindTexture(GL_TEXTURE_2D, stex)
                            glActiveTexture(GL_TEXTURE0)
                        glClear(GL_COLOR_BUFFER_BIT)
                        glDrawArrays(GL_TRIANGLES, 0, 3)
                        if est:
                            glUniform1f(uniforms['vista'], 0.0)
                        cur_l = lt['layer']
                        tops = []                               # EM CIMA (PLANO_CONVERSA §2): ligados, com opacidade e programa
                        for pj, pm in enumerate(posts):
                            pk = ('post', key, oj, pm.get('id')) if live else None
                            pa = sv(pk and pk + ('a',), min(1.0, float(pm.get('opacity', 1.0))) * fx_amt, 0.0)
                            om = (pm.get('mod') or {}).get('opacity')
                            if om and pa > 0.002:
                                pa = _mod_total(pa / max(fx_amt, 1e-3), om, mv_st[0], trk_) * fx_amt
                            ph = layer_program(pm['file']) if pa > 0.002 else None
                            if ph:
                                tops.append((pj, pm, pk, pa, ph))
                        stacked = bool(tops)
                        if stacked and h[4].get('marca') == 'mudanca':   # a MARCA de um FILTRO: a saida dele onde mudou a entrada
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            stack_into(lt['layer2'], 0, lt['layer'], inp=lt['src'][si])
                            cur_l = lt['layer2']
                        for pj, pm, pk, pa, ph in tops:         # cada um age na MARCA (a cor, o espaco, a memoria dela)
                            alt = lt['layer2'] if cur_l == lt['layer'] else lt['layer']
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            blend_into(lt['chain'], cur_l, cur_l, 1.0, 0, flip=1, aout=2)   # a marca topo->baixo, com o alfa (como o atomo le A)
                            pfx, pseed = pm.get('fx') or {}, _atom_seed(pm, key, 200 + pj)
                            pvals = pst = None
                            if ph[4]['estado']:                 # com MEMORIA em cima: o rastro da marca (Feedback = a linha deixa rastro)
                                pvals, pst = run_state(ph, pm, key, oj, pfx, pk, trk_, lt['chain'], pseed, (), live, bk, tframe, raw)
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['layer3'], 0)
                            use_program(ph)
                            set_uniforms(pfx, pm.get('mod'), pk, trk_, seed=pseed, vals=pvals)
                            bind_inputs(pm, lt['chain'], key, bk, tframe, raw)
                            bind_subject(bk, tframe, sjt)
                            if pst is not None:
                                glUniform1f(uniforms['vista'], 1.0)
                                glActiveTexture(GL_TEXTURE0 + STATE_UNIT)
                                glBindTexture(GL_TEXTURE_2D, pst)
                                glActiveTexture(GL_TEXTURE0)
                            glClear(GL_COLOR_BUFFER_BIT)
                            glDrawArrays(GL_TRIANGLES, 0, 3)
                            if pst is not None:
                                glUniform1f(uniforms['vista'], 0.0)
                            stack_into(alt, 2 if ph[4].get('troca') else 1, cur_l, top=lt['layer3'], a=pa)   # quem desenha: DENTRO
                            cur_l = alt
                        mode = dash_server.LAYER_BLENDS.index(o['blend']) if o.get('blend') in dash_server.LAYER_BLENDS else 0
                        um = 0
                        if rg and sjt is not None:              # so' dentro (2) / fora (3) do assunto
                            glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_MASK)
                            glBindTexture(GL_TEXTURE_2D, sjt[0])
                            um = 2 if rg == 'subject' else 3
                        if mk_on and not h[4].get('troca'):   # QUEM DESENHA na corrente: a marca nova = o desenho, dentro da de baixo
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            stack_into(own_tex('mk_d', rgba=True), 3, lt['src'][si], top=cur_l, a=a)
                            drew = True
                        blend_into(lt['src'][1 - si], lt['src'][si], cur_l, a, mode, mask=um, mth=_subject_params(b), dith=1,
                                   aout=5 if h[4].get('troca') and not stacked else 3)   # com algo EM CIMA: a marca POR CIMA da entrada
                        si = 1 - si
                        after_module(key, oj, o, lt['src'][si])
                    if mt_items:                            # MASCARA DA CAIXA (Matte TOP): atomos de mascara leem a ENTRADA
                        acc = None                          # e dao um cinza; 'e' = multiplica, 'ou' = o mais claro
                        for mj, x in enumerate(mt_items):
                            mh = layer_program(x['file'])
                            if not mh:
                                continue
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['layer'], 0)
                            use_program(mh)
                            set_uniforms(x.get('fx') or {}, x.get('mod'), ('mt', key, mj, x['file']) if live else None, trk_)
                            for i, (unit, loc) in enumerate(zip(INS_UNITS, uniforms['ins'])):   # Luma: a mascara vem de OUTRA caixa
                                if loc >= 0:
                                    r = (x.get('ins') or [None])[i] if i < len(x.get('ins') or ()) else None
                                    glActiveTexture(GL_TEXTURE0 + unit)
                                    glBindTexture(GL_TEXTURE_2D, _ins_tex(r, key, lane_out, tap_tex, raw))
                            if uniforms['track']:               # Rosto, Olhos, Corpo, Maos, Objeto
                                _bind_track(uniforms, bk, tframe)
                            if uniforms['subject_on'] >= 0:
                                if tframe is not None:
                                    subject_want[bk] = (time.time(), tframe)
                                glUniform1f(uniforms['subject_on'], 1.0 if sjt is not None else 0.0)
                                glActiveTexture(GL_TEXTURE0 + SUBJ_UNIT)
                                glBindTexture(GL_TEXTURE_2D, sjt[0] if sjt is not None else 0)
                            if uniforms['src'] >= 0:
                                glActiveTexture(GL_TEXTURE0 + SRC_UNIT)
                                glBindTexture(GL_TEXTURE_2D, raw)
                            glActiveTexture(GL_TEXTURE0)
                            glBindTexture(GL_TEXTURE_2D, ftex)
                            glClear(GL_COLOR_BUFFER_BIT)
                            glDrawArrays(GL_TRIANGLES, 0, 3)
                            nxt = 'm_b' if acc == 'm_a' else 'm_a'
                            if acc is None:
                                blend_into(own_tex(nxt), lt['layer'], lt['layer'], 1.0, 0)
                            else:
                                blend_into(own_tex(nxt), own_tex(acc), lt['layer'], 1.0, 4 if mt.get('op') == 'ou' else 3)
                            acc = nxt
                        if acc:
                            copy_flip(own, 'm', own_tex(acc))   # topo->baixo, como o u_mask do blend le
                            glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_MASK)
                            glBindTexture(GL_TEXTURE_2D, own['m'])
                            if mt.get('cut'):                   # RECORTAR: fora fica transparente NO ALFA (segue pelo fio)
                                blend_into(lt['src'][1 - si], lt['src'][si], lt['src'][si], 1.0, 0, mask=1, aout=2)
                            else:                               # fora da mascara passa a ENTRADA da caixa
                                blend_into(lt['src'][1 - si], own['m_in'], lt['src'][si], 1.0, 0, mask=1, aout=5)
                            si = 1 - si
                    if mk_on:                               # UM SOBRE O OUTRO: guarda marca + fundo; a saida = marca POR CIMA do fundo
                        m_lt = own['mk_d'] if drew else lt['src'][si]
                        fundo = p_full if drew else p_fundo
                        ids_ = [i for i in (src_id.get(key), ((rb.get('shaders') or [{}])[0]).get('id')) if i]
                        if any(i in tap_want for i in ids_):
                            for i in ids_:
                                copy_flip(mark_tex, i, m_lt)
                                mark_fundo[i] = fundo
                                mark_ok.add(i)
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                        if fundo is not None:
                            blend_into(own_tex('mk_f', rgba=True), fundo, fundo, 1.0, 0, flip=1, aout=2)   # o fundo em orientacao GL
                            blend_into(lt['src'][1 - si], own['mk_f'], m_lt, 1.0, 0, aout=3)
                            si = 1 - si
                        elif drew:
                            blend_into(lt['src'][1 - si], m_lt, m_lt, 1.0, 0, aout=2)
                            si = 1 - si
                        for i in ids_[1:]:                  # quem le o ATOMO ('@id do atomo') tambem recebe a saida inteira
                            if i in tap_want:
                                copy_flip(tap_tex, i, lt['src'][si])
                    if src_id.get(key) in tap_want:    # dash v5: alguem le o FIM desta caixa
                        copy_flip(tap_tex, src_id[key], lt['src'][si])
                    if live and src_id.get(key) in no_want:     # o FIM da caixa como sinal (no:<id da caixa>)
                        grab_no(src_id[key], lt['src'][si])
                    if key == step_key:
                        state['steps_small'] = {'key': key, 'n': len(b.get('shaders') or []), 'img': steps_img}
                        step_pv['t'] = time.perf_counter()
                    if key in lane_want:                        # saida da raia, virada topo->baixo, pra quem le (ins)
                        copy_flip(lane_out, key, lt['src'][si])
                    fx_preview(key, lt['src'][si], straight=True)
                    return lt['src'][si]

                nst = node_tex.setdefault(pair[0], {})      # staging/saida DESTA mistura (viva, a que sai, a previa)
                lay = lay_tex.setdefault(pair[0], {})
                by_key = {_chkey(o): o for o in ovl}
                row_ids = {o['id']: _chkey(o) for o in ovl if o.get('id') and not o.get('kind')}
                ix = dash_data.graph_index(ovl, bindings)
                lays = {row_ids[r] for o in ovl if o.get('kind') and _chkey(o) in need for L in o.get('layers') or ()
                        if not L.get('off') and (r := str(L.get('from') or '')[1:]) in row_ids}

                def bake(key, tex):
                    """FIM de uma fileira que uma CAMADA le -> textura propria RGBA linear (cor + alfa: transparencia da fonte,
                    recorte da mascara): o staging/saida mistura depois, na ordem DELE."""
                    t = own_tex(key, lay, rgba=True)
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    blend_into(t, tex, tex, 1.0, 0, aout=2)

                def layer_in(key, L):
                    """CAMADA L do staging/saida key -> (textura, opacidade ja' suavizada/movida, modo, flip, pre, snap) | None."""
                    ref = str(L.get('from') or '')[1:]
                    k = ix.get(ref)
                    if not k:
                        return None
                    flip = pre = snap = 0
                    if (by_key.get(k) or {}).get('kind'):   # outro staging (laco: o do quadro anterior)
                        src = nst.get(ref)
                        t, pre = (src[src[3]] if src else None), 1
                    elif row_ids.get(ref) == k:             # o FIM de uma fileira (cor + alfa)
                        t, snap = lay.get(k), 1
                    else:                                   # um atomo do meio (tap, topo->baixo)
                        t, flip = tap_tex.get(ref), 1
                    if t is None:
                        return None
                    a = sv(('lay', key, L['from']) if live else None, 0.0 if L.get('off') else min(1.0, float(L.get('opacity', 1.0))), 0.0)
                    om = (L.get('mod') or {}).get('opacity')
                    if om and a > 0.002:                    # MOVIMENTO na opacidade da camada (ducking: abaixa no kick)
                        a = _mod_total(a, om, mv_st[0], row_trk.get(k))
                    if live:                                # CAIXA-PRETA: a opacidade que valeu (o mais aberto se a fonte aparece 2x)
                        nm_ = os.path.basename(str(k))
                        bb_lay[nm_] = max(bb_lay.get(nm_, 0.0), a)
                        if L.get('off') and L.get('acao'):
                            bb_acao[nm_] = next(iter(L['acao'].values()))
                    if a <= 0.002:
                        return None
                    mode = dash_server.LAYER_BLENDS.index(L['blend']) if L.get('blend') in dash_server.LAYER_BLENDS else 0
                    return t, a, mode, flip, pre, snap

                def mix_node(o, key):
                    """STAGING / SAIDA: as camadas (opacidade, modo, lugar, movimento) numa textura PRE-MULTIPLICADA com a
                    cobertura no alfa (o vazio fica transparente: o staging entra como UMA camada em outro mixer), depois os
                    atomos DEPOIS da mistura. 3 texturas: a pronta do quadro anterior fica intacta (laco le ela)."""
                    e = nst.get(o['id'])
                    if e is None:
                        e = nst[o['id']] = [own_tex(0, {}, rgba=True, near=True) for _ in range(3)] + [0]
                    cur, nxt = [i for i in range(3) if i != e[3]]
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, e[cur], 0)
                    glClear(GL_COLOR_BUFFER_BIT)            # (0, 0, 0, 0): nada = transparente
                    for L in o.get('layers') or ():
                        q = layer_in(key, L)
                        if q:
                            blend_into(e[nxt], e[cur], q[0], q[1], q[2], flip=q[3], rect=_rect_uv(L.get('rect'), FULL_UV),
                                       pre=q[4], snap=q[5], aout=1)
                            cur, nxt = nxt, cur
                    if any(not x.get('off') for x in (bindings.get(key) or {}).get('shaders') or ()):   # ATOMOS DEPOIS DA MISTURA
                        copy_flip(own, 'nx', e[cur], pre=1)  # a mistura (alfa direto: o vazio continua vazio) vira a "fonte" deles
                        r = run_row(key, 1.0, None, ftex=own['nx'])
                        if r:
                            glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                            blend_into(e[nxt], r, r, 1.0, 0, aout=4)   # de volta PRE-multiplicada
                            cur = nxt
                    else:
                        fx_preview(key, e[cur])
                    e[3] = cur
                    if o['id'] in tap_want:        # um atomo le este staging ('@<id>')
                        copy_flip(tap_tex, o['id'], e[cur], pre=1)
                    if live and o['id'] in no_want:
                        grab_no(o['id'], e[cur])

                fr = {k: (a, f) for k, a, f in frames}
                has_fx = {k for k in by_key if k[:1] == '+' and any(not x.get('off') for x in (bindings.get(k) or {}).get('shaders') or ())}
                for key in dash_data.graph_order(ovl, bindings)[0]:   # cada no' DEPOIS de quem ele le
                    o = by_key[key]
                    if o.get('kind'):
                        if key in need and (o['kind'] == 'mix' or key in has_fx):
                            mix_node(o, key)
                    elif key in fr:
                        r = run_row(key, *fr[key])
                        if r and key in lays:
                            bake(key, r)
                for k_ in [k_ for k_ in nst if k_ not in {o['id'] for o in ovl if o.get('kind')}]:
                    glDeleteTextures(nst.pop(k_)[:3])
                for k_ in [k_ for k_ in lay if k_ not in lays]:
                    glDeleteTextures([lay.pop(k_)])
                glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                for o in ovl:                               # SAIDAS no PALCO: cada uma no rect dela (ausente = o palco inteiro)
                    if o.get('kind') != 'out' or _chkey(o) not in need:
                        continue
                    R = o.get('rect') or (0.0, 0.0, 1.0, 1.0)
                    ob = _rect_uv(R, cbox)                  # a saida na janela; a camada nao vaza dela
                    x0, y0 = max(ob[0], cbox[0]), max(ob[1], cbox[1])
                    clip = (x0, y0, max(1e-4, min(ob[0] + ob[2], cbox[0] + cbox[2]) - x0), max(1e-4, min(ob[1] + ob[3], cbox[1] + cbox[3]) - y0))
                    if _chkey(o) in has_fx:                 # atomos DEPOIS da mistura: a textura da saida, inteira
                        e = nst.get(o['id'])
                        if e:
                            blend_into(pair[1 - oi], pair[oi], e[e[3]], 1.0, 0, rect=ob, clip=clip, scr=scr_uv, pre=1)
                            oi = 1 - oi
                        continue
                    for L in o.get('layers') or ():         # sem atomos: cada camada DIRETO no palco (a mascara amostrada no
                        q = layer_in(_chkey(o), L)          # lugar final, como sempre foi — cena antiga sai igual)
                        if not q:
                            continue
                        r = L.get('rect') or (0.0, 0.0, 1.0, 1.0)
                        sr = (R[0] + r[0] * R[2], R[1] + r[1] * R[3], r[2] * R[2], r[3] * R[3])
                        blend_into(pair[1 - oi], pair[oi], q[0], q[1], q[2], flip=q[3], rect=_rect_uv(sr, cbox), clip=clip, scr=scr_uv, pre=q[4], snap=q[5])
                        oi = 1 - oi
                    if pv is not None and (time.time() - (state.get('fx_want') or {}).get(pv + _chkey(o), 0) < 1.5 or
                                           (atlas['due'] and pv + _chkey(o) in atlas['cel'])):   # (o atlas do mapa: so' no quadro da vez)
                        mix_node(o, _chkey(o))              # previa do no' SAIDA = a imagem DELA sozinha (antes: o palco ate' aqui); so' enquanto o dash pede
                # IMAGEM DA CENA (campo 'grade' do set; knobs no Palco do v2): o mesmo calibrar.frag na MISTURA
                # da cena -> antes da transicao (cada cena cruza com a sua) e da calibracao do telao. Neutro = sem passe.
                sg = sc.get('grade') or {}
                sfx = (sg.get('fx') or {}) if sg.get('on', 1) else {}
                sgh = layer_program(dash_server.GRADE_FRAG) if sfx else None
                if sgh and any(abs(float(sfx.get(n, d)) - d) > 1e-4 for n, d in sgh[3].items()):
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, pair[1 - oi], 0)
                    use_program(sgh)
                    set_uniforms(sfx, sk=('sg',) if live else None)
                    glUniform1i(uniforms['test'], 0)
                    glUniform1f(uniforms['dim'], 0.0)
                    glActiveTexture(GL_TEXTURE0)
                    glBindTexture(GL_TEXTURE_2D, pair[oi])
                    glClear(GL_COLOR_BUFFER_BIT)
                    glDrawArrays(GL_TRIANGLES, 0, 3)
                    oi = 1 - oi
                # CALIBRACAO POR TELA (SCREENS[i]['grade'], dash v2 > Saida): igualar paineis diferentes.
                # calibrar.frag na mistura inteira -> 'layer', e o blend so' deixa passar DENTRO da tela i
                # (forma livre). As telas antes dela vao pra longe (sa.xy = 1e6) so' pra manter o indice i =
                # a linha dela no u_poly. Antes da transicao (fixa por tela, os 2 lados ja' saem calibrados).
                if scr_rects:
                    for i, t in enumerate(_valid_screens(scr_)):
                        tfx = t[0].get('grade') or {}
                        th = layer_program(dash_server.GRADE_FRAG) if tfx else None
                        if not th or i >= len(scr_uv):
                            continue
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['layer'], 0)
                        use_program(th)
                        set_uniforms(tfx, sk=('scr', i) if live else None)
                        glUniform1i(uniforms['test'], 0)
                        glUniform1f(uniforms['dim'], 0.0)
                        glActiveTexture(GL_TEXTURE0)
                        glBindTexture(GL_TEXTURE_2D, pair[oi])
                        glClear(GL_COLOR_BUFFER_BIT)
                        glDrawArrays(GL_TRIANGLES, 0, 3)
                        far = ((1e6, 1e6, 1.0, 0.0), (0.0, 1.0, 0.0, 0.0))
                        blend_into(pair[1 - oi], pair[oi], lt['layer'], 1.0, 0, clip=cbox, scr=[far] * i + [scr_uv[i]])
                        oi = 1 - oi
                return pair[oi]

            bb_lay.clear()
            bb_acao.clear()
            atlas_tick()   # o MAPA NOVO: este quadro poe as caixas pedidas no atlas? (a PROXIMA, no PRE, entra no mesmo; lida no ciclo seguinte)
            mixed = render_mix(lt['out'], {'overlays': state.get('overlays'), 'bindings': state.get('bindings'),
                                           'grade': getattr(tuning, 'SCENE_GRADE', None)},
                               src_frames, _alpha_now, True)
            atlas_read()
            # PROTECAO DA SAIDA (Limiter; tuning.LIMITS; fase 0B 2026-12-03): mede a MISTURA a 16 px (leitura async, quase de
            # graca; ANTES de transicao/master/protecao — o ganho nao entra na conta) e, com estrobo, SUAVIZA NO TEMPO
            # (ANTIFLASH_SRC) em vez de escurecer tudo. O teto de brilho (bright < 1) continua no master (lim_g -> g_dim).
            lim = getattr(tuning, 'LIMITS', None) or {}
            if lim.get('on', 1):
                try:
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, mixed, 0)
                    img = pv_grab(lim_pv, 'lim', (0, 0, CMP_W, CMP_H), 16, max(2, int(round(16 * CMP_H / max(1, CMP_W)))))
                    if img is not None:
                        luma_mix[0] = float((img[..., 0] * 0.2126 + img[..., 1] * 0.7152 + img[..., 2] * 0.0722).mean()) / 255.0
                        lim_g[0] = limiter.step(time.monotonic(), luma_mix[0], float(lim.get('bright', 1.0)), bool(lim.get('flash', 1)),
                                                int(lim.get('limiar', 3) or 3), lin=_luma_lin(img))
                    k_af = antiflash_k(limiter.suave, float(lim.get('forca', 0.8)), sm_dt)
                    if k_af < 0.999:
                        if 'af0' not in own:                # textura nova (comeco, canvas mudou): o filtro comeca do quadro atual
                            af_st['ok'] = False
                        prv, nxt_ = own_tex('af%d' % af_st['i']), own_tex('af%d' % (1 - af_st['i']))
                        glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, nxt_, 0)
                        _use_basic(af_prog)
                        glUniform2f(af_u['u_res'], CMP_W, CMP_H)
                        glUniform1f(af_u['u_k'], k_af if af_st['ok'] else 1.0)
                        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_BASE)
                        glBindTexture(GL_TEXTURE_2D, prv)
                        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_LAYER)
                        glBindTexture(GL_TEXTURE_2D, mixed)
                        glDrawArrays(GL_TRIANGLES, 0, 3)
                        mixed, af_st['i'], af_st['ok'] = nxt_, 1 - af_st['i'], True
                    else:
                        af_st['ok'] = False
                except Exception as e:
                    if lim_pv.get('err') != str(e):
                        print('protecao da saida ->', e)
                        lim_pv['err'] = str(e)
                glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
            else:
                lim_g[0], limiter.why, limiter.suave, af_st['ok'] = 1.0, '', 0.0, False
            state['limit'] = {'g': round(lim_g[0], 2), 'why': limiter.why, 'suave': round(limiter.suave, 2),
                              'piscadas': limiter.piscadas()}
            for t_ in [t_ for t_ in tap_tex if t_ not in live_taps[0]]:   # modulo que ninguem mais le: solta o tap
                glDeleteTextures([tap_tex.pop(t_)])
            if frame_n % 120 == 0:   # ESTADO de atomo que saiu da cena (300 quadros sem uso): libera os buffers
                for k_ in [k_ for k_, S_ in st_bufs.items() if frame_n - S_.get('used', 0) > 300]:
                    glDeleteTextures(st_bufs.pop(k_)['tex'])
            def mix_fora(qual, sc, frames, alpha, mv):
                """uma cena FORA do ar (a que sai, a previa da PROXIMA), com os movimentos DELA"""
                antes = _mv_usa(mv)
                try:
                    return render_mix(lt[qual], sc, frames, alpha, False)
                finally:
                    _mv_usa(antes)
                    mv_st[0] = state
            mixed_from = mix_fora('old', old, old_frames, old_alpha, scene_tr['mv']) if old else None
            if not old and lt['old'][0] in grafo_fora:
                grafo_solta(lt['old'][0])
            if time.time() - state.get('cue_want', 0) > 3 and lt['cue'][0] in grafo_fora:
                grafo_solta(lt['cue'][0])
            if cue:
                try:
                    ctex = mix_fora('cue', cue, cue_frames, cue_alpha, cue_mv)
                    state['pre_mv'] = cue_mv[1]              # o sinal vivo dos movimentos dela (o painel no PRE)
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, ctex, 0)
                    pw = min(FX_PV_W, CMP_W)
                    a = pv_grab(cue_pv, 'cue', (0, 0, CMP_W, CMP_H), pw, max(2, int(round(pw * CMP_H / max(1, CMP_W)))))
                    if a is not None:
                        state['cue_small'] = (a.tobytes(), a.shape[1], a.shape[0])
                except Exception as e:
                    if cue_pv.get('err') != str(e):
                        print('previa da proxima cena ->', e)
                        cue_pv['err'] = str(e)
                glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
            # PREVIA FORA DO AR (dash v4, POST /try): versoes da pilha de UM canal, uma por frame (rodizio), no par
            # lt['cue'] (fora dos frames da previa da proxima cena); a saida nao muda. So' enquanto alguem le.
            tr = state.get('try')
            if tr and tr.get('v') and time.time() - tr.get('t', 0) < 1.5:
                if not cue:
                    try:
                        i = try_pv['i'] = (try_pv['i'] + 1) % len(tr['v'])
                        row = next((o for o in state.get('overlays') or [] if _chkey(o) == tr['key']), None)
                        if row:
                            tsc = {'overlays': [dict({k: v for k, v in row.items() if k not in ('rect', 'blend', 'off')}, opacity=1.0)],
                                   'bindings': dict(state.get('bindings') or {}, **{tr['key']: tr['v'][i]}), 'grade': None}
                            t_alpha = {}
                            ttex = render_mix(lt['cue'], tsc, _source_frames(tsc, t_alpha), t_alpha, False)
                            glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                            glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, ttex, 0)
                            pw = min(FX_PV_W, CMP_W)
                            a = pv_grab(try_pv, f'try:{i}', (0, 0, CMP_W, CMP_H), pw, max(2, int(round(pw * CMP_H / max(1, CMP_W)))))
                            if a is not None:
                                state.setdefault('try_small', {})[i] = (a.tobytes(), a.shape[1], a.shape[0])
                    except Exception as e:
                        if try_pv.get('err') != str(e):
                            print('previa fora do ar ->', e)
                            try_pv['err'] = str(e)
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
            elif state.get('try_small'):
                state.pop('try_small', None)
            # CALIBRACAO DA SAIDA (tuning.OUTPUT_GRADE, shaders/calibrar.frag): ligada e fora do
            # neutro (ou no padrao de teste) -> a imagem final (copia ou transicao) vai pra textura
            # `final` e o calibrar.frag a desenha na tela. Neutro = caminho de sempre, sem passe extra.
            # MASTER (dash v2, grade['master'] < 1) forca o passe mesmo com a calibracao desligada
            # (ai com os knobs no neutro); vira u_dim = 1 - master no calibrar.frag.
            grade = getattr(tuning, 'OUTPUT_GRADE', None) or {}
            g_on = bool(grade.get('on', 1))
            g_dim = 1.0 - min(1.0, max(0.0, float(grade.get('master', 1.0)))) * lim_g[0]   # x protecao (Limiter)
            if (state.get('light_scan') or {}).get('run'):   # mapeando as luzes: telao preto (a camera so' ve o rig)
                g_dim = 1.0
            g_test = g_on and bool(grade.get('test'))
            gh = layer_program(dash_server.GRADE_FRAG) if (g_on or g_dim > 1e-4) else None
            gfx = (grade.get('fx') or {}) if g_on else {}
            if gh and not (g_test or g_dim > 1e-4 or any(abs(float(gfx.get(n, d)) - d) > 1e-4
                                                         for n, d in gh[3].items())):
                gh = None
            # calibrada: a transicao fica em textura e a calibracao desenha na tela. `final` = a imagem
            # ANTES da calibracao.
            # com telao, "a tela" desses passes e' a textura `canvas` (o palco pronto) e o OUTPUT_MAP a
            # desenha no raster no fim
            def to_screen():
                if omap:
                    glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['canvas'], 0)
                else:
                    glBindFramebuffer(GL_FRAMEBUFFER, 0)

            final = mixed
            if scene_tr and gh:
                glBindFramebuffer(GL_FRAMEBUFFER, lt['fbo'])
                glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['layer'], 0)
                final = lt['layer']
            else:
                to_screen()
            if scene_tr:                                    # transicao de set: a cena que sai (VIVA) -> a nova
                use_trans_program(scene_tr['prog'])
                glUniform2f(tuni['res'], CMP_W, CMP_H)
                glUniform1f(tuni['progress'], min(1.0, (time.perf_counter() - scene_tr['t0'])
                                                  / max(0.001, scene_tr['ms'] / 1000.0)))
                glUniform1i(tuni['from'], LAYER_BLEND_UNIT_BASE)
                glUniform1i(tuni['to'], LAYER_BLEND_UNIT_LAYER)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_BASE)
                glBindTexture(GL_TEXTURE_2D, mixed_from if mixed_from is not None else mixed)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_LAYER)
                glBindTexture(GL_TEXTURE_2D, mixed)
                glClear(GL_COLOR_BUFFER_BIT)
                glDrawArrays(GL_TRIANGLES, 0, 3)
            elif not gh:                                    # copia (modo 0, a=1) a saida pra tela
                glClear(GL_COLOR_BUFFER_BIT)
                _use_basic(blend_prog)
                glUniform2f(blend_u['u_res'], CMP_W, CMP_H)
                glUniform1f(blend_u['u_a'], 1.0)
                glUniform1i(blend_u['u_mode'], 0)
                glUniform1i(blend_u['u_flip'], 0)
                glUniform1i(blend_u['u_use_mask'], 0)
                glUniform4f(blend_u['u_rect'], *FULL_UV)
                glUniform4f(blend_u['u_clip'], *FULL_UV)
                glUniform1i(blend_u['u_nscr'], 0)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_BASE)
                glBindTexture(GL_TEXTURE_2D, mixed)
                glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_LAYER)
                glBindTexture(GL_TEXTURE_2D, mixed)
                glDrawArrays(GL_TRIANGLES, 0, 3)
            if gh:                                          # final -> calibrar.frag -> tela
                to_screen()
                use_program(gh)
                set_uniforms(gfx, sk=('og',))
                glUniform1i(uniforms['test'], int(g_test))
                glUniform1f(uniforms['dim'], g_dim)
                glActiveTexture(GL_TEXTURE0)
                glBindTexture(GL_TEXTURE_2D, final)
                glClear(GL_COLOR_BUFFER_BIT)
                glDrawArrays(GL_TRIANGLES, 0, 3)
            if omap:                                        # OUTPUT MAP: palco pronto -> blocos do raster (a janela)
                glBindFramebuffer(GL_FRAMEBUFFER, 0)
                glViewport(0, 0, WIN_W, WIN_H)
                glClear(GL_COLOR_BUFFER_BIT)
                _use_basic(map_prog)
                ba, bb, bc = _map_uniforms(scr_rects, omap[2])
                glUniform2f(map_u['u_res'], WIN_W, WIN_H)
                glUniform4f(map_u['u_box'], *_canvas_box(WIN_W, WIN_H, omap[0], omap[1]))
                glUniform2f(map_u['u_rast'], omap[0], omap[1])
                glUniform1i(map_u['u_nblk'], len(scr_rects))
                glUniform4fv(map_u['u_ba'], len(scr_rects), ba)
                glUniform4fv(map_u['u_bb'], len(scr_rects), bb)
                glUniform4fv(map_u['u_bc'], len(scr_rects), bc)
                _tn = time.time(); _mi = state.get('map_ident')   # (revisao geral P2) padrao de teste por bloco / identificar (dash_server.map_test)
                glUniform1f(map_u['u_test'], 1.0 if (state.get('map_test') or 0) > _tn else 0.0)
                glUniform1f(map_u['u_ident'], float(_mi[0]) if _mi and _mi[1] > _tn else -1.0)
                glUniform1f(map_u['u_time'], _tn % 1000.0)
                glActiveTexture(GL_TEXTURE0 + POLY_UNIT)
                glBindTexture(GL_TEXTURE_2D, poly_tex[0])
                glActiveTexture(GL_TEXTURE0 + OUTPUT_MAP_UNIT)
                glBindTexture(GL_TEXTURE_2D, lt['canvas'])
                glDrawArrays(GL_TRIANGLES, 0, 3)
            glActiveTexture(GL_TEXTURE0)
            state['output']['shader'] = f'{len(src_frames)} fonte(s)'

            # SAIDA pro dash: ler antes do flip trocar o buffer, e so' quando alguem pede (o glReadPixels espera a GPU)
            t_pv = time.perf_counter()
            want_pv = time.time() - state.get('out_want', 0) < 1.5
            if want_pv and t_pv - out_pv_t[0] >= 1.0 / OUT_PREVIEW_HZ:
                if t_pv - out_pv_t[0] > 1.0:   # ninguem olhava: o guardado (e o que a placa ainda devolve: read_async anda um atras) e' de antes disso
                    state.pop('out_small', None)
                    out_pv['velho'] = True
                out_pv_t[0] = t_pv
                pw = OUT_PV_W if WIN_W > OUT_PV_W else WIN_W
                ph = max(2, int(round(pw * WIN_H / max(1, WIN_W))))
                small = None
                try:
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, 0)
                    small = pv_grab(out_pv, 'out', (0, 0, WIN_W, WIN_H), pw, ph)
                except Exception as e:                      # sem blit/PBO (driver velho): le inteira e reduz
                    if not out_pv.get('warned'):
                        print('previa da saida: blit indisponivel, lendo a janela inteira ->', e)
                        out_pv['warned'] = True
                    out_pv['wh'] = None
                    glBindFramebuffer(GL_FRAMEBUFFER, 0)
                    buf = glReadPixels(0, 0, WIN_W, WIN_H, GL_RGB, GL_UNSIGNED_BYTE)
                    st_ = max(1, -(-WIN_W // OUT_PV_W))
                    # OpenGL le de baixo pra cima — inverte pra topo->baixo (igual ao Source Image / ffmpeg)
                    small = np.frombuffer(buf, dtype=np.uint8).reshape(WIN_H, WIN_W, 3)[::st_, ::st_][::-1]
                glBindFramebuffer(GL_FRAMEBUFFER, 0)
                if small is not None and out_pv.pop('velho', False):
                    small = None
                if small is not None:
                    small = np.ascontiguousarray(small)
                    sh_, sw_ = small.shape[:2]
                    state['out_small'] = (small.tobytes(), sw_, sh_)

            def read_canvas():
                """liga o READ framebuffer no CANVAS pronto (o palco, sem o raster) e devolve a regiao (x0, y0,
                x1, y1): com telao a textura `canvas`; sem, a janela no retangulo do canvas (sem as barras)."""
                if omap:
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, lt['fbo'])
                    glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, lt['canvas'], 0)
                    return (0, 0, CMP_W, CMP_H)
                glBindFramebuffer(GL_READ_FRAMEBUFFER, 0)
                return (int(round(cbox[0] * WIN_W)), int(round(cbox[1] * WIN_H)),
                        int(round((cbox[0] + cbox[2]) * WIN_W)), int(round((cbox[1] + cbox[3]) * WIN_H)))

            # CAIXA-PRETA (src/caixa_preta.py; fase 0B): a SAIDA pronta a 16 px (async) -> luminancia; a ~10 Hz junta cada
            # multiplicador que pode escurecer e empurra no anel (barato: dicts pequenos). Escureceu sem culpado = retrato.
            try:
                img = pv_grab(out_lpv, 'outl', read_canvas(), 16, max(2, int(round(16 * FIT_H / max(1, FIT_W)))))
                if img is not None:
                    luma_out[0] = float((img[..., 0] * 0.2126 + img[..., 1] * 0.7152 + img[..., 2] * 0.0722).mean()) / 255.0
                    out_acc[0] += luma_out[0]
                    out_acc[1] += 1
            except Exception as e:
                if out_lpv.get('err') != str(e):
                    print('caixa-preta (leitura) ->', e)
                    out_lpv['err'] = str(e)
            glBindFramebuffer(GL_FRAMEBUFFER, 0)
            # a leitura async devolve o quadro ANTERIOR: os multiplicadores vao no retrato DAQUELE quadro (cxp_snap), senao
            # num estrobo a luz de um quadro casa com a opacidade de outro e o culpado sai errado
            tb_ = time.monotonic()
            try:
                if cxp_snap[0] and cxp_snap[0][0] == frame_n - 1:
                    l_ = out_acc[0] / out_acc[1] if out_acc[1] else luma_out[0]
                    out_acc[:] = [0.0, 0]
                    r_ = cxp.push(tb_, l_, *cxp_snap[0][1:], mistura=luma_mix[0])
                    if r_:
                        print('saida escureceu ->', r_['resumo'])
                        state['escureceu'] = cxp.ultimo()
                        state['escureceu_todos'] = cxp.todos()
                cxp_snap[0] = None
                if cxp.quer(tb_ + 0.02):
                    cxp_snap[0] = (frame_n, _entrada_luma(src_frames),
                                   _cxp_mult(grade, lim_g[0], scene_tr, bb_lay, (state.get('health') or {}).get('stale'),
                                             {os.path.basename(str(k_)): e_[0] for k_, e_ in auto_lv.items() if e_ and e_[0]}, limiter.suave),
                                   _cxp_info(limiter, scene_tr, state, bb_acao))
            except Exception as e:
                cxp_snap[0] = None
                if out_lpv.get('cerr') != str(e):
                    print('caixa-preta ->', e)
                    out_lpv['cerr'] = str(e)

            # WEBCAM VIRTUAL (tuning.VCAM -> vcam_thread): o palco pronto (sem o raster do telao) encaixado num
            # quadro 16:9 fixo com barras pretas, blit na GPU + PBO; a thread escreve o ultimo que ficou pronto
            vc = dash_data.vcam_cfg(getattr(tuning, 'VCAM', None))
            if vc['on'] and t_pv - vc_pv['t'] >= 1.0 / vc['fps']:
                vc_pv['t'] = t_pv
                try:
                    vw, vh = vc['w'], vc['h']
                    if vc_pv['wh'] != (vw, vh):
                        if vc_pv['fbo'] is None:
                            vc_pv['fbo'], vc_pv['tex'] = glGenFramebuffers(1), glGenTextures(1)
                        glBindTexture(GL_TEXTURE_2D, vc_pv['tex'])
                        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, vw, vh, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
                        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, vc_pv['fbo'])
                        glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, vc_pv['tex'], 0)
                        vc_pv['wh'] = (vw, vh)
                    sr = read_canvas()
                    sw, sh = max(1, sr[2] - sr[0]), max(1, sr[3] - sr[1])
                    k = min(vw / sw, vh / sh)
                    dw, dh = int(round(sw * k)), int(round(sh * k))
                    dx, dy = (vw - dw) // 2, (vh - dh) // 2
                    glBindFramebuffer(GL_DRAW_FRAMEBUFFER, vc_pv['fbo'])
                    glClear(GL_COLOR_BUFFER_BIT)
                    glBlitFramebuffer(*sr, dx, dy, dx + dw, dy + dh, GL_COLOR_BUFFER_BIT, GL_LINEAR)
                    glBindFramebuffer(GL_READ_FRAMEBUFFER, vc_pv['fbo'])
                    a = read_async('vcam', vw, vh)
                    if a is not None:
                        vcam_q['frame'] = a
                        vcam_q['ev'].set()
                except Exception as e:
                    if vc_pv.get('err') != str(e):
                        print('webcam virtual (leitura) ->', e)
                        vc_pv['err'] = str(e)
                glBindFramebuffer(GL_FRAMEBUFFER, 0)

            # PREVIA DO CANVAS (vista Palco do dash: cada tela mostra a regiao dela): o palco pronto, sem o
            # raster — com telao a textura `canvas`; sem, a janela no retangulo do canvas (sem as barras)
            if time.time() - state.get('cv_want', 0) < 1.5 and t_pv - cv_pv['t'] >= 1.0 / OUT_PREVIEW_HZ:
                cv_pv['t'] = t_pv
                try:
                    k = min(1.0, CV_PV_MAX / max(1, FIT_W, FIT_H))
                    pw, ph = max(2, int(round(FIT_W * k))), max(2, int(round(FIT_H * k)))
                    sr = read_canvas()
                    a = pv_grab(cv_pv, 'cv', sr, pw, ph)
                    if a is not None:
                        state['cv_small'] = (a.tobytes(), a.shape[1], a.shape[0])
                except Exception as e:                      # sem blit: o Palco fica sem previa
                    if not cv_pv.get('warned'):
                        print('previa do canvas indisponivel ->', e)
                        cv_pv['warned'] = True
                glBindFramebuffer(GL_FRAMEBUFFER, 0)

            # LUZES (tuning.LIGHTS, ver luzes.py): o canvas pronto (= o da previa cv) pequeno -> cor de cada
            # zona -> brilho pelo som (♪, mesmo _mod_value dos knobs) x master -> Art-Net a LIGHTS['fps']
            lcfg = getattr(tuning, 'LIGHTS', None) or {}
            req = state.pop('light_scan_req', None)
            if req and not (state.get('light_scan') or {}).get('run'):
                state['light_scan'] = {'run': 1, 'prog': 0.0, 'txt': 'começando'}
                threading.Thread(target=light_scan_thread, args=(req,), daemon=True).start()
            if lcfg.get('on') and lcfg.get('fixtures') and not (state.get('light_scan') or {}).get('run') and t_pv - lt_pv['t'] >= 1.0 / max(1, min(60, int(lcfg.get('fps', 40)))):
                lt_pv['t'] = t_pv
                try:
                    pw = min(LIGHT_PV_W, FIT_W)
                    ph = max(2, int(round(pw * FIT_H / max(1, FIT_W))))
                    sr = read_canvas()
                    img = pv_grab(lt_pv, 'luz', sr, pw, ph)
                    if img is not None:
                        lt_pv['tx'] = lt_pv['tx'] or luzes.Sender()
                        unis = luzes.dmx_frame(img, lcfg['fixtures'], lambda fx: _mod_value(1.0, fx.get('mod'), state),
                                               lt_pv['prev'], master=1.0 - g_dim, host=str(lcfg.get('host') or '255.255.255.255'),
                                               key_rgb=(state.get('tempo') or {}).get('key_rgb'))
                        lt_pv['tx'].send(unis)
                        state['lights_live'] = [[int(c) for c in (lt_pv['prev'].get(i) or [(0, 0, 0)])[0]]
                                                for i in range(len(lcfg['fixtures']))]   # 1a cor de cada aparelho (dash)
                except Exception as e:                      # config torta / sem rede: o video nao para por causa da luz
                    if lt_pv.get('err') != str(e):
                        print('luzes ->', e)
                        lt_pv['err'] = str(e)
                glBindFramebuffer(GL_FRAMEBUFFER, 0)

            # GRADE (tuning.SCENE_QUANT vale pra TODA acao discreta): o que o dash pediu em /grid espera a proxima
            # batida/compasso/frase; acao de fileira disparada por evento (o['acao'] = {liga, desliga}: nome do evento)
            # ja' cai no tempo do evento e vai na hora. Aplicar = dash_server.grid_apply numa thread (grava disco).
            pb_ = int(getattr(tuning, 'PHRASE_BARS', PHRASE_BARS) or PHRASE_BARS)
            evs = state.get('ev') or {}
            for o in state.get('overlays') or []:
                for verb, name in (o.get('acao') or {}).items():   # a FONTE: o ▶ do video; cena antiga: a caixa na SAIDA
                    ak = (o.get('id') or _chkey(o), verb)
                    c_ = evs.get(name, 0)
                    if ak in acao_mem and c_ > acao_mem[ak]:
                        if verb == 'tocar':   # (12-08) o EVENTO no ▶ do video: recomeca na marca (= um POST /vid; o leitor ve no _apply_play)
                            vg_ = state.setdefault('vgo', {})
                            vg_[o.get('file')] = vg_.get(o.get('file'), 0) + 1
                        elif verb == 'proxima':   # (12-20) o EVENTO na tecla ▶▶: o proximo da LISTA da fonte (o src_swap de sempre: um leitor, a ponte)
                            state.setdefault('grid_q', []).append({'op': 'src_next', 'id': o.get('id'), 'key': _chkey(o), 'unit': ''})
                        else:
                            state.setdefault('grid_q', []).append({'op': 'box_off', 'key': _chkey(o), 'unit': '',
                                                                   'off': int(verb == 'desliga' or (verb == 'alterna' and not o.get('off')))})
                    acao_mem[ak] = c_
                for L in o.get('layers') or ():                    # grafo: a CAMADA de um staging/saida
                    for verb, name in (L.get('acao') or {}).items():
                        ak = (_chkey(o), L.get('from'), verb)
                        c_ = evs.get(name, 0)
                        if ak in acao_mem and c_ > acao_mem[ak]:
                            state.setdefault('grid_q', []).append({'op': 'layer_off', 'node': _chkey(o), 'from': L.get('from'), 'unit': '',
                                                                   'off': int(verb == 'desliga' or (verb == 'alterna' and not L.get('off')))})
                        acao_mem[ak] = c_
            for bk, bv in (state.get('bindings') or {}).items():   # (fase 3: EVENTO VIRA CABO) o ATOMO: o LIGA alterna, o seletor anda
                for j, it in enumerate((bv or {}).get('shaders') or ()):
                    for verb, name in (it.get('acao') or {}).items():
                        ak = (bk, it.get('id') or j, verb)
                        c_ = evs.get(name, 0)
                        if ak in acao_mem and c_ > acao_mem[ak]:
                            if verb.startswith('opcao:'):
                                state.setdefault('grid_q', []).append({'op': 'opt_next', 'key': bk, 'j': j, 'file': it.get('file'), 'n': verb[6:], 'unit': ''})
                            else:
                                state.setdefault('grid_q', []).append({'op': 'fx_off', 'key': bk, 'j': j, 'file': it.get('file'), 'unit': '',
                                                                       'off': int(verb == 'desliga' or (verb == 'alterna' and not it.get('off')))})
                        acao_mem[ak] = c_
            gq = state.get('grid_q')
            if gq:
                nowm = time.monotonic()
                for g in list(gq):
                    if not _espera_a_batida(g, tp_, g.get('unit') or '', pb_, state['beats'], nowm):
                        gq.remove(g)
                        threading.Thread(target=dash_server.grid_apply, args=(g,), daemon=True).start()

            # TROCA QUANTIZADA (tuning.SCENE_QUANT = 'beat' | 'bar'; '' = na hora): o pedido espera a proxima
            # batida/'1' do compasso (ritmo.Tempo); sem tempo em que confiar, o proximo bumbo. Pedido novo substitui.
            pend = state.get('scene_pending')
            if pend and _espera_a_batida(pend, tp_, str(getattr(tuning, 'SCENE_QUANT', '') or '') if pend.get('transition') else '', pb_,
                                         state['beats'], time.monotonic()):
                pend = None                         # ainda nao chegou a batida
            elif pend and state.get('scene_pending') is pend:
                state.pop('scene_pending', None)
            if pend:
                # a cena que SAI segue viva na transicao (render_mix com os dados dela + fontes abertas).
                # ponytail: trocar NO MEIO de uma transicao larga a cena que ja' saia (corte nela); encadear
                # 3 cenas = guardar uma lista de 'old' em vez de uma
                old_sc = {'overlays': state.get('overlays'), 'bindings': state.get('bindings'),
                          'grade': getattr(tuning, 'SCENE_GRADE', None)} if pend.get('transition') else None
                try:
                    dash_server.apply_scene(pend['name'], defer=True)   # memoria agora; disco numa thread (sem perder frame)
                    print('set ->', pend['name'])
                except (KeyError, ValueError, OSError) as e:
                    print('set: nao aplicou', pend.get('name'), '->', e)
                else:
                    tpath, tms = _resolve_transition(dash_server.scene_transition_name(pend['name'])) \
                        if pend.get('transition') else (None, 0)
                    nb = float(getattr(tuning, 'TRANS_BEATS', 0) or 0)   # duracao em BATIDAS (0 = o ms do .glsl)
                    if tpath and nb > 0 and state.get('bpm'):
                        tms = nb * 60000.0 / state['bpm']
                    prog_t = trans_program(tpath) if tpath else None
                    scene_tr = {'prog': prog_t, 'ms': tms, 't0': time.perf_counter(), 'old': old_sc,
                                'nome': os.path.basename(tpath), 'mv': (copy.deepcopy(_MV), dict(MV_OUT)),
                                'limite': time.perf_counter() + TRANS_ESPERA_S} if prog_t and old_sc else None
                    sm_store.clear()
                    sm_entra[0] = now_t + 0.3
                    if scene_tr:
                        grafo_passa(layer_targets())
                        _ponte.clear()                      # (ids iguais nas duas cenas: a ponte punha o quadro da velha na nova)
                        state['scene_from'] = old_sc        # _sync_overlays mantem as fontes dela abertas

            lat_c = LAT['c']
            if lat_c is not None:                   # MEDIDOR DE ATRASO (lat_thread): a saida vira preto/branco
                glBindFramebuffer(GL_FRAMEBUFFER, 0)
                glClearColor(lat_c, lat_c, lat_c, 1.0)
                glClear(GL_COLOR_BUFFER_BIT)
                glClearColor(0.0, 0.0, 0.0, 0.0)
            tarde = bool(getattr(tuning, 'QUADRO_TARDE', 1))   # 0 = o ritmo de antes (relogio, troca na fila do driver)
            if tarde:
                glFinish()                          # (quadro tarde) a GPU acabou este quadro: o trabalho medido = CPU + GPU
            t_done = time.perf_counter()
            pygame.display.flip()
            if tarde:
                glFinish()                          # espera a TROCA acontecer (com vsync = o vblank): nada fica na fila do driver
            t_v = time.perf_counter()
            if lat_c is not None:
                t_lat = time.monotonic()
                if LAT['shown'] != lat_c:
                    LAT['tc'], LAT['shown'] = t_lat, lat_c
                if LAT['t1'] is not None and LAT['t2'] is None and LAT['snap'] >= LAT['t1']:
                    LAT['t2'] = t_lat
            try:
                fps_t = max(10, min(240, int(getattr(tuning, 'OUTPUT_FPS', 60) or 60)))
            except (TypeError, ValueError):
                fps_t = 60
            # RITMO. Com vsync (VSYNC['per']): o proximo quadro COMECA o mais tarde possivel antes do vblank em que ele vai
            # aparecer (late_start; ver VSYNC). Sem: prazo absoluto do relogio (o clock.tick do pygame conta em ms inteiros:
            # 16 em vez de 16,67 -> ~62 fps num monitor de 60 = um tranco a cada meio segundo); atrasou mais de 1 quadro =
            # recomeca daqui (sem rajada pra "recuperar"). Nos dois: dorme ate' perto e fecha o ultimo pedaco no relogio
            # (o sleep do SO erra uns 0,1-1 ms).
            per = 1.0 / fps_t
            work = max(0.0, t_done - pace_t[0])
            work_ms[0] = work_ms[0] * 0.9 + min(1000.0, work * 1000.0) * 0.1   # (revisao geral R5) o TRABALHO do quadro (CPU + GPU), sem a espera do ritmo
            work_hist.append(work)
            if tarde:
                VSYNC['fw'] = VSYNC['fw'] * 0.98 + (t_v - t_done) * 0.02
            if VSYNC['per'] and VSYNC['fw'] < 0.00025:   # a troca parou de esperar o vblank (driver/compositor): volta pro relogio
                VSYNC['per'] = None
                print('saida: a troca parou de esperar o vblank — ritmo pelo relogio', flush=True)
            t_now = time.perf_counter()
            if VSYNC['per'] and tarde:
                VSYNC['m'] = late_margin(VSYNC['m'], t_v - VSYNC['tv'], per, VSYNC['per'])
                nxt = max(t_now, late_start(t_v, per, VSYNC['per'], work_hist, VSYNC['m']))
            else:
                nxt = pace_t[0] + per
                if nxt < t_now - per:
                    nxt = t_now
            VSYNC['tv'] = t_v
            if nxt - t_now > 0.0012:
                time.sleep(nxt - t_now - 0.0008)
            while time.perf_counter() < nxt:
                pass
            pace_t[0] = nxt
            clock.tick()                            # so' registra (get_fps); sem limite aqui
            frame_n += 1
            if frame_n % 15 == 0:
                state['output']['fps'] = round(clock.get_fps(), 1)
                state['output']['ms'] = round(work_ms[0], 1)   # ms de trabalho por quadro (media); > 1000/alvo = nao da' conta
                state['output']['fps_target'] = fps_t
                # dims originais da midia ativa (botao "tamanho da mídia" no dash). So le o cache:
                # _probe_dims ja rodou quando a midia abriu; ffprobe aqui travaria o render.
                v = state['video']
                dims = _dims_cache.get(v['path']) if v and v.get('mode') == 'media' else None
                state['output']['media_dims'] = list(dims) if dims else None
                at = state.get('audio_t')
                state['health'] = {'audio_age': round(time.monotonic() - at, 1) if at else None,
                                   'audio_err': state.get('audio_err'), 'stale': _stale_sources()}
        except Exception as ex:
            if fail_msg != repr(ex) or time.monotonic() - fail_log > 10.0:   # o mesmo erro: no maximo 1 aviso a cada 10 s
                fail_msg, fail_log = repr(ex), time.monotonic()
                print('quadro com erro (largado; a saida segue no ultimo quadro bom):', flush=True)
                traceback.print_exc()
            fail_t = fail_t or time.monotonic()
            if time.monotonic() - fail_t > FRAME_FAIL_S:
                print(f'quadro com erro ha {FRAME_FAIL_S:.0f} s seguidos: fechando pro show.sh reabrir', flush=True)
                raise
            time.sleep(1.0 / 60)
        else:
            fail_t = None

    # da um instante pras threads daemon (audio_thread) notarem running=False e rodarem
    # seu "finally" (ex. sair da tela alternada) antes do processo sumir de baixo delas
    time.sleep(0.15)
    pygame.quit()


def _selfcheck():
    """Sem GL: so o cache de imagem parada. Precisa do ffmpeg (dep do app de qualquer jeito)."""
    import tempfile
    # canvas encaixado na janela: 16:9 numa janela 4:3 = barras em cima/embaixo; 4:3 em 16:9 = dos lados
    ok = lambda a, b: all(abs(x - y) < 1e-6 for x, y in zip(a, b))
    # QUADRO TARDE: comeca o p90 do trabalho + a folga antes do vblank; fps pedido = numero inteiro de vblanks
    vb = 1 / 60
    w = [0.004] * 9 + [0.010]                                    # um quadro lento em 10 nao puxa o p90
    assert abs(late_start(1.0, 1 / 60, vb, w) - (1.0 + vb - 0.010 - LATE_MARGIN_S)) < 1e-9
    assert abs(late_start(1.0, 1 / 60, vb, [0.004] * 20) - (1.0 + vb - 0.006)) < 1e-9
    assert abs(late_start(1.0, 1 / 30, vb, [0.004] * 20) - (1.0 + 2 * vb - 0.006)) < 1e-9   # 30 em 60 Hz: 2 vblanks
    assert abs(late_start(1.0, 1 / 24, vb, [0.004] * 20) - (1.0 + 2 * vb - 0.006)) < 1e-9   # 24 -> 2 vblanks (30 fps)
    assert abs(late_start(1.0, 1 / 60, 1 / 75, [0.004] * 20) - (1.0 + 1 / 75 - 0.006)) < 1e-9   # 75 Hz: 1 vblank
    assert late_start(1.0, 1 / 60, vb, [0.5] * 20) == 1.0 + 0.001   # nao da' conta: comeca logo depois da troca
    assert late_start(1.0, 1 / 60, vb, []) < 1.0 + vb               # sem historico: meio quadro antes
    assert late_start(1.0, 1 / 60, vb, [0.0] * 5) == 1.0 + vb - LATE_MARGIN_S - 0.001
    assert late_start(1.0, 1 / 60, vb, [0.004] * 20, 0.005) == 1.0 + vb - 0.009    # a folga entra no lead
    assert abs(late_margin(0.002, 2 * vb, 1 / 60, vb) - 0.0035) < 1e-12              # perdeu um vblank: +1,5 ms
    assert late_margin(0.002, vb, 1 / 60, vb) == LATE_MARGIN_S                       # nunca abaixo do minimo
    assert late_margin(0.005, vb, 1 / 60, vb) < 0.005                                # sem perder: desce devagar
    assert late_margin(0.003, 2 * vb, 1 / 30, vb) < 0.003 and late_margin(0.003, 3 * vb, 1 / 30, vb) > 0.003
    assert late_margin(0.005, 1.0, 1 / 60, vb) == 0.005                              # pausa longa: nao conta
    assert late_margin(0.0099, 2 * vb, 1 / 60, vb) == 0.6 * vb                       # teto: 60% do quadro
    assert ok(_canvas_box(1600, 900, 1920, 1080), FULL_UV)
    assert ok(_canvas_box(800, 600, 1600, 900), (0, 0.125, 1, 0.75))
    assert ok(_canvas_box(1600, 900, 800, 600), (0.125, 0, 0.75, 1))
    assert ok(_rect_uv(None, (0.125, 0, 0.75, 1)), (0.125, 0, 0.75, 1))
    # ESPERAR A BATIDA: com tempo = a fronteira do relogio; sem = o proximo bumbo, ou 1 s; '' = na hora
    tp = ritmo.Tempo()
    tp.bpm, tp.t0, tp.certo = 120.0, 0.0, True
    vai = lambda unit, passos: next((t for t, b in passos if not _espera_a_batida(p_, tp, unit, 8, b, t)), None)
    passos = [(10.1 + i / 60, 5.0 + (i >= 20)) for i in range(400)]   # um bumbo em 10,43
    p_ = {}; assert abs(vai('beat', passos) - 10.5) < 0.02 and 'bumbo' not in p_, p_
    p_ = {}; assert abs(vai('bar', passos) - 12.0) < 0.02
    p_ = {}; assert vai('', passos) == 10.1
    tp.certo = False
    for u_ in ('beat', 'bar', 'phrase'):
        p_ = {}; assert abs(vai(u_, passos) - 10.4333) < 0.01, ('sem tempo: no bumbo', u_, p_)
        p_ = {}; assert abs(vai(u_, [(t, 5.0) for t, _ in passos]) - 11.1) < 0.02, ('sem tempo nem bumbo: 1 s', u_, p_)
    tp.manual = True
    p_ = {}; assert abs(vai('bar', passos) - 12.0) < 0.02, 'o TAP vale como tempo'
    # caixa que le OUTRA caixa rastreia a fonte de origem (mascara Rosto/Olhos numa caixa '@id' nao fica vazia)
    _fr = object()
    _ids = {'webcam:/dev/video0#2': 'cA', '@cA': 'cB', '@cB': 'cC'}
    _bd = {'webcam:/dev/video0#2': {'shaders': [{'file': 'x.frag', 'id': 'm1'}]}}
    _frs = [('webcam:/dev/video0#2', 1, _fr), ('@cA', 1, None), ('@cB', 1, None), ('@m1', 1, None)]
    assert _track_root('@cB', None, _ids, _bd, _frs) == ('webcam:/dev/video0', _fr), 'cadeia de 2 caixas'
    assert _track_root('@m1', None, _ids, _bd, _frs) == ('webcam:/dev/video0', _fr), 'ramo do meio (modulo)'
    assert _track_root('webcam:/dev/video0#2', _fr, _ids, _bd, _frs) == ('webcam:/dev/video0', _fr)
    assert _track_root('@sumiu', None, _ids, _bd, _frs) == ('@sumiu', None)
    # telas: portal = 2 colunas 1x4 m (256x1024) + faixa 4x1 m (1024x256) em cima -> canvas 4x5 m
    arco = [{'x': 0, 'y': 1, 'w': 1, 'h': 4, 'pw': 256, 'ph': 1024}, {'x': 3, 'y': 1, 'w': 1, 'h': 4, 'pw': 256, 'ph': 1024},
            {'x': 0, 'y': 0, 'w': 4, 'h': 1, 'pw': 1024, 'ph': 256}, {'x': 'ruim'}]
    cw, ch, rs = _stage(arco, 800, 600)
    assert (cw, ch) == (1024, 1280) and len(rs) == 3, (cw, ch, rs)
    assert ok(rs[1][0], (0.75, 0.2, 0.25, 0.8)) and ok(rs[2][0], (0, 0, 1, 0.2))
    assert ok(rs[2][1] + rs[2][2] + rs[2][3], (0, 0, 1, 0, 0, 0.2)) and rs[2][4] is None
    # forma livre: faixa 4x1 girada 90 graus = coluna 1x4 (canvas = o contorno girado); triangulo
    rr = _stage([dict(arco[2], rot=90)], 800, 600)[2]
    assert ok(rr[0][0], (0, 0, 1, 1)) and ok(rr[0][1], (1, 0)) and ok(rr[0][2], (0, 1)) and ok(rr[0][3], (-1, 0)), rr
    sa, sb = _blend_scr(rr)[0]                       # inversa: canto de cima a direita do canvas = (u, v) (0, 0)
    assert ok(sa, (1, 0, 0, 1)) and ok(sb, (-1, 0, 0, 0)), (sa, sb)
    tri = [dict(arco[2], poly=[[0, 1], [0.5, 0], [1, 1]])]
    pt = _poly_tex(_stage(tri, 800, 600)[2])
    assert pt.shape == (16, 32, 4) and tuple(pt[0, 1]) == (128, 0, 0, 0) and not pt[1].any()
    assert _blend_scr(_stage(tri, 800, 600)[2])[0][1][2] == 3
    assert _stage([], 800, 600) == (800, 600, [])   # sem telas: canvas = janela
    # TELAO (pixel map ligado): o canvas continua o PALCO; cada tela com ox/oy vira um bloco do raster
    # (pw x ph; orot = deitado: ocupa ph x pw), alinhado com as shapes do _stage; sem ox/oy = fora
    blocos = [dict(arco[0], ox=0, oy=0, rot=30), dict(arco[2], ox=256, oy=0, orot=90, poly=[[0, 0], [1, 0], [0, 1]]), arco[1], {'x': 'ruim'}]
    pm = {'on': 1, 'w': 1920, 'h': 1080}
    assert _raster({'on': 0, 'w': 1920, 'h': 1080}) is None and _raster({'on': 1, 'w': 8, 'h': 8}) is None
    assert _stage(blocos, 800, 600)[:2] == _stage(blocos, 800, 600, MAX_CANVAS_PX)[:2] != (1920, 1080)   # canvas = palco
    rw, rh, bl = _out_blocks(blocos, pm)
    assert (rw, rh) == (1920, 1080) and bl == [(0, 0, 256, 1024, 0), (256, 0, 256, 1024, 1), None], bl
    assert _out_blocks(blocos, dict(pm, on=0)) is None and _out_blocks([arco[1]], pm) is None   # desligado / sem blocos
    ba, bb, bc = _map_uniforms(_stage(blocos, 800, 600)[2], bl)
    assert ba.shape == (12,) and tuple(ba[4:8]) == (256, 0, 256, 1024) and not ba[8:].any()
    assert tuple(bc[4:8])[2:] == (1, 3) and bc[3] == 0                    # quartos de giro, pontos do poligono
    cw, ch, _ = _stage([{'x': 0, 'y': 0, 'w': 10, 'h': 1, 'pw': 8000, 'ph': 800}], 800, 600, 1000 * 100)
    assert (cw, ch) == (1000, 100), (cw, ch)                              # teto de area: a densidade cai por igual
    assert ok(_rect_uv([0.5, 0, 0.5, 0.5], FULL_UV), (0.5, 0.5, 0.5, 0.5))   # canto de CIMA a direita
    p = os.path.join(tempfile.mkdtemp(), 't.png')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=320x240',
                    '-frames:v', '1', p], check=True)
    v = {'path': p, 'fit': 'fill'}
    a = _decode_still(v)
    assert a is not None and a.shape == (FRAME_SIZE,), a
    assert _decode_still(v) is a, 'segundo decode nao veio do cache'
    assert int(a[0]) > 200 and int(a[1]) < 60 and int(a[2]) < 60, a[:3].tolist()  # vermelho
    os.remove(p)
    # FUNDO (2026-12-17): imagem transparente sobre claro/escuro; o logo BRANCO no claro tem que sumir inteiro (sem contorno escuro na borda)
    import cv2
    im = np.zeros((900, 900, 4), np.uint8)
    cv2.circle(im, (450, 450), 300, (255, 255, 255, 255), -1, cv2.LINE_AA)
    im[im[..., 3] > 0, :3] = 255                # (o cv2 escurece a COR da borda junto com o alfa; um PNG de SVG tem a cor inteira)
    cv2.imwrite(p, im)
    v = {'path': p, 'fit': 'fit'}
    kf = (p, 'fit', FIT_W, FIT_H)
    _decode_still(v)
    cl, es, meio = _still_fundo[kf]['claro'], _still_fundo[kf]['escuro'], (HEIGHT // 2 * WIDTH + WIDTH // 2) * 3
    # ponytail: folga, nao valor exato: o premultiply do ffmpeg novo (o do CI Windows / do instalador) arredonda o branco cheio pra 254
    # e a borda no claro pra 252 (o 6.1 do Ubuntu: 255 e 253); o contorno do erro = 213
    assert int(cl.min()) >= 245, ('branco no claro: sobrou contorno', int(cl.min()))
    assert int(es[0]) <= 2 and int(es[meio]) >= 250, ('escuro: preto em volta, o desenho inteiro', int(es[0]), int(es[meio]))
    os.remove(p)
    for d in (_still_cache, _still_alpha, _still_fundo):
        d.pop(kf, None)
    print('native_synth still-cache self-check ok')

    # --- PONTE: trocou o arquivo da fonte e o novo ainda nao tem quadro = o ultimo da antiga, ate' PONTE_S ---
    f1, f2 = np.zeros(FRAME_SIZE, np.uint8), np.ones(FRAME_SIZE, np.uint8)
    assert _ponte_frame('t1', None, None, 10.0) == (None, None), 'fonte que nunca teve quadro: nada'
    assert _ponte_frame('t1', f1, None, 10.0)[0] is f1 and _ponte_frame('t1', None, None, 12.9)[0] is f1, 'a ponte segura o ultimo'
    assert _ponte_frame('t1', None, None, 13.1)[0] is None, 'PONTE_S: nao segura pra sempre'
    assert _ponte_frame('t1', f2, None, 13.2)[0] is f2 and _ponte_frame(None, None, None, 13.3)[0] is None
    _ponte.clear()
    # --- midia do set ativo / solta na pasta entra na mistura ---
    global MEDIA_DIR
    _md0, MEDIA_DIR = MEDIA_DIR, tempfile.mkdtemp()
    os.makedirs(os.path.join(MEDIA_DIR, 'S1'))
    for n in ('a.mp4', 'b.mp4', 'c.mp4', 'd.mp4', 'e.png'):
        open(os.path.join(MEDIA_DIR, 'S1', n), 'wb').write(b'')
    _keep = {k: getattr(tuning, k, None) for k in
             ('MEDIA', 'MEDIA_SET')}
    tuning.MEDIA = [{'name': 'a', 'file': 'S1/a.mp4', 'kind': 'video'},
                   {'name': 'b', 'file': 'S1/b.mp4', 'kind': 'video'},
                   {'name': 'c', 'file': 'S1/c.mp4', 'kind': 'video'},
                   {'name': 'd', 'file': 'S1/d.mp4', 'kind': 'video'},
                   {'name': 'e', 'file': 'S1/e.png', 'kind': 'image'},   # imagem -> fora do pool
                   {'name': 'x', 'file': 'S2/x.mp4', 'kind': 'video'}]   # outro set -> fora
    tuning.MEDIA_SET = 'S1'
    open(os.path.join(MEDIA_DIR, 'S1', 'solta.mp4'), 'wb').write(b'')   # na pasta, fora de MEDIA (como a galeria mostra)
    _ov = state.get('overlays')
    state['overlays'] = [{'file': 'S1/solta.mp4', 'opacity': 1.0}]
    it = _overlay_items()
    assert it and it[0][0]['kind'] == 'video', ('midia solta posta na mesa tem que entrar na mistura', it)
    state['overlays'] = _ov
    for k, val in _keep.items():
        setattr(tuning, k, val) if val is not None else delattr(tuning, k)
    MEDIA_DIR = _md0
    print('native_synth pool self-check ok')

    # --- transicoes: harness, // ms:, e resolucao (arquivo -> none -> arquivo sumido) ---
    w = _wrap_transition('vec4 transition(vec2 uv){ return getToColor(uv); }')
    assert 'getFromColor' in w and 'getToColor' in w and 'void main' in w, w
    global TRANS_DIR
    _td0, TRANS_DIR = TRANS_DIR, tempfile.mkdtemp()
    open(os.path.join(TRANS_DIR, 'fade.glsl'), 'w', encoding='utf-8').write('// ms: 250\nvec4 transition(vec2 uv){return vec4(0.0);}\n')
    assert _transition_ms(os.path.join(TRANS_DIR, 'fade.glsl')) == 250
    _tk = {k: getattr(tuning, k, None) for k in ('MEDIA', 'MEDIA_SET', 'TRANSITION_DEFAULT')}
    assert _resolve_transition('fade.glsl')[1] == 250
    assert _resolve_transition('none') == (None, 0) and _resolve_transition('') == (None, 0)
    assert _resolve_transition('sumiu.glsl') == (None, 0)                           # arquivo sumido
    assert _resolve_transition('../fade.glsl')[0] == os.path.join(TRANS_DIR, 'fade.glsl')  # basename: sem sair da pasta
    for k, val in _tk.items():
        setattr(tuning, k, val) if val is not None else delattr(tuning, k)
    TRANS_DIR = _td0
    print('native_synth transitions self-check ok')

    # --- camadas: ordem de baixo pra cima, opacidade, set ativo, camada fria pulada ---
    _md0, MEDIA_DIR = MEDIA_DIR, tempfile.mkdtemp()
    os.makedirs(os.path.join(MEDIA_DIR, 'default'))
    os.makedirs(os.path.join(MEDIA_DIR, 'S2'))
    for f in ('default/a.png', 'default/b.png', 'default/v.mp4', 'S2/c.png'):
        open(os.path.join(MEDIA_DIR, f), 'wb').write(b'x')
    _tk = {k: getattr(tuning, k, None) for k in ('MEDIA', 'MEDIA_SET')}
    tuning.MEDIA = [{'name': 'a', 'file': 'default/a.png', 'kind': 'image'},
                   {'name': 'b', 'file': 'default/b.png', 'kind': 'image'},
                   {'name': 'v', 'file': 'default/v.mp4', 'kind': 'video'},
                   {'name': 'c', 'file': 'S2/c.png', 'kind': 'image'}]
    tuning.MEDIA_SET = 'default'
    key = lambda f: (os.path.join(MEDIA_DIR, f), 'fill', FIT_W, FIT_H)
    _still_cache[key('default/a.png')] = np.full(FRAME_SIZE, 200, np.uint8)
    _still_cache[key('default/b.png')] = np.full(FRAME_SIZE, 0, np.uint8)
    _still_cache[key('S2/c.png')] = np.full(FRAME_SIZE, 255, np.uint8)
    assert lat_stats([(50.0, 10.0), (70.0, 20.0)]) == {'ida': (60.0, 50.0, 70.0), 'volta': (15.0, 10.0, 20.0), 'total': (75.0, 60.0, 90.0)}
    comp = lambda: _composite(_source_frames())
    state['overlays'] = []
    assert _source_frames() == [] and int(comp().max()) == 0, 'nada marcado = preto'
    state['overlays'] = [{'file': 'default/a.png', 'opacity': 0.5}]
    assert abs(int(comp()[0]) - 100) <= 1, comp()[0]                             # 0 -> 200 a 50%
    assert [k for k, _, _ in _source_frames()] == ['default/a.png']
    state['overlays'] = [{'file': 'default/a.png', 'opacity': 1.0}, {'file': 'default/b.png', 'opacity': 0.5}]
    assert abs(int(comp()[0]) - 100) <= 1, comp()[0]                             # a cobre; b (0) a 50% por cima
    state['overlays'] = [{'file': 'default/b.png', 'opacity': 0.5}, {'file': 'default/a.png', 'opacity': 1.0}]
    assert int(comp()[0]) == 200, 'ordem: a ultima marcada fica por cima'
    state['overlays'] = [{'file': 'S2/c.png', 'opacity': 1.0}, {'file': 'default/v.mp4', 'opacity': 1.0}]
    assert _source_frames() == [], 'camada de outro set / video sem frame ainda devia ser pulada'
    # fonte viva: sempre o frame do _ovl — a selecionada (state['frame']) nao mexe na saida
    _f0, _v0 = state.get('frame'), state.get('video_id')
    state['frame'] = np.full(FRAME_SIZE, 50, np.uint8); state['video_id'] = 'webcam:/dev/video9'
    _ovl['webcam:/dev/video9'] = {'frame': np.full(FRAME_SIZE, 200, np.uint8)}
    state['overlays'] = [{'file': 'webcam:/dev/video9', 'opacity': 0.5}]
    assert _overlay_items() == [('webcam:/dev/video9', 0.5)], _overlay_items()
    assert abs(int(comp()[0]) - 100) <= 1, comp()[0]
    _ovl.pop('webcam:/dev/video9')
    assert _source_frames() == [], 'selecionada sem _ovl nao devia vazar state[frame] na saida'
    state['overlays'] = [{'file': 'screen:HDMI-9', 'opacity': 1.0}]
    assert _source_frames() == [], 'tela sem ffmpeg ainda devia ser pulada'
    _ovl['screen:HDMI-9'] = {'frame': np.zeros(FRAME_SIZE, np.uint8)}
    assert [k for k, _, _ in _source_frames()] == ['screen:HDMI-9'] and int(comp()[0]) == 0
    state['pool'] = {'sources': ['default/a.png']}   # (12-18) lista de disponiveis de uma cena antiga: nao esconde nada da mesa
    state['overlays'] = [{'file': 'screen:HDMI-9', 'opacity': 1.0}, {'file': 'default/a.png', 'opacity': 1.0}]
    assert [k for k, _, _ in _source_frames()] == ['screen:HDMI-9', 'default/a.png'], _source_frames()
    state.pop('pool')
    state['overlays'] = [{'file': 'screen:HDMI-9', 'opacity': 1.0, 'off': 1}]  # desligada = fora da saida
    assert _source_frames() == [], _source_frames()
    ka = key('default/a.png')                    # imagem com transparencia: pesa so' onde e' opaca
    _still_alpha[ka] = np.zeros(FRAME_SIZE, np.uint8)
    state['overlays'] = [{'file': 'default/a.png', 'opacity': 1.0}]
    assert int(comp()[0]) == 0, 'alpha 0 devia deixar ver o de baixo (preto)'
    _still_fundo[ka] = {'claro': np.full(FRAME_SIZE, 255, np.uint8), 'escuro': np.zeros(FRAME_SIZE, np.uint8)}
    state['overlays'] = [{'file': 'default/a.png', 'opacity': 1.0}, {'file': 'default/a.png', 'opacity': 1.0, 'dup': 2, 'fundo': 'claro'}]
    _sf = {k: f for k, _, f in _source_frames()}
    assert int(_sf['default/a.png'][0]) == 200 and int(_sf['default/a.png#2'][0]) == 255 and list(_alpha_now) == ['default/a.png'], 'o fundo e\' de CADA fonte'
    assert int(comp()[0]) == 255, 'fundo claro = opaca'
    _still_alpha.pop(ka); _still_fundo.pop(ka)
    state['overlays'] = [{'file': 'default/a.png', 'opacity': 1.0}, {'file': 'default/a.png', 'opacity': 1.0, 'dup': 2}]
    assert [k for k, _, _ in _source_frames()] == ['default/a.png', 'default/a.png#2'], 'mesma fonte 2x = 2 canais'
    _ovl.pop('screen:HDMI-9'); state['frame'], state['video_id'] = _f0, _v0
    for k, val in _tk.items():
        setattr(tuning, k, val) if val is not None else delattr(tuning, k)
    for f in ('default/a.png', 'default/b.png', 'S2/c.png'):
        _still_cache.pop(key(f), None)
    state['overlays'] = []
    MEDIA_DIR = _md0
    print('native_synth overlay self-check ok')
    lv = {'subbass': 0.5, 'air': 0.9, 'kick': 0.0}
    assert resolve_output({'monitor': dash_data.PIN_MON, 'pin': {'box': [100, 50, 400, 400], 'onde': 'programa', 'aspect': 2}})[:3] \
        == (400, 200, (100, 150)), 'saida POR CIMA DO PRISMA: no painel PROGRAMA, sem tela cheia'
    assert _mod_value(0.3, None, lv) == 0.3, '♪ desligado = o knob'
    assert abs(_mod_value(0.3, {'b': ['subbass'], 'lo': 0.2, 'hi': 0.6}, lv) - 0.4) < 1e-9, '♪ = lo + (hi-lo) * nivel'
    assert abs(_mod_value(0.3, {'b': ['subbass', 'air'], 'lo': 1.0, 'hi': 0.0}, lv) - 0.1) < 1e-9, '♪ mais forte vale; hi<lo inverte'
    assert abs(_mod_value(0.5, {'b': ['kick']}, lv) - 0.5) < 1e-9, '♪ formato velho = do knob ate 1'
    assert abs(_mod_value(0.0, {'b': ['m1'], 'lo': 0.2, 'hi': 0.8}, {'m1': 0.5}) - 0.5) < 1e-9, 'macro = fonte do ♪'
    two = {'b': ['subbass'], 'lo': 0.2, 'hi': 0.6, 'mais': [{'b': ['air'], 'lo': 0.5, 'hi': 0.7}]}
    assert abs(_mod_total(0.3, two, lv) - (0.4 + 0.2 * 0.9)) < 1e-9, 'varios ativadores: o 2o SOMA (hi-lo)*sinal'
    assert _mod_total(0.3, dict(two, mais=[{'b': ['air'], 'lo': 0.0, 'hi': 1.0}]), lv) == 1.0, 'soma fica em 0..1'
    gi = {'b': ['subbass'], 'lo': 0.2, 'hi': 0.7, 'gira': 1, 'id': 'gi'}   # SEM FIM: o empurrao (0,5 x sinal) e' a velocidade, em voltas/s
    for i_ in range(101):   # 5 s a 0,5 volta/s = 2,5 voltas, saindo do valor do knob
        g_ = _mod_total(0.3, gi, {'subbass': 1.0, 'now_t': i_ * 0.05}, None, (0.5, 'giro'))
    assert abs(g_ - 0.8) < 1e-6 and abs(MV_OUT['gi@giro@500002'] - g_) < 1e-9, ('sem fim: passa do fim do knob e da a volta', g_)
    assert abs(_mod_total(0.3, gi, {'subbass': 1.0, 'now_t': 5.0}, None, (0.5, 'giro')) - g_) < 1e-9, 'sem fim: lido 2x no quadro anda uma vez'
    assert abs(_mod_total(0.3, gi, {'subbass': 0.0, 'now_t': 5.05}, None, (0.5, 'giro')) - g_) < 1e-9, 'sem fim: sinal 0 = para onde esta, nao volta'
    assert abs(_mod_total(0.3, dict(gi, lo=0.7, hi=0.2), {'subbass': 1.0, 'now_t': 5.10}, None, (0.5, 'giro')) - (g_ - 0.025)) < 1e-6, 'sem fim invertido = pro outro lado'
    assert abs(_mod_total(0.3, gi, {'subbass': 1.0, 'now_t': 5.15, 'mv_freeze': 1}, None, (0.5, 'giro')) - (g_ - 0.025)) < 1e-6, 'sem fim: congelar para'
    assert _mod_total(0.3, dict(gi, pausa=1), lv, None, (0.5, 'giro')) == 0.3, 'sem fim pausado (REC ARM): o knob manda'
    assert abs(_mod_total(0.3, gi, {'subbass': 1.0}) - 0.7) < 1e-9, 'knob que nao fecha a volta: a marca nao vale'
    assert _mod_total(0.3, None, lv) == 0.3 and abs(_mod_total(0.3, {'b': ['subbass'], 'lo': 0.2, 'hi': 0.6}, lv) - 0.4) < 1e-9
    near = lambda a, b: abs(a - b) < 1e-9
    assert near(_mod_value(0.0, {'b': ['lfo'], 'lo': 0.2, 'hi': 0.6, 'lfo': {'f': 'saw', 'r': 4}}, {'bpos': 2.0}), 0.4), 'lfo: serra no meio'
    assert near(_mod_value(0.0, {'b': ['lfo', 'kick'], 'lo': 0, 'hi': 1, 'lfo': {'f': 'sq', 'r': 4}}, {'bpos': 3.0, 'kick': 0.7}), 0.7), \
        'lfo + kick: vale o mais forte'
    assert near(_mod_value(0.0, {'b': ['mov'], 'lo': 0.0, 'hi': 0.5}, {'mov': 0.6}), 0.3), 'imagem (mov) = fonte do ♪'
    # MOVIMENTO: disparo (envelope no evento, com condicao), segue (slew), quantidade por sinal, faixa invertida, rastreio
    _MV.clear()
    pul = {'b': [], 'modo': 'disparo', 'ev': {'src': 'kick', 'cond': {'n': 2}}, 'env': {'a': 0, 'd': 1}, 'lo': 0.0, 'hi': 1.0, 'id': 'tp'}
    lv = {'bpos': 10.0, 'ev': {'kick': 5}}
    assert _mod_value(0.3, pul, lv) == 0.0, 'disparo: o que ja passou nao dispara'
    lv = {'bpos': 10.5, 'ev': {'kick': 6}}
    assert near(_mod_value(0.3, pul, lv), 1.0) and near(MV_OUT['tp'], 1.0), 'kick novo (1o, passa no a cada 2) = soco'
    assert near(_mod_value(0.3, pul, dict(lv, bpos=11.0)), 0.25), 'cai em (1-t)^2'
    assert near(_mod_value(0.3, pul, {'bpos': 11.0, 'ev': {'kick': 6}}), 0.25), 'mesmo id em outro knob no mesmo quadro = mesmo valor'
    assert _mod_value(0.3, pul, {'bpos': 12.0, 'ev': {'kick': 7}}) == 0.0, '2o kick: a condicao a cada 2 barra'
    assert near(_mod_value(0.3, pul, {'bpos': 13.0, 'ev': {'kick': 8}}), 1.0), '3o kick passa'
    duck = {'b': ['kick'], 'lo': 1.0, 'hi': 0.4}
    assert near(_mod_value(0.5, duck, {'kick': 1.0}), 0.4) and near(_mod_value(0.5, duck, {'kick': 0.0}), 1.0), 'faixa invertida = ducking'
    sg = {'b': ['subbass'], 'modo': 'segue', 'seg': {'a': 0, 'r': 1000}, 'lo': 0, 'hi': 1, 'id': 'sg'}
    assert near(_mod_value(0, sg, {'subbass': 1.0, 'now_t': 0.0}), 1.0), 'ataque 0 = sobe na hora'
    v_ = _mod_value(0, sg, {'subbass': 0.0, 'now_t': 1.0})
    assert near(v_, math.exp(-1)), ('soltura de 1 s', v_)
    assert near(_mod_value(0, {'b': ['lfo'], 'q': 'energia', 'lo': 0, 'hi': 1, 'lfo': {'f': 'saw', 'r': 4}}, {'bpos': 2.0, 'energia': 0.5}), 0.25), \
        'quantidade movida pela energia'
    # ADSR NO FIO (12-06): le a receita da ENTRADA na pilha ~ctl (mesmo sem knob) e abre o gate quando ela passa de 0,6
    bd_ = {'~ctl': {'shaders': [{'file': 'ctl', 'id': 'cs', 'mod': {'sinal': {'b': ['subbass'], 'id': 'cs'}}}]}}
    ad = {'b': [], 'modo': 'adsr', 'ent': 'cs', 'adsr': {'a': 0, 'd': 0, 's': 1, 'r': 0.5}, 'lo': 0.2, 'hi': 0.6, 'id': 'ad1'}
    assert near(_mod_value(0, ad, {'bindings': bd_, 'subbass': 0.0, 'now_t': 0.0}), 0.2), 'ADSR: gate fechado = lo'
    assert near(_mod_value(0, ad, {'bindings': bd_, 'subbass': 0.9, 'now_t': 0.1}), 0.6) and near(MV_OUT['cs'], 0.9), \
        'ADSR: a entrada passou de 0,6 = sobe (e o sinal da entrada aparece no dash)'
    assert 0.2 < _mod_value(0, ad, {'bindings': bd_, 'subbass': 0.0, 'now_t': 0.5}) < 0.6, 'ADSR: fechou = cai em r'
    assert _mod_value(0.3, dict(ad, ent='nada', id='ad2'), {'bindings': bd_, 'now_t': 1.0}) == 0.2, 'ADSR sem entrada = gate fechado'
    # BOTAO ADSR (12-20): a forma no PROPRIO botao (m.btn com a/d/s/r + a marca adsr) = o btn_step de sempre: sobe, assenta, fica, cai
    ba = {'b': [], 'modo': 'botao', 'id': 'ba', 'lo': 0.0, 'hi': 1.0, 'btn': {'g': 1, 'q': 1, 'a': 0.15, 'd': 0.3, 's': 0.5, 'r': 0.4, 'adsr': 1}}
    bv = lambda t, on, n: _mod_value(0, ba, {'btn': {'ba': on}, 'btn_n': {'ba': n}, 'now_t': t})
    bv(0.0, 0, 0)
    assert near(bv(0.05, 1, 1), 0.5) and near(bv(0.10, 1, 1), 1.0), 'botao ADSR: apertou = sobe (A = 0,1 s)'
    assert 0.5 < bv(0.16, 1, 1) < 1.0 and near(bv(1.0, 1, 1), 0.5), 'botao ADSR: do topo assenta no nivel (D = 0,37 s, S = 0,5)'
    assert near(bv(2.0, 1, 1), 0.5) and 0.0 < bv(2.3, 0, 1) < 0.5 and near(bv(3.0, 0, 1), 0.0), 'botao ADSR: segura no nivel; soltou = cai (R)'
    lp = {'~ctl': {'shaders': [{'file': 'ctl', 'id': 'l1', 'mod': {'sinal': {'b': [], 'modo': 'adsr', 'ent': 'l1', 'id': 'l1'}}}]}}
    assert _mod_value(0, {'b': [], 'modo': 'adsr', 'ent': 'l1', 'id': 'l2', 'lo': 0, 'hi': 1}, {'bindings': lp, 'now_t': 0}) == 0, 'laco nao trava'
    tk = lambda n, as_ev=False: {'mao.y': 0.8}.get(n, 3 if as_ev else 0.0)
    assert near(_mod_value(0, {'b': ['mao.y'], 'lo': 0, 'hi': 0.5}, {}, tk), 0.4), 'rastreio = fonte (mao sobe = mais)'
    hz_ = {'b': ['lfo'], 'modo': 'loop', 'lo': 0, 'hi': 1, 'lfo': {'f': 'saw', 'r': 4, 'hz': 0.5}, 'id': 'lfhz'}   # em HZ: segue o tempo, nao a musica
    assert near(_mod_value(0, hz_, {'bpos': 3.0, 'now_t': 0.5}), 0.25) and near(_mod_value(0, hz_, {'bpos': 99.0, 'now_t': 1.0}), 0.5), 'lfo em Hz'
    eh_ = {'b': [], 'modo': 'disparo', 'lo': 0, 'hi': 1, 'ev': {'src': 'batida'}, 'env': {'a': 0, 'd': 0.5, 'hz': 2}, 'id': 'evhz'}
    assert near(_mod_value(0, eh_, {'bpos': 3.3, 'now_t': 1.0}), 1.0) and near(_mod_value(0, eh_, {'bpos': 3.3, 'now_t': 1.3}), 0.0), 'envelope em Hz'
    lf = {'b': ['lfo'], 'modo': 'loop', 'lo': 0, 'hi': 1, 'lfo': {'f': 'sin', 'r': 4}, 'id': 'lfc'}   # (12-06) a frequencia muda sem a onda pular
    y0 = _mod_value(0, lf, {'bpos': 9.0}); lf['lfo'] = {'f': 'sin', 'r': 1}
    assert near(_mod_value(0, lf, {'bpos': 9.0}), y0), 'LFO: fase continua ao mudar r'
    pz = dict(lf, pausa=1, id='lfp')
    assert _mod_value(0.33, pz, {'bpos': 3.0}) == 0.33 and 'lfp' in MV_OUT, 'pausado (REC ARM): o knob manda, mas o sinal VIVO segue (a animacao nao para)'
    a_ = MV_OUT['lfp']; _mod_value(0.33, pz, {'bpos': 3.5}); assert MV_OUT['lfp'] != a_, 'pausado: o sinal anda'
    assert near(_mod_value(0, dict(pul, lo=0.2, hi=0.6), {'mv_freeze': 1, 'bpos': 99.0, 'ev': {'kick': 99}}), 0.2 + 0.4 * MV_OUT['tp']), 'congelado'
    gm = {'b': [], 'modo': 'disparo', 'ev': {'src': 'rosto.on'}, 'env': {'a': 0, 'd': 2}, 'lo': 0, 'hi': 1, 'id': 'gm'}
    _mod_value(0, gm, {'bpos': 0.0}, lambda n, as_ev=False: 1 if as_ev else 0.0)
    assert near(_mod_value(0, gm, {'bpos': 1.0}, lambda n, as_ev=False: 2 if as_ev else 0.0), 1.0), 'gesto (rosto apareceu) dispara'
    # EVENTOS do quadro: relogio, kick do state, secao, manual; silencio -> kick cai pra batida
    mem, st_ = {}, {'bpos': 0.0, 'amp': 0.5, 'beats': 3.0, 'ev_man': {'pad:1': 2}}
    e_ = _music_events(st_, None, mem, 8)
    assert e_['kick'] == 3 and e_['pad:1'] == 2 and e_['batida'] == 0 and st_['phrase'] == 0.0, e_
    st_['amp'] = 0.0
    for k in range(0, 12):
        st_['bpos'] = 8.0 + k
        e_ = _music_events(st_, None, mem, 8)
    assert e_['kick'] == 3 and e_['golpe'] == 0, ('sem som o kick PARA (o substituto e\' opcao do alterador)', e_)
    assert e_['kick~'] == 3 + 4 and e_['golpe~'] == 4 and st_['ev_sub'] == 1, ('8 batidas de silencio, depois kick~ = batida', e_)
    assert e_['chimbal'] == 0 and e_['chimbal~'] == 4 and e_['caixa~'] == 4, e_
    st_['amp'] = 0.5; st_['bpos'] = 21.0; st_['ataques'] = {'chimbal': 5, 'golpe': 2}
    e_ = _music_events(st_, None, mem, 8)
    assert e_['kick~'] == 7 and st_['ev_sub'] == 0, 'som voltou: para de substituir'
    assert e_['chimbal'] == 5 and e_['chimbal~'] == 9 and e_['golpe'] == 2 and e_['caixa'] == 0, ('ataques por faixa', e_)
    rl = {'b': [], 'modo': 'disparo', 'ev': {'src': 'kick', 'rel': 1}, 'env': {'a': 0, 'd': 1}, 'lo': 0.0, 'hi': 1.0, 'id': 'rl'}
    para = dict(rl, ev={'src': 'kick'}, id='pa')
    for m_ in (rl, para):
        _mod_value(0, m_, {'bpos': 30.0, 'ev': {'kick': 3, 'kick~': 9}})
    lv_ = {'bpos': 30.5, 'ev': {'kick': 3, 'kick~': 10}}
    assert near(_mod_value(0, rl, lv_), 1.0) and _mod_value(0, para, lv_) == 0.0, 'rel: o relogio dispara; sem rel: parado'
    fq, bd, dc = np.array([100.0, 10000.0]), [('Air', 5000.0, 20000.0)], {'Air': 0.999}
    pk, lg = {'Air': 1e-6}, {}
    for _ in range(200):
        named_band_levels(np.array([0.0, 1.0]), fq, bd, pk, dc, lg)          # agudo de verdade
    for _ in range(13000):                                                    # ~5 min so' de chiado
        lv_air = named_band_levels(np.array([0.0, 0.02]), fq, bd, pk, dc, lg)[0][2]
    assert lv_air < 0.3, ('faixa vazia nao pode acender com o proprio chiado', lv_air)
    pk2 = {'Air': 1e-6}
    for _ in range(13000):
        lv_old = named_band_levels(np.array([0.0, 0.02]), fq, bd, pk2, dc)[0][2]
    assert lv_old > 0.9, 'sem piso (chamada antiga) = o comportamento de antes'
    pk3 = {'Air': 1e-6}
    named_band_levels(np.array([0.0, 1.0]), fq, bd, pk3, dc, {}, {'Air': 0.02})
    r_ = named_band_levels(np.array([0.0, 0.025]), fq, bd, pk3, dc, {}, {'Air': 0.02})[0]
    assert r_[2] == 0.0 and r_[1] == 0.025, ('calibrado: chiado ate 1.5x o ruido = 0; a magnitude crua continua', r_)
    # ANALISE LONGA DO GRAVE: um baixo em 86 Hz (Low-mid) quase nao aparece no Sub-bass (21-79 Hz) — na curta vazava inteiro;
    # e um seno no centro de uma fatia tem a MESMA magnitude na longa e na curta (escala igual)
    rate_, win_ = 44100, np.hanning(1024)
    fq_ = np.fft.rfftfreq(1024, 1 / rate_)
    gl = GraveLongo(fq_, win_, rate_)
    tt_ = np.arange(GRAVE_N) / rate_
    x_ = np.sin(2 * np.pi * (rate_ / 1024 * 2) * tt_)              # 86,13 Hz: centro de fatia nas duas
    for i in range(0, GRAVE_N, 1024):
        gl.push(x_[i:i + 1024])
    sc_ = np.abs(np.fft.rfft(x_[-1024:] * win_))
    mx_ = gl.mix(sc_)
    sub = lambda sp, f: sp[(f >= 21) & (f < 79)].mean()
    pk_s, pk_l = sc_[2], mx_[np.argmin(np.abs(gl.freqs - rate_ / 1024 * 2))]
    assert abs(pk_l / pk_s - 1) < 0.05, ('mesma escala', pk_s, pk_l)
    assert sub(mx_, gl.freqs) < 0.25 * sub(sc_, fq_), ('o baixo de 86 Hz nao vaza no sub', sub(mx_, gl.freqs), sub(sc_, fq_))
    assert (gl.freqs[1:] > gl.freqs[:-1]).all() and ((gl.freqs >= 21) & (gl.freqs < 79)).sum() >= 5, 'sub com >= 5 fatias'
    print('native_synth mod self-check ok')
    # --- dash v4: quem le quem (ramo, entrada B, feedback) ---
    bnd = {'cam': {'shaders': [{'file': 'a.frag', 'id': 'k1'}, {'file': 'b.frag', 'id': 'k2', 'ins': ['fb']}]},
           'vid': {'shaders': [{'file': 'm.frag', 'ins': ['cam', '@k1']}]},
           '@k2': {'shaders': [{'file': 'c.frag'}]}}
    gw = _graph_wants(bnd, [{'file': 'cam', 'opacity': 1.0}, {'file': '@k2', 'opacity': 0.5}])
    assert gw == ({'cam'}, {'k2'}, {'cam', '@k2', '+o1'}), gw   # need = tudo que chega na saida (cena antiga: migrada)
    assert _graph_wants(bnd, [{'file': 'cam', 'opacity': 0.0}, {'file': '@k2', 'opacity': 0.7}]) == ({'cam'}, {'k2'}, {'cam', '@k2', '+o1'}), \
        'ramo no ar: a fileira mae roda mesmo a 0%'
    assert _graph_wants(bnd, [{'file': 'cam', 'opacity': 1}, {'file': '@k2', 'opacity': 0}]) == ({'cam'}, set(), {'cam', '+o1'}), \
        'ramo a 0% que ninguem le: sem tap'
    assert _graph_wants(bnd, [{'file': 'cam', 'off': 1}, {'file': 'vid'}]) == ({'cam'}, {'k1'}, {'cam', 'vid', '+o1'}), \
        'entrada B (raia + tap) faz a desligada rodar'
    assert _graph_wants({}, []) == (set(), set(), {'+o1'})
    bn5 = {'vid#2': {'shaders': [{'file': 'r.frag', 'id': 'rc'}]}, 'vid': {'shaders': [{'file': 'f.frag', 'mod': {'rastro': {'b': ['no:rc']}}}]}}
    assert 'vid#2' in _graph_wants(bn5, [{'file': 'vid', 'dup': 2, 'off': 1}, {'file': 'vid'}])[2], 'no\' lido como sinal roda fora da SAIDA'
    # dash v5: caixa lendo o FIM de outra caixa ('@<id da fileira>'): a mae roda (mesmo fora da saida) e o fim vira tap
    b5 = {'cam': {'shaders': [{'file': 'a.frag', 'id': 'k1'}]}, '@c1': {'shaders': []}}
    assert _graph_wants(b5, [{'file': 'cam', 'id': 'c1', 'opacity': 0.0}, {'file': '@c1', 'opacity': 1.0}]) == \
        (set(), {'c1'}, {'cam', '@c1', '+o1'}), 'caixa lida por outra roda a 0% e o fim dela e\' guardado'
    assert _graph_wants(b5, [{'file': 'cam', 'id': 'c1'}, {'file': '@c1', 'opacity': 0}]) == (set(), set(), {'cam', '+o1'}), 'a 0% e sem leitor nao roda'
    # GRAFO novo: staging lido por um atomo vira tap; camada que le o fim de uma fileira nao (textura propria no loop GL)
    g5 = [{'file': 'cam', 'id': 'c1'}, {'kind': 'mix', 'id': 'm1', 'layers': [{'from': '@c1'}]}, {'file': '@m1', 'id': 'c2'},
          {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@c2'}, {'from': '@c1', 'off': 1}]}, {'file': 'solta.png', 'id': 'c3'}]
    assert _graph_wants({}, g5) == (set(), {'m1'}, {'cam', '+m1', '@m1', '+o1'}), _graph_wants({}, g5)
    assert _out_alpha(g5) == {'@m1': 1.0}, 'opacidade na SAIDA = camada ligada direto numa saida'
    _f0 = state.get('frame')
    _ovl['webcam:/dev/video9'] = {'frame': np.full(FRAME_SIZE, 200, np.uint8)}
    state['bindings'] = {'webcam:/dev/video9': {'shaders': [{'file': 'a.frag', 'id': 'k1'}]}}
    state['overlays'] = [{'file': 'webcam:/dev/video9', 'opacity': 0.0}, {'file': '@k1', 'opacity': 1.0}]
    sf = _source_frames()
    assert [(k, a, f is None) for k, a, f in sf] == [('webcam:/dev/video9', 0.0, False), ('@k1', 1.0, True)], sf
    assert int(_composite(sf).max()) == 0, 'a 0% e o ramo (so GPU) nao entram na mistura da CPU'
    state['overlays'] = [{'file': 'webcam:/dev/video9', 'opacity': 1.0, 'off': 1}, {'file': '@k1', 'opacity': 1.0, 'dup': 2}]
    assert [(m, a, k) for m, a, k in _overlay_items(chans=True)] == [('webcam:/dev/video9', 0.0, 'webcam:/dev/video9'),
                                                                     ('@k1', 1.0, '@k1#2')], 'desligada mas lida: entra a 0%'
    assert _stale_sources() == [], 'ramo nao e fonte parada'
    state['overlays'] = [{'file': '@k1', 'opacity': 1.0}]
    assert [k for k, _, _ in _source_frames()] == ['@k1'], 'ramo cuja mae nem esta na mesa: o loop GL pula (sem tap)'
    _ovl.pop('webcam:/dev/video9')
    state['overlays'], state['bindings'], state['frame'] = [], {}, _f0
    # miniaturas por passo (empilhadas, buraco = preto) e previa fora do ar
    state['steps_small'] = {'key': 'cam', 'n': 3, 'img': {0: (b'\x01' * 12, 2, 2), 2: (b'\x02' * 12, 2, 2)}}
    assert _preview_frame('steps', 'cam') == (b'\x01' * 12 + bytes(12) + b'\x02' * 12, 2, 6) and state['steps_want'][0] == 'cam'
    assert _preview_frame('steps', 'vid') is None
    state['try'], state['try_small'] = {'key': 'cam', 'v': [{}, {}], 't': 0.0}, {1: (b'xyz', 1, 1)}
    assert _preview_frame('try', '1') == (b'xyz', 1, 1) and state['try']['t'] > 0 and _preview_frame('try', '0') is None
    state.pop('try'), state.pop('try_small'), state.pop('steps_small'), state.pop('steps_want')
    # ATLAS do mapa novo: so' devolve o atlas da MESMA lista pedida; pedir faz as caixas cozinharem (como o fx)
    state['atlas_small'] = (('a', '+o1'), b'\x05' * 6, 2, 1)
    assert _preview_frame('atlas', 'a|+o1') == (b'\x05' * 6, 2, 1) and state['atlas_want'][0] == ('a', '+o1')
    assert _preview_frame('atlas', 'a') is None and state['atlas_want'][0] == ('a',)
    assert _preview_ids([{'file': 'a', 'id': 'i1'}, {'file': 'b', 'id': 'i2'}]) == ['i1']
    state.pop('atlas_small'), state.pop('atlas_want')
    assert _ins_tex('@m1', 'cam', {'cam': 1}, {'m1': 7}, 0) == 7 and _ins_tex('@x', 'cam', {}, {}, 0) == 0
    assert _ins_tex('fb', 'cam', {'cam': 1}, {}, 0) == 1 and _ins_tex('vid', 'cam', {'vid': 2}, {}, 0) == 2 and _ins_tex(None, 'cam', {}, {}, 9) == 9
    pb = {dash_server.POST_KEY: {'shaders': [{'file': 'M.frag', 'id': 'm1'}, {'file': 'N.frag', 'id': 'm2', 'off': 1}]}}
    assert [x['id'] for x in _post_items({'post': ['m2', 'm1', 'zz']}, pb)] == ['m1'], 'post: ligados, na ordem, id que sumiu sai'
    assert _post_items({}, pb) == [] and _post_items({'post': ['m1']}, {}) == []
    print('native_synth graph (v4) self-check ok')
    rng = np.random.default_rng(1)
    fa, fb = (rng.integers(0, 256, FRAME_SIZE, dtype=np.uint8) for _ in range(2))

    def slow(frames):   # a conta de antes (preto + cada uma por cima), sem o atalho da opaca
        out = np.zeros(FRAME_SIZE, np.uint16)
        for _k, a, f in frames:
            a8 = int(round(min(1.0, a) * 256))
            out = (out * (256 - a8) + f * np.uint16(1) * a8) >> 8
        return out.astype(np.uint8)
    _alpha_now.clear()
    for fr in ([('a', 1.0, fa)], [('a', 0.4, fa)], [('a', 1.0, fa), ('b', 0.5, fb)], [('a', 0.5, fa), ('b', 1.0, fb)],
               [('a', 0.3, fa), ('b', 1.0, fb), ('c', 0.7, fa)]):
        d_ = np.abs(_composite(fr).astype(int) - slow(fr)).max()
        assert d_ <= len(fr), (d_, [(k, a) for k, a, _ in fr])   # cv2 arredonda diferente: ate' 1 nivel por camada
    assert _composite([('a', 1.0, fa)]) is fa, 'fonte opaca sozinha = o proprio frame, sem copia'
    print('native_synth composite self-check ok')
    st_ = {}
    assert _smooth(st_, 'a', 1.0, 0.5, 0, start=0.0) == 0.5, 'chave nova com start: anda a partir dele'
    assert _smooth(st_, 'a', 1.0, 0.5, 1) == 0.75 and _smooth(st_, 'b', 0.3, 0.5, 1) == 0.3, 'sem start = ja no alvo'
    assert _smooth(st_, 'a', 0.2, 1.0, 2) == 0.2, 'k=1 (suavizacao desligada) = pula'
    for f in range(3, 200):
        v = _smooth(st_, 'a', 0.9, 0.2, f)
    assert v == 0.9, 'chega exatamente no alvo (sem ficar rastejando pra sempre)'
    assert _smooth(st_, 'c', 1.0, 0.5, 300, start=0.0) == 0.5 and _smooth(st_, 'c', 1.0, 0.5, 300) == 0.5, 'lida 2x no MESMO quadro: anda uma vez so (previa da saida)'
    assert _smooth(st_, 'c', 1.0, 0.5, 301) == 0.75, 'quadro seguinte: anda de novo'
    print('native_synth smooth self-check ok')
    # PROTECAO (fase 0B 2026-12-03): a luminancia e' a da MISTURA (antes da protecao), o filtro no tempo e' simulado
    # aqui num escalar (o ANTIFLASH_SRC faz o mesmo por pixel). Estrobo: contido SEM escurecer (media fica); pulso no
    # kick (1 flash por batida) passa; kick + chimbal (> 3/s) e' suavizado mas o master NAO desce; teto de brilho desce.
    s2l = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    def prot(src, secs, forca=0.8, linear=False, **kw):
        L, y, ys = Limiter(), None, []
        for f in range(int(secs * 60)):
            t = f / 60
            x = src(t)
            L.step(t, x, lin=s2l(min(1.0, x)) if linear else None, **kw)
            k = antiflash_k(L.suave, forca, 1 / 60)
            y = x if y is None else y + (x - y) * k
            ys.append((t, y, L.g, L.why))
        last = [q[1] for q in ys if q[0] > secs - 1.0]
        return L, max(last) - min(last), sum(last) / len(last), min(q[2] for q in ys)
    L, amp, avg, gmin = prot(lambda t: 1.0 if int(t * 16) % 2 else 0.0, 3)        # estrobo 8 Hz preto/branco
    assert L.why == 'flash' and L.piscadas() >= 7 and amp < 0.10 and 0.4 < avg < 0.6 and gmin == 1.0, (L.why, amp, avg, gmin)
    bpm_b = 60 / 128
    L, amp, avg, gmin = prot(lambda t: 0.25 + 0.6 * math.exp(-((t % bpm_b) / 0.08)), 4)   # pulso no kick a 128 BPM
    assert L.why == '' and L.suave < 0.01 and amp > 0.5, ('kick passa inteiro', L.why, amp)
    L, amp, avg, gmin = prot(lambda t: 0.25 + 0.6 * math.exp(-((t % bpm_b) / 0.08)) + 0.18 * ((t % (bpm_b / 2)) < 0.03), 4)
    assert L.why == 'flash' and gmin == 1.0 and avg > 0.25, ('kick + chimbal: suaviza, nao escurece', L.why, gmin, avg)
    L, amp, avg, gmin = prot(lambda t: 0.9, 2, bright=0.6)
    assert L.why == 'brilho' and abs(0.9 * L.g - 0.6) < 0.03, (L.why, L.g)
    L, amp, avg, gmin = prot(lambda t: 1.0 if int(t * 16) % 2 else 0.0, 3, flash=False)
    assert L.why == '' and amp > 0.9, 'anti-estrobo desligado = passa'
    L, amp, avg, gmin = prot(lambda t: 1.0 if int(t * 8) % 2 else 0.0, 3, limiar=5)     # 4 flashes/s com limiar 5 = passa
    assert L.why == '' and amp > 0.9, ('limiar 5', L.why)
    # (2026-12-04) LINEAR: chimbal moderado (+0,11 sRGB sobre o kick a 0,25 = +0,056 linear) NAO e' flash pro WCAG -> nao age;
    # o mesmo medido com gama agia (era o 'escurece do nada' com chimbal). Estrobo preto/branco continua contido. Tremer entre
    # dois CLAROS (0,9 <-> 1,0 linear, o escuro acima de 0,80) nao e' flash.
    chimbal = lambda t: 0.25 + 0.6 * math.exp(-((t % bpm_b) / 0.08)) + 0.11 * ((t % (bpm_b / 2)) < 0.03)
    L, amp, avg, gmin = prot(chimbal, 4, linear=True)
    assert L.why == '' and L.suave < 0.01, ('chimbal moderado em linear = nao e flash', L.why, L.piscadas())
    L, amp, avg, gmin = prot(chimbal, 4)
    assert L.why == 'flash', 'o mesmo medido com gama agia (o defeito antigo)'
    L, amp, avg, gmin = prot(lambda t: 1.0 if int(t * 16) % 2 else 0.0, 3, linear=True)
    assert L.why == 'flash' and amp < 0.10, ('estrobo em linear', L.why, amp)
    L = Limiter()
    for f in range(180):
        L.step(f / 60, 0.0, lin=1.0 if int(f / 60 * 16) % 2 else 0.85)
    assert L.why == '' and L.piscadas() == 0, ('dois claros nao piscam (WCAG: o escuro < 0,80)', L.piscadas())
    assert abs(_luma_lin(np.full((2, 2, 3), 255, np.uint8)) - 1.0) < 1e-6 and abs(_luma_lin(np.full((2, 2, 3), 128, np.uint8)) - 0.2158) < 0.002
    assert antiflash_k(0.0, 1.0, 1 / 60) == 1.0 and antiflash_k(1.0, 1.0, 1 / 60) < antiflash_k(1.0, 0.2, 1 / 60) < 1.0
    assert _trans_dark('dip_black.glsl', 0.5) == 0.0 and _trans_dark('dip_black.glsl', 0.0) == 1.0 and _trans_dark('wipe.glsl', 0.5) == 1.0
    print('native_synth limiter self-check ok')
    # auto-nivel: imagem escura (faixa 0.1..0.3) e clara (0.6..0.95) saem na MESMA faixa depois do ajuste
    for lo_, hi_ in ((0.15, 0.45), (0.6, 0.95)):
        ramp = np.tile(np.linspace(lo_, hi_, 640), (480, 1))       # degrade na horizontal, 640x480
        fr = (np.repeat(ramp[..., None], 3, 2) * 255).astype(np.uint8)
        g_, o_ = _auto_levels(fr, 640, 480)
        a2, b2 = lo_ * g_ + o_, hi_ * g_ + o_                         # pontas: um pouco alem de LO/HI (percentis 2/98)
        assert abs(a2 - AUTO_LO) < 0.05 and abs(b2 - AUTO_HI) < 0.05, (lo_, hi_, a2, b2)
    assert _auto_levels(fr, 640, 480, (1.0, 0.0), 0.0) == (1.0, 0.0), 'k=0 = fica onde estava'
    dark = (np.full((480, 640, 3), 0.1) * 255).astype(np.uint8); dark[:, ::2] += 20
    assert _auto_levels(dark, 640, 480)[0] == AUTO_GAIN[1], 'quase preto: ganho para no teto (ruido nao grita)'
    print('native_synth auto-levels self-check ok')
    # ATOMO v2: passo fixo — 1 s a 30, 60 e 144 fps (e com tropeco) da' o MESMO numero de passos; travada de 1 s nao espirala
    for fps in (30, 60, 144, 47.3):
        acc, tot = 0.0, 0
        for _ in range(int(round(fps * 10))):
            n_, acc = _state_steps(acc, 1.0 / fps, 4)
            tot += n_
        assert abs(tot - 2400) <= 4, (fps, tot)
    assert _state_steps(0.0, 1.0, 4) == (STATE_MAX_STEPS * 4, 0.0), 'travada: no maximo 2x, sem divida'
    assert _atom_seed({'id': 'a'}, 'k', 0) != _atom_seed({'id': 'b'}, 'k', 0) and _atom_seed({'id': 'a'}, 'x', 9) == _atom_seed({'id': 'a'}, 'k', 0)
    sc_ = {'bindings': {'c': {'shaders': [{'file': 'x', 'mod': {'forca': {'b': ['no:r1', 'kick'], 'q': 'no:r2'}}}]}},
           'overlays': [{'file': 'c', 'mod': {'opacity': {'b': ['no:r3']}}}]}
    assert _no_wants(sc_) == {'r1', 'r2', 'r3'}
    print('native_synth atomo v2 self-check ok')
    import matriz   # MATRIZ DE EMERGENCIA (ATOMO.md §11): todo atomo, todo par, estado 300 passos — so' com GL
    fails = matriz.run()
    assert not fails, 'matriz de emergencia:\n  ' + '\n  '.join(fails)
    if fails is not None:   # com GL: o PADRAO DE TESTE POR BLOCO (revisao geral P2) desenha borda de 1 px, numero e fundo de cada bloco
        _selfcheck_test_card()
        _selfcheck_antiflash()


def _selfcheck_antiflash():
    """(fase 0B) o PASSE do anti-estrobo na GPU: estrobo 8 Hz preto/branco por 3 s com o Limiter de verdade -> o ultimo
    segundo varia < 10% e a media fica no meio (nao escurece)."""
    W, H = 32, 18
    prog, u = build_antiflash_program()
    vbo = glGenBuffers(1); glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, np.array([-1, -1, 3, -1, -1, 3], np.float32), GL_STATIC_DRAW)
    texs = glGenTextures(4)
    for t_ in texs:
        glBindTexture(GL_TEXTURE_2D, t_)
        for pn, pv in ((GL_TEXTURE_MIN_FILTER, GL_NEAREST), (GL_TEXTURE_MAG_FILTER, GL_NEAREST)):
            glTexParameteri(GL_TEXTURE_2D, pn, pv)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, W, H, 0, GL_RGB, GL_UNSIGNED_BYTE, None)
    white, black = texs[2], texs[3]
    for t_, v in ((white, 255), (black, 0)):
        glBindTexture(GL_TEXTURE_2D, t_)
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, W, H, GL_RGB, GL_UNSIGNED_BYTE, np.full((H, W, 3), v, np.uint8))
    fbo = glGenFramebuffers(1)
    glViewport(0, 0, W, H)
    L, i, ok, ys = Limiter(), 0, False, []
    for f in range(180):
        t = f / 60
        cur = white if int(t * 16) % 2 else black
        L.step(t, 1.0 if cur == white else 0.0)
        k = antiflash_k(L.suave, 0.8, 1 / 60)
        glBindFramebuffer(GL_FRAMEBUFFER, fbo)
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, texs[1 - i], 0)
        _use_basic(prog)
        glUniform2f(u['u_res'], W, H); glUniform1f(u['u_k'], k if ok else 1.0)
        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_BASE); glBindTexture(GL_TEXTURE_2D, texs[i])
        glActiveTexture(GL_TEXTURE0 + LAYER_BLEND_UNIT_LAYER); glBindTexture(GL_TEXTURE_2D, cur)
        glDrawArrays(GL_TRIANGLES, 0, 3)
        i, ok = 1 - i, True
        if t > 2.0:
            ys.append(float(np.frombuffer(glReadPixels(W // 2, H // 2, 1, 1, GL_RGB, GL_UNSIGNED_BYTE), np.uint8)[0]) / 255.0)
    glActiveTexture(GL_TEXTURE0)
    glDeleteFramebuffers(1, [fbo]); glDeleteTextures(list(texs)); glBindFramebuffer(GL_FRAMEBUFFER, 0)
    amp, avg = max(ys) - min(ys), sum(ys) / len(ys)
    assert L.why == 'flash' and amp < 0.12 and 0.35 < avg < 0.65, ('anti-estrobo na GPU', L.why, amp, avg)
    print(f'native_synth anti-estrobo na GPU ok (variacao {amp:.2f}, media {avg:.2f})')


def _selfcheck_test_card():
    W, H = 400, 200
    prog, u = build_output_map_program()
    vbo = glGenBuffers(1); glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, np.array([-1, -1, 3, -1, -1, 3], np.float32), GL_STATIC_DRAW)
    tex = glGenTextures(1); glBindTexture(GL_TEXTURE_2D, tex)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)
    fbo = glGenFramebuffers(1); glBindFramebuffer(GL_FRAMEBUFFER, fbo)
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0)
    glViewport(0, 0, W, H); _use_basic(prog)
    glUniform2f(u['u_res'], W, H); glUniform4f(u['u_box'], 0, 0, 1, 1); glUniform2f(u['u_rast'], W, H); glUniform1i(u['u_nblk'], 2)
    glUniform4fv(u['u_ba'], 2, np.array([0, 0, 200, 200, 200, 0, 200, 200], np.float32))
    glUniform4fv(u['u_bb'], 2, np.zeros(8, np.float32)); glUniform4fv(u['u_bc'], 2, np.array([0, 0, 0, -1, 0, 0, 0, -1], np.float32))
    glUniform1f(u['u_test'], 1.0); glUniform1f(u['u_ident'], -1.0); glUniform1f(u['u_time'], 0.0)
    glDrawArrays(GL_TRIANGLES, 0, 3)
    px = np.frombuffer(glReadPixels(0, 0, W, H, GL_RGB, GL_UNSIGNED_BYTE), np.uint8).reshape(H, W, 3)[::-1]
    white = lambda y0, y1, x0, x1: int((px[y0:y1, x0:x1] == 255).all(axis=2).sum())
    assert (px[0, 50] == 255).all() and (px[100, 199] == 255).all() and (px[100, 200] == 255).all(), 'teste por bloco: sem a borda de 1 px'
    assert white(80, 120, 80, 120) > 100 and white(80, 120, 280, 320) > 200, 'teste por bloco: sem o NUMERO do bloco'
    assert tuple(px[30, 40]) != tuple(px[30, 240]), 'teste por bloco: os blocos tem a mesma cor de fundo'
    glDeleteFramebuffers(1, [fbo]); glDeleteTextures([tex]); glBindFramebuffer(GL_FRAMEBUFFER, 0)
    print('native_synth padrao de teste por bloco ok')


if __name__ == '__main__':
    if '--selfcheck' in sys.argv:
        _selfcheck()
        sys.exit(0)
    try:
        main()
    except KeyboardInterrupt:
        pass
    finally:
        try:   # (2026-12-05) TODO jeito de fechar (Esc na saida, /quit, SIGTERM) grava o que a grade mudou (antes so' o /quit gravava)
            dash_server.grava_ao_fechar()
        except Exception as e:  # noqa: BLE001 — fechar nunca trava por isso
            print('nao gravou ao fechar:', e)
        try:   # (12-06) as luzes do MIDI se despedem num processo solto (espera o navegador do dash soltar a porta)
            dash_server.luzes_fim()
        except Exception as e:  # noqa: BLE001
            print('luzes do MIDI -> sem despedida:', e)
        dash_server.stop()  # fecha o socket ja -> o dash detecta a queda e mostra "encerrado"
