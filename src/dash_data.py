"""Funcoes puras que produzem os NUMEROS do dashboard (nao formatam terminal nem HTML).

Fonte unica de verdade do dash de audio: o audio_thread chama audio_dash_data() e publica
o dict em state['audio_dash']; tanto o dash de terminal quanto o payload HTTP so renderizam
esse mesmo dict. Sem import de native_synth (evita circular) — so numpy.
"""
import glob
import json
import math
import os
import re
import tempfile

import numpy as np


def parse_fx_manifest(src):
    """Nomes dos potenciometros de efeito que um shader expoe, do comentario-cabecalho
    "// fx: nome1, nome2, ..." (aba Efeitos do dash). Sem essa linha -> []. Cada nome vira
    o uniform u_fx_<nome> no GLSL (0..1, 1.0 = cheio) e um slider no dash. "nome=0.5" da' o
    valor padrao do knob (ver parse_fx_defaults)."""
    return list(parse_fx_defaults(src))


def parse_fx_defaults(src):
    """{nome: padrao} do cabecalho "// fx: nome, nome=0.5, ..." — padrao = valor do knob
    enquanto a entrada da pilha nao tem forca gravada (e o do duplo-clique). Sem "=x" -> 1.0."""
    m = re.search(r'(?m)^//\s*fx:\s*(.+)$', src or '')
    out = {}
    for s in (m.group(1).split(',') if m else []):
        n, _, d = s.partition('=')
        if not n.strip():
            continue
        try:
            v = min(1.0, max(0.0, float(d))) if d.strip() else 1.0
        except ValueError:
            v = 1.0
        out[n.strip()] = v
    return out

def parse_meta(src):
    """Modulo (dash v3): {cat, ins, desc} do cabecalho — "// cat: cor", "// in: fb, src" (entradas
    padrao ao inserir: u_texture_1/2) e a 1a linha de comentario livre ("// SET · Nome. desc" -> desc)."""
    src = src or ''
    m = re.search(r'(?m)^//\s*cat:\s*(\S+)', src)
    i = re.search(r'(?m)^//\s*in:\s*(.+)$', src)
    d = re.search(r'(?m)^//(?!\s*(?:fx|cat|in|mod|opcoes|bipolar|ritmo|estado|escala|B|entra|marca|fader|montagem|oculto|anda|volta):)\s*(.+)$', src)
    mo = re.search(r'(?m)^//\s*mod:\s*(.+)$', src)
    desc = d.group(1).strip() if d else ''
    nome = ''
    if '·' in desc:   # "SORTIDOS · Contorno. Contornos em neon." -> "Contornos em neon." (+ nome "Contorno", com acento)
        nome = desc.split('·', 1)[1].strip().partition('.')[0].strip()
        desc = desc.split('·', 1)[1].strip().partition('. ')[2] or desc
    out = {'cat': m.group(1) if m else '', 'ins': [s.strip() for s in i.group(1).split(',') if s.strip()][:2] if i else [],
           'desc': desc}
    if nome:   # o nome mostrado no dash (o arquivo nao tem acento: Reacao.frag -> "Reação")
        out['nome'] = nome[:32]
    bn = re.search(r'(?m)^//\s*B:\s*(.+)$', src)
    if bn:   # o que a ENTRADA B significa pra este atomo ("direção", "outra imagem"): nome do jack pro leigo (PLANO_CONVERSA §3)
        out['bnome'] = bn.group(1).strip()[:24]
    if mo:   # MOVIMENTO SUGERIDO: "// mod: forca=pulsa, matiz=respira" (knob = preset de MOV_PRESETS; o dash oferece, nao liga)
        out['mod'] = {k.strip(): v.strip() for k, _, v in (x.partition('=') for x in mo.group(1).split(',')) if k.strip() and v.strip()}
    ch = knob_switches(src)
    if ch:
        out['chave'] = ch
    es = knob_choices(src)
    if es:
        out['escolha'] = es
    for tag in ('bipolar', 'ritmo', 'volta'):   # ATOMO v2: knob de dois lados (0.5 = nada) / que pode travar no BPM / que FECHA A VOLTA (0 = 1: pode girar sem fim)
        if _header_list(src, tag):
            out[tag] = _header_list(src, tag)
    est = parse_estado(src)
    if est:                            # ATOMO v2: atomo com MEMORIA (o dash oferece semear/limpar)
        out['estado'] = est
    oc = re.search(r'(?m)^//\s*oculto:\s*(.+)$', src)
    if oc:   # (revisao geral B3) RODA mas NAO aparece pra montar (cena antiga continua): "// oculto: use o Assunto com inverter"
        out['oculto'] = oc.group(1).strip()[:80]
    mt = re.search(r'(?m)^//\s*montagem:\s*(.+)$', src)
    if mt:   # DECLARADO de montagem (ajusta uma vez pro lugar, ex. Lente): pode ter ate' ATOM_MAX_KNOBS_MONTAGEM knobs
        out['montagem'] = mt.group(1).strip()[:80]
    return out


def knob_choices(src):
    """Knobs que sao ESCOLHA (um entre N): o codigo le floor(u_fx_X * K) (K ~ N - 0.01). -> {knob: [nomes]}; os nomes vem de
    "// opcoes: modo=a|b|c" no cabecalho (sem eles, "1".."N"). O valor guardado da opcao i e' (i + 0.5) / N."""
    code = re.sub(r'//[^\n]*', '', src or '')
    op = re.search(r'(?m)^//\s*opcoes:\s*(.+)$', src or '')
    names = {}
    if op:
        for part in re.split(r'[;,]\s*(?=\w+=)', op.group(1)):
            k, _, v = part.partition('=')
            names[k.strip()] = [x.strip() for x in v.split('|') if x.strip()]
    out = {}
    for k in parse_fx_defaults(src):
        m = re.search(r'floor\(\s*u_fx_' + re.escape(k) + r'\s*\*\s*([0-9.]+)\s*\)', code)
        if not m:
            continue
        n = int(round(float(m.group(1))))
        if 2 <= n <= 16:
            nm = names.get(k) or []
            out[k] = nm if len(nm) == n else [str(i + 1) for i in range(n)]
    return out


def knob_switches(src):
    """Knobs que sao CHAVE (liga/desliga): o codigo so' os le como step(0.5, u_fx_X) — o dash mostra um botao, nao
    um knob. Deduzido do codigo (sem cabecalho): quem usa o valor continuo continua knob."""
    code = re.sub(r'//[^\n]*', '', src or '')
    out = []
    for k in parse_fx_defaults(src):
        uses = len(re.findall(r'\bu_fx_' + re.escape(k) + r'\b', code))
        steps = len(re.findall(r'step\(\s*0?\.5\s*,\s*u_fx_' + re.escape(k) + r'\s*\)', code))
        if steps and steps == uses - 1:   # -1 = a declaracao do uniform
            out.append(k)
    return out



# PADRAO ATOMO (shaders/ATOMO.md): o que um .frag de shaders/presets/atomos/ pode e nao pode
ATOM_CATS = ('cor', 'luz', 'forma', 'geometria', 'distorcao', 'textura', 'tempo', 'mistura', 'gerador', 'mascara')
ATOM_DRAW_CATS = ('gerador', 'forma')   # quem DESENHA/gera: vai POR CIMA da corrente; o resto e' FILTRO (TROCA, ATOMO §5)
# EM CIMA (historico/PLANO_CONVERSA.md §2.1): a MARCA de um filtro = a saida dele onde |saida - entrada| (pre-multiplicada, o maior
# canal) passa de LO; a partir de HI vale inteira. Abaixo de LO o fundo sai intacto; o erro de identidade fica < ~0.4 * HI.
MARCA_LO, MARCA_HI = 0.012, 0.06


ATOM_ENTRA = ('troca', 'cima')                 # // entra: contraria a cat: (filtro TROCA / desenha POR CIMA)
ATOM_MARCAS = ('mudanca', 'alfa')               # // marca: o que EM CIMA pega deste atomo (PLANO_CONVERSA §9.4)

ATOM_FADERES = ('opacidade',)                   # // fader: contraria atom_quanto (a forca vira knob, o fader e' a opacidade)


def _header_word(src, tag):
    m = re.search(r'(?m)^//\s*' + tag + r':\s*(\S+)', src or '')
    return m.group(1).strip().lower() if m else ''


def atom_replaces(rel, src):
    """COMO o atomo entra na corrente (ATOMO §5): True = FILTRO, a saida dele SUBSTITUI a entrada (opacidade = o quanto
    do original volta; o alfa e' o que ele devolve: leu transparente, fica transparente); False = DESENHA por cima
    (gerador, traco; e todo shader classico, que sempre foi camada com cobertura). Base opaca = o mesmo resultado."""
    if not is_atom_path(rel):
        return False
    e = _header_word(src, 'entra')
    if e in ATOM_ENTRA:                       # o desenvolvedor contraria a deducao
        return e == 'troca'
    return parse_meta(src)['cat'] not in ATOM_DRAW_CATS


def atom_quanto(rel, src):
    """O FADER do modulo (2026-12-18, pedido: "mudar opacidade por forca nos modulos que tem essa propriedade": no zero o efeito PARA em
    vez de sumir): 'forca' quando ela e' o "quanto" do efeito = o principal, 0 = nada (a matriz confere). '' = o fader e' a opacidade:
    quem desenha ou gera (forca 0 ainda pinta), a forca de dois lados (0.5 = nada) e quem declara // fader: opacidade (so' mexe em
    luz ou cor: Brilhar, Paleta...; nao ha' movimento pra parar, e com o som na forca o fader tem de ficar livre pra entrar e sair)."""
    if _header_word(src, 'fader') in ATOM_FADERES:
        return ''
    return 'forca' if next(iter(parse_fx_defaults(src)), '') == 'forca' and atom_replaces(rel, src) and \
        'forca' not in _header_list(src, 'bipolar') else ''


def atom_marca(rel, src):
    """EM CIMA (PLANO_CONVERSA §2.1): o que o de cima pega deste atomo. 'mudanca' = onde a saida difere da entrada (filtro);
    'alfa' = a saida como ele devolve (a cobertura = o alfa: quem desenha; num filtro = a imagem toda). // marca: contraria."""
    m = _header_word(src, 'marca')
    if m in ATOM_MARCAS:
        return m
    return 'mudanca' if atom_replaces(rel, src) else 'alfa'


MASK_UNIFORMS = {'u_subject', 'u_subject_on'}   # so' atomo de MASCARA (dash v5): a mascara do assunto (U2-Net) da fonte
MASK_UNIFORMS |= {'u_rosto', 'u_olhos', 'u_rosto_on', 'u_corpo', 'u_corpo_on', 'u_obj', 'u_obj_p', 'u_obj_on', 'u_olho', 'u_olho_on'}   # + o RASTREIO (src/rastreio.py)
ATOM_MAX_KNOBS = 3   # minimalismo: o principal + ate' 2 detalhes essenciais; mais que isso = dividir em atomos
ATOM_MAX_KNOBS_MONTAGEM = 6   # "// montagem: <o que descreve>" = ajuste de LUGAR (geometria do telao), mexe uma vez, nao no show

# PRELUDIO do ATOMO v2 (shaders/ATOMO.md §3): o motor poe ISTO antes de todo .frag de presets/atomos/ (atom_source).
# O atomo nao declara estes uniforms nem copia funcoes: a mesma palavra faz a mesma coisa em todo atomo. Texturas
# topo->baixo (A/B/C/S leem em uv()); o ESTADO (E) e' gravado em gl_FragCoord, entao E() vira de volta. u_agl = 1:
# u_texture_0 tambem esta' em orientacao GL (loop RETORNO: o atomo le o estado de outro como a sua corrente).
ATOM_PRELUDE_U = {'u_resolution', 'u_time', 'u_beat', 'u_bar', 'u_phrase', 'u_dt', 'u_seed', 'u_vista', 'u_fase',
                  'u_semear', 'u_agl', 'u_anda', 'u_texture_0', 'u_texture_1', 'u_texture_2', 'u_texture_src', 'u_state'}
ATOM_PRELUDE = """#ifdef GL_ES
precision highp float;
#endif
uniform vec2 u_resolution, u_anda;
uniform float u_time, u_beat, u_bar, u_phrase, u_dt, u_seed, u_vista, u_fase, u_semear, u_agl;
uniform sampler2D u_texture_0, u_texture_1, u_texture_2, u_texture_src, u_state;
vec2 uv() { vec2 s = gl_FragCoord.xy / u_resolution; return vec2(s.x, 1.0 - s.y); }
vec2 px() { return 1.0 / u_resolution; }
vec2 _ag(vec2 s) { return u_agl > 0.5 ? vec2(s.x, 1.0 - s.y) : s; }
vec4 A(vec2 s) { return texture2D(u_texture_0, _ag(s)); }
vec4 Am(vec2 s) { vec4 c = A(s); return vec4(c.rgb * c.a, c.a); }
vec4 B(vec2 s) { return texture2D(u_texture_1, s); }
vec4 C(vec2 s) { return texture2D(u_texture_2, s); }
vec4 S(vec2 s) { return texture2D(u_texture_src, s); }
vec4 E(vec2 s) { return texture2D(u_state, vec2(s.x, 1.0 - s.y)); }
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float aspecto() { return u_resolution.x / u_resolution.y; }
vec2 asp(vec2 s) { return vec2((s.x - 0.5) * aspecto(), s.y - 0.5); }
vec2 desasp(vec2 p) { return vec2(p.x / aspecto() + 0.5, p.y + 0.5); }
mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031 + u_seed * 0.6180339);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p, float detalhe) {
    float s = 0.0, a = 0.5, w = 0.0, n = 1.0 + floor(clamp(detalhe, 0.0, 1.0) * 5.0);
    for (int i = 0; i < 6; i++) {
        if (float(i) >= n) break;
        s += a * noise(p); w += a;
        p = rot(0.6) * p * 2.03 + 17.1; a *= 0.5;
    }
    return s / w;
}
float _lu(sampler2D t, vec2 s) { return luma(texture2D(t, s).rgb); }
vec2 dirOf(sampler2D t, vec2 s, float modo, float ang) {
    if (modo < 0.5) { float a = ang * 6.2831853; return vec2(cos(a), -sin(a)); }
    if (modo > 2.5) { vec2 v = (texture2D(t, s).rg - 0.5) * 2.0; return vec2(v.x, -v.y); }
    vec2 e = vec2(1.0 / (240.0 * aspecto()), 1.0 / 240.0);
    vec2 g = vec2(_lu(t, s + vec2(e.x, 0.0)) - _lu(t, s - vec2(e.x, 0.0)),
                  _lu(t, s + vec2(0.0, e.y)) - _lu(t, s - vec2(0.0, e.y))) * 6.0;
    if (modo > 1.5) g = vec2(-g.y, g.x);
    else g = -g;
    float l = length(g);
    return l > 1.0 ? g / l : g;
}
vec3 paleta(float t, vec3 a, vec3 b, vec3 c, vec3 d) { return a + b * cos(6.2831853 * (c * t + d)); }
float decai(float s) { return exp2(-u_dt / max(s, 1e-4)); }
"""


def is_atom_path(rel):
    """O .frag e' um ATOMO (recebe o preludio)? rel = caminho sob shaders/ ('presets/atomos/X.frag')."""
    return str(rel or '').replace('\\', '/').lstrip('/').startswith('presets/atomos/')


def atom_source(rel, src):
    """Fonte que vai pro compilador: atomo = PRELUDIO + o arquivo (#line: o erro aponta a linha do arquivo — GLSL
    1.10, sem #version: a linha depois de '#line N' e' a N+1). Outros shaders: como estao."""
    return ATOM_PRELUDE + '#line 0\n' + src if is_atom_path(rel) else src


def parse_estado(src):
    """'// estado: canais=4, passos=8, fases=1, escala=0.25' -> {canais, passos, fases, escala} | None (sem estado).
    passos = quantos passos a cada 1/60 s (passo fixo); fases = sub-passes por passo (u_fase 0..F-1, a sim de
    fluido); escala = linhas do buffer / 1080 (fixa: a mesma forma em qualquer saida)."""
    m = re.search(r'(?m)^//\s*estado:\s*(.*)$', src or '')
    if not m:
        return None
    kv = {k.strip(): v.strip() for k, _, v in (x.partition('=') for x in m.group(1).split(',')) if k.strip()}
    num = lambda k, lo, hi, d, t=float: max(lo, min(hi, t(kv[k]))) if re.fullmatch(r'[0-9.]+', kv.get(k, '')) else d
    return {'canais': num('canais', 1, 4, 4, int), 'passos': num('passos', 1, 32, 1, int),
            'fases': num('fases', 1, 64, 1, int), 'escala': num('escala', 0.05, 2.0, 0.5)}


def parse_anda(src):
    """'// anda: velocidade, angulo' -> ('velocidade', 'angulo') | (): o atomo ANDA. O motor soma o caminho (anda_passo) e entrega em u_anda
    (fracao da tela, 0..1, da' a volta). Nunca u_time x velocidade: com o relogio em 1000 s, um nada no knob jogaria a imagem longe."""
    ks = _header_list(src, 'anda')
    return tuple(ks[:2]) if len(ks) >= 2 else ()


def anda_passo(p, vel, ang, dt, aspecto):
    """o lugar `p` (x, y em fracao da tela, y pra baixo) depois de `dt` s andando pro angulo `ang` (0..1 = a volta; 0 = direita, 0.25 = cima).
    vel 0..1 = 0 a 1 altura de tela por segundo, ao quadrado (devagar tem mais curso no knob)."""
    d, a = max(0.0, vel) ** 2 * max(0.0, min(0.1, dt)), ang * 2.0 * math.pi
    return (p[0] + math.cos(a) * d / max(1e-6, aspecto)) % 1.0, (p[1] - math.sin(a) * d) % 1.0


def parse_volta(src):
    """'// volta: giro' -> ('giro',): knobs em que 0 e 1 sao o MESMO lugar. So' neles a ligacao pode GIRAR SEM FIM (mod[knob].gira)."""
    return tuple(_header_list(src, 'volta'))


def gira_passo(p, vel, dt):
    """SEM FIM: a volta `p` (0..1) depois de `dt` s a `vel` voltas/s (negativa = pro outro lado)."""
    return (p + vel * max(0.0, min(0.1, dt))) % 1.0


def _header_list(src, tag):
    """'// bipolar: giro, zoom' -> ['giro', 'zoom']."""
    m = re.search(r'(?m)^//\s*' + tag + r':\s*(.+)$', src or '')
    return [x.strip() for x in m.group(1).split(',') if x.strip()] if m else []


# DECLARAR, NAO PROIBIR (PLANO_CONVERSA §9): o som e o rastreio entram em QUALQUER atomo que os le — o motor liga e o dash
# mostra (♪ ouve a musica, 👁 ve). O caminho recomendado continua o movimento no knob; nao e' o unico.
AUDIO_UNIFORMS = {'u_amp', 'u_bass', 'u_mid', 'u_treble', 'u_kick', 'u_build', 'u_bpm', 'u_key_hue', 'u_key_minor', 'u_key_conf',
                  'u_subbass', 'u_lowmid', 'u_midrange', 'u_highmid', 'u_presence', 'u_treble_hi', 'u_brilho', 'u_air',
                  'u_chan', 'u_chan_hit', 'u_dominant', 'u_beats'}


def atom_check(src):
    """O .frag diante do contrato (PLANO_CONVERSA §9.3) -> {quebra, avisos, ouve, ve}. QUEBRA = o motor nao roda ou
    nao encaixa (o arquivo nao entra na biblioteca); AVISOS = foge do padrao mas roda (a biblioteca mostra ⚠); ouve/ve =
    uniforms de som/rastreio que ele le (o motor liga, o dash mostra). Lido SEM o preludio (atom_source o poe antes)."""
    src = src or ''
    q, w, ouve, ve = [], [], [], []
    fx, meta = parse_fx_defaults(src), parse_meta(src)
    code = re.sub(r'//[^\n]*', '', src)
    mx = ATOM_MAX_KNOBS_MONTAGEM if meta.get('montagem') else ATOM_MAX_KNOBS
    nk = len([k for k in fx if k not in (meta.get('escolha') or {}) and k not in (meta.get('chave') or [])])   # ESCOLHA/CHAVE nao sao knob
    nk -= len(parse_anda(src)) == 2 and all(k in fx for k in parse_anda(src))   # o par do "// anda:" (rapidez + rumo) conta como UM: e' um movimento so'
    if nk > mx:
        w.append(f'{nk} knobs: o padrao e\' ate\' {mx} (o card mostra todos; mais = mais dificil pro leigo)')
    if meta['cat'] not in ATOM_CATS:
        e = _header_word(src, 'entra')
        w.append(f"// cat: '{meta['cat']}' nao e' um tipo conhecido ({', '.join(ATOM_CATS)}): entra "
                 + ('por cima' if e == 'cima' else 'como filtro'))
    if not re.search(r'(?m)^//\s*ATOMOS\s*·\s*\S', src):
        w.append('sem a linha "// ATOMOS · Nome. o que faz": o nome vem do arquivo')
    for n in re.findall(r'\buniform\s+\w+\s+([^;]+);', code):
        for u in (x.strip().split('[')[0] for x in n.split(',')):
            if u.startswith('u_fx_'):
                k = u[5:]
                if k == 'layer' or k.startswith('on_'):
                    w.append(f'knob {k}: misturar = opacidade da peca; disparo = movimento no knob')
                elif k not in fx:
                    w.append(f'{u} declarado mas fora do // fx: (vale 0, sem controle)')
            elif u in ATOM_PRELUDE_U:
                q.append(f'{u} vem do preludio: nao declare (ATOMO.md §3)')
            elif u in AUDIO_UNIFORMS:
                ouve.append(u[2:])
            elif u in MASK_UNIFORMS:
                ve.append(u[2:])
            else:
                w.append(f'{u}: o motor nao conhece esta entrada (vale 0)')
    if re.search(r'^\s*#\s*(ifdef\s+GL_ES|version)', code, re.M):
        q.append('#ifdef GL_ES/#version vem do preludio')
    anda = parse_anda(src)
    if anda and [k for k in anda if k not in fx]:
        w.append(f"// anda: {', '.join(anda)}: os dois knobs (rapidez, angulo) tem que existir no // fx:")
    if bool(anda) != bool(re.search(r'\bu_anda\b', code)):
        w.append('// anda: e u_anda andam juntos (o motor soma o caminho dos knobs de rapidez e angulo)')
    for k in fx:
        if k not in anda and not re.search(r'\bu_fx_' + re.escape(k) + r'\b', code):
            w.append(f'knob {k} do // fx: nao e\' usado no codigo')
    if re.search(r'\b(u_texture_[12]|[BC]\s*\()', code) and not meta['ins']:
        w.append('le a entrada B (B()/u_texture_1) sem "// in:" (sem fio = a fonte crua)')
    for k, v in (meta.get('mod') or {}).items():
        if k not in fx and k != 'opacity':
            w.append(f'// mod: knob {k} nao existe no // fx:')
        if v not in MOV_PRESETS:
            w.append(f"// mod: '{v}' nao e' um movimento ({', '.join(MOV_PRESETS)})")
    for tag in ('bipolar', 'ritmo', 'volta'):
        for k in _header_list(src, tag):
            if k not in fx:
                w.append(f'// {tag}: knob {k} nao existe no // fx:')
    for tag, ok in (('entra', ATOM_ENTRA), ('marca', ATOM_MARCAS), ('fader', ATOM_FADERES)):
        v = _header_word(src, tag)
        if v and v not in ok:
            w.append(f"// {tag}: '{v}' nao e' {' | '.join(ok)} (vale o padrao)")
    est = meta.get('estado')
    if est:
        if not re.search(r'\bu_vista\b', code):
            q.append('// estado: sem u_vista (fase 0 atualiza, 1 mostra)')
        if re.search(r'\bu_time\b', code):
            w.append('// estado: acumula com u_dt/decai(), nao com u_time (o rastro muda com o fps)')
    elif re.search(r'\b(u_state|u_vista|u_fase|u_semear|E\s*\()', code):
        q.append('le o estado (E()/u_state/u_vista) sem "// estado:"')
    op = re.search(r'(?m)^//\s*opcoes:\s*(.+)$', src)   # (revisao geral F3) nomes da ESCOLHA que nao batem com o floor(u_fx_X * K): viravam "1..N" calado
    if op:
        for part in re.split(r'[;,]\s*(?=\w+=)', op.group(1)):
            k, _, v = part.partition('=')
            k, names = k.strip(), [x.strip() for x in v.split('|') if x.strip()]
            m = re.search(r'floor\(\s*u_fx_' + re.escape(k) + r'\s*\*\s*([0-9.]+)\s*\)', code)
            if not m:
                w.append(f'// opcoes: {k} sem floor(u_fx_{k} * N) no codigo (nao vira escolha)')
            elif int(round(float(m.group(1)))) != len(names):
                w.append(f'// opcoes: {k} tem {len(names)} nomes mas o codigo divide em {int(round(float(m.group(1))))} (aparece "1..N")')
    if 'gl_FragColor' not in code:
        q.append('sem gl_FragColor')
    return {'quebra': q, 'avisos': w, 'ouve': sorted(set(ouve)), 've': sorted(set(ve))}


def atom_problems(src):
    """O que QUEBRA (o arquivo nao entra): ver atom_check. Lista vazia = roda e encaixa."""
    return atom_check(src)['quebra']


def atom_avisos(src):
    """O que foge do PADRAO mas roda (a biblioteca mostra ⚠ com o motivo; nunca tira o arquivo)."""
    return atom_check(src)['avisos']


# MODULADOR LFO (dash v4: peca de controle que se solta num knob; mod[knob] = {b: ['lfo'], lo, hi, lfo: {f, r, ph}})
IMG_MODS = (('luz', 'BRILHO'), ('mov', 'MOVIMENTO'))   # fonte de modulacao -> grid da analise da imagem de entrada


def img_mod_levels(image):
    """Analise da imagem de entrada (image_dash_data) -> {'luz', 'mov'} 0..1 pros knobs modulados pela IMAGEM."""
    tot = {g.get('name'): g.get('total', 0.0) for g in (image or {}).get('grids') or ()}
    return {k: max(0.0, min(1.0, float(tot.get(g, 0.0)))) for k, g in IMG_MODS}


LFO_SHAPES = ('sin', 'tri', 'saw', 'sq', 'rnd', 'sh', 'gat', 'passos')   # sh = acaso SEGURADO (S&H); gat = GATILHO ao acaso; passos = sequencia 'st'


PIN_MON = '@topo'   # SAIDA "por cima do PRISMA" (2026-11-04): janela sempre no topo, ancorada no dash (no lugar do monitor)
PIN_SPOTS = ('programa', 'se', 'sw', 'ne', 'nw')   # sobre o painel PROGRAMA | canto da janela do dash (sudeste, sudoeste...)


def norm_pin(p):
    """{box: [x, y, w, h] px de TELA (o PROGRAMA ou a janela do dash, medido pelo dash), onde, tam 0.1..0.8, aspect} | None."""
    if not isinstance(p, dict):
        return None
    try:
        box = [int(round(float(v))) for v in p['box']][:4]
        aspect = max(0.2, min(8.0, float(p.get('aspect') or 16 / 9)))
        tam = max(0.1, min(0.8, float(p.get('tam') or 0.3)))
    except (KeyError, TypeError, ValueError):
        return None
    if len(box) != 4 or box[2] < 40 or box[3] < 40:
        return None
    return {'box': box, 'onde': p.get('onde') if p.get('onde') in PIN_SPOTS else 'programa', 'tam': round(tam, 3), 'aspect': round(aspect, 4)}


def pin_rect(p):
    """Onde a janela FIXADA fica (x, y, w, h) em px de tela. programa = o maior retangulo no aspecto da saida dentro do painel
    (centrado: a saida de verdade, a 60 fps, no lugar da previa); canto = largura tam x a do dash, 16 px da borda."""
    p = norm_pin(p) or {'box': [0, 0, 1280, 720], 'onde': 'se', 'tam': 0.3, 'aspect': 16 / 9}
    x, y, w, h = p['box']
    a = p['aspect']
    if p['onde'] == 'programa':
        ww, hh = (w, w / a) if w / a <= h else (h * a, h)
        ww, hh = max(160, int(ww)), max(90, int(hh))
        return x + (w - ww) // 2, y + (h - hh) // 2, ww, hh
    ww = max(160, int(w * p['tam']))
    hh = max(90, int(ww / a))
    m = 16
    px = x + w - ww - m if p['onde'] in ('se', 'ne') else x + m
    py = y + h - hh - m if p['onde'] in ('se', 'sw') else y + m
    return px, py, ww, hh


def saida_guardada(v):
    """tuning.SAIDA (a janela de saida como ficou: volta ao reabrir) -> o cfg do native set_output | None (nunca guardou / estragado)."""
    if not isinstance(v, dict):
        return None
    try:
        out = {'monitor': str(v.get('monitor') or ''), 'fullscreen': int(bool(v.get('fullscreen'))),
               'w': max(0, min(16384, int(v.get('w') or 0))), 'h': max(0, min(16384, int(v.get('h') or 0)))}
    except (TypeError, ValueError):
        return None
    if out['monitor'] == PIN_MON:
        out.update(fullscreen=0, pin=norm_pin(v.get('pin')))
        if not out['pin']:
            return None
    return out


def saida_ao_abrir(v, monitores):
    """a saida guardada, se da' pra voltar AGORA. Monitor que nao esta' ligado = None (janela comum: em tela cheia ela cairia em cima do
    painel); o guardado fica, e volta na proxima abertura com o cabo no lugar."""
    s = saida_guardada(v)
    return s if s and (s['monitor'] in ('', PIN_MON) or s['monitor'] in monitores) else None


GATE_MODES = ('ativa', 'teto')   # LIMIAR da faixa de audio (dash: coluna do mixer): ativa = gate, teto = limite


def band_gate(v, g):
    """LIMIAR de uma faixa de audio (tuning.BAND_GATE[nome] = {th, m}) no nivel 0..1 dela, como no mixer de som:
    m 'ativa' (gate) = abaixo do limiar vale 0, acima passa igual (th 0 = sempre passa);
    m 'teto' (limite) = nunca passa do limiar (th 1 = sem teto). Sem g = o nivel."""
    if not g:
        return v
    th = float(g.get('th', 0.0))
    return min(v, th) if g.get('m') == 'teto' else (v if v >= th else 0.0)


BAND_NAMES = ('Sub-bass', 'Low-mid', 'Midrange', 'High-mid', 'Presence', 'Treble', 'Brilliance', 'Air')
SIL_MARGEM = 1.5     # CALIBRAR SILENCIO: o limiar = o MAIOR valor do ruido medido x isso (o chiado nunca passa dele)
SIL_SEGUNDOS = 3.0   # quanto tempo o native ouve o silencio
SIL_MAX_AMP = 0.15   # medido acima disso nao e' silencio (tinha musica): recusa a calibracao


def _f4(x):
    return float(f'{max(0.0, float(x)):.4g}')


def norm_silencio(d):
    """PISO DE RUIDO medido pelo "calibrar silencio" (tuning.SILENCIO) -> {amp, bass, bands: {faixa: magnitude}, flux: {ataque:
    fluxo}, quando} so' com o que e' conhecido (4 algarismos); vazio/lixo = {} (= sem calibracao, vale o SILENCE_AMP/pisos fixos)."""
    if not isinstance(d, dict):
        return {}
    try:
        out = {'amp': _f4(d.get('amp', 0)), 'bass': _f4(d.get('bass', 0)),
               'bands': {n: _f4(v) for n, v in (d.get('bands') or {}).items() if n in BAND_NAMES},
               'flux': {n: _f4(v) for n, v in (d.get('flux') or {}).items() if n in ATAQUE_FAIXAS}}
    except (TypeError, ValueError, AttributeError):
        return {}
    if isinstance(d.get('quando'), str):
        out['quando'] = d['quando'][:16]
    if isinstance(d.get('fonte'), str) and d['fonte']:   # a calibracao so' vale NESSA fonte de audio (mic != monitor)
        out['fonte'] = d['fonte'][:300]
    return out if out['amp'] or out['bass'] or out['bands'] else {}


def norm_band_gate(d, names):
    """{nome: {th, m}} do dash -> so' faixas conhecidas, th 0..1 (3 casas), m em GATE_MODES; neutro (ativa 0 / teto 1) sai."""
    out = {}
    for n in names:
        g = (d or {}).get(n)
        if not isinstance(g, dict):
            continue
        try:
            th = round(max(0.0, min(1.0, float(g.get('th', 0.0)))), 3)
        except (TypeError, ValueError):
            continue
        m = g.get('m') if g.get('m') in GATE_MODES else 'ativa'
        if (m == 'ativa' and th > 0) or (m == 'teto' and th < 1):
            out[n] = {'th': th, 'm': m}
    return out


HZ_MIN, HZ_MAX = 0.02, 15.0   # FREQUENCIA em Hz (lfo.hz / env.hz): de 50 s por ciclo ate' 4 quadros por ciclo (60 fps)


def periodo(p, padrao=None):
    """Quanto dura UM CICLO, na unidade do relogio dele: hz (2026-12-17, pedido: "fazer as coisas baseada em frequencia mesmo") = SEGUNDOS
    (o bpos de quem chama e' o tempo, nao a musica); sem hz = r, em BATIDAS. Sem nenhum = padrao."""
    hz = (p or {}).get('hz')
    if isinstance(hz, (int, float)) and hz > 0:
        return 1.0 / max(HZ_MIN, min(HZ_MAX, float(hz)))
    return (p or {}).get('r') or padrao


def lfo(p, bpos, o=0.0):
    """Valor 0..1 de um LFO no TEMPO da musica. p = {f: forma (LFO_SHAPES), r: batidas por ciclo, ph: fase
    0..1}; bpos = batidas desde um '1' (continuo; sem tempo detectado o native conta a 120 BPM). sin/tri
    comecam em 0 no '1'; sq = metade ligado; rnd = acaso suave (um valor novo por ciclo, deslizando do anterior).
    o = ciclos a mais (fase_continua: a frequencia mudou sem a onda pular). Com p.hz, bpos = SEGUNDOS (periodo)."""
    p = p or {}
    c = bpos / max(1 / 16, float(periodo(p, 4))) + float(p.get('ph') or 0) + o
    x, f = c % 1.0, p.get('f', 'sin')
    if f == 'tri':
        return 1.0 - abs(2.0 * x - 1.0)
    if f == 'saw':
        return x
    if f == 'sq':
        return 1.0 if x < 0.5 else 0.0
    if f in ('rnd', 'sh'):
        a, b = _h(math.floor(c)), _h(math.floor(c) + 1)
        return a if f == 'sh' else a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * x))
    if f == 'gat':   # GATILHO ao acaso: cada ciclo sorteia se dispara; disparou = um pulso quadrado INTEIRO (0 -> 1 -> 0)
        return 1.0 if x < 0.5 and gat_bate(math.floor(c)) else 0.0
    if f == 'passos':
        st = [v for v in p.get('st') or () if isinstance(v, (int, float))] or [1.0, 0.0, 0.5, 0.0]
        return max(0.0, min(1.0, float(st[min(len(st) - 1, int(x * len(st)))])))
    return 0.5 - 0.5 * math.cos(2.0 * math.pi * x)


ENV_BASE = {'batida': 1.0, 'compasso': 4.0}   # o periodo natural (batidas) do envelope de RELOGIO: o knob FREQUENCIA muda env.r


def fase_continua(st, r, bpos, rel='b'):
    """FASE CONTINUA (2026-12-06, pedido: "ao mexer na frequencia ela altera o formato da onda… quero a onda continua"): a fase de um LFO
    preso ao relogio era bpos / r — trocar r SALTAVA a fase (a onda quebrava). Como o Tempo._set_bpm reancora o t0: quando r muda, guarda em
    st (o estado do movimento: 'fr' = o r de antes, 'fo' = ciclos a mais) o desvio que mantem a fase de agora. Devolve 'fo'.
    rel = o relogio de bpos: 'b' batidas | 's' segundos (hz); trocar de relogio tambem continua da fase em que estava ('fa')."""
    r = max(1 / 16, float(r))
    if 'fr' not in st:
        st['fr'], st['fo'] = r, 0.0
    elif st.get('rl', 'b') != rel:
        st['fr'], st['fo'] = r, (st.get('fa', 0.0) - bpos / r) % 1.0
    elif st['fr'] != r:
        st['fo'] = (bpos / st['fr'] + st['fo'] - bpos / r) % 1.0
        st['fr'] = r
    st['rl'], st['fa'] = rel, (bpos / r + st['fo']) % 1.0
    return st['fo']


def env_ciclo(en, src, bpos, o=0.0):
    """ENVELOPE COMO LFO (2026-12-06, pedido: "no envelope de tempo quero algo mais tipo lfo, controlando a frequencia por knob"): com
    env.r (batidas por ciclo) o envelope de batida/compasso dispara SOZINHO a cada r batidas, preso ao relogio (como o LFO), e a FORMA
    (a, d) escala junto (r / o periodo natural): mais rapido = o mesmo soco, mais curto. None = sem env.r (segue o evento).
    o = ciclos a mais (fase_continua)."""
    try:
        r = float(periodo(en))
    except (TypeError, ValueError):
        return None
    if r <= 0 or src not in ENV_BASE:
        return None
    s = r / ENV_BASE[src]
    return env(float(en.get('a', 0) or 0) * s, float(en.get('d', 0.5) or 0.5) * s, r * ((bpos / r + o) % 1.0), float(en.get('h', 0) or 0) * s)


def _h(k):
    """acaso deterministico 0..1 de um inteiro (o mesmo k = o mesmo valor em todo knob que segue o movimento)."""
    return (math.sin(k * 12.9898 + 78.233) * 43758.5453) % 1.0


def gat_bate(k):
    """GATILHO ao acaso: o ciclo k dispara? 40% de chance; 3 ciclos calados seguidos = o proximo dispara (nunca parece parado)."""
    return _h(k) < 0.4 or all(_h(k - i) >= 0.4 for i in (1, 2, 3))


# MOVIMENTO (Claude Doc "PRISMA — sync com a musica"): fonte -> modo -> forma -> faixa. mod[knob] = {b, lo, hi, lfo?,
# modo?, ev?, env?, seg?, q?, id?, nome?}. Formato velho (sem modo) = 'loop' se b tem 'lfo', senao 'segue' sem slew.
MOV_MODES = ('loop', 'disparo', 'segue', 'botao', 'adsr')   # botao = ENVELOPE DE BOTAO (btn_step; com btn.adsr = o BOTAO ADSR, a forma nele); adsr = ADSR NO FIO (adsr_step)
TRACK_SIGNALS = ('rosto.x', 'rosto.y', 'rosto.tam', 'mao.x', 'mao.y', 'corpo.x', 'corpo.abre', 'obj.x', 'obj.y', 'obj.tam')
TRACK_GATES = ('rosto.on', 'mao.on', 'corpo.on', 'obj.on')
SECOES = ('intro', 'sobe', 'drop', 'pausa')
# SOM em grupos de faixas (2026-11-19, "usar outras faixas de mixagem"): o NIVEL de cada grupo = a mais forte das faixas finas
# dele (native: state[grupo]); os ATAQUES (eventos) = kick (detector do grave) + ritmo.Ataque nos Hz das faixas de ATAQUE_FAIXAS
SOUND_GROUPS = {'grave': ('subbass', 'lowmid'), 'medio': ('midrange', 'highmid', 'presence'), 'agudo': ('treble_hi', 'brilho', 'air')}
ATAQUE_FAIXAS = {'caixa': ('Midrange', 'Presence'), 'chimbal': ('Brilliance', 'Air'), 'golpe': ('Sub-bass', 'Air')}   # da 1a a' ultima
SOUND_EVENTS = ('kick', 'caixa', 'chimbal', 'golpe')   # eventos do SOM: param sem som (ev.rel = 1: seguem o relogio, kick~...)
EVENTS = ('batida', 'compasso', 'frase') + SOUND_EVENTS + tuple('secao:' + x for x in SECOES) + TRACK_GATES \
    + ('pad:1', 'pad:2', 'pad:3', 'pad:4')
# presets de 1 gesto (dash: botao do knob). faixa = (de, ate') RELATIVA ao valor do knob (None = absoluta 0..1)
MOV_PRESETS = {
    'pulsa':   {'mod': {'b': [], 'modo': 'disparo', 'ev': {'src': 'kick'}, 'env': {'a': 0, 'd': 0.5}}, 'faixa': (0.0, 0.4)},
    'respira': {'mod': {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'sin', 'r': 4, 'ph': 0}}, 'faixa': (-0.25, 0.25)},
    'anda':    {'mod': {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'saw', 'r': 16, 'ph': 0}}, 'faixa': None},
    'passos':  {'mod': {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'passos', 'r': 4, 'ph': 0, 'st': [1, 0, 0.5, 0, 0.75, 0, 0.25, 0]}}, 'faixa': (-0.3, 0.3)},
    'acaso':   {'mod': {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'sh', 'r': 1, 'ph': 0}}, 'faixa': (-0.3, 0.3)},
    'gatilho': {'mod': {'b': ['lfo'], 'modo': 'loop', 'lfo': {'f': 'gat', 'r': 1, 'ph': 0}}, 'faixa': None},
    'grave':   {'mod': {'b': ['grave'], 'modo': 'segue', 'seg': {'a': 10, 'r': 200}}, 'faixa': (0.0, 1.0)},
    'drop':    {'mod': {'b': [], 'modo': 'disparo', 'ev': {'src': 'secao:drop'}, 'env': {'a': 0, 'd': 8}}, 'faixa': (0.0, 1.0)},
    'abaixa':  {'mod': {'b': [], 'modo': 'disparo', 'ev': {'src': 'kick'}, 'env': {'a': 0, 'd': 0.5}}, 'faixa': (0.0, -0.5)},
}


def env(a, d, x, h=0.0):
    """ENVELOPE AD em batidas: x = batidas desde o disparo. Sobe em `a` (linear), cai em `d` (curva (1-t)^2: soco
    rapido e cauda). Antes do disparo / depois do fim = 0. h = SEGURA (2026-12-06): fica no topo h batidas antes de cair (AHD)."""
    if x < 0:
        return 0.0
    a, d, h = max(0.0, float(a or 0)), max(1e-3, float(d or 0.5)), max(0.0, float(h or 0))
    if x < a:
        return x / a
    if x < a + h:
        return 1.0
    t = (x - a - h) / d
    return (1.0 - t) ** 2 if t < 1 else 0.0


def btn_s(k):
    """ENVELOPE DE BOTAO: knob 0..1 -> segundos (10 ms .. ~4 s; curva quadrada = o comeco do knob e' o mais fino)."""
    k = max(0.0, min(1.0, float(k or 0)))
    return 0.01 + 4.0 * k * k


# (12-06, ADSR no fio) o BOTAO = GATE PURO (sobe/cai em 10 ms, sem D): a forma mora no modulo ADSR (adsr_step). (12-20, pedido: "UM modulo:
# o botao abre o gate e o proprio modulo tem A, D, S e R") o BOTAO ADSR = btn com a/d/s/r e a marca `adsr`: o MESMO btn_step (o que o
# adsr_step usa por dentro), sem motor paralelo. Botao gate e ADSR no fio seguem iguais; botao antigo com forma ganha a marca ao abrir.
BTN_PADRAO = {'g': 1, 'a': 0.0, 'd': 0.0, 's': 1.0, 'r': 0.0, 'q': 1.0}
ADSR_PADRAO = {'a': 0.15, 'd': 0.3, 's': 0.7, 'r': 0.4}   # sobe ~0,1 s · assenta ~0,37 s · nivel 70% · cai ~0,65 s (knobs 0..1 -> btn_s)


BTN_PULSO = 0.12   # s: DISPARAR dura no minimo isto (12-18: o pulso era de 10 ms, menos que um quadro: o knob andava 5% e o ADSR nem abria)


def btn_step(bt, st, now, on, presses):
    """ENVELOPE DE BOTAO (2026-12-05, pedido: "o botao envelope de botao, que ativa no ratio que eu definir conforme aperto"):
    bt = {g, a, r, q} (knobs 0..1; a/r -> btn_s); st = o estado dele (dict, mudado aqui); on = segurando AGORA; presses = contador de
    apertos (um toque mais curto que um quadro ainda conta). g = 1 SEGURAR: sobe (linear) em `a` enquanto segura — no minimo o tempo
    de subir, entao um toque rapido ainda sobe —, fica em 1, cai em `r` ao soltar. g = 0 DISPARAR: cada aperto = sobe em `a` e cai em
    `r` (a curva do env), quanto tempo segura nao importa. Saida 0..1 x `q` (QUANTO MEXE).
    ADSR (2026-12-06, pedido: "faca o 1" = D e S no envelope de botao): `d` = ASSENTA (o tempo de ir do topo ate' o nivel) e `s` = o
    NIVEL que fica enquanto segura (0..1). SEGURAR: sobe -> assenta em s -> fica -> cai ao soltar. DISPARAR: sobe -> assenta -> cai
    sozinho (do nivel s). s = 1 = sem D (o de antes). Forma mais curta que BTN_PULSO SEGURA no topo (no nivel s) o que falta."""
    ta, tr = btn_s(bt.get('a', BTN_PADRAO['a'])), btn_s(bt.get('r', BTN_PADRAO['r']))
    sl = max(0.0, min(1.0, float(bt.get('s', BTN_PADRAO['s']))))
    td = btn_s(bt.get('d', BTN_PADRAO['d'])) if sl < 1.0 else 0.0
    if 'c' not in st:
        st.update(c=presses, t0=-1e9, y=0.0, t=now, ph='r')
    if presses != st['c']:
        if presses > st['c']:
            st['t0'], st['ph'] = now, 'a'
        st['c'] = presses
    if bt.get('g', 1):
        dt, y, ph = max(0.0, now - st['t']), st['y'], st.get('ph', 'r')
        if on or now - st['t0'] < ta:
            if ph == 'r':                                 # segurando sem aperto novo visto: sobe de onde esta'
                ph = 'a'
            if ph == 'a':
                y += dt / ta
                if y >= 1.0:
                    y, ph = 1.0, 'd'
            elif ph == 'd':
                y = y - dt / td * (1.0 - sl) if td > 0 else sl
                if y <= sl:
                    y, ph = sl, 's'
            else:
                y = sl
        else:
            if ph != 'r':                                 # comecou a soltar: cai do nivel de agora ate' 0 em `r` (o R inteiro)
                st['yr'] = max(y, 1e-6)
            y, ph = max(0.0, y - dt / tr * st.get('yr', 1.0)), 'r'
        st['y'], st['ph'] = y, ph
    else:
        x, h = now - st['t0'], max(0.0, BTN_PULSO - ta - td - tr)
        if x < ta + td or td <= 0:
            y = env(ta, tr, x, h) if td <= 0 else (x / ta if x < ta else 1.0 - (1.0 - sl) * (x - ta) / td) if x >= 0 else 0.0
        else:
            u = max(0.0, (x - ta - td - h) / tr)
            y = sl * (1.0 - u) ** 2 if u < 1 else 0.0
    st['t'] = now
    return y * max(0.0, min(1.0, float(bt.get('q', 1.0))))


def adsr_step(p, st, now, x):
    """ADSR NO FIO (2026-12-06, pedido: "faca o modulo ADSR no fio"): um alterador que se poe ENTRE um sinal e o alvo. O GATE = o
    sinal de entrada x (0..1) passando de 0,5 (o mesmo comparador do OUT ½: abre em 0,6, fecha em 0,4 — o som nao faz tremer); cada
    abertura = um aperto. Gate aberto = sobe (a) -> assenta (d) ate' o nivel (s) -> fica; fechou = cai (r) do nivel de agora. p = {a, d,
    s, r} (knobs 0..1; tempos por btn_s); st = o estado (dict, mudado aqui). Serve pra qualquer sinal: botao, LFO, faixa, envelope."""
    g = st.setdefault('g', [0, False])                    # [aberturas, aberto]
    if not g[1] and x >= 0.6:
        g[0], g[1] = g[0] + 1, True
    elif g[1] and x <= 0.4:
        g[1] = False
    bt = {'g': 1, 'q': 1.0, **{k: (p or {}).get(k, ADSR_PADRAO[k]) for k in ('a', 'd', 's', 'r')}}
    return btn_step(bt, st.setdefault('e', {}), now, g[1], g[0])


def ev_ok(cond, k, salt=0):
    """CONDICAO do evento (trig condition do Elektron) para a k-esima vez (1, 2, 3...) que ele aconteceu:
    {n: N} a cada N | {a: A, b: B} A:B (a A-esima de cada B) | {p: 0..1} probabilidade | {first: 1} so' a 1a."""
    if not cond:
        return True
    if cond.get('first'):
        return k == 1
    if 'b' in cond:
        b = max(1, int(cond['b']))
        return (k - 1) % b + 1 == max(1, min(b, int(cond.get('a', 1))))
    if 'n' in cond:
        return (k - 1) % max(1, int(cond['n'])) == 0
    if 'p' in cond:
        return _h(k * 7.31 + salt) < float(cond['p'])
    return True


def track_signals(kind, d):
    """Rastreio (dict da track_thread: u_rosto/u_corpo/u_obj + on) -> SINAIS 0..1 com y PRA CIMA (1 = alto da tela).
    Posicao x fica no ultimo lugar quando perde; o resto (y, tamanho, abertura) vai junto com 'on' (some com a pessoa)."""
    d = d or {}
    on = float(d.get('on', 0.0))
    if kind == 'rosto':
        r = d.get('u_rosto')
        if r is None or len(r) < 4:
            return {}
        return {'rosto.x': float(r[0]), 'rosto.y': (1 - float(r[1])) * on, 'rosto.tam': min(1.0, float(r[2]) * 2.5) * on}
    if kind == 'corpo':
        c = d.get('u_corpo')
        if c is None or len(c) < 99:
            return {}
        c = np.asarray(c, np.float32).reshape(33, 3)
        w = [i for i in (15, 16) if c[i, 2] > 0.5] or [15, 16]       # pulsos visiveis (MediaPipe: 15 esq, 16 dir)
        top = min(w, key=lambda i: c[i, 1])                           # a mao mais alta
        return {'mao.x': float(c[top, 0]), 'mao.y': (1 - float(c[top, 1])) * on,
                'corpo.x': float((c[23, 0] + c[24, 0]) / 2), 'corpo.abre': min(1.0, abs(float(c[15, 0] - c[16, 0])) * 1.5) * on}
    if kind == 'obj':
        o = d.get('u_obj')
        if o is None or len(o) < 4:
            return {}
        x0, y0, x1, y1 = (float(v) for v in o[:4])
        return {'obj.x': (x0 + x1) / 2, 'obj.y': (1 - (y0 + y1) / 2) * on, 'obj.tam': min(1.0, max(0.0, (x1 - x0) * (y1 - y0)) * 4) * on}
    return {}


TRACK_KIND = {'rosto': 'rosto', 'mao': 'corpo', 'corpo': 'corpo', 'obj': 'obj'}   # prefixo do sinal -> thread de rastreio


# espelha FREQ_BANDS (native_synth.py) pro lado web/JSON — nome, [lo, hi] default, cor.
_FREQ_BANDS = [
    ('Sub-bass', 20, 250, (30, 140, 255)), ('Low-mid', 250, 500, (0, 200, 255)),
    ('Midrange', 500, 2000, (0, 230, 200)), ('High-mid', 2000, 4000, (140, 140, 255)),
    ('Presence', 4000, 6000, (190, 100, 255)), ('Treble', 6000, 10000, (225, 80, 255)),
    ('Brilliance', 10000, 16000, (255, 70, 210)), ('Air', 16000, 20000, (255, 110, 160)),
]
FREQ_BAND_RGB = {name: rgb for name, _, _, rgb in _FREQ_BANDS}
_GREY = (95, 95, 95)  # Hz que nao cai em nenhuma faixa (buraco no modo crossover)


def _band_rgb_for_hz(hz, lohi=None):
    """Cor da faixa de mixagem que contem esse Hz, ou cinza se nenhuma. `lohi` = [(lo, hi)]x8
    ao vivo (de native_synth.freq_bands); sem ele usa os defaults de _FREQ_BANDS."""
    pairs = lohi if lohi is not None else [(lo, hi) for _, lo, hi, _ in _FREQ_BANDS]
    for (lo, hi), (*_, rgb) in zip(pairs, _FREQ_BANDS):
        if lo <= hz < hi:
            return rgb
    return _GREY


def band_magnitudes(spectrum, freqs, bars):
    """`bars` faixas log (30Hz-Nyquist): (freq do topo, magnitude media bruta). Faixa mais
    estreita que a resolucao da FFT usa o bin mais proximo do centro (senao viraria 0/-120dB,
    artefato, nao silencio de verdade)."""
    edges = np.logspace(np.log10(30), np.log10(freqs[-1]), bars + 1)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (freqs >= lo) & (freqs < hi)
        mag = spectrum[mask].mean() if mask.any() else spectrum[np.argmin(np.abs(freqs - (lo + hi) / 2))]
        out.append((float(hi), float(mag)))
    return out


def audio_dash_data(bands_raw, amp_raw, amp_raw_level, amp_final, amp_smoothing,
                    kick_final, kick_decay, smooth_spectrum, freqs, bars=24, range_db=40.0,
                    band_lohi=None):
    """Monta o dict do dash de audio.

    bands_raw: 8 tuplas (nome, mag_bruta, nivel_bruto, final, smoothing) na ordem grave->agudo
    de FREQ_BANDS. 'bands' sai na ordem de exibicao do terminal: amp primeiro, depois agudo->grave.
    Cada linha tem raw_mag (magnitude crua, sem teto), raw_level (0..1 relativo ao pico da
    propria banda, sem suavizar), final (o que vai pro shader), smoothing (coef attack/release
    que valeu no chunk) e delta = |final - raw_level|.
    'spectrum': `bars` faixas log, agudo em cima, com db absoluto e rel (0..1, dB abaixo do
    pico do frame / range_db)."""
    rows = [{'name': 'amp', 'rgb': None, 'raw_mag': amp_raw, 'raw_level': amp_raw_level,
             'final': amp_final, 'smoothing': amp_smoothing,
             'delta': min(1.0, abs(amp_final - amp_raw_level))}]
    for name, mag, lvl, final, s in reversed(bands_raw):
        rows.append({'name': name, 'rgb': FREQ_BAND_RGB.get(name),
                     'raw_mag': float(mag), 'raw_level': float(lvl), 'final': float(final),
                     'smoothing': float(s), 'delta': min(1.0, abs(float(final) - float(lvl)))})

    mags = band_magnitudes(smooth_spectrum, freqs, bars)
    peak_db = 20.0 * np.log10(max(m for _, m in mags) + 1e-6)
    spectrum = []
    for hz, mag in reversed(mags):
        db = 20.0 * np.log10(mag + 1e-6)
        rel = float(np.clip((db - peak_db + range_db) / range_db, 0.0, 1.0))
        spectrum.append({'hz': int(round(hz)), 'db': round(float(db), 1), 'rel': round(rel, 3),
                         'rgb': _band_rgb_for_hz(hz, band_lohi)})

    return {
        'kick': {'final': round(float(kick_final), 4), 'decay': round(float(kick_decay), 4)},
        'bands': [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows],
        'spectrum': spectrum,
    }


def parse_xrandr(text):
    """Saida de `xrandr --query` -> [{name, primary, active, w, h, x, y, pref}] das saidas CONECTADAS.
    active = tem modo ligado agora (w/h/x/y = geometria atual; 0 se nao). pref = [w, h] do modo
    preferido do EDID (o '+'), senao o 1o listado — e' o que `xrandr --auto` liga. Plug novo
    (telao, processadora, dummy) costuma aparecer conectado mas DESLIGADO."""
    outs, cur = [], None
    for line in (text or '').splitlines():
        m = re.match(r'(\S+) (connected|disconnected)( primary)?(?: (\d+)x(\d+)\+(-?\d+)\+(-?\d+))?', line)
        if m:
            cur = None
            if m.group(2) == 'connected':
                w, h, x, y = (int(v) if v else 0 for v in m.group(4, 5, 6, 7))
                cur = {'name': m.group(1), 'primary': bool(m.group(3)), 'active': bool(m.group(4)),
                       'w': w, 'h': h, 'x': x, 'y': y, 'pref': None}
                outs.append(cur)
            continue
        mm = re.match(r'\s+(\d+)x(\d+)i?\s+(.*)$', line)
        if cur is not None and mm:
            wh = [int(mm.group(1)), int(mm.group(2))]
            if '+' in mm.group(3):
                cur['pref'] = wh
            cur.setdefault('first', wh)
    for o in outs:
        first = o.pop('first', None)
        o['pref'] = o['pref'] or first
    return outs


# TELAO VIRTUAL (src/telao_sim.py): enquanto aberto, o simulador anuncia saidas aqui —
# {"outputs": [{"name": "SIM-1", "w", "h", "label"}], "pid": N}. Native (get_monitors) e dash
# (detectar telao) leem junto com o xrandr; pid morto = arquivo velho, ignorado. A janela de saida
# "vai pra" x = largura da tela X (fora da area visivel; o WM deixa uma tira) e o simulador a
# captura pelo id (composite: pega a janela inteira mesmo fora da tela).
VIRTUAL_OUTPUTS = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir(), 'prisma-telao-virtual.json')


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


def virtual_outputs(screen_w, path=None, alive=_pid_alive):
    """Saidas do telao virtual no formato do parse_xrandr (+ virtual=True), a direita da tela X
    (x = screen_w). [] sem simulador aberto."""
    try:
        with open(path or VIRTUAL_OUTPUTS, encoding='utf-8') as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(d, dict) or not alive(d.get('pid')):
        return []
    out = []
    for o in d.get('outputs') or []:
        try:
            w, h = int(o['w']), int(o['h'])
        except (KeyError, TypeError, ValueError):
            continue
        if w >= 16 and h >= 16:
            out.append({'name': str(o.get('name') or 'SIM-1'), 'primary': False, 'active': True, 'virtual': True,
                        'w': w, 'h': h, 'x': int(screen_w or 0), 'y': 0, 'pref': [w, h],
                        'label': str(o.get('label') or '')})
    return out


def xrandr_screen_w(text):
    """Largura atual da tela X ('Screen 0: ... current W x H') — onde o telao virtual comeca."""
    m = re.search(r'current (\d+) x (\d+)', text or '')
    return int(m.group(1)) if m else 0


def pick_led_output(outs):
    """Qual saida e' o telao: a 1a REAL que NAO e' a principal (sem principal marcada, a 1a depois
    da que tem a tela em 0,0); sem nenhuma, o telao VIRTUAL (simulador). None se so' ha' a do
    operador. Real ganha do virtual: simulador esquecido aberto nao rouba o show."""
    real, virt = [o for o in outs if not o.get('virtual')], [o for o in outs if o.get('virtual')]
    rest = [o for o in real if not o['primary']]
    if len(rest) == len(real):
        rest = [o for o in real if not (o['active'] and o['x'] == 0 and o['y'] == 0)] or real[1:]
    if len(real) < 2:
        rest = []
    return (rest + virt)[0] if rest + virt else None


# ---------- TELAS DO PALCO com forma livre (tuning.SCREENS[i].rot / .poly) ----------
# Uma tela = o PAINEL retangular (x, y, w, h em metros, origem em cima; pw x ph LEDs) GIRADO `rot`
# graus (horario, em volta do centro) e, opcional, recortado pelo poligono `poly` ([[u, v], ...]
# 0..1 no painel SEM giro, origem em cima): fora dele o painel fica apagado. Sem rot/poly = o
# retangulo de sempre. Mesma conta no native (_stage), no dash v2 (shapeAxes) e no telao_sim.
MAX_POLY = 32   # = largura da textura de poligonos do native (POLY_TEX_W)


def screen_poly(t):
    """`poly` valido da tela -> [(u, v), ...] (3..MAX_POLY pontos, 0..1) ou None (= o painel inteiro)."""
    try:
        pts = [(min(1.0, max(0.0, float(p[0]))), min(1.0, max(0.0, float(p[1])))) for p in t.get('poly') or ()]
    except (TypeError, ValueError, IndexError, AttributeError):
        return None
    return pts[:MAX_POLY] if len(pts) >= 3 else None


def screen_axes(t):
    """O painel em metros: (o, ex, ey) — o = canto (u, v) = (0, 0) dele, ex/ey = vetores de u e v
    de 0 a 1. Ponto do painel em metros = o + u*ex + v*ey (ja girado)."""
    x, y, w, h = (float(t[k]) for k in ('x', 'y', 'w', 'h'))
    a = math.radians(float(t.get('rot') or 0.0))
    c, s = math.cos(a), math.sin(a)
    ex, ey = (w * c, w * s), (-h * s, h * c)
    cx, cy = x + w / 2, y + h / 2
    return (cx - (ex[0] + ey[0]) / 2, cy - (ex[1] + ey[1]) / 2), ex, ey


def screen_pts(t):
    """Contorno da tela em metros (o poligono, ou os 4 cantos do painel), ja girado."""
    o, ex, ey = screen_axes(t)
    return [(o[0] + u * ex[0] + v * ey[0], o[1] + u * ex[1] + v * ey[1])
            for u, v in (screen_poly(t) or ((0, 0), (1, 0), (1, 1), (0, 1)))]


def screen_bbox(t):
    """Retangulo (x0, y0, x1, y1) em metros que envolve o contorno da tela."""
    p = screen_pts(t)
    return min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)


def pack_raster(screens, rw, rh):
    """ox/oy de cada tela (pw x ph) no raster rw x rh, como a processadora reempacota: 1o canto livre
    (de cima pra baixo) em algumas ordens; fica a 1a que cabe inteira, senao a que deixa menos px de
    fora (essas vao pra baixo do raster). = pmPack do dash v2. Muda as telas; -> as que nao couberam."""
    def hit(a, b):
        return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
    orders = [lambda t: (-t['ph'], -t['pw']), lambda t: (-t['pw'], -t['ph']),
              lambda t: -t['pw'] * t['ph'], lambda t: -max(t['pw'], t['ph'])]
    best = None
    for key in orders:
        placed, pos, out, bottom = [], {}, 0, 0
        for i, t in sorted(enumerate(screens), key=lambda it: key(it[1])):
            cand = sorted([(0, 0)] + [c for o in placed for c in ((o[0] + o[2], o[1]), (o[0], o[1] + o[3]), (0, o[1] + o[3]))],
                          key=lambda c: (c[1], c[0]))
            at = next((c for c in cand if c[0] + t['pw'] <= rw and c[1] + t['ph'] <= rh
                       and not any(hit((c[0], c[1], t['pw'], t['ph']), o) for o in placed)), None)
            if at is None:
                out += t['pw'] * t['ph']
                at = (0, max(rh, bottom))
            r = (at[0], at[1], t['pw'], t['ph'])
            placed.append(r)
            pos[i] = r
            bottom = max(bottom, r[1] + r[3])
        if best is None or out < best[0]:
            best = (out, pos)
        if not out:
            break
    for i, r in best[1].items():
        screens[i]['ox'], screens[i]['oy'] = r[0], r[1]
    return [t for t in screens if t['ox'] + t['pw'] > rw or t['oy'] + t['ph'] > rh]


def in_poly(pts, x, y):
    """Ponto dentro do poligono (par-impar)."""
    ins, j = False, len(pts) - 1
    for i in range(len(pts)):
        (xi, yi), (xj, yj) = pts[i], pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def vcam_cfg(d):
    """WEBCAM VIRTUAL (tuning.VCAM): {on, w (largura 320..1920), fps 10..60}. Sai SEMPRE 16:9 (w x h pares) com o
    palco encaixado e barras pretas — mudar o palco nao troca o formato da camera (com alguem lendo, trocar falha)."""
    d = d or {}
    w = int(max(320, min(1920, int(d.get('w', 1280)))) // 16 * 16)
    return {'on': int(bool(d.get('on', 0))), 'w': w, 'h': w * 9 // 16 // 2 * 2,
            'fps': int(max(10, min(60, int(d.get('fps', 30)))))}


# ---------------- GRAFO (dash v5, 2026-11-01: cabos como no VCV) ----------------
# OVERLAYS = os NOS: fonte (file = camera/video/imagem), atomo (file '@<id>' = le aquele no'; 1 atomo em BINDINGS[chave]),
# STAGING (kind 'mix') e SAIDA (kind 'out'). Staging e saida = mixer: layers = [{from: '@<id>', opacity, blend, off, mod,
# acao, rect}] (0 = atras; rect = lugar DENTRO dele, 0..1), atomos DEPOIS da mistura em BINDINGS['+<id>']; a saida tem
# rect no PALCO. Entrada aceita UM fio, saida varios. Laco (A -> B -> A) = o fio que fecha le o QUADRO ANTERIOR.
# ESPELHO = item da pilha {file, espelho: <id do original>, id}: knobs/movimento/liga do original, fio e estado do lugar.
NODE_KINDS = ('mix', 'out')
LAYER_PROPS = ('opacity', 'off', 'blend', 'mod', 'acao', 'rect')   # o que era da caixa NA SAIDA e virou da CAMADA
MIRROR_PROPS = ('fx', 'mod', 'opacity', 'off', 'kick', 'in', 'estado', 'region')   # do ORIGINAL; ins/post/id = do lugar


def node_key(o):
    """Chave do no' (= a de BINDINGS): staging/saida = '+<id>'; fonte/atomo = 'file' ('file#N' se repetido)."""
    if o.get('kind') in NODE_KINDS:
        return '+' + str(o.get('id') or '')
    d = o.get('dup')
    return f"{o.get('file', '')}#{d}" if d else o.get('file', '')


def stable_id(key):
    """Id deterministico de uma chave (FNV-1a 32 bits em base 36): a mesma cena antiga migra sempre igual
    (o dash5 faz a mesma conta em stableId)."""
    h = 2166136261
    for ch in str(key).encode('utf-8'):
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    s, d = '', '0123456789abcdefghijklmnopqrstuvwxyz'
    while True:
        h, r = divmod(h, 36)
        s = d[r] + s
        if not h:
            return 'k' + s


def migrate_graph(overlays):
    """Cena SEM saida (todas antes de 2026-11-01) -> a mesma imagem no grafo novo: cada caixa NO AR vira uma camada
    da 'saida 1' (palco inteiro), na mesma ordem, levando o que era dela na SAIDA (LAYER_PROPS). v5 (caixas com xy):
    'off' = meio de corrente, nao entra. v3/v4: 'off' = mudo no programa, entra desligada (menos quem outra fileira le).
    Ja' tem saida = devolve a MESMA lista (o native guarda pela identidade)."""
    if any(o.get('kind') == 'out' or o.get('semsaida') for o in overlays or ()):
        return overlays   # (2026-12-05) semsaida = a pessoa APAGOU a ultima saida: nada vai pro ar (nao e' cena antiga)
    rows = [dict(o) for o in overlays or () if o.get('kind') not in NODE_KINDS]
    v5 = any('xy' in o for o in rows)
    used = {o['id'] for o in rows if o.get('id')}
    for o in rows:
        if not o.get('id'):
            i, base = 1, stable_id(node_key(o))
            o['id'] = base
            while o['id'] in used:
                i += 1
                o['id'] = f'{base}{i}'
            used.add(o['id'])
    read = {str(o['file'])[1:] for o in rows if str(o.get('file') or '').startswith('@')}
    layers = []
    for o in rows:
        lay = {'from': '@' + o['id']}
        for p in LAYER_PROPS:
            if p in o:
                lay[p] = o.pop(p)
        if lay.get('off') and (v5 or o['id'] in read):
            continue
        if (lay.get('opacity') if 'opacity' in lay else 1.0) == 1.0:
            lay.pop('opacity', None)
        layers.append(lay)
    oid = 'o1' if 'o1' not in used else stable_id('saida' + ''.join(sorted(used)))
    return rows + [{'kind': 'out', 'id': oid, 'n': 1, 'nome': 'saída 1', 'layers': layers}]


def _stack_items(b):
    return list((b or {}).get('shaders') or []) + list(((b or {}).get('matte') or {}).get('items') or [])


def graph_index(overlays, bindings):
    """id -> chave do no' que o tem: id da fileira (o FIM, depois da mascara), id de staging/saida e id de cada atomo
    (pilha e mascara; ramo do meio da v4)."""
    ix = {}
    for o in overlays or ():
        if o.get('id'):
            ix[o['id']] = node_key(o)
    for o in overlays or ():
        for it in _stack_items((bindings or {}).get(node_key(o))):
            if it.get('id'):
                ix.setdefault(it['id'], node_key(o))
    return ix


def node_refs(o, b, active=False):
    """'@<id>' que o no' le: fileira = a entrada (file) + entrada B de cada atomo + Luma da mascara; staging/saida = as
    camadas. active=True = so' o que conta pra RODAR (atomo/camada desligada ou camada a 0% nao puxa)."""
    out = []
    if o.get('kind') in NODE_KINDS:
        for L in o.get('layers') or ():
            if active and (L.get('off') or float(L.get('opacity', 1.0) or 0) <= 0):
                continue
            if str(L.get('from') or '').startswith('@'):
                out.append(L['from'])
    elif str(o.get('file') or '').startswith('@'):
        out.append(o['file'])
    for it in _stack_items(b):
        if active and it.get('off'):
            continue
        out += [r for r in it.get('ins') or () if str(r).startswith('@')]
    return out


def graph_order(overlays, bindings):
    """Ordem de render (cada no' DEPOIS de quem ele le) -> (chaves, late): late = {(quem, id lido)} = fios que fecham um
    LACO; esses leem o quadro anterior (como o LocalIn/LocalOut). Ordem estavel: a do OVERLAYS onde nao ha dependencia."""
    ix = graph_index(overlays, bindings)
    deps = {}
    for o in overlays or ():
        k = node_key(o)
        deps[k] = [(ix[r[1:]], r[1:]) for r in node_refs(o, (bindings or {}).get(k)) if ix.get(r[1:]) not in (None, k)]
    seen, out, late = {}, [], set()

    def visit(k):
        seen[k] = 1
        for d, rid in deps.get(k, ()):
            if seen.get(d) == 1:
                late.add((k, rid))
            elif not seen.get(d):
                visit(d)
        seen[k] = 2
        out.append(k)
    for o in overlays or ():
        if not seen.get(node_key(o)):
            visit(node_key(o))
    return out, late


def graph_pull(overlays, bindings, extra=()):
    """Chaves dos nos que precisam RODAR: tudo que chega numa SAIDA (camada ligada) + os ids em `extra` (sinal no:<id>)."""
    ix = graph_index(overlays, bindings)
    by = {node_key(o): o for o in overlays or ()}
    todo = [node_key(o) for o in overlays or () if o.get('kind') == 'out'] + [ix[i] for i in extra if i in ix]
    need = set()
    while todo:
        k = todo.pop()
        if k in need or k not in by:
            continue
        need.add(k)
        todo += [ix[r[1:]] for r in node_refs(by[k], (bindings or {}).get(k), active=True) if r[1:] in ix]
    return need


# ===== CONTRATO DOS MÓDULOS (revisão de design, fase 3, 2026-12-05; design/revisao-design/ARQUITETURA.md §5) =====
# UM registro do que cada TIPO de módulo do canvas TEM: família (cor do gabinete), portas que ENTRAM e que SAEM (com o tipo do cabo:
# img = imagem azul | cv = sinal laranja | ev = evento verde), os controles desenhados, os eventos que ele RECEBE (o cabo de evento mora
# no DESTINO: o 'acao' dele) e os verbos do menu do botão direito. O dash lê daqui pelo /vocab (VOCAB.modules, nada copiado à mão) e o
# teste t6_contrato_dos_modulos confere que o canvas de verdade não tem NADA fora do contrato (porta, controle ou item de menu novo =
# entra aqui primeiro). Portas = as do grafo (a/b/m/out; L = as camadas da mistura/saída; cv = o sinal de cada controle). (rodada 5: o canvas G6 saiu;
# o 'evento' — relógio e som — saiu com ele: o evento mora no DESTINO, pelo L)
# (rodada 6b, 2026-12-23) 'mover' e 'lugar automático' = a CAIXA no mapa (o lugar escolhido, mp): só no direito do mapa
_MENU_FONTE = ['pôr no ar', 'tirar do ar', 'fora da máscara', 'juntar as máscaras', 'mandar pra uma saída']   # (12-05) saída nova lendo o módulo
MODULES = {
    'fonte': {'fam': ['fonte'], 'entra': {'m': 'img'}, 'sai': {'out': 'img'}, 'controles': ['addc', 'fundo', 'vbar', 'vgo', 'vpau', 'vrev', 'vnext'],   # vnext = ▶▶ o proximo da LISTA (12-20)   # fundo = sem | claro | escuro (12-17, so' imagem); addc = trocar a fonte (12-16: uma fonte = um arquivo; a bandeja saiu); (12-08) vbar = a barra do video (marca), vgo = ▶ da marca, vpau = pausa, vrev = inverter (a velocidade saiu)
              'recebe': ['tocar', 'proxima'],   # tocar = o EVENTO no ▶ (a cada kick recomeca na marca); proxima = o EVENTO no ▶▶ (12-20: o proximo da lista)
              'menu': ['abrir na lente', 'mover', 'lugar automático', 'lista da fonte'] + _MENU_FONTE + ['cruzar com outra imagem', 'entrar no mix', 'máscara', 'preencher a tela', 'auto-nível', 'rebater', 'usar o som deste vídeo', 'duplicar', 'apagar']},
    'atomo': {'fam': list(ATOM_CATS) + ['outros'], 'entra': {'a': 'img', 'b': 'img', 'm': 'img', 'cv': 'cv'}, 'sai': {'out': 'img'},
              'controles': ['knob', 'rot', 'notch', 'btn', 'fader', 'cvj', 'led'], 'recebe': ['alterna', 'opcao:<knob>'],
              'menu': ['abrir na lente', 'mover', 'lugar automático', 'mistura', 'entrada B sem cabo', 'semear agora', 'limpar agora', 'semeia sozinho em', 'limpa sozinho em',
                       'espelhar', 'variações', 'ler o fio A (cena antiga)', 'tirar “só na batida” (cena antiga)',
                       'só no assunto → máscara (cena antiga)', 'só no fundo → máscara (cena antiga)'] + _MENU_FONTE
                      + ['cruzar com outra imagem', 'entrar no mix', 'máscara', 'soltar da corrente', 'duplicar', 'apagar']},   # (12-22, painel novo) os gestos do canvas que viraram menu: entraNoMix, maskNode, soltaDaCorrente
    'mistura': {'fam': ['mistura'], 'entra': {'L': 'img', 'cv': 'cv'}, 'sai': {'out': 'img'}, 'controles': ['fader', 'eye', 'cvj'],
                'recebe': ['alterna'], 'menu': ['abrir na lente', 'mover', 'lugar automático', 'renomear', 'virar saída', 'mandar pra uma saída', 'cruzar com outra imagem', 'entrar no mix', 'duplicar', 'apagar']},
    'saida': {'fam': ['saida'], 'entra': {'L': 'img', 'cv': 'cv'}, 'sai': {}, 'controles': ['fader', 'eye', 'cvj'],
              'recebe': ['alterna'], 'menu': ['abrir na lente', 'mover', 'lugar automático', 'renomear', 'virar mistura', 'no palco', 'posição e tamanho no palco', 'copiar saída', 'duplicar', 'apagar']},
    'alterador': {'fam': ['alterador'], 'entra': {'trig': 'ev'}, 'sai': {'out': 'cv'}, 'controles': ['botao', 'frequencia', 'adsr'], 'recebe': [],   # adsr = o BOTAO ADSR (12-20: sobe/assenta/nivel/cai no proprio botao)
                  'menu': ['sinal', 'duplicar', 'apagar']},   # (rodada 5) sinal = a lente do bloco no Q
    'adsr': {'fam': ['alterador'], 'entra': {'in': 'cv'}, 'sai': {'out': 'cv'}, 'controles': ['adsr'], 'recebe': [],
             'menu': ['sinal', 'duplicar', 'apagar']},   # ADSR NO FIO (12-06): entra o sinal de um alterador, sai o envelope
    'mao': {'fam': ['mao'], 'entra': {}, 'sai': {'fader': 'cv', 'pad': 'ev'}, 'controles': ['fader', 'pad'], 'recebe': [],
            'menu': ['abrir na lente', 'apagar']},
}
# o direito num CONTROLE (knob, fader da entrada, controle da MÃO): o movimento e o MIDI daquele controle + o menu do módulo dele
# (rodada 5, 2026-12-23: 'abrir na lente' = o 1o item do direito numa caixa do mapa; 'enquadrar' fica no menuOf/alterador)
MODULE_CTRL_MENU = ['quem mexe aqui', 'movimento', 'movimento e eventos', 'mistura desta entrada', 'aprender MIDI', 'tirar o MIDI', 'o módulo']   # (rodada 5) o direito na LINHA do mapa: quem mexe aqui = o L


# ===== INVARIANTES (revisão de design, fase 3, 2026-12-05; design/revisao-design/ARQUITETURA.md §3) =====
# O que TEM que valer no estado depois de qualquer mudança. Função PURA (sem servidor, sem disco), com espelho no dash5
# (`invariants`, mesma entrada, mesma saída — teste t6_js_python_concordam). Devolve [(codigo, detalhe)] ordenado; [] = ok.
# Quem chama: o servidor depois de cada transação (PRISMA_CHECK=1 = falha alto; sem = só avisa no log) e os testes.
INV_CODES = ('id_repetido', 'fio_solto', 'movimento_divergente', 'cena_repetida')   # (2026-12-05: os bancos de cenas sairam)
# (pilha de fonte que SAIU não é erro: "fora do pool some mas fica lembrado" — volta com a fonte; os ids dela não contam)
_MOV_FAIXA = ('lo', 'hi', 'mais', 'pausa', 'gira')   # o que cada knob tem de SEU num movimento compartilhado (pausa = REC ARM; gira = SEM FIM); o resto (a receita) é igual pro mesmo id


def _mods(overlays, bindings):
    """(movimento, onde) de TODO movimento da mesa — o forEachMod do dash: pilha e máscara de cada fileira, a fileira, as camadas
    (com os 'mais' = outros ativadores do mesmo knob), a pilha ~post e os alteradores (~ctl: mod.sinal)."""
    keys = [node_key(o) for o in overlays or ()] + [k for k in ('~post', '~ctl') if k in (bindings or {})]
    for k in keys:
        for j, it in enumerate(_stack_items((bindings or {}).get(k))):
            for n, m in sorted((it.get('mod') or {}).items()):
                yield m, f'{k}[{j}].{n}'
                for x, e in enumerate(m.get('mais') or ()):
                    yield e, f'{k}[{j}].{n}+{x}'
    for o in overlays or ():
        for n, m in sorted((o.get('mod') or {}).items()):
            yield m, f'{node_key(o)}.{n}'
        for i, L in enumerate(o.get('layers') or ()):
            for n, m in sorted((L.get('mod') or {}).items()):
                yield m, f'{node_key(o)}/{i}.{n}'
                for x, e in enumerate(m.get('mais') or ()):
                    yield e, f'{node_key(o)}/{i}.{n}+{x}'


def invariants(st):
    """st = {overlays, bindings, scenes: [nome | {name}]}. Cada chave é opcional."""
    ov, bd = st.get('overlays') or [], st.get('bindings') or {}
    bad = set()
    seen = set()   # ids: fileira, staging/saída e cada item de pilha (átomo, máscara, alterador, MÃO) — um espaço só (graph_index)
    for o in ov:
        if o.get('id'):
            (bad.add(('id_repetido', o['id'])) if o['id'] in seen else seen.add(o['id']))
    keys = {node_key(o) for o in ov}
    for k, b in sorted(bd.items()):
        if k not in keys and not str(k).startswith('~'):
            continue
        for it in _stack_items(b):
            if it.get('id'):
                (bad.add(('id_repetido', it['id'])) if it['id'] in seen else seen.add(it['id']))
    ix = graph_index(ov, bd)
    for o in ov:
        for r in node_refs(o, bd.get(node_key(o))):
            if r != '@-' and r[1:] not in ix:
                bad.add(('fio_solto', f'{node_key(o)} -> {r}'))
    rec = {}
    for m, where in _mods(ov, bd):
        if isinstance(m, dict) and m.get('id'):
            r = json.dumps({k: v for k, v in m.items() if k not in _MOV_FAIXA}, sort_keys=True)
            if rec.setdefault(m['id'], r) != r:
                bad.add(('movimento_divergente', m['id']))
    names = [s if isinstance(s, str) else (s or {}).get('name') for s in st.get('scenes') or ()]
    for n in {n for n in names if names.count(n) > 1}:
        bad.add(('cena_repetida', n))
    return sorted(bad)


def solta_fios(overlays, bindings):
    """Depois de uma MESCLA (revisão de design, fase 5; ARQUITETURA.md §4): a outra aba apagou um nó enquanto esta ligava um cabo
    nele -> o cabo SOLTA, como o removeRow faria: a camada sai da mistura/saída, a entrada A fica sem entrada ('@-'; a pilha vai
    junto pra chave nova), a entrada B e a Luma da máscara saem. -> (overlays, bindings, quantos soltaram); nada = os MESMOS objetos.
    Só o servidor usa (depois do merge3); fora da mescla um fio solto é defeito de quem mandou e as invariantes acusam."""
    ov, bd, n = json.loads(json.dumps(overlays or [])), json.loads(json.dumps(bindings or {})), 0
    for _ in range(8):   # soltar a Luma tira um id: repete até parar (na prática 1 volta)
        ix, n0 = graph_index(ov, bd), n
        miss = lambda r: isinstance(r, str) and r.startswith('@') and r != '@-' and r[1:] not in ix
        for o in ov:
            if o.get('kind') in NODE_KINDS:
                keep = [L for L in o.get('layers') or [] if not miss(L.get('from'))]
                n += len(o.get('layers') or []) - len(keep)
                o['layers'] = keep
        for o in [o for o in ov if o.get('kind') not in NODE_KINDS and miss(o.get('file'))]:
            old = node_key(o)
            o['file'] = '@-'
            same = [r for r in ov if r is not o and r.get('kind') not in NODE_KINDS and r.get('file') == '@-']
            if same:
                o['dup'] = max(int(r.get('dup') or 1) for r in same) + 1
            else:
                o.pop('dup', None)
            if old in bd:
                bd[node_key(o)] = bd.pop(old)
            n += 1
        for k in [node_key(o) for o in ov]:
            b = bd.get(k) or {}
            for it in b.get('shaders') or []:
                if any(miss(r) for r in it.get('ins') or ()):
                    it.pop('ins')
                    n += 1
            mt = b.get('matte')
            if mt:
                keep = [x for x in mt.get('items') or [] if not any(miss(r) for r in x.get('ins') or ())]
                n += len(mt.get('items') or []) - len(keep)
                if keep:
                    mt['items'] = keep
                else:
                    b.pop('matte')
        if n == n0:
            break
    return (ov, bd, n) if n else (overlays, bindings, 0)


# ===== MESCLA DE 3 (revisão de design, fase 3, 2026-12-05; ARQUITETURA.md §4): "duas abas (ou a aba e o MIDI) mexendo ao mesmo
# tempo não se desfazem". O dash manda a mesa INTEIRA (camadas | pilhas); se ela foi calculada de uma revisão (base) MAIS VELHA que
# uma mudança de OUTRO (aba, pad do MIDI na grade, troca de cena), o servidor aplica só o que ESTA aba mudou (mine × base) por cima
# do estado atual (theirs). Mesmo campo mudado pelos dois = o pedido mais NOVO (mine) ganha.
_NADA = object()


def _by_id(x):
    """lista de dicts com identidade ÚNICA em todos -> {chave: item}: 'id' (fileiras, átomos) ou 'from' (as CAMADAS de uma
    mistura/saída: o pad do MIDI desliga uma, o fader mexe noutra da mesma saída); senão None (lista sem identidade = um valor só)"""
    if not isinstance(x, list) or not all(isinstance(i, dict) for i in x):
        return None
    for k in ('id', 'from'):
        if all(i.get(k) for i in x):
            d = {(k, i[k]): i for i in x}
            if len(d) == len(x):
                return d
    return None if x else {}


_JUNTOS = ('file', 'dup')   # (fase 5) a CHAVE do nó (file#dup) mescla como UM campo: o file de uma aba com o dup da outra = pilha órfã


def merge3(base, mine, theirs):
    """base = a mesa que ESTA aba tinha; mine = o que ela mandou; theirs = a mesa agora. Dict: chave por chave (file + dup juntos).
    Lista de dicts com id único (fileiras, átomos da pilha): item por item, na ordem de mine (o que só o outro criou entra no fim; o
    que esta aba apagou sai; o que o outro apagou e esta aba não mexeu sai). Resto (número, texto, lista sem id): mudou aqui = mine,
    senão theirs."""
    if mine == base:
        return theirs
    if theirs == base or theirs is _NADA:
        return mine
    if isinstance(mine, dict) and isinstance(theirs, dict) and ('id' in mine or 'id' in theirs) and mine.get('id') != theirs.get('id'):
        # OUTRO objeto no mesmo lugar (o knob trocou de movimento numa aba): inteiro, nunca o id de um com a receita do outro
        return mine if mine.get('id') != (base.get('id') if isinstance(base, dict) else None) else theirs
    if isinstance(base, dict) and isinstance(mine, dict) and isinstance(theirs, dict):
        out = {}
        g = lambda d: tuple(d.get(k, _NADA) for k in _JUNTOS)
        uni = _JUNTOS if 'file' in mine or 'file' in theirs else ()
        src = mine if g(mine) != g(base) else theirs
        for k in list(mine) + [k for k in theirs if k not in mine]:
            if k in uni:
                if k in src:
                    out[k] = src[k]
                continue
            b, m, t = base.get(k, _NADA), mine.get(k, _NADA), theirs.get(k, _NADA)
            if m is _NADA:   # esta aba NAO tem a chave: tirou (tinha na base) ou nunca viu (o outro criou)
                if b is _NADA:
                    out[k] = t
                continue
            if b is _NADA and str(k).startswith('~') and isinstance(m, dict) and isinstance(t, dict):
                b = {}   # as duas abas criaram a MESMA pilha GLOBAL (o 1o alterador das duas = '~ctl'): mescla item a item. (A pilha
                #          de um NÓ não: a mesma chave nas duas = nós diferentes, quem separa é o chaves_unicas — 2026-12-08, stress)
            r = m if b is _NADA and t is _NADA else merge3(b, m, t)
            if r is not _NADA:
                out[k] = r
        return out
    bb, mm, tt = _by_id(base) if base is not _NADA else {}, _by_id(mine), _by_id(theirs)
    if bb is not None and mm is not None and tt is not None:
        out = []
        for i, m in mm.items():
            b, t = bb.get(i, _NADA), tt.get(i, _NADA)
            if t is _NADA and b is not _NADA and m == b:   # o outro apagou, esta aba nao mexeu
                continue
            out.append(m if t is _NADA else merge3(b, m, t))
        out += [t for i, t in tt.items() if i not in mm and i not in bb]   # o que SO' o outro criou
        return out
    return mine


def _receitas(ov, bd):
    """{id: a receita (o movimento sem o que é do knob: _MOV_FAIXA)} — a 1ª ocorrência de cada id"""
    out = {}
    for m, _w in _mods(ov, bd):
        if isinstance(m, dict) and m.get('id'):
            out.setdefault(m['id'], {k: v for k, v in m.items() if k not in _MOV_FAIXA})
    return out


def um_movimento(overlays, bindings, base, mine, theirs):
    """Depois da MESCLA (2026-12-08, stress `estado`): o MESMO id = a MESMA receita (ATOMO.md §10), mas cada lugar mescla sozinho —
    esta aba religou a entrada do nó (a pilha mudou de chave, sem base) e a outra mudou a receita: o knob ficava com a velha e o
    alterador com a nova. Aqui a receita de cada id divergente = merge3(base, mine, theirs) das receitas, posta em TODO lugar (o
    lo/hi/mais/pausa de cada knob ficam). base/mine/theirs = (overlays, bindings). -> (overlays, bindings, quantos ids); nada = os MESMOS."""
    ver = {}
    for m, _w in _mods(overlays, bindings):
        if isinstance(m, dict) and m.get('id'):
            ver.setdefault(m['id'], set()).add(json.dumps({k: v for k, v in m.items() if k not in _MOV_FAIXA}, sort_keys=True))
    bad = {i for i, s in ver.items() if len(s) > 1}
    if not bad:
        return overlays, bindings, 0
    rb, rm, rt = _receitas(*base), _receitas(*mine), _receitas(*theirs)
    ov, bd = json.loads(json.dumps(overlays)), json.loads(json.dumps(bindings or {}))
    for i in bad:
        m_, t_ = rm.get(i, _NADA), rt.get(i, _NADA)
        r = t_ if m_ is _NADA else m_ if t_ is _NADA else merge3(rb.get(i, {}), m_, t_)
        for m, _w in _mods(ov, bd):
            if isinstance(m, dict) and m.get('id') == i:
                fica = {k: m[k] for k in _MOV_FAIXA if k in m}
                m.clear()
                m.update(r, **fica)
    return ov, bd, len(bad)


def chaves_unicas(overlays, bindings, theirs_ov, theirs_bd, mine_bd, mine_ov=None):
    """Depois da MESCLA (fase 5): duas abas criaram ao mesmo tempo a mesma fonte (cada uma calculou o mesmo dup: chave file#dup igual,
    ids diferentes) -> o servidor descartava uma na normalização e o cabo que lia ela soltava. Em cada colisão fica com a chave quem
    JÁ a tinha no servidor (theirs); a outra volta pra chave que o servidor deu a ela (a aba ainda não tinha visto a renumeração) ou
    ganha um dup novo, e leva a pilha que ESTA aba mandou pra ela (mine_bd na chave velha). -> (overlays, bindings, quantas trocaram);
    nada = os MESMOS objetos."""
    row = lambda o: o.get('kind') not in NODE_KINDS
    tro = {o['id']: o for o in theirs_ov or () if row(o) and o.get('id')}
    tkey = {i: node_key(o) for i, o in tro.items()}
    mkey = {o['id']: node_key(o) for o in mine_ov or () if row(o) and o.get('id')}
    grupos = {}
    for o in overlays or ():
        if row(o):
            grupos.setdefault(node_key(o), []).append(o)
    colide = {k: g for k, g in grupos.items() if len(g) > 1}
    if not colide:
        return overlays, bindings, 0
    ov, bd = json.loads(json.dumps(overlays)), json.loads(json.dumps(bindings or {}))
    por_pos = {id(o0): o for o0, o in zip(overlays, ov)}
    usadas, n = set(grupos), 0
    for k, g in colide.items():
        fica = next((o for o in g if tkey.get(o.get('id')) == k), None) or next((o for o in g if o.get('id') in tkey), g[0])
        for o0 in g:
            if o0 is fica:
                continue
            o, tk = por_pos[id(o0)], tkey.get(o0.get('id'))
            if tk and tk != k and tk not in usadas:   # a chave que o servidor já tinha dado a ela
                o['file'] = tro[o['id']]['file']
                if tro[o['id']].get('dup'):
                    o['dup'] = tro[o['id']]['dup']
                else:
                    o.pop('dup', None)
            else:
                o['dup'] = max(int(r.get('dup') or 1) for r in ov if row(r) and r.get('file') == o['file']) + 1
            nk = node_key(o)
            usadas.add(nk)
            if o0.get('id') and mkey.get(o0['id']) == k and mine_bd is not None and k in mine_bd:   # a pilha que ESTA aba mandou pra ela
                bd[nk] = json.loads(json.dumps(mine_bd[k]))
                if k in (theirs_bd or {}) and tkey.get(fica.get('id')) == k:
                    bd[k] = json.loads(json.dumps(theirs_bd[k]))
            else:
                bd.setdefault(nk, {'shaders': [], 'fx': {}})
            n += 1
    return ov, bd, n


# os CASOS das invariantes (o self-check daqui e o t6_js_python_concordam usam OS MESMOS): (estado, o que tem que acusar)
_INV_BOM = {'overlays': [{'file': 'a.png', 'id': 'r1'}, {'file': '@r1', 'id': 'r2'}, {'kind': 'mix', 'id': 'x1', 'layers': [{'from': '@-'}]},
                         {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@r2', 'mod': {'opacity': {'b': ['kick'], 'id': 'm2', 'lo': 0, 'hi': 1}}}]}],
            'bindings': {'@r1': {'shaders': [{'file': 'Matiz.frag', 'id': 'k1', 'ins': ['src', '@r1'],
                                              'mod': {'giro': {'b': ['lfo'], 'lfo': {'f': 'sin'}, 'id': 'm1', 'lo': 0.2, 'hi': 0.8}}}]},
                         '~ctl': {'shaders': [{'file': 'ctl', 'id': 'c1', 'mod': {'sinal': {'b': ['lfo'], 'lfo': {'f': 'sin'}, 'id': 'm1'}}}]},
                         'sumiu.png': {'shaders': [{'file': 'Matiz.frag', 'id': 'k1'}]}},   # pilha lembrada de fonte que saiu: o k1 dela nao conta
            'scenes': ['A', 'B']}
_INV_CASES = [
    (_INV_BOM, []),
    (dict(_INV_BOM, overlays=_INV_BOM['overlays'] + [{'file': 'b.png', 'id': 'r1'}, {'file': 'c.png', 'id': 'k1'}]),
     [('id_repetido', 'k1'), ('id_repetido', 'r1')]),
    (dict(_INV_BOM, overlays=_INV_BOM['overlays'] + [{'kind': 'out', 'id': 'o2', 'layers': [{'from': '@zz'}]}, {'file': '@yy', 'id': 'r9'}]),
     [('fio_solto', '+o2 -> @zz'), ('fio_solto', '@yy -> @yy')]),
    (dict(_INV_BOM, bindings=dict(_INV_BOM['bindings'], **{'@r1': {'shaders': [{'file': 'Matiz.frag', 'id': 'k1', 'ins': ['@nada'],
                                                                                 'mod': {'giro': {'b': ['kick'], 'id': 'm1'}}}]}})),
     [('fio_solto', '@r1 -> @nada'), ('movimento_divergente', 'm1')]),
    (dict(_INV_BOM, scenes=['A', 'A', {'name': 'B'}]), [('cena_repetida', 'A')]),
    ({'overlays': [], 'bindings': {}}, []),
]


def resolve_mirrors(bindings):
    """ESPELHOS -> itens de verdade pro motor: knobs, movimento, opacidade, liga/desliga (MIRROR_PROPS) do ORIGINAL;
    fio (ins, post), id (estado = um buffer por LUGAR) e chave da cena do lugar; '_seed' = id do original (o mesmo
    acaso). Original sumido = o espelho roda com o que tem. Sem espelho = devolve o MESMO dict."""
    if not any(it.get('espelho') for b in (bindings or {}).values() for it in (b or {}).get('shaders') or ()):
        return bindings
    orig = {}
    for b in bindings.values():
        for it in _stack_items(b):
            if it.get('id') and not it.get('espelho'):
                fx = it['fx'] if isinstance(it.get('fx'), dict) else ((b.get('fx') or {}).get(it.get('file')) or {})
                orig[it['id']] = dict(it, fx=fx)
    out = {}
    for k, b in bindings.items():
        st = (b or {}).get('shaders') or []
        if not any(it.get('espelho') for it in st):
            out[k] = b
            continue
        new = []
        for it in st:
            o = orig.get(it.get('espelho')) if it.get('espelho') else None
            if o and o.get('file') == it.get('file'):
                it = dict({p: it[p] for p in ('file', 'id', 'ins', 'post', 'espelho') if p in it},
                          **{p: o[p] for p in MIRROR_PROPS if p in o}, _seed=o['id'])
            new.append(it)
        out[k] = dict(b, shaders=new)
    return out


if __name__ == '__main__':  # self-check (roda: python dash_data.py)
    assert pin_rect({'box': [100, 50, 400, 400], 'onde': 'programa', 'aspect': 2}) == (100, 150, 400, 200), 'fixada: cabe no PROGRAMA'
    assert pin_rect({'box': [0, 0, 1000, 800], 'onde': 'se', 'tam': 0.3, 'aspect': 1.5}) == (684, 584, 300, 200), 'fixada: canto sudeste'
    _sd = {'monitor': 'HDMI-0', 'fullscreen': True, 'w': 1920, 'h': 1080, 'again': 1}
    assert saida_ao_abrir(_sd, ['DP-1', 'HDMI-0']) == {'monitor': 'HDMI-0', 'fullscreen': 1, 'w': 1920, 'h': 1080}, 'a saida volta no monitor de antes'
    assert saida_ao_abrir(_sd, ['DP-1']) is None and saida_guardada(_sd), 'monitor fora do cabo: janela comum, o guardado fica'
    assert saida_ao_abrir({'monitor': '', 'w': 800, 'h': 450}, [])['w'] == 800, 'janela: o tamanho volta'
    assert saida_ao_abrir({'monitor': PIN_MON, 'pin': {'box': [0, 0, 900, 500], 'onde': 'se'}}, [])['pin']['onde'] == 'se', 'por cima do PRISMA volta'
    assert saida_guardada(None) is None and saida_guardada({'w': 'x'}) is None and saida_guardada({'monitor': PIN_MON}) is None
    assert pin_rect({'box': [0, 0, 1000, 800], 'onde': 'nw', 'tam': 0.3, 'aspect': 1.5})[:2] == (16, 16) and norm_pin({'box': [1, 2]}) is None
    assert band_gate(0.3, None) == 0.3 and band_gate(0.3, {'th': 0.4, 'm': 'ativa'}) == 0.0 and band_gate(0.5, {'th': 0.4}) == 0.5, 'limiar ativa = gate'
    assert band_gate(0.9, {'th': 0.6, 'm': 'teto'}) == 0.6 and band_gate(0.2, {'th': 0.6, 'm': 'teto'}) == 0.2, 'limiar teto = limite'
    assert norm_silencio({'amp': 0.0123456, 'bass': 1e-5, 'bands': {'Air': 0.002, 'lixo': 9}, 'flux': {'chimbal': 0.5, 'x': 1},
                          'quando': '2026-11-19 10:00'}) == {'amp': 0.01235, 'bass': 1e-5, 'bands': {'Air': 0.002}, 'flux': {'chimbal': 0.5},
                                                              'quando': '2026-11-19 10:00'}, 'silencio normalizado'
    assert norm_silencio(None) == {} and norm_silencio({'amp': 'x'}) == {} and norm_silencio({'amp': 0}) == {}, 'lixo/vazio = sem calibracao'
    assert norm_band_gate({'Air': {'th': 2, 'm': 'x'}, 'amp': {'th': 1, 'm': 'teto'}, 'lixo': {'th': .5}, 'kick': {'th': 0}}, ('Air', 'amp', 'kick')) \
        == {'Air': {'th': 1.0, 'm': 'ativa'}}, 'limiar: so\' faixa conhecida, neutro sai'
    # GRAFO: a cena antiga vira saida 1 com as caixas no ar, na mesma ordem; ja' migrada = a mesma lista
    v5 = [{'file': 'webcam:/dev/video0', 'id': 'c1', 'xy': [0, 0], 'off': 1}, {'file': '@c1', 'id': 'c2', 'xy': [9, 0], 'opacity': 0.5,
          'blend': 'soma', 'rect': [0, 0, 0.5, 0.5]}, {'file': 'a.png', 'xy': [0, 99], 'mod': {'opacity': {'b': ['kick']}}}]
    g = migrate_graph(v5)
    assert [o.get('kind') for o in g] == [None, None, None, 'out'] and g[2]['id'] == stable_id('a.png') == migrate_graph(v5)[2]['id']
    assert g[3]['layers'] == [{'from': '@c2', 'opacity': 0.5, 'blend': 'soma', 'rect': [0, 0, 0.5, 0.5]},
                              {'from': '@' + g[2]['id'], 'mod': {'opacity': {'b': ['kick']}}}], g[3]
    assert 'off' not in g[0] and 'opacity' not in g[1] and migrate_graph(g) is g and v5[1]['opacity'] == 0.5, 'migra sem mexer no original'
    v4 = migrate_graph([{'file': 'a.png', 'id': 'r1', 'off': 1}, {'file': '@r1', 'id': 'r2'}, {'file': 'b.png', 'id': 'r3', 'off': 1}])
    assert v4[3]['layers'] == [{'from': '@r2'}, {'from': '@r3', 'off': 1}], 'v4: mudo continua na saida (desligado); lido por outra nao'
    # ENVELOPE DE BOTAO: segurar sobe e fica, soltar cai; toque rapido ainda sobe; disparar = sobe e cai sozinho; quanto = escala
    st, bt = {}, {'g': 1, 'a': 0.0, 'r': 0.5, 'q': 0.5}   # sobe em 10 ms, cai em ~1,01 s, mexe a metade
    assert btn_step(bt, st, 0.0, False, 0) == 0.0
    assert btn_step(bt, st, 0.1, True, 1) == 0.5 and btn_step(bt, st, 2.0, True, 1) == 0.5, 'segurando: sobe e fica (x quanto)'
    assert 0 < btn_step(bt, st, 2.5, False, 1) < 0.5 and btn_step(bt, st, 3.2, False, 1) == 0.0, 'soltou: cai em r'
    assert btn_step(bt, st, 4.0, False, 2) > 0, 'toque mais curto que um quadro (on nunca visto) ainda sobe'
    st, bt = {}, {'g': 1, 'a': 0.0, 'd': 0.5, 's': 0.4, 'r': 0.5, 'q': 1.0}   # ADSR: assenta em ~1 s ate' 40%
    btn_step(bt, st, 0.0, False, 0)
    assert btn_step(bt, st, 0.05, True, 1) == 1.0, 'ADSR: o topo'
    assert 0.4 < btn_step(bt, st, 0.5, True, 1) < 1.0 and btn_step(bt, st, 2.0, True, 1) == 0.4, 'ADSR: assenta no nivel e fica'
    assert 0 < btn_step(bt, st, 2.5, False, 1) < 0.4 and btn_step(bt, st, 3.2, False, 1) == 0.0, 'ADSR: soltou, cai do nivel (em r inteiro)'
    # ADSR NO FIO: o gate = o sinal passando de 0,5 (abre em 0,6, fecha em 0,4); sobe, assenta no nivel, cai ao fechar
    st, p = {}, {'a': 0.0, 'd': 0.5, 's': 0.4, 'r': 0.5}
    assert adsr_step(p, st, 0.0, 0.0) == 0.0 and adsr_step(p, st, 0.05, 0.55) == 0.0, 'ADSR no fio: abaixo de 0,6 nao abre'
    assert adsr_step(p, st, 0.1, 0.7) == 1.0 and 0.4 < adsr_step(p, st, 0.5, 0.7) < 1.0, 'ADSR no fio: abriu = sobe ao topo e assenta'
    assert adsr_step(p, st, 3.0, 0.45) == 0.4, 'ADSR no fio: 0,45 ainda aberto (histerese) = fica no nivel'
    assert 0 < adsr_step(p, st, 3.5, 0.2) < 0.4 and adsr_step(p, st, 4.2, 0.2) == 0.0, 'ADSR no fio: fechou = cai'
    assert st['g'] == [1, False], 'ADSR no fio: uma abertura'
    st, bt = {}, {'g': 0, 'a': 0.0, 'd': 0.5, 's': 0.4, 'r': 0.5, 'q': 1.0}
    btn_step(bt, st, 0.0, False, 0); btn_step(bt, st, 0.0, False, 1)   # o aperto em t = 0
    v = [btn_step(bt, st, t, False, 1) for t in (0.02, 0.5, 1.2, 3.0)]
    assert v[0] > 0.9 and 0.4 < v[1] < 1 and 0 < v[2] < 0.4 and v[3] == 0.0, f'ADSR disparar: sobe, assenta, cai sozinho {v}'
    assert env(0.0, 0.5, 0.3, 0.5) == 1.0 and env(0.0, 0.5, 0.75, 0.5) == 0.25, 'SEGURA: fica no topo h batidas e depois cai'
    assert env_ciclo({'a': 0, 'd': 0.5}, 'batida', 3.0) is None and env_ciclo({'r': 1, 'd': 0.5}, 'kick', 3.0) is None, 'sem r / fora do relogio'
    assert env_ciclo({'a': 0, 'd': 0.5, 'r': 0.5}, 'batida', 3.0) == 1.0 and env_ciclo({'a': 0, 'd': 0.5, 'r': 0.5}, 'batida', 3.5) == 1.0, 'r=1/2: 2 socos por batida'
    st = {}; fase_continua(st, 4, 10.0); o = fase_continua(st, 2, 10.0)
    assert abs(lfo({'r': 2}, 10.0, o) - lfo({'r': 4}, 10.0)) < 1e-9 and abs(lfo({'r': 2}, 10.5, o) - lfo({'r': 4}, 10.0)) > 0.01, 'trocar r: a fase continua (e a onda segue no r novo)'
    for f in LFO_SHAPES:   # em HZ: o relogio e' o segundo, o BPM nao entra
        assert abs(lfo({'f': f, 'hz': 2, 'r': 4}, 3.3) - lfo({'f': f, 'r': 0.5}, 3.3)) < 1e-9, f'hz 2 = um ciclo a cada meio segundo: {f}'
    assert env_ciclo({'a': 0, 'd': 0.5, 'hz': 2}, 'batida', 3.5) == 1.0 and env_ciclo({'a': 0, 'd': 0.5, 'hz': 2}, 'kick', 3.5) is None, 'envelope em hz'
    st = {}; o = fase_continua(st, 4, 9.0); y0 = lfo({'f': 'saw', 'r': 4}, 9.0, o); o = fase_continua(st, 0.5, 777.7, 's')
    assert abs(lfo({'f': 'saw', 'hz': 2}, 777.7, o) - y0) < 1e-6, 'trocar batidas -> Hz: a onda continua de onde estava'
    y1 = lfo({'f': 'saw', 'hz': 2}, 777.8, fase_continua(st, 0.5, 777.8, 's')); o = fase_continua(st, 4, 12.5)
    assert abs(y1 - y0 - 0.2) < 1e-6 and abs(lfo({'f': 'saw', 'r': 4}, 12.5, o) - y1) < 1e-6, 'e Hz -> batidas tambem'
    st = {}; o1 = fase_continua(st, 2, 10.3); E = {'a': 0.1, 'd': 0.5}
    y1 = env_ciclo(dict(E, r=2), 'batida', 10.3, o1); o2 = fase_continua(st, 1, 10.3)
    assert abs(env_ciclo(dict(E, r=1), 'batida', 10.3, o2) - y1) < 1e-9 and 0 < y1 < 1, 'envelope com frequencia: trocar r nao pula o envelope'
    assert env_ciclo({'a': 0, 'd': 0.5, 'r': 0.5}, 'batida', 3.25) == 0.0 and env_ciclo({'a': 0, 'd': 0.5, 'r': 2}, 'batida', 2.2) > 0.6, 'a forma escala com r'
    st, bt = {}, {'g': 0, 'a': 0.0, 'r': 0.5, 'q': 1.0}
    btn_step(bt, st, 0.0, False, 0)
    assert btn_step(bt, st, 0.0, True, 1) == 0.0 and btn_step(bt, st, 0.01, True, 1) == 1.0 and btn_step(bt, st, 0.5, True, 1) < 0.5 and btn_step(bt, st, 1.2, True, 1) == 0.0, \
        'disparar: cai sozinho mesmo segurando'
    for fase in (0.0, 0.004, 0.008, 0.012):   # DISPARAR a 60 fps, o aperto em qualquer ponto do quadro: chega ao topo, o knob suavizado tambem, o ADSR abre
        st, ad, y, v = {}, {}, 0.0, []
        for i in range(40):
            v.append(btn_step(dict(BTN_PADRAO, g=0), st, i / 60 + fase, False, int(i >= 6)))
            y = max(y, y + (v[-1] - y) * (1 - math.exp(-1 / 60 / (0.08 / 3))))
            adsr_step({}, ad, i / 60 + fase, v[-1])
        assert max(v) == 1.0 and y > 0.9 and v[-1] == 0.0 and 6 <= sum(x > 0.9 for x in v) <= 8 and ad['g'] == [1, False], f'disparar: o pulso tem de ser visto {y} {v}'
    assert btn_s(0) == 0.01 and abs(btn_s(1) - 4.01) < 1e-9
    so = [{'file': 'a.png', 'id': 'r1', 'semsaida': 1}]
    assert migrate_graph(so) is so, 'semsaida (a ultima saida apagada) nao migra'
    assert migrate_graph([])[0]['layers'] == [] and stable_id('x') == stable_id('x') != stable_id('y')
    gb = {'@c1': {'shaders': [{'file': 'A.frag', 'id': 'a1', 'ins': ['@c9']}]}, '+m1': {'shaders': []}}
    gg = [{'file': 'v.mp4', 'id': 'c1'}, {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@m1'}]},
          {'kind': 'mix', 'id': 'm1', 'layers': [{'from': '@a1'}, {'from': '@c9', 'off': 1}]}, {'file': '@c1', 'id': 'c3'}, {'file': 'w.png', 'id': 'c9'}]
    order, late = graph_order(gg, gb)
    assert order.index('v.mp4') < order.index('@c1') < order.index('+m1') < order.index('+o1') and order.index('w.png') < order.index('@c1'), order
    assert late == set() and graph_index(gg, gb)['a1'] == '@c1'
    assert graph_pull(gg, gb) == {'+o1', '+m1', '@c1', 'v.mp4', 'w.png'}, 'puxa so\' o que chega numa saida (w.png = entrada B)'
    assert graph_pull(gg, gb, extra=('c3',)) >= {'@c1'} and 'w.png' in graph_pull(gg, gb)
    loop = [{'kind': 'mix', 'id': 'm1', 'layers': [{'from': '@m2'}]}, {'kind': 'mix', 'id': 'm2', 'layers': [{'from': '@m1'}]}]
    o2, l2 = graph_order(loop, {})
    assert len(o2) == 2 and len(l2) == 1, 'laco: um fio le o quadro anterior'
    mb = {'a': {'shaders': [{'file': 'M.frag', 'id': 'h1', 'fx': {'matiz': 0.7}, 'mod': {'matiz': {'b': ['lfo']}}}]},
          '+m1': {'shaders': [{'file': 'M.frag', 'id': 'h2', 'espelho': 'h1', 'fx': {'matiz': 0.1}, 'ins': ['@x']}]}}
    rm = resolve_mirrors(mb)
    assert rm['+m1']['shaders'][0] == {'file': 'M.frag', 'id': 'h2', 'ins': ['@x'], 'espelho': 'h1', 'fx': {'matiz': 0.7},
                                       'mod': {'matiz': {'b': ['lfo']}}, '_seed': 'h1'}, rm
    assert rm['a'] is mb['a'] and resolve_mirrors(gb) is gb, 'sem espelho = o mesmo dict'

    assert vcam_cfg(None) == {'on': 0, 'w': 1280, 'h': 720, 'fps': 30}
    assert vcam_cfg({'on': True, 'w': 99999, 'fps': 1}) == {'on': 1, 'w': 1920, 'h': 1080, 'fps': 10}
    assert parse_fx_manifest('// fx: wave, grain ,vignette\nfoo bar') == ['wave', 'grain', 'vignette']
    assert parse_fx_manifest('//fx:wave') == ['wave']
    assert parse_fx_manifest('nada aqui') == [] and parse_fx_manifest('') == []
    assert parse_fx_manifest('// fx: a=0.5, b') == ['a', 'b']
    assert parse_fx_defaults('// fx: a=0.5, b, c=2, d=x') == {'a': 0.5, 'b': 1.0, 'c': 1.0, 'd': 1.0}
    assert parse_meta('// fx: a\n// cat: tempo\n// in: fb, src, x\n// ATOMOS · Feedback. Rastro. Mais.\n') == \
        {'cat': 'tempo', 'ins': ['fb', 'src'], 'desc': 'Rastro. Mais.', 'nome': 'Feedback'}
    assert parse_meta('// fx: a\n// so texto\n') == {'cat': '', 'ins': [], 'desc': 'so texto'}
    near = lambda a, b: abs(a - b) < 1e-9
    assert near(lfo({'f': 'sin', 'r': 4}, 0), 0) and near(lfo({'f': 'sin', 'r': 4}, 2), 1) and near(lfo({'r': 4}, 4), 0), 'sin: 0 no 1, cheio no meio'
    assert near(lfo({'f': 'tri', 'r': 2}, 1), 1) and near(lfo({'f': 'saw', 'r': 4}, 1), 0.25), 'tri e serra'
    assert lfo({'f': 'sq', 'r': 4}, 1) == 1.0 and lfo({'f': 'sq', 'r': 4}, 3) == 0.0, 'quadrada: metade ligada'
    assert near(lfo({'f': 'saw', 'r': 4, 'ph': 0.5}, 0), 0.5), 'fase desloca o ciclo'
    rs = [lfo({'f': 'rnd', 'r': 1}, k / 8) for k in range(64)]
    assert all(0 <= v <= 1 for v in rs) and max(rs) - min(rs) > 0.2 and max(abs(a - b) for a, b in zip(rs, rs[1:])) < 0.5, 'acaso: 0..1, suave'
    assert near(lfo({'f': 'rnd', 'r': 2}, 6), lfo({'f': 'rnd', 'r': 2}, 6.0)) and lfo(None, 1) == lfo({'f': 'sin', 'r': 4}, 1), 'deterministico; padrao = seno de 4 batidas'

    assert lfo({'f': 'sh', 'r': 1}, 2.1) == lfo({'f': 'sh', 'r': 1}, 2.9) != lfo({'f': 'sh', 'r': 1}, 3.1), 'acaso segurado: um valor por ciclo'
    gt = [[lfo({'f': 'gat', 'r': 2}, 2 * k + d) for d in (0, 0.5, 0.99, 1, 1.5, 1.99)] for k in range(2000)]
    assert all(g in ([1, 1, 1, 0, 0, 0], [0] * 6) for g in gt), 'gatilho: pulso quadrado inteiro ou nada'
    gs = ''.join('#' if g[0] else '.' for g in gt)
    assert 0.35 < gs.count('#') / len(gs) < 0.6 and '....' not in gs and '##' in gs and '...' in gs, 'gatilho: irregular, nunca 4 ciclos calado'
    assert lfo({'f': 'passos', 'r': 4, 'st': [1, 0, 0.5, 0]}, 0.1) == 1 and lfo({'f': 'passos', 'r': 4, 'st': [1, 0, 0.5, 0]}, 2.5) == 0.5, 'passos'
    assert env(0, 1, -0.1) == 0 and env(0, 1, 0) == 1 and near(env(0, 1, 0.5), 0.25) and env(0, 1, 1) == 0, 'envelope: soco e cauda'
    assert near(env(1, 1, 0.5), 0.5) and env(1, 1, 1) == 1, 'ataque linear'
    assert [k for k in range(1, 9) if ev_ok({'n': 2}, k)] == [1, 3, 5, 7] and [k for k in range(1, 9) if ev_ok({'a': 2, 'b': 4}, k)] == [2, 6]
    assert [k for k in range(1, 4) if ev_ok({'first': 1}, k)] == [1] and ev_ok(None, 5)
    ps = [ev_ok({'p': 0.5}, k) for k in range(200)]; assert 60 < sum(ps) < 140 and ps == [ev_ok({'p': 0.5}, k) for k in range(200)], 'probabilidade deterministica'
    cp = np.zeros((33, 3), np.float32); cp[15] = (0.2, 0.3, 1); cp[16] = (0.8, 0.9, 1); cp[23] = (0.4, 0.6, 1); cp[24] = (0.6, 0.6, 1)
    ts = track_signals('corpo', {'u_corpo': cp.ravel(), 'on': 1.0})
    assert all(abs(ts[k] - v) < 1e-6 for k, v in {'mao.y': 0.7, 'mao.x': 0.2, 'corpo.x': 0.5, 'corpo.abre': 0.9}.items()), ts
    assert track_signals('corpo', {'u_corpo': cp.ravel(), 'on': 0.0})['mao.y'] == 0, 'perdeu = some'
    assert abs(track_signals('rosto', {'u_rosto': np.array([0.5, 0.25, 0.2, 0.3] * 4), 'on': 1})['rosto.y'] - 0.75) < 1e-6
    assert set(TRACK_KIND) == {x.split('.')[0] for x in TRACK_SIGNALS + TRACK_GATES}
    assert parse_meta('// fx: a\n// cat: cor\n// mod: a=pulsa, b = respira\n// ATOMOS · X. y\n')['mod'] == {'a': 'pulsa', 'b': 'respira'}
    assert parse_meta('// fx: a\n// cat: cor\n// mod: a=pulsa\n// ATOMOS · X. y\n')['desc'] == 'y', '// mod: nao vira descricao'

    freqs = np.fft.rfftfreq(1024, d=1 / 44100)
    spec = np.full(len(freqs), 0.01)
    spec[5:15] = 1.0  # pico no grave
    bands_raw = [(n, 0.3, 0.3, 0.2, 0.7) for n in FREQ_BAND_RGB]  # 8, grave->agudo
    d = audio_dash_data(bands_raw, 0.25, 0.8, 0.6, 0.9, 0.5, 0.83, spec, freqs)
    assert d['kick'] == {'final': 0.5, 'decay': 0.83}, d['kick']
    names = [b['name'] for b in d['bands']]
    assert names[0] == 'amp' and names[-1] == 'Sub-bass', names
    assert len(d['bands']) == 9 and len(d['spectrum']) == 24
    assert d['bands'][0]['delta'] == round(abs(0.6 - 0.8), 4), d['bands'][0]
    assert tuple(d['bands'][-1]['rgb']) == (30, 140, 255)
    assert max(s['rel'] for s in d['spectrum']) == 1.0  # faixa mais forte sempre 100%
    assert all(0.0 <= s['rel'] <= 1.0 for s in d['spectrum'])
    # cinza quando o Hz cai num buraco entre faixas (modo crossover)
    assert _band_rgb_for_hz(300, [(20, 200), (400, 600)] + [(0, 0)] * 6) == _GREY
    assert _band_rgb_for_hz(100, [(20, 200), (400, 600)] + [(0, 0)] * 6) == (30, 140, 255)
    xr = ('Screen 0: minimum 8 x 8, current 3286 x 1080\n'
          'HDMI-0 connected primary 1366x768+0+0 (normal left) 434mm x 236mm\n'
          '   1366x768      59.79*+\n   1280x720      60.00\n'
          'DP-0 disconnected (normal left inverted right x axis y axis)\n'
          'HDMI-1 connected (normal left inverted right x axis y axis)\n'
          '   3840x2160     30.00 +  60.00\n   1920x1080     60.00\n'
          'DP-2 connected 1920x1080+1366+0 (normal left) 0mm x 0mm\n'
          '   2560x1440     60.00\n   1920x1080     60.00*+\n')
    o = parse_xrandr(xr)
    assert [x['name'] for x in o] == ['HDMI-0', 'HDMI-1', 'DP-2'], o
    assert o[0]['primary'] and o[0]['active'] and (o[0]['w'], o[0]['h']) == (1366, 768)
    assert not o[1]['active'] and o[1]['pref'] == [3840, 2160], o[1]
    assert o[2]['active'] and o[2]['x'] == 1366 and o[2]['pref'] == [1920, 1080], o[2]
    assert pick_led_output(o)['name'] == 'HDMI-1' and pick_led_output(o[:1]) is None
    np_ = [dict(x, primary=False) for x in o]
    assert pick_led_output(np_)['name'] == 'HDMI-1'
    v = [{'name': 'SIM-1', 'primary': False, 'active': True, 'virtual': True, 'w': 3840, 'h': 1080, 'x': 1366, 'y': 0}]
    assert pick_led_output(o[:1] + v)['name'] == 'SIM-1'          # so' a principal + simulador
    assert pick_led_output(o + v)['name'] == 'HDMI-1'             # real ganha
    assert xrandr_screen_w(xr) == 3286
    vp = os.path.join(tempfile.gettempdir(), 'prisma-vo-test.json')
    json.dump({'pid': 1, 'outputs': [{'name': 'SIM-1', 'w': 3840, 'h': 2160, 'label': '4K'}, {'w': 'x'}]}, open(vp, 'w', encoding='utf-8'))
    vo = virtual_outputs(1366, vp, alive=lambda p: True)
    assert len(vo) == 1 and vo[0]['x'] == 1366 and vo[0]['pref'] == [3840, 2160] and vo[0]['virtual'], vo
    assert virtual_outputs(1366, vp, alive=lambda p: False) == []
    os.remove(vp); assert virtual_outputs(1366, vp) == []
    # telas com forma livre: giro em volta do centro, poligono no painel sem giro
    sq = {'x': 0, 'y': 0, 'w': 2, 'h': 1}
    assert [tuple(round(c, 6) for c in p) for p in screen_pts(sq)] == [(0, 0), (2, 0), (2, 1), (0, 1)]
    r = [tuple(round(c, 6) + 0.0 for c in p) for p in screen_pts(dict(sq, rot=90))]
    assert r == [(1.5, -0.5), (1.5, 1.5), (0.5, 1.5), (0.5, -0.5)], r     # em pe', mesmo centro
    assert [round(c, 6) for c in screen_bbox(dict(sq, rot=90))] == [0.5, -0.5, 1.5, 1.5]
    tri = dict(sq, poly=[[0, 1], [0.5, 0], [1, 1]])
    assert screen_bbox(tri) == (0, 0, 2, 1) and in_poly(screen_pts(tri), 1, 0.6) and not in_poly(screen_pts(tri), 0.2, 0.2)
    assert screen_poly({'poly': [[0, 0], [1, 1]]}) is None and screen_poly({'poly': [[0, 0], [2, 'x']]}) is None
    assert screen_poly({'poly': [[-1, 0], [1, 0], [1, 5]]}) == [(0, 0), (1, 0), (1, 1)]
    pk = [{'pw': 256, 'ph': 1024}, {'pw': 1024, 'ph': 256}, {'pw': 256, 'ph': 1024}]
    assert pack_raster(pk, 1920, 1080) == [] and [(t['ox'], t['oy']) for t in pk] == [(0, 0), (512, 0), (256, 0)], pk
    assert [t['pw'] for t in pack_raster([{'pw': 2000, 'ph': 10}, {'pw': 10, 'ph': 10}], 1920, 1080)] == [2000]
    assert img_mod_levels({'grids': [{'name': 'BRILHO', 'total': 0.4}, {'name': 'MOVIMENTO', 'total': 1.3}]}) == {'luz': 0.4, 'mov': 1.0}
    assert img_mod_levels(None) == {'luz': 0.0, 'mov': 0.0}
    ok = '// fx: forca=0.5\n// cat: cor\n// ATOMOS · T. x\nuniform float u_fx_forca;\nvoid main(){ gl_FragColor = vec4(u_fx_forca) * A(uv()); }\n'
    assert atom_problems(ok) == [] and atom_avisos(ok) == [], atom_check(ok)
    bad = '// fx: layer, z\n// cat: luzes\nuniform float u_bass, u_fx_layer, u_zz;\nvoid main(){ gl_FragColor = vec4(u_bass * u_fx_layer * u_zz) * B(uv()); }\n'
    ck = atom_check(bad)
    assert ck['quebra'] == [] and ck['ouve'] == ['bass'], ck   # DECLARAR, NAO PROIBIR: fora do padrao RODA (so' avisa)
    pr = ' | '.join(ck['avisos'])
    for frag in ("cat: 'luzes'", 'ATOMOS', 'knob layer', 'knob z', 'sem "// in:"', 'u_zz'):
        assert frag in pr, (frag, pr)
    assert any('ate\' 3' in x for x in atom_avisos('// fx: a, b, c, d\n' + ok)) and not atom_problems('// fx: a, b, c, d\n' + ok)
    assert not any('knobs:' in x for x in atom_avisos('// fx: a, b, c, d, e\n// montagem: telao\n' + ok)) and parse_meta('// montagem: x\n' + ok)['montagem'] == 'x'
    assert any('ate\' 6' in x for x in atom_avisos('// fx: a, b, c, d, e, f, g\n// montagem: telao\n' + ok))
    mk = '// cat: mascara\n// ATOMOS · M. x\nuniform sampler2D u_subject;\nuniform float u_subject_on;\nvoid main(){ gl_FragColor = vec4(u_subject_on); }\n'
    assert atom_problems(mk) == [] and atom_avisos(mk) == [] and atom_check(mk)['ve'] == ['subject', 'subject_on']
    assert atom_check(mk.replace('mascara', 'cor', 1))['avisos'] == [], 'rastreio/assunto em QUALQUER atomo (ve)'
    assert any("'pula' nao" in x for x in atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// mod: forca=pula')))
    assert any('knob zz' in x for x in atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// mod: zz=pulsa')))
    assert atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// mod: forca=pulsa')) == []
    assert atom_avisos(mk.replace('M. x', 'M. x\n// in: src').replace('vec4(u_subject_on)', 'B(uv())')) == [], 'mascara le B (Luma)'
    # // entra: e // marca: contrariam a deducao da cat:
    rel = 'presets/atomos/T.frag'
    assert atom_replaces(rel, ok) and atom_marca(rel, ok) == 'mudanca'
    assert not atom_replaces(rel, ok.replace('// cat: cor', '// cat: cor\n// entra: cima')) and atom_marca(rel, ok.replace('// cat: cor', '// cat: cor\n// entra: cima')) == 'alfa'
    gen = ok.replace('// cat: cor', '// cat: gerador')
    assert atom_quanto(rel, ok) == 'forca' and not atom_quanto('presets/default/T.frag', ok), 'o fader do filtro = a forca'
    assert not any(atom_quanto(rel, x) for x in (gen, ok.replace('cat: cor', 'cat: forma'), ok.replace('// cat: cor', '// cat: cor\n// bipolar: forca'), ok.replace('fx: forca', 'fx: giro=0, forca'))), 'quem gera/desenha, forca de dois lados ou forca que nao e\' o principal: opacidade'
    _fo = ok.replace('// cat: cor', '// cat: cor\n// fader: opacidade')
    assert not atom_quanto(rel, _fo) and parse_meta(_fo)['desc'] == 'x' and atom_avisos(_fo) == [] and atom_avisos(_fo.replace('opacidade', 'zz')), '// fader: opacidade'
    assert not atom_replaces(rel, gen) and atom_replaces(rel, gen.replace('// cat: gerador', '// cat: gerador\n// entra: troca'))
    assert atom_marca(rel, ok.replace('// cat: cor', '// cat: cor\n// marca: alfa')) == 'alfa' and parse_meta(ok.replace('// cat: cor', '// cat: cor\n// marca: alfa'))['desc'] == 'x'
    assert any("'zz'" in x for x in atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// marca: zz')))
    # ATOMO QUE ANDA (// anda:): passo somado, sem salto ao mudar o angulo; sem o cabecalho (ou sem o knob) avisa
    _an = '// fx: quantos=0.2, angulo=0, velocidade=0\n// cat: geometria\n// anda: velocidade, angulo\n// ATOMOS · X. y\nuniform float u_fx_quantos;\nvoid main(){ gl_FragColor = A(fract(uv() - u_anda) * u_fx_quantos); }'
    assert parse_anda(_an) == ('velocidade', 'angulo') and atom_check(_an) == {'quebra': [], 'avisos': [], 'ouve': [], 've': []}, atom_check(_an)
    assert atom_check(_an.replace('// anda: velocidade, angulo\n', ''))['avisos'] and atom_check(_an.replace('angulo=0, ', ''))['avisos']
    _p = (0.0, 0.0)
    for _ in range(60):
        _p = anda_passo(_p, 0.5, 0.0, 1 / 60, 2.0)
    assert abs(_p[0] - 0.125) < 1e-9 and abs(_p[1]) < 1e-9, _p      # 1 s a 0,25 altura/s, tela 2:1 = 0,125 da largura
    _q = anda_passo(_p, 0.5, 0.25, 1 / 60, 2.0)
    assert abs(_q[0] - _p[0]) < 1e-9 and 0.99 < _q[1] < 1.0, ('0.25 = pra cima, e da a volta', _q)
    assert anda_passo(_p, 0.0, 0.7, 1.0, 2.0) == _p and abs(anda_passo((0.0, 0.0), 1.0, 0.0, 9.0, 1.0)[0] - 0.1) < 1e-9, 'parado fica; engasgo longo nao salta'
    # ATOMO v2: preludio nao se declara; estado pede u_vista e nao usa u_time; bipolar/ritmo so' em knob que existe
    assert any('vem do preludio' in x for x in atom_problems(ok.replace('uniform float', 'uniform vec2 u_resolution;\nuniform float')))
    assert any('#ifdef' in x for x in atom_problems('#ifdef GL_ES\nprecision mediump float;\n#endif\n' + ok))
    st_ = ok.replace('// cat: cor', '// cat: tempo\n// estado: canais=2, passos=4\n// bipolar: forca').replace('A(uv())', 'E(uv()) * u_vista')
    assert atom_problems(st_) == [], atom_problems(st_)
    assert parse_meta(st_)['estado'] == {'canais': 2, 'passos': 4, 'fases': 1, 'escala': 0.5} and parse_meta(st_)['bipolar'] == ['forca']
    assert any('u_vista' in x for x in atom_problems(st_.replace('* u_vista', '')))
    assert any('u_time' in x for x in atom_avisos(st_.replace('* u_vista', '* u_vista * u_time')))
    assert any('sem "// estado:"' in x for x in atom_problems(ok.replace('A(uv())', 'E(uv())')))
    assert any('bipolar: knob zz' in x for x in atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// bipolar: zz')))
    vo_ = ok.replace('// cat: cor', '// cat: cor\n// volta: forca')   # SEM FIM: o knob que fecha a volta
    assert parse_volta(vo_) == ('forca',) and parse_meta(vo_)['volta'] == ['forca'] and parse_meta(vo_)['desc'] == parse_meta(ok)['desc'] and parse_volta(ok) == ()
    assert any('volta: knob zz' in x for x in atom_avisos(ok.replace('// cat: cor', '// cat: cor\n// volta: zz')))
    assert abs(gira_passo(0.95, 1.0, 0.1) - 0.05) < 1e-9 and abs(gira_passo(0.05, -1.0, 0.1) - 0.95) < 1e-9 and abs(gira_passo(0.0, 1.0, 9.0) - 0.1) < 1e-9
    assert atom_source('presets/atomos/X.frag', 'y').startswith(ATOM_PRELUDE) and atom_source('presets/sortidos/X.frag', 'y') == 'y'
    assert parse_estado('// estado: canais=9, passos=x, escala=0.25') == {'canais': 4, 'passos': 1, 'fases': 1, 'escala': 0.25}
    sw = '// fx: limiar=0.5, inverter=0\nuniform float u_fx_limiar, u_fx_inverter;\nvoid main(){ float m = step(u_fx_limiar, 0.3); m = mix(m, 1.0 - m, step(0.5, u_fx_inverter)); }'
    assert knob_switches(sw) == ['inverter'] and parse_meta(sw)['chave'] == ['inverter'], 'chave = so\' step(0.5, ...)'
    assert knob_switches(sw.replace('step(0.5, u_fx_inverter)', 'u_fx_inverter')) == [], 'valor continuo = knob'
    assert knob_switches(sw.replace('step(0.5,', 'step(.5,')) == ['inverter'], 'step(.5, ...) tambem'
    es = '// fx: modo=0\n// opcoes: modo=a|b|c\nuniform float u_fx_modo;\nvoid main(){ float m = floor(u_fx_modo * 2.999); }'
    assert knob_choices(es) == {'modo': ['a', 'b', 'c']} and parse_meta(es)['escolha'] == {'modo': ['a', 'b', 'c']}
    assert knob_choices(es.replace('// opcoes: modo=a|b|c\n', '')) == {'modo': ['1', '2', '3']}, 'sem nomes = numeros'
    assert all(int((i + 0.5) / 3 * 2.999) == i for i in range(3)), 'valor da opcao cai no meio da fatia'
    assert atom_check(ok.replace('u_fx_forca;', 'u_fx_forca;\nuniform vec4 u_rosto[4];'))['ve'] == ['rosto'], 'rastreio em qualquer atomo'
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'shaders', 'presets', 'atomos', '*.frag'))):
        ck = atom_check(open(f, encoding='utf-8').read())   # os da casa: nem quebra nem aviso (o padrao vale pra eles)
        assert not ck['quebra'] and not ck['avisos'], (os.path.basename(f), ck)
    for st_, want in _INV_CASES:   # INVARIANTES (fase 3): cada caso acusa exatamente o que deve, e so' com os codigos da lista
        assert invariants(st_) == want, (invariants(st_), want)
        assert {c for c, _d in want} <= set(INV_CODES), want
    assert {c for _s, w in _INV_CASES for c, _d in w} == set(INV_CODES), 'todo codigo de invariante tem um caso de teste'
    # MESCLA DE 3 (fase 3): o que esta aba mudou por cima do que o outro mudou, sem desfazer o outro
    r1, r2, r3 = {'id': 'r1', 'opacity': 1.0}, {'id': 'r2', 'opacity': 1.0}, {'id': 'r3', 'file': 'c.png'}
    B = [r1, r2]
    assert merge3(B, [dict(r1, opacity=0.5), r2], [r1, dict(r2, off=1)]) == [dict(r1, opacity=0.5), dict(r2, off=1)], 'campos de fileiras diferentes'
    assert merge3(B, [dict(r1, opacity=0.5), r2], [dict(r1, opacity=0.2), r2]) == [dict(r1, opacity=0.5), r2], 'o MESMO campo: o pedido mais novo ganha'
    assert merge3(B, [r1, r2, {'id': 'r4'}], [r1, r2, r3]) == [r1, r2, {'id': 'r4'}, r3], 'os dois criaram: os dois ficam'
    assert merge3(B, [r1], [r1, dict(r2, off=1)]) == [r1], 'esta aba apagou (o outro so\' mexeu) = apagado'
    assert merge3(B, [r1, r2], [r1]) == [r1] and merge3(B, [r1, dict(r2, opacity=0.3)], [r1]) == [r1, dict(r2, opacity=0.3)], 'o outro apagou'
    assert merge3(B, B, [r3]) == [r3], 'esta aba nao mudou nada = o estado de agora'
    # (fase 5, stress) a CHAVE do nó mescla junta: esta aba religou a entrada (file), a outra também (file + dup) -> a desta inteira
    assert merge3({'id': 'r', 'file': '@a'}, {'id': 'r', 'file': '@b'}, {'id': 'r', 'file': '@c', 'dup': 2}) == {'id': 'r', 'file': '@b'}
    assert merge3({'id': 'r', 'file': '@a', 'opacity': 1}, {'id': 'r', 'file': '@a', 'opacity': 0.5}, {'id': 'r', 'file': '@c', 'dup': 2, 'opacity': 1}) \
        == {'id': 'r', 'file': '@c', 'opacity': 0.5, 'dup': 2}, 'so\' a outra mexeu na chave: a dela inteira'
    # (2026-12-08, stress semente 7) MOVIMENTO trocado numa aba enquanto a outra mudava a receita do velho: o novo INTEIRO
    mv0, mv1, mv2 = {'b': ['lfo'], 'id': 'a3'}, {'b': ['kick'], 'id': 'a3'}, {'b': ['lfo'], 'lo': 0.1, 'id': 'b1'}
    assert merge3({'giro': mv0}, {'giro': mv1}, {'giro': mv2}) == {'giro': mv2}, 'o outro trocou o movimento: o dele inteiro'
    assert merge3({'giro': mv0}, {'giro': mv2}, {'giro': mv1}) == {'giro': mv2}, 'esta aba trocou o movimento: o dela inteiro'
    assert merge3({}, {'giro': mv2}, {'giro': mv1}) == {'giro': mv2}, 'os dois criaram no mesmo knob: o pedido mais novo'
    c1, c2 = {'id': 'c1', 'file': 'ctl'}, {'id': 'c2', 'file': 'ctl'}   # as duas abas criaram o 1o alterador (o '~ctl') ao mesmo tempo
    assert merge3({}, {'~ctl': {'shaders': [c2], 'fx': {}}}, {'~ctl': {'shaders': [c1], 'fx': {}}}) == {'~ctl': {'shaders': [c2, c1], 'fx': {}}}, \
        'os dois criaram a mesma chave: os dois alteradores ficam'
    # um_movimento: esta aba religou o nó (pilha em chave nova, receita velha), a outra mudou a receita -> a nova em todo lugar
    sig = lambda b, **kw: dict({'b': [b], 'id': 'c1'}, **kw)
    ctl = lambda b: {'file': 'ctl', 'id': 'c1', 'mod': {'sinal': sig(b)}}
    knob = lambda b: {'file': 'Matiz.frag', 'id': 'k1', 'mod': {'giro': sig(b, lo=0.1, hi=0.9)}}
    ov_ = [{'file': 'a.png', 'id': 's1'}, {'file': '@s1', 'id': 'r1'}]
    base_ = (ov_, {'@s1': {'shaders': [knob('lfo')]}, '~ctl': {'shaders': [ctl('lfo')]}})
    mine_ = (ov_, {'@s9': {'shaders': [knob('lfo')]}, '~ctl': {'shaders': [ctl('lfo')]}})
    theirs_ = (ov_, {'@s1': {'shaders': [knob('kick')]}, '~ctl': {'shaders': [ctl('kick')]}})
    res_ = (ov_, {'@s1': {'shaders': [knob('lfo')]}, '~ctl': {'shaders': [ctl('kick')]}})
    o2_, b2_, n_ = um_movimento(*res_, base_, mine_, theirs_)
    assert n_ == 1 and b2_['@s1']['shaders'][0]['mod']['giro'] == sig('kick', lo=0.1, hi=0.9) and not invariants({'overlays': o2_, 'bindings': b2_}), b2_
    assert um_movimento(*theirs_, base_, mine_, theirs_)[2] == 0, 'sem divergência: nada muda'
    # duas abas criaram a MESMA fonte (dup 2 nas duas): a de agora fica, a desta aba vira dup 3 com a pilha dela
    tv = [{'file': 'cam', 'id': 's1'}, {'file': 'cam', 'dup': 2, 'id': 'a1'}]
    mv = [{'file': 'cam', 'id': 's1'}, {'file': 'cam', 'dup': 2, 'id': 'b1'}]
    cu = chaves_unicas(merge3([{'file': 'cam', 'id': 's1'}], mv, tv), {}, tv, {'cam#2': {'shaders': [{'id': 'ka'}]}}, {'cam#2': {'shaders': [{'id': 'kb'}]}}, mv)
    assert [(node_key(o), o['id']) for o in cu[0]] == [('cam', 's1'), ('cam#3', 'b1'), ('cam#2', 'a1')] and cu[2] == 1, cu
    assert cu[1] == {'cam#3': {'shaders': [{'id': 'kb'}]}, 'cam#2': {'shaders': [{'id': 'ka'}]}}, cu[1]
    # ...e a aba manda de NOVO com a chave velha (ainda não adotou a renumeração): b1 volta pra cam#3 (a do servidor), a1 fica na cam#2
    tv2 = cu[0]
    cu2 = chaves_unicas(merge3([{'file': 'cam', 'id': 's1'}], mv, tv2), {}, tv2, cu[1], {'cam#2': {'shaders': [{'id': 'kb', 'off': 1}]}}, mv)
    assert sorted((node_key(o), o['id']) for o in cu2[0]) == [('cam', 's1'), ('cam#2', 'a1'), ('cam#3', 'b1')], cu2[0]
    assert cu2[1]['cam#3'] == {'shaders': [{'id': 'kb', 'off': 1}]} and cu2[1]['cam#2'] == {'shaders': [{'id': 'ka'}]}, cu2[1]
    out = {'kind': 'out', 'id': 'o1', 'layers': [{'from': '@a'}, {'from': '@b'}]}
    m_ = merge3([out], [dict(out, layers=[{'from': '@a', 'opacity': 0.4}, {'from': '@b'}])], [dict(out, layers=[{'from': '@a'}, {'from': '@b', 'off': 1}])])
    assert m_ == [dict(out, layers=[{'from': '@a', 'opacity': 0.4}, {'from': '@b', 'off': 1}])], ('fader numa camada + pad do MIDI noutra da MESMA saida', m_)
    bb = {'@r1': {'shaders': [{'id': 'k1', 'file': 'A.frag'}], 'fx': {'A.frag': {'giro': 0.1, 'x': 0.5}}}}
    mb = {'@r1': {'shaders': [{'id': 'k1', 'file': 'A.frag'}], 'fx': {'A.frag': {'giro': 0.9, 'x': 0.5}}}}
    tb = {'@r1': {'shaders': [{'id': 'k1', 'file': 'A.frag', 'off': 1}], 'fx': {'A.frag': {'giro': 0.1, 'x': 0.2}}}, '@r2': {'shaders': []}}
    assert merge3(bb, mb, tb) == {'@r1': {'shaders': [{'id': 'k1', 'file': 'A.frag', 'off': 1}], 'fx': {'A.frag': {'giro': 0.9, 'x': 0.2}}},
                                 '@r2': {'shaders': []}}, 'pilhas: knob aqui, liga/desliga e outro knob la\', pilha nova la\''
    # CONTRATO (fase 3): todo tipo tem tudo; tipo de cabo so' img/cv/ev
    for k_, m_ in MODULES.items():
        assert set(m_) == {'fam', 'entra', 'sai', 'controles', 'recebe', 'menu'}, (k_, set(m_))
        assert set(m_['entra'].values()) | set(m_['sai'].values()) <= {'img', 'cv', 'ev'}, k_
        assert m_['menu'][0] in ('abrir na lente', 'sinal'), f'{k_}: todo modulo abre na lente (2 cliques; o alterador = o bloco no Q)'
    print('dash_data self-check ok')
