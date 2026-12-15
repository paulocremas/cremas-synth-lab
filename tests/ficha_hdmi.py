#!/usr/bin/env python3
"""FICHA DO TELAO: plugar o notebook no telao (HDMI) num dia de teste, gravar tudo o que ele diz de si e medir
como a saida se comporta LA; no dia do show, conferir se e' o mesmo telao do mesmo jeito.  (Linux/X11; o show e' Linux.)

  .venv/bin/python tests/ficha_hdmi.py                 # GRAVA: ficha + padrao de teste no telao + mede fps (~20 s)
  .venv/bin/python tests/ficha_hdmi.py --modos         # idem + testa cada modo bom (troca a resolucao do telao e volta)
  .venv/bin/python tests/ficha_hdmi.py replug          # vigia o xrandr enquanto voce desPLUGA e rePLUGA o HDMI
  .venv/bin/python tests/ficha_hdmi.py confere         # DIA DO SHOW: compara com a ultima ficha; --aplica volta o modo gravado
  opcoes: --monitor HDMI-0 (padrao: o nao-primario, como o --monitor do native)  --segundos N  --sem-perguntas

Grava em ~/prisma-telao/<data>-<saida>/: ficha.json (o que vale), relatorio.txt (pra ler), xrandr-verbose.txt, edid.bin.
O padrao de teste mostra: bordas (overscan: o telao corta?), degraus de preto/branco (faixa de cor limitada x cheia),
xadrez de 1 px (escala: a resolucao e' a nativa?), barra andando (engasgo/rasgo) — tire FOTO do telao com ele na tela.
"""
import argparse, datetime, glob, hashlib, json, os, re, statistics, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
PASTA = os.environ.get('PRISMA_TELAO_DIR') or os.path.expanduser('~/prisma-telao')


def sh(*cmd, timeout=10):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        return ''


# ---------------------------------------------------------------- xrandr
def parse_xrandr(texto):
    """xrandr --verbose -> {saida: {conectado, primario, geo, modos:[{res,hz,atual,preferido}], props, edid(hex)}}"""
    saidas, cur, modo, em_edid = {}, None, None, False
    for ln in texto.splitlines():
        m = re.match(r'^(\S+) (connected|disconnected)( primary)?\s*(\d+x\d+\+\d+\+\d+)?', ln)
        if m:
            cur = saidas[m.group(1)] = {'conectado': m.group(2) == 'connected', 'primario': bool(m.group(3)),
                                        'geo': m.group(4), 'modos': [], 'props': {}, 'edid': ''}
            em_edid, modo = False, None
            continue
        if cur is None:
            continue
        if em_edid:
            if re.match(r'^\t\t[0-9a-f]+$', ln):
                cur['edid'] += ln.strip()
                continue
            em_edid = False
        if ln.rstrip() == '\tEDID:':
            em_edid = True
            continue
        pm = re.match(r'^\t([^\t:][^:]*):\s*(.*)$', ln)
        if pm:
            cur['props'][pm.group(1).strip()] = pm.group(2).strip()
            continue
        mm = re.match(r'^  (\d+x\d+i?) \(0x[0-9a-f]+\)\s+([\d.]+)MHz(.*)$', ln)
        if mm:
            modo = {'res': mm.group(1), 'clock_mhz': float(mm.group(2)), 'atual': '*current' in mm.group(3),
                    'preferido': '+preferred' in mm.group(3), 'hz': None}
            cur['modos'].append(modo)
            continue
        vm = re.match(r'^\s+v:.*clock\s+([\d.]+)Hz', ln)
        if vm and modo:
            modo['hz'] = float(vm.group(1))
    return saidas


# ---------------------------------------------------------------- EDID
def edid_info(b):
    """O que o telao (ou a processadora de LED) declara de si. Faixa de cor: video_cap.QS = aceita RGB cheio quando pedido."""
    if len(b) < 128 or b[:8] != bytes.fromhex('00ffffffffffff00'):
        return {'valido': False}
    m = (b[8] << 8) | b[9]
    info = {'valido': True, 'fabricante': ''.join(chr(((m >> s) & 31) + 64) for s in (10, 5, 0)),
            'produto': b[10] | (b[11] << 8), 'serie_num': int.from_bytes(b[12:16], 'little'),
            'ano': b[17] + 1990, 'tamanho_cm': [b[21], b[22]], 'versao': f'{b[18]}.{b[19]}',
            'timings': [], 'nome': '', 'serie': '', 'texto': '', 'faixa': None, 'sha1': hashlib.sha1(b).hexdigest()[:12]}
    for off in (54, 72, 90, 108):
        d = b[off:off + 18]
        if d[0] | d[1]:
            clk = (d[0] | (d[1] << 8)) * 10_000
            ha, hb = d[2] | ((d[4] & 0xF0) << 4), d[3] | ((d[4] & 0x0F) << 8)
            va, vb = d[5] | ((d[7] & 0xF0) << 4), d[6] | ((d[7] & 0x0F) << 8)
            if (ha + hb) and (va + vb):
                info['timings'].append({'res': f'{ha}x{va}', 'hz': round(clk / ((ha + hb) * (va + vb)), 2),
                                        'clock_mhz': clk / 1e6, 'entrelacado': bool(d[17] & 0x80)})
        else:
            txt = d[5:18].split(b'\n')[0].decode('ascii', 'replace').strip()
            if d[3] == 0xFC: info['nome'] = txt
            elif d[3] == 0xFF: info['serie'] = txt
            elif d[3] == 0xFE: info['texto'] = txt
            elif d[3] == 0xFD:
                info['faixa'] = {'v_hz': [d[5], d[6]], 'h_khz': [d[7], d[8]], 'clock_max_mhz': d[9] * 10}
    info['preferido'] = info['timings'][0] if info['timings'] else None
    cea = {'audio': False, 'hdmi': False, 'hdmi2': False, 'ycbcr444': False, 'ycbcr422': False, 'vics': [], 'video_cap': None}
    for i in range(b[126]):
        blk = b[128 * (i + 1):128 * (i + 2)]
        if len(blk) < 4 or blk[0] != 2:
            continue
        cea.update(audio=bool(blk[3] & 0x40), ycbcr444=bool(blk[3] & 0x20), ycbcr422=bool(blk[3] & 0x10))
        p, fim = 4, blk[2]
        while 4 <= p < fim and p < 127:
            tag, n = blk[p] >> 5, blk[p] & 31
            dado = blk[p + 1:p + 1 + n]
            if tag == 1: cea['audio'] = True
            elif tag == 2: cea['vics'] += [x & 0x7F for x in dado]
            elif tag == 3 and len(dado) >= 3:
                oui = dado[0] | (dado[1] << 8) | (dado[2] << 16)
                cea['hdmi'] |= oui == 0x000C03
                cea['hdmi2'] |= oui == 0xC45DD8
            elif tag == 7 and dado and dado[0] == 0 and len(dado) > 1:
                cea['video_cap'] = {'QY': bool(dado[1] & 0x80), 'QS': bool(dado[1] & 0x40)}
            p += 1 + n
    info['cea'] = cea
    return info


# ---------------------------------------------------------------- o resto da maquina que decide o show
def sistema(saida):
    s = {'sessao': os.environ.get('XDG_SESSION_TYPE', '?'), 'desktop': os.environ.get('DESKTOP_SESSION', '?'),
         'kernel': sh('uname', '-r').strip()}
    g = sh('glxinfo', '-B')
    if not g:
        print('  (glxinfo ausente: sudo apt install mesa-utils — sem ele a ficha nao diz a GPU)')
    s['gpu'] = (re.search(r'OpenGL renderer string: (.*)', g) or [None, '?'])[1]
    s['driver'] = (re.search(r'OpenGL version string: (.*)', g) or [None, '?'])[1]
    if 'NVIDIA' in g and sh('which', 'nvidia-settings'):
        for q in ('ColorRange', 'ColorSpace', 'CurrentColorRange', 'CurrentColorSpace'):
            v = sh('nvidia-settings', '-t', '-q', f'[dpy:{saida}]/{q}').strip()
            if v:
                s['nv_' + q] = v   # 0 = cheia/RGB, 1 = limitada/YCbCr422... (ver relatorio)
        for q in ('SyncToVBlank', 'AllowFlipping'):   # globais: sem eles o OpenGL em tela cheia pode rasgar
            v = sh('nvidia-settings', '-t', '-q', q).strip().splitlines()
            if v:
                s['nv_' + q] = v[0]
    s['muffin_unredirect'] = sh('gsettings', 'get', 'org.cinnamon.muffin', 'unredirect-fullscreen-windows').strip()
    sink = sh('pactl', 'get-default-sink').strip()
    s['audio'] = {'sink_padrao': sink, 'sinks': sh('pactl', 'list', 'short', 'sinks').strip().splitlines(),
                  'fontes': sh('pactl', 'list', 'short', 'sources').strip().splitlines(),   # de onde o PRISMA pode OUVIR
                  'sink_padrao_e_hdmi': bool(re.search(r'hdmi|displayport', sink, re.I))}
    xq = sh('xset', 'q')
    s['xset'] = {'protetor_s': int((re.search(r'timeout:\s+(\d+)', xq) or [0, 0])[1]),
                 'dpms_ligado': 'DPMS is Enabled' in xq,
                 'dpms': [int(x) for x in (re.search(r'Standby: (\d+)\s+Suspend: (\d+)\s+Off: (\d+)', xq) or [0, 0, 0, 0]).groups()]
                 if re.search(r'Standby: (\d+)', xq) else []}
    gs = {}
    for esquema, chave in (('org.cinnamon.desktop.session', 'idle-delay'),
                           ('org.cinnamon.settings-daemon.plugins.power', 'sleep-display-ac'),
                           ('org.cinnamon.settings-daemon.plugins.power', 'sleep-display-battery'),
                           ('org.cinnamon.desktop.screensaver', 'lock-enabled'),
                           ('org.gnome.desktop.session', 'idle-delay')):
        v = sh('gsettings', 'get', esquema, chave).strip()
        if v:
            gs[f'{esquema.split(".")[-1]}.{chave}'] = v
    s['gsettings'] = gs
    ac = [open(f).read().strip() for f in glob.glob('/sys/class/power_supply/A*/online')]
    s['na_tomada'] = (ac[0] == '1') if ac else None
    return s


# ---------------------------------------------------------------- padrao de teste + medida de quadros
def padrao(w, h, legenda):
    import numpy as np, pygame
    pygame.font.init()
    s = pygame.Surface((w, h))
    s.fill((48, 48, 48))
    u = min(w, h) / 100
    fonte = pygame.font.Font(None, max(14, int(u * 3.2)))
    peq = pygame.font.Font(None, max(12, int(u * 2.2)))

    def txt(t, x, y, cor=(230, 230, 230), f=None, centro=False):
        im = (f or fonte).render(t, True, cor)
        s.blit(im, (x - im.get_width() // 2, y) if centro else (x, y))

    # overscan: molduras a 5% e 2.5% e a borda exata de 1 px + cantos
    for pct, cor in ((5, (210, 50, 50)), (2.5, (230, 200, 40))):
        ix, iy = int(w * pct / 100), int(h * pct / 100)
        pygame.draw.rect(s, cor, (ix, iy, w - 2 * ix, h - 2 * iy), max(1, int(u * .25)))
        txt(f'{pct}%', ix + 4, iy + 4, cor, peq)
    pygame.draw.rect(s, (255, 255, 255), (0, 0, w, h), 1)
    c = int(u * 4)
    for x, y, dx, dy in ((0, 0, 1, 1), (w - 1, 0, -1, 1), (0, h - 1, 1, -1), (w - 1, h - 1, -1, -1)):
        pygame.draw.polygon(s, (0, 220, 255), [(x, y), (x + dx * c, y), (x, y + dy * c)])
    # degraus de PRETO (fundo 0) e de BRANCO (fundo 255)
    qd, gap = int(u * 5.5), int(u * 1)
    def degraus(vals, fundo, y, rot):
        larg = len(vals) * (qd + gap) + gap
        x0 = (w - larg) // 2
        pygame.draw.rect(s, (fundo,) * 3, (x0, y, larg, qd + 2 * gap + int(u * 2.6)))
        for i, v in enumerate(vals):
            x = x0 + gap + i * (qd + gap)
            pygame.draw.rect(s, (v,) * 3, (x, y + gap, qd, qd))
            txt(str(v), x + qd // 2, y + gap + qd + 2, (128, 128, 128), peq, True)
        txt(rot, x0 + larg + gap, y + gap, (200, 200, 200), peq)
    degraus([0, 2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 32], 0, int(h * .10), 'pretos: 2..16 devem SE VER')
    degraus([223, 231, 235, 239, 243, 247, 250, 253, 255], 255, int(h * .10) + qd + int(u * 5.5), 'brancos: 235..253 devem SE VER')
    # rampa de cinza + barras de cor
    y = int(h * .40)
    a = pygame.surfarray.pixels3d(s)
    x0, x1 = int(w * .08), int(w * .92)
    rampa = np.linspace(0, 255, x1 - x0).astype(np.uint8)
    a[x0:x1, y:y + int(u * 5)] = rampa[:, None, None]
    y2 = y + int(u * 6)
    barras = [(255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0), (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0)]
    bw = (x1 - x0) // len(barras)
    for i, cor in enumerate(barras):
        a[x0 + i * bw:x0 + (i + 1) * bw, y2:y2 + int(u * 6)] = cor
    # xadrez de 1 px e 2 px + linhas de 1 px (escala: liso = 1:1; listras/moire = o telao reescala)
    yy, lado = int(h * .58), int(u * 14)
    xs, ys = np.meshgrid(np.arange(lado), np.arange(lado), indexing='ij')
    for k, (xc, passo) in enumerate(((int(w * .30), 1), (int(w * .46), 2))):
        a[xc:xc + lado, yy:yy + lado] = (((xs // passo + ys // passo) % 2) * 255).astype(np.uint8)[:, :, None]
    xc = int(w * .62)
    a[xc:xc + lado, yy:yy + lado] = ((xs % 2) * 255).astype(np.uint8)[:, :, None]
    del a
    txt('xadrez 1px', int(w * .30), yy + lado + 2, (160, 160, 160), peq)
    txt('xadrez 2px', int(w * .46), yy + lado + 2, (160, 160, 160), peq)
    txt('linhas 1px', int(w * .62), yy + lado + 2, (160, 160, 160), peq)
    for i, l in enumerate(legenda):
        txt(l, w // 2, int(h * .755) + i * int(u * 3.4), (240, 240, 240) if i == 0 else (180, 180, 180), None, True)
    # faixa de baixo: a barra que anda e' desenhada a cada quadro (engasgo = pula; rasgo = quebra na vertical)
    pygame.draw.rect(s, (0, 0, 0), (0, int(h * .84), w, int(h * .05)))
    return s


def mede(mon, segundos, legenda):
    """Abre tela cheia no monitor, mostra o padrao e mede o intervalo entre quadros com vsync (o que o telao recebe)."""
    import pygame
    from OpenGL import GL
    os.environ['SDL_VIDEO_WINDOW_POS'] = f"{mon['x']},{mon['y']}"
    pygame.display.init()
    w, h = mon['w'], mon['h']
    flags = pygame.OPENGL | pygame.DOUBLEBUF | pygame.NOFRAME
    if os.environ.get('PRISMA_HIDDEN'):   # testes: mede sem aparecer
        flags |= pygame.HIDDEN
    try:
        pygame.display.set_mode((w, h), flags, vsync=1)
        vs = True
    except pygame.error:
        pygame.display.set_mode((w, h), flags)
        vs = False
    pygame.display.set_caption('PRISMA · ficha do telão')
    wid = pygame.display.get_wm_info().get('window')
    if wid:
        pygame.event.pump()
        sh('wmctrl', '-i', '-r', hex(wid), '-b', 'add,fullscreen')
    surf = padrao(w, h, legenda)
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    for p in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
        GL.glTexParameteri(GL.GL_TEXTURE_2D, p, GL.GL_NEAREST)
    GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, w, h, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE,
                    pygame.image.tostring(surf, 'RGBA', True))
    GL.glViewport(0, 0, w, h)
    faixa_h = int(h * .05)
    faixa_y = h - int(h * .84) - faixa_h              # GL conta de baixo: a faixa preta do padrao
    passo, bw = max(4, w // 240), max(6, w // 160)
    dts, t_ant, n, fim, inibe = [], None, 0, time.perf_counter() + segundos, None
    while time.perf_counter() < fim:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                fim = 0
        if n == 20:   # antes de comecar a contar (a consulta custa ~20 ms)
            r = sh('gdbus', 'call', '--session', '--dest', 'org.gnome.SessionManager', '--object-path',
                   '/org/gnome/SessionManager', '--method', 'org.gnome.SessionManager.IsInhibited', '8')
            inibe = True if 'true' in r else (False if 'false' in r else None)
        GL.glDisable(GL.GL_SCISSOR_TEST)
        GL.glEnable(GL.GL_TEXTURE_2D)
        GL.glBegin(GL.GL_QUADS)
        for tx, ty in ((0, 0), (1, 0), (1, 1), (0, 1)):
            GL.glTexCoord2f(tx, ty); GL.glVertex2f(tx * 2 - 1, ty * 2 - 1)
        GL.glEnd()
        GL.glDisable(GL.GL_TEXTURE_2D)
        GL.glEnable(GL.GL_SCISSOR_TEST)
        GL.glScissor((n * passo) % w, faixa_y, bw, faixa_h)
        GL.glClearColor(1, 1, 1, 1); GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glScissor(w - faixa_h, faixa_y, faixa_h, faixa_h)            # quadrado que pisca a cada quadro
        v = n % 2; GL.glClearColor(v, v, v, 1); GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        pygame.display.flip()
        GL.glFinish()
        t = time.perf_counter()
        if t_ant is not None and n > 30:
            dts.append(t - t_ant)
        t_ant, n = t, n + 1
    pygame.display.quit()
    if len(dts) < 30:
        return {'vsync': vs, 'quadros': len(dts), 'erro': 'curto demais', 'inibe_protetor': inibe}
    med = statistics.median(dts)
    perdidos = sum(max(0, round(d / med) - 1) for d in dts)
    srt = sorted(dts)
    return {'vsync': vs, 'quadros': len(dts), 'hz_mediana': round(1 / med, 2), 'hz_media': round(len(dts) / sum(dts), 2),
            'ms_p99': round(srt[int(len(srt) * .99)] * 1000, 2), 'ms_max': round(srt[-1] * 1000, 2),
            'perdidos': perdidos, 'perdidos_pct': round(100 * perdidos / (len(dts) + perdidos), 2), 'inibe_protetor': inibe}


# ---------------------------------------------------------------- relatorio / alertas
DICAS = {   # pergunta feita depois do padrao -> o que fazer quando a resposta e' NAO
    'a borda branca de 1 px e os 4 triangulos azuis aparecem INTEIROS (nada cortado)?':
        'overscan: no telao/TV procurar "Just Scan"/"1:1"/"PC"/"Tamanho: original"; na processadora, recorte = entrada inteira; '
        'senao, deixar margem no PIXEL_MAP/SCREENS (PRISMA: Equipamento > Telao)',
    "os quadrados de preto 2..16 se distinguem do fundo, e o fundo e' preto de verdade (nao cinza)?":
        'faixa de cor trocada: fundo CINZA = PC manda limitada e o telao espera cheia; 2..16 SUMIDOS = o contrario. '
        'NVIDIA: nvidia-settings > (tela) > Color Range; Intel/AMD: xrandr --output X --set "Broadcast RGB" "Full"; ou o '
        '"nivel de preto"/"HDMI black level" do telao',
    'os brancos 235..253 se distinguem do fundo branco?':
        'brancos estourados: mesma faixa de cor da pergunta anterior, ou brilho/contraste do telao alto demais',
    'o xadrez de 1 px parece cinza liso (sem listras/moire)?':
        'o telao/processadora REESCALA: usar a resolucao nativa (a preferida do EDID) ou "pixel a pixel" na processadora',
    'a barra branca de baixo anda lisa, sem pulos nem rasgos?':
        'pulos = quadros perdidos (ver medida); rasgo = sem vsync: nvidia-settings Sync to VBlank + Allow Flipping; '
        'notebook hibrido: testar "NVIDIA (performance)" no prime-select',
    'as cores das barras estao certas (sem tom esverdeado/rosado)?':
        'cor errada: ColorSpace YCbCr em vez de RGB (nvidia-settings > Color Space = RGB) ou cabo/adaptador ruim',
}
PROXIMOS = '''PROXIMOS PASSOS (com o telao ainda plugado):
  1. ./show.sh --monitor {nome}   com a cena MAIS PESADA do show por uns minutos: olhar o fps no dash (alvo 60)
  2. no dash: Equipamento > Telao > "padrao de teste" por bloco: conferir onde cada tela de LED cai; ajustar PIXEL_MAP/SCREENS
  3. Equipamento > Telao > casa > salvar com o nome do lugar (no dia: abrir a casa)
  4. som: tocar a musica pela fonte REAL do show (mesa/cabo) e ver o espectro mexer no dash; CALIBRAR SILENCIO na fonte certa
  5. .venv/bin/python tests/ficha_hdmi.py replug   (desplugar e replugar o HDMI / desligar e ligar o telao)
  6. foto do padrao e da tela de configuracao da processadora (resolucao do painel, recorte x/y, escala)'''
def alertas(f):
    a, s, sd = [], f['sistema'], f['saida']
    e = sd.get('edid_info', {})
    if s['sessao'] != 'x11':
        a.append(f"sessao {s['sessao']}: o PRISMA e o xrandr contam com X11 — entrar na sessao Cinnamon (X11)")
    if f.get('espelhado'):
        a.append('telao ESPELHANDO a tela do notebook: o PRISMA quer a tela ESTENDIDA (Configuracoes > Telas > desmarcar espelhar)')
    if not sd.get('geo'):
        a.append('telao conectado mas DESLIGADO no xrandr: ligar em Configuracoes > Telas')
    at = next((m for m in sd['modos'] if m['atual']), None)
    pref = next((m for m in sd['modos'] if m['preferido']), None)
    if at and pref and (at['res'], round(at['hz'] or 0)) != (pref['res'], round(pref['hz'] or 0)):
        a.append(f"modo atual {at['res']}@{at['hz']} difere do preferido do telao {pref['res']}@{pref['hz']}")
    if at and at['hz'] and at['hz'] < 55:
        a.append(f"so' {at['hz']} Hz: o PRISMA desenha a 60 — vai pular quadros (usar 1920x1080@60 se o telao aceitar)")
    m = f.get('medida') or {}
    if m.get('hz_mediana') and at and at['hz'] and abs(m['hz_mediana'] - at['hz']) > 2:
        a.append(f"quadros chegando a {m['hz_mediana']} Hz com o modo em {at['hz']} Hz (sem vsync? compositor?)")
    if m.get('perdidos_pct', 0) > 1:
        a.append(f"{m['perdidos_pct']}% de quadros perdidos so' com o padrao (sem o PRISMA): GPU/driver/compositor")
    if not m.get('vsync', True):
        a.append('vsync recusado pelo SDL: pode rasgar (no NVIDIA: nvidia-settings > OpenGL > Sync to VBlank)')
    vc = (e.get('cea') or {}).get('video_cap')
    if e.get('cea', {}).get('hdmi') and not (vc and vc['QS']):
        a.append('o telao nao declara a faixa de cor (RGB cheio x limitado): conferir os degraus de preto — fundo cinza ou 2..16 sumidos '
                 '(NVIDIA: nvidia-settings > tela > Color Range Full/Limited, testar os dois)')
    if s['audio']['sink_padrao_e_hdmi']:
        a.append(f"o SOM do sistema esta saindo pelo HDMI ({s['audio']['sink_padrao']}): o PRISMA escuta esse sink — "
                 'se a musica toca por outra saida, escolher a fonte certa no dash (ou --audio)')
    xs = s['xset']
    if xs.get('protetor_s') or (xs.get('dpms_ligado') and any(xs.get('dpms') or [])):
        a.append(f"protetor/DPMS pode apagar o telao (protetor {xs.get('protetor_s')} s, DPMS {xs.get('dpms')}): antes do show "
                 '`xset s off -dpms`')
    for k, v in s['gsettings'].items():
        if k.endswith(('idle-delay', 'sleep-display-ac')) and re.search(r'\b[1-9]\d*\b', v):
            ini = ' (com a janela do PRISMA aberta fica inibido — medido —, mas vale se ele cair/fechar)' \
                if (f.get('medida') or {}).get('inibe_protetor') else ''
            a.append(f'{k} = {v}: o Cinnamon pode apagar/bloquear a tela no meio do show (por 0 / "nunca"){ini}')
    if m.get('inibe_protetor') is False:
        a.append('com a janela em tela cheia o Cinnamon NAO ficou inibido (protetor/apagar tela seguem valendo): zerar os tempos a mao')
    if s.get('nv_SyncToVBlank') == '0':
        a.append('NVIDIA Sync to VBlank DESLIGADO: o OpenGL rasga — nvidia-settings > OpenGL Settings > Sync to VBlank')
    if s.get('nv_AllowFlipping') == '0':
        a.append('NVIDIA Allow Flipping DESLIGADO: tela cheia pode rasgar — nvidia-settings > OpenGL Settings > Allow Flipping')
    if s['na_tomada'] is False:
        a.append('notebook NA BATERIA: GPU desacelera — ligar na tomada')
    for q, r in f.get('perguntas', {}).items():
        if r == 'n':
            a.append(f'NAO: {q}  -> {DICAS.get(q, "")}')
    for mt in f.get('modos_testados', []):
        if mt.get('telao_mostrou') == 'n':
            a.append(f"o telao NAO mostrou {mt['res']}@{mt['hz']}: nao usar esse modo")
    for ev in (f.get('replug') or {}).get('alertas', []):
        a.append('replug: ' + ev)
    return a


def relatorio(f):
    sd, e, s = f['saida'], f['saida'].get('edid_info', {}), f['sistema']
    L = [f"FICHA DO TELAO  {f['quando']}   saida {f['nome']}  geo {sd.get('geo')}", '']
    if e.get('valido'):
        L += [f"telao: {e['nome'] or '?'} (fab {e['fabricante']}, produto {e['produto']}, serie {e['serie'] or e['serie_num']}, {e['ano']})",
              f"  EDID {e['versao']} sha1 {e['sha1']}  tamanho {e['tamanho_cm'][0]}x{e['tamanho_cm'][1]} cm  preferido {e['preferido']}",
              f"  faixa {e['faixa']}  CEA {e['cea']}"]
    else:
        L.append('telao: sem EDID legivel (cabo/adaptador/processadora que nao conta?)')
    L += ['', 'modos (* atual, + preferido):']
    for m in sd['modos']:
        L.append(f"  {m['res']:>11} {m['hz'] or 0:7.2f} Hz {m['clock_mhz']:8.2f} MHz {'*' if m['atual'] else ' '}{'+' if m['preferido'] else ''}")
    L += ['', 'propriedades da saida:'] + [f'  {k}: {v}' for k, v in sd['props'].items()]
    L += ['', f"sistema: {s['sessao']}/{s['desktop']}  {s['gpu']}  {s['driver']}  kernel {s['kernel']}  tomada {s['na_tomada']}"]
    L += [f"  {k}: {v}" for k, v in s.items() if k.startswith('nv_')]
    L += [f"  audio: padrao {s['audio']['sink_padrao']}"] + [f'    {x}' for x in s['audio']['sinks']]
    L += ['  fontes (de onde o PRISMA pode ouvir):'] + [f'    {x}' for x in s['audio'].get('fontes', [])]
    L += [f"  compositor: muffin unredirect-fullscreen-windows = {s.get('muffin_unredirect') or '?'}"]
    L += [f"  tela: xset {s['xset']}  gsettings {s['gsettings']}"]
    if f.get('medida'):
        L += ['', f"medida (padrao na tela, vsync): {f['medida']}"]
    for mt in f.get('modos_testados', []):
        L.append(f"  modo {mt['res']}@{mt['hz']}: {mt.get('medida')}")
    if f.get('perguntas'):
        L += ['', 'o que se viu no telao:'] + [f'  [{v}] {k}' for k, v in f['perguntas'].items()]
    al = alertas(f)
    L += ['', 'ALERTAS:' if al else 'sem alertas.'] + [f'  ! {x}' for x in al]
    at = next((m for m in sd['modos'] if m['atual']), None)
    if at:
        L += ['', 'pra repetir no dia:',
              f"  xrandr --output {f['nome']} --mode {at['res']} --rate {at['hz']}",
              f"  ./show.sh --monitor {f['nome']}"]
    return '\n'.join(L)


# ---------------------------------------------------------------- comandos
def escolhe_saida(saidas, nome):
    if nome:
        if nome not in saidas or not saidas[nome]['conectado']:
            sys.exit(f'{nome} nao esta conectado. Conectados: {[k for k, v in saidas.items() if v["conectado"]]}')
        return nome
    con = [k for k, v in saidas.items() if v['conectado']]
    if not con:
        sys.exit('nenhuma saida conectada')
    nao = [k for k in con if not saidas[k]['primario']]
    fora = [k for k in con if not re.match(r'(eDP|LVDS|DSI)', k)]   # a tela do proprio notebook nunca e' o telao
    nome = (nao and [k for k in nao if k in fora] or fora or nao or con)[0]
    if re.match(r'(eDP|LVDS|DSI)', nome):
        sys.exit(f'so a tela do notebook ({nome}) esta conectada: o telao nao aparece no xrandr (cabo? entrada do telao?)')
    return nome


def geo_mon(geo):
    w, h, x, y = map(int, re.match(r'(\d+)x(\d+)\+(\d+)\+(\d+)', geo).groups())
    return {'w': w, 'h': h, 'x': x, 'y': y}


def le_estado(nome_pedido):
    txt = sh('xrandr', '--verbose', timeout=20)
    if not txt:
        sys.exit('xrandr falhou (sessao Wayland? sem DISPLAY?)')
    saidas = parse_xrandr(txt)
    nome = escolhe_saida(saidas, nome_pedido)
    sd = saidas[nome]
    edid = bytes.fromhex(sd['edid']) if sd['edid'] else b''
    sd['edid_info'] = edid_info(edid) if edid else {'valido': False}
    ativas = [v['geo'] for v in saidas.values() if v['geo']]
    esp = bool(sd['geo']) and sum(1 for g in ativas if g.split('+', 1)[1] == sd['geo'].split('+', 1)[1]) > 1
    return txt, saidas, nome, sd, edid, esp


def pergunta(q):
    try:
        r = input(f'  {q} [s/n/?] ').strip().lower()[:1]
    except EOFError:
        r = ''
    return r if r in ('s', 'n') else '?'


def grava(args):
    txt, saidas, nome, sd, edid, esp = le_estado(args.monitor)
    print(f'telao = {nome}  ({sd["edid_info"].get("nome") or "sem nome no EDID"})  {sd["geo"] or "DESLIGADO"}')
    f = {'quando': datetime.datetime.now().isoformat(timespec='seconds'), 'nome': nome, 'espelhado': esp,
         'saida': sd, 'sistema': sistema(nome), 'outras': {k: {'conectado': v['conectado'], 'geo': v['geo'], 'primario': v['primario']}
                                                           for k, v in saidas.items() if k != nome and v['conectado']}}
    if sd['geo'] and not args.sem_padrao:
        mon = geo_mon(sd['geo'])
        e = sd['edid_info']
        leg = [f"PRISMA · ficha do telão · {nome} {mon['w']}x{mon['h']}",
               f"{e.get('nome') or '?'} · {f['quando']} · Esc encerra · tire FOTO do telão"]
        print(f'padrao de teste no telao por {args.segundos} s (Esc encerra) — olhe o telao e tire foto...')
        f['medida'] = mede(mon, args.segundos, leg)
        print('  medida:', f['medida'])
        if args.modos:
            f['modos_testados'] = testa_modos(nome, sd, args)
        if not args.sem_perguntas:
            print('\no que voce viu no telao? (s = sim, n = nao, Enter = nao sei)')
            f['perguntas'] = {q: pergunta(q) for q in DICAS}
    os.makedirs(PASTA, exist_ok=True)
    dest = os.path.join(PASTA, f"{f['quando'][:16].replace(':', '')}-{nome}")
    os.makedirs(dest, exist_ok=True)
    open(os.path.join(dest, 'xrandr-verbose.txt'), 'w').write(txt)
    if edid:
        open(os.path.join(dest, 'edid.bin'), 'wb').write(edid)
    json.dump(f, open(os.path.join(dest, 'ficha.json'), 'w'), indent=1, ensure_ascii=False)
    rel = relatorio(f)
    open(os.path.join(dest, 'relatorio.txt'), 'w').write(rel)
    print('\n' + rel + f'\n\ngravado em {dest}/\n\n' + PROXIMOS.format(nome=nome))


def testa_modos(nome, sd, args):
    """Troca o telao por cada modo bom (preferido, atual, 1080p60, 720p60, 4K), mede 6 s cada e VOLTA ao original."""
    at = next((m for m in sd['modos'] if m['atual']), None)
    cand, vistos = [], set()
    for m in sd['modos']:
        k = (m['res'], round(m['hz'] or 0))
        bom = m['atual'] or m['preferido'] or (m['res'] in ('1920x1080', '1280x720', '3840x2160') and 49 < (m['hz'] or 0) < 61)
        if bom and k not in vistos and not m['res'].endswith('i'):
            vistos.add(k); cand.append(m)
    res = []
    try:
        for m in cand:
            print(f"  modo {m['res']}@{m['hz']}...")
            sh('xrandr', '--output', nome, '--mode', m['res'], '--rate', f"{m['hz']:.2f}", timeout=20)
            time.sleep(4)   # o telao/processadora ressincroniza
            g = parse_xrandr(sh('xrandr', '--verbose', timeout=20)).get(nome, {}).get('geo')
            r = {'res': m['res'], 'hz': m['hz'], 'geo': g}
            if g:
                r['medida'] = mede(geo_mon(g), 6, [f"modo {m['res']} @ {m['hz']} Hz", 'o telão mostra? (anote)'])
                r['telao_mostrou'] = 'pulado' if args.sem_perguntas else pergunta(f"o telao mostrou {m['res']}@{m['hz']} certinho?")
            res.append(r)
    finally:
        if at:
            print(f"  voltando ao modo original {at['res']}@{at['hz']}")
            sh('xrandr', '--output', nome, '--mode', at['res'], '--rate', f"{at['hz']:.2f}", timeout=20)
            time.sleep(3)
    return res


def replug(args):
    """Vigia o xrandr enquanto alguem DESPLUGA e REPLUGA o HDMI (ou desliga/liga o telao/processadora): quanto tempo some,
    se volta no mesmo nome/modo/lugar, se volta espelhado. Grava junto da ultima ficha (ou sozinho)."""
    def foto():
        sa = parse_xrandr(sh('xrandr', '--current', '--verbose', timeout=20))   # --current: sem sondar (nao pisca o telao)
        return {k: (v['geo'], next(((m['res'], m['hz']) for m in v['modos'] if m['atual']), None), v['primario'])
                for k, v in sa.items() if v['conectado']}
    ini = foto()
    print(f'agora: {ini}\nDESPLUGUE o HDMI (ou desligue o telao), espere uns segundos e REPLUGUE. Vigiando por {args.segundos * 3:.0f} s...')
    eventos, ant, t0, fim = [], ini, time.time(), time.time() + args.segundos * 3
    while time.time() < fim:
        time.sleep(.5)
        cur = foto()
        if cur != ant:
            ev = {'t': round(time.time() - t0, 1), 'saidas': cur}
            eventos.append(ev)
            print(f"  {ev['t']:6.1f} s  {cur}")
            ant = cur
    al = []
    if not eventos:
        al.append('nada mudou no xrandr (nao desplugou? ou o telao/processadora segura o sinal: otimo)')
    else:
        fin = eventos[-1]['saidas']
        for k, v in ini.items():
            if k not in fin:
                al.append(f'{k} NAO voltou')
            elif fin[k] != v:
                al.append(f'{k} voltou DIFERENTE: {v} -> {fin[k]} (o PRISMA precisa de Saida > "reabrir")')
        for k in fin:
            if k not in ini:
                al.append(f'saida nova {k} apareceu (o telao voltou com outro nome?)')
        geos = [g[0].split('+', 1)[1] for g in fin.values() if g[0]]
        if len(geos) != len(set(geos)):
            al.append('voltou ESPELHADO: estender de novo (Configuracoes > Telas) e reabrir a saida no PRISMA')
        if not al:
            al.append('voltou IGUAL: mesmo assim, no show, se a imagem nao voltar: Saida > "reabrir" no dash')
    for x in al:
        print('  ! ' + x)
    r = {'inicio': ini, 'eventos': eventos, 'alertas': al}
    fichas = sorted(glob.glob(os.path.join(PASTA, '*', 'ficha.json')))
    if fichas:
        f = json.load(open(fichas[-1]))
        f['replug'] = r
        json.dump(f, open(fichas[-1], 'w'), indent=1, ensure_ascii=False)
        open(os.path.join(os.path.dirname(fichas[-1]), 'relatorio.txt'), 'w').write(relatorio(f))
        print(f'gravado na ficha {os.path.dirname(fichas[-1])}')


def confere(args):
    fichas = sorted(glob.glob(os.path.join(PASTA, '*', 'ficha.json')))
    if args.ficha:
        fichas = [args.ficha if args.ficha.endswith('.json') else os.path.join(args.ficha, 'ficha.json')]
    if not fichas:
        sys.exit(f'nenhuma ficha em {PASTA}: rode antes sem "confere" com o telao plugado')
    g = json.load(open(fichas[-1]))
    print(f"ficha de {g['quando']} ({os.path.dirname(fichas[-1])})")
    txt, saidas, nome, sd, edid, esp = le_estado(args.monitor or (g['nome'] if g['nome'] in sh('xrandr', '--query') else None))
    ok, ruim = [], []
    (ok if nome == g['nome'] else ruim).append(f"saida {nome} (gravada: {g['nome']})")
    ge, ae = g['saida'].get('edid_info', {}), sd['edid_info']
    if ge.get('sha1') and ae.get('sha1') == ge['sha1']:
        ok.append(f"mesmo telao (EDID {ae['sha1']}, {ae.get('nome')})")
    else:
        ruim.append(f"EDID diferente: gravado {ge.get('nome')}/{ge.get('sha1')}, agora {ae.get('nome')}/{ae.get('sha1')} "
                    '(outro telao, outra entrada da processadora ou adaptador no meio)')
    gat = next((m for m in g['saida']['modos'] if m['atual']), None)
    aat = next((m for m in sd['modos'] if m['atual']), None)
    if gat and aat and gat['res'] == aat['res'] and abs((gat['hz'] or 0) - (aat['hz'] or 0)) < .05:
        ok.append(f"modo {aat['res']}@{aat['hz']}")
    else:
        ruim.append(f"modo agora {aat and (aat['res'], aat['hz'])}, gravado {gat and (gat['res'], gat['hz'])}")
        if args.aplica and gat:
            sh('xrandr', '--output', nome, '--mode', gat['res'], '--rate', f"{gat['hz']:.2f}", timeout=20)
            print(f"  -> aplicado xrandr --output {nome} --mode {gat['res']} --rate {gat['hz']:.2f}")
    if esp:
        ruim.append('telao ESPELHANDO a tela do notebook (o PRISMA quer estendida)')
    s = sistema(nome)
    ga, aa = g['sistema']['audio']['sink_padrao'], s['audio']['sink_padrao']
    (ok if ga == aa else ruim).append(f'som padrao {aa}' + ('' if ga == aa else f' (gravado: {ga})'))
    for k in [k for k in g['sistema'] if k.startswith('nv_')]:
        (ok if g['sistema'][k] == s.get(k) else ruim).append(f"{k} {s.get(k)}" + ('' if g['sistema'][k] == s.get(k) else f" (gravado {g['sistema'][k]})"))
    (ok if g['sistema']['driver'] == s['driver'] else ruim).append(f"driver {s['driver']}")
    f = {'quando': '', 'nome': nome, 'espelhado': esp, 'saida': sd, 'sistema': s}
    for x in ok:
        print('  ok  ', x)
    for x in ruim:
        print('  !!  ', x)
    for x in alertas(f):
        if 'ESPELHANDO' not in x:
            print('  !   ', x)
    print(f"\npra rodar: ./show.sh --monitor {nome}")
    sys.exit(1 if ruim else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('acao', nargs='?', default='grava', choices=['grava', 'confere', 'replug'])
    ap.add_argument('--monitor', help='saida do telao (ex. HDMI-0); padrao: a nao-primaria')
    ap.add_argument('--segundos', type=float, default=20)
    ap.add_argument('--modos', action='store_true', help='testa cada modo bom (MUDA a resolucao do telao e volta)')
    ap.add_argument('--sem-perguntas', action='store_true')
    ap.add_argument('--sem-padrao', action='store_true', help='so a ficha, sem abrir janela')
    ap.add_argument('--ficha', help='confere contra esta ficha (pasta ou ficha.json) em vez da ultima')
    ap.add_argument('--aplica', action='store_true', help='confere: volta o modo gravado se mudou')
    args = ap.parse_args()
    {'grava': grava, 'confere': confere, 'replug': replug}[args.acao](args)


if __name__ == '__main__':
    main()
