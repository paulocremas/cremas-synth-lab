"""TESTES DE GESTO do dash5 (/v6, o canvas dos modulos como jogo; o canvas HTML de reserva e os testes dele sairam em 2026-11-26): o dash de verdade num navegador headless, mexido com mouse de verdade (CDP).

Por que: cada correcao de usabilidade era checada so' na sintaxe; o "conserta um, quebra outro" chegava no usuario.
Aqui cada gesto da revisao (Claude Doc "PRISMA — revisão de usabilidade") vira um teste: clique, direito, 2 cliques,
arrastar cabo, girar knob — com hover, captura de ponteiro e elementFromPoint iguais aos da mao.

Isolado: sobe o dash_server numa porta propria com uma COPIA temporaria do tuning.py (o do repo nao e' tocado) e um
perfil de navegador temporario. So' stdlib (cliente WebSocket minimo pro CDP). Precisa de Chromium/Brave/Chrome.

    .venv/bin/python tests/dash_gestos.py            # roda tudo; sai 1 se algum falhar
    .venv/bin/python tests/dash_gestos.py cabo knob  # so' os que tem essas palavras no nome
    .venv/bin/python tests/dash_gestos.py 2/3        # a 2a de 3 partes (portas proprias: as 3 podem rodar JUNTAS)
"""
import base64
import importlib.util
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile

import time
import traceback
import urllib.request

os.environ.setdefault('PRISMA_CHECK', '1')   # (fase 3) o servidor confere as INVARIANTES depois de cada mudanca

_HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')   # o src/ do repo
sys.path.insert(0, _HERE)
PARTE = next((tuple(map(int, a.split('/'))) for a in sys.argv[1:] if __name__ == '__main__' and re.fullmatch(r'[1-9]/[1-9]', a)), None)   # (i, n)
PORT, CDP_PORT = (8799, 9333) if not PARTE or PARTE[0] == 1 else (8800 + PARTE[0], 9333 + PARTE[0])
if os.environ.get('GESTOS_SLOT'):   # (rodada 5) portas PRÓPRIAS: varias rodadas ao mesmo tempo (worktrees) sem brigar pela 8799/9333
    PORT, CDP_PORT = 8820 + int(os.environ['GESTOS_SLOT']), 9360 + int(os.environ['GESTOS_SLOT'])
BROWSERS = ('chromium', 'chromium-browser', 'google-chrome', 'brave-browser', 'microsoft-edge')


# ---------------------------------------------------------------- CDP (WebSocket minimo, so' stdlib)
class CDP:
    def __init__(self, ws_url):
        host_port, path = ws_url[len('ws://'):].split('/', 1)
        host, port = host_port.split(':')
        self.s = socket.create_connection((host, int(port)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f'GET /{path} HTTP/1.1\r\nHost: {host_port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            buf += self.s.recv(4096)
        self.rest = buf.split(b'\r\n\r\n', 1)[1]
        self.n, self.events = 0, []

    def _recv(self, k):
        while len(self.rest) < k:
            d = self.s.recv(65536)
            if not d:
                raise ConnectionError('CDP fechou')
            self.rest += d
        out, self.rest = self.rest[:k], self.rest[k:]
        return out

    def _frame(self):
        msg = b''
        while True:
            b0, b1 = self._recv(2)
            ln = b1 & 0x7F
            if ln == 126:
                ln = struct.unpack('>H', self._recv(2))[0]
            elif ln == 127:
                ln = struct.unpack('>Q', self._recv(8))[0]
            msg += self._recv(ln)
            if b0 & 0x80:
                return msg

    def send(self, method, **params):
        self.n += 1
        data = json.dumps({'id': self.n, 'method': method, 'params': params}).encode()
        hdr = bytes([0x81])
        ln = len(data)
        hdr += bytes([0x80 | ln]) if ln < 126 else (bytes([0x80 | 126]) + struct.pack('>H', ln) if ln < 65536
                                                   else bytes([0x80 | 127]) + struct.pack('>Q', ln))
        mask = os.urandom(4)
        self.s.sendall(hdr + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))
        while True:
            m = json.loads(self._frame())
            if m.get('id') == self.n:
                if 'error' in m:
                    raise RuntimeError(f'{method}: {m["error"]}')
                return m.get('result', {})
            self.events.append(m)

    def js(self, expr):
        """avalia na pagina (await ok) e devolve o valor JSON"""
        r = self.send('Runtime.evaluate', expression=f'(async () => {{ {expr} }})()', awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            raise RuntimeError('js: ' + json.dumps(r['exceptionDetails'].get('exception', {}).get('description', r['exceptionDetails']))[:600])
        return r.get('result', {}).get('value')

    mods = 0   # 2 = Ctrl, 8 = Shift (vale pro proximo gesto: c.mods = 2; ...; c.mods = 0)

    def mouse(self, kind, x, y, button='none', clicks=0, buttons=0):
        self.send('Input.dispatchMouseEvent', type=kind, x=x, y=y, button=button, clickCount=clicks, buttons=buttons, modifiers=self.mods)

    def click(self, x, y, button='left', clicks=1):
        b = {'left': 1, 'right': 2, 'middle': 4}[button]
        self.mouse('mouseMoved', x, y)
        self.mouse('mousePressed', x, y, button, clicks, b)
        self.mouse('mouseReleased', x, y, button, clicks, 0)

    def drag(self, pts, button='left', check=None, cancel=False):
        """aperta no 1o ponto, passa por todos (em passos), solta no ultimo; check(i) roda no meio de cada trecho"""
        b = {'left': 1, 'right': 2}[button]
        x, y = pts[0]
        self.mouse('mouseMoved', x, y)
        self.mouse('mousePressed', x, y, button, 1, b)
        out = []
        for i, (nx, ny) in enumerate(pts[1:]):
            for k in range(1, 9):
                self.mouse('mouseMoved', x + (nx - x) * k / 8, y + (ny - y) * k / 8, button, 0, b)
                if k == 4 and check:
                    out.append(check(i))
            x, y = nx, ny
        if cancel:   # Esc ANTES de soltar = o gesto e' cancelado (nao liga nada)
            self.key('Escape')
        self.mouse('mouseReleased', x, y, button, 1, 0)
        return out

    def key(self, k, mods=0):
        code = {'Escape': 'Escape', 'Delete': 'Delete'}.get(k, 'Key' + k.upper() if len(k) == 1 else k)
        vk = {'Escape': 27, 'Delete': 46}.get(k, ord(k.upper()) if len(k) == 1 else 0)
        for t in ('keyDown', 'keyUp'):
            self.send('Input.dispatchKeyEvent', type=t, key=k, code=code, windowsVirtualKeyCode=vk, modifiers=mods)


# ---------------------------------------------------------------- ambiente isolado
def boot():
    tmp = tempfile.mkdtemp(prefix='prisma-gestos-')
    tpath = os.path.join(tmp, 'tuning.py')
    shutil.copy(os.path.join(_HERE, 'tuning.py'), tpath)
    spec = importlib.util.spec_from_file_location('tuning', tpath)
    tun = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tun)
    sys.modules['tuning'] = tun
    import dash_server
    import plat
    plat.cam_modes = lambda d: []   # a pagina Camera nao sonda a camera de verdade desta maquina
    dash_server.start({}, tun, tpath, lambda: True, port=PORT, open_browser=False)
    try:
        urllib.request.urlopen(f'http://127.0.0.1:{CDP_PORT}/json/version', timeout=0.5)
        sys.exit(f'a porta {CDP_PORT} ja tem um navegador (de uma rodada velha?): feche ele antes (pkill -f prisma-gestos-)')
    except OSError:
        pass
    exe = next((shutil.which(b) for b in BROWSERS if shutil.which(b)), None)
    if not exe:
        sys.exit('sem Chromium/Brave/Chrome no PATH')
    br = subprocess.Popen([exe, '--headless=new', f'--remote-debugging-port={CDP_PORT}', f'--user-data-dir={tmp}/perfil',
                           '--window-size=1366,768', '--no-first-run', '--no-default-browser-check', 'about:blank',
                           *(['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] if os.environ.get('GESTOS_WEBGL') else ['--disable-gpu'])],   # WebGL por software: so' pras pecas das transicoes
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)   # grupo proprio: sair mata TODOS os processos dele
    for _ in range(100):
        try:
            pages = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP_PORT}/json/list', timeout=1))
            pg = next(p for p in pages if p.get('type') == 'page')
            break
        except Exception:
            time.sleep(0.1)
    else:
        br.kill()
        sys.exit('o navegador nao abriu o CDP')
    c = CDP(pg['webSocketDebuggerUrl'])
    c.send('Runtime.enable')
    c.send('Page.enable')
    return c, br, tmp, tpath


def kill_browser(br):
    """mata o navegador E os filhos dele (o Brave/Chrome do sistema e' um script que deixa o processo real orfao: ele ficava
    segurando a porta do CDP e a rodada seguinte conversava com o navegador VELHO -> falhas aleatorias)"""
    import signal
    try:
        os.killpg(br.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, AttributeError, OSError):
        br.kill()
    br.wait()


def fixture(c):
    """cena FIXA do teste (nao depende do tuning): camera -> Contornar -> Matiz -> saida"""
    ok = c.js("""lastOverlays = lastOverlays.filter(o => !isTapKey(o.file) && !o.kind && !o.dup);   // do zero: so' as fontes
      for (const k of Object.keys(lastBindings)) delete lastBindings[k];
      sel = { key: '', j: -1 }; msel.clear(); document.querySelectorAll('.nmenu').forEach(x => x.remove());
      if (!lastOverlays.some(o => !isTapKey(o.file))) lastOverlays.push({ file: 'webcam:/dev/video0', opacity: 1 });   // a semente do repo vem VAZIA (revisao geral R1)
      lastOverlays.forEach((o, i) => { o.xy = [40, 160 + i * 300]; });
      const src = lastOverlays.find(o => !isTapKey(o.file)); if (!src) return 'sem fonte';
      const A = 'presets/atomos/Contornar.frag', B = 'presets/atomos/Matiz.frag';
      if (!lastShaderList.includes(A) || !lastShaderList.includes(B)) return 'sem atomos';
      const a = newNode('@' + ensureRowId(src), [560, 160], newModule(A));   // (o filho do Contornar fica a' esquerda dele)
      const b = newNode('@' + a.id, [960, 160], newModule(B));
      newMix('out', '@' + b.id, [1340, 160]);
      const m = newMix('out', '@' + ensureRowId(src), [1340, 560]);
      cvSig = ''; renderBoxes(); MAPAV.refaz(true); return 'ok'""")
    assert ok == 'ok', f'fixture: {ok}'
    time.sleep(0.5)


def center(c, css, i=0):
    r = c.js(f"const e = document.querySelectorAll({json.dumps(css)})[{i}]; if (!e) return null; e.scrollIntoView({{block: 'center', inline: 'center'}});"
             f" const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]")
    if not r:
        raise AssertionError(f'nao achei {css}[{i}]')
    return r


def errors(c):
    return [e['params']['exceptionDetails'].get('exception', {}).get('description', '?')[:300]
            for e in c.events if e.get('method') == 'Runtime.exceptionThrown']


# ---------------------------------------------------------------- os testes (um por gesto da revisao)
T = []
def gesto(f):
    T.append(f)
    return f


ATOM = "Object.keys(lastBindings).find(k => atomNode(k) && rowOf(k) && rowOf(k).xy && boxEls[k])"


# ---------------------------------------------------------------- rodada 1: nos e cabos (itens 1-19 da revisao)
def empty_pt(c):
    """um ponto VAZIO do canvas (nada embaixo alem do fundo/fios)"""
    p = c.js("""const R = CV.getBoundingClientRect();
      for (let y = R.top + 30; y < R.bottom - 20; y += 23) for (let x = R.left + 20; x < R.right - 20; x += 29){
        const t = document.elementFromPoint(x, y); if (t === CV || t === CVI || t === WIRES || (t && t.id === 'cv-empty')) return [x, y]; }
      return null""")
    assert p, 'canvas sem espaco vazio'
    return p


def graph(c):
    """o GRAFO, sem ordem de chave nem campo que o servidor acrescenta: nos (id, de onde le, camadas) + atomo/entrada B/mascara"""
    return c.js("""const B = k => (lastBindings[k] || {});
      return JSON.stringify(lastOverlays.map(o => { const k = chKey(o); return [o.id, o.file, (o.layers || []).map(L => L.from + (L.off ? '-' : '')),
        (B(k).shaders || []).map(x => [x.file, (x.ins || []).join(), x.off ? 1 : 0]), ((B(k).matte || {}).items || []).map(x => [x.file, (x.ins || []).join()])]; }).sort())""")


def wire_mid(c, port='a', margin=20):
    """meio de um fio de imagem (o 1o da lista) em coordenadas de tela + a assinatura dele (margin = longe das bordas da janela)"""
    return c.js("""const M = """ + str(margin) + """;for (const p of document.querySelectorAll('#cv-wires path.w:not(.cv)')){ if (!p._w) continue;
        const L = p.getTotalLength(), q0 = p.getPointAtLength(L / 2), z = cvZoom();   // leva a vista ate' o meio do fio
        CV.scrollLeft = q0.x * z - CV.clientWidth / 2; CV.scrollTop = q0.y * z - CV.clientHeight / 2; await new Promise(r => setTimeout(r, 60));
        const m = p.getScreenCTM();
        for (const f of [0.5, 0.4, 0.6, 0.3, 0.7]){ const q = p.getPointAtLength(L * f), x = q.x * m.a + m.e, y = q.y * m.d + m.f, t = document.elementFromPoint(x, y);
          if (x < M || y < M + 110 || x > innerWidth - M || y > innerHeight - M) continue;   // longe da borda (a roda abre centrada no ponto)
          if (t && t.classList && t.classList.contains('hit')) return [x, y, p._w.key, p._w.port]; } }
      return null""")


def mkb(c):
    return c.js("return mkBase(sel.key)")


FILHO = "Object.keys(lastBindings).find(k => tvNode(k) && boxEls[k] && boxEls[k].querySelector(':scope > .fil'))"


PERF = {}


# ---------------------------------------------------------------- /v6: os MESMOS gestos no canvas de jogo (migracao 1: arrastar + cabos)
FREE = """(() => { const r = document.getElementById('gcv').getBoundingClientRect(), g = document.getElementById('gcv');   // um VAZIO do canvas
  for (let fy = 0.85; fy > 0.15; fy -= 0.05) for (let fx = 0.1; fx < 0.9; fx += 0.05){ const x = r.left + r.width * fx, y = r.top + r.height * fy;
    const w = G6.world({ clientX: x, clientY: y }); if (w[0] < 150 || w[1] < 150) continue;   // dentro do mundo (o dash5 guarda tudo >= 0)
    if (document.elementFromPoint(x, y) === g && !G6.pick({ clientX: x, clientY: y }) && !G6.wireNear(w, '', 60)) return [x, y]; } return null })()"""


def v6_open(c):
    """abre o painel com a cena fixa (rodada 5: o MAPA é a única vista; espera ele montar a cena fixa)"""
    c.send('Page.navigate', url=f'http://127.0.0.1:{PORT}/v6')
    for _ in range(80):
        time.sleep(0.15)
        try:
            if c.js("return !!(MAPAV.on && lastShaderList.length && Object.keys(lastMeta).length && document.getElementById('mapa'))"):
                break
        except RuntimeError:
            pass
    fixture(c)
    for _ in range(40):
        if c.js("const D = MAPAV.dados(); return !!(D.G && D.G.nos && Object.keys(D.G.nos).length >= rowsVisible().length)"):
            break
        time.sleep(0.1)
    assert c.js("const D = MAPAV.dados(); return !!(D.G && D.G.nos && Object.keys(D.G.nos).length >= rowsVisible().length)"), 'o mapa nao montou a cena fixa'


def v6(f):
    """teste do /v6: abre, roda, e SEMPRE volta pro /v5 (o resto da suite e' do v5). Depois de cada teste: sem erro de JS e
    (fase 3) o estado VIVO passa nas INVARIANTES (dash_data.invariants / invariants do dash5) — nenhum gesto deixa a mesa torta."""
    def run(c):
        v6_open(c)
        try:
            f(c)
            err = errors(c)
            if err:
                raise AssertionError('erro de JS no /v6: ' + err[0])
            time.sleep(0.3)
            inv = c.js("return typeof invariants === 'function' ? invariants(invState()) : []")
            if inv:
                raise AssertionError(f'o gesto deixou o estado TORTO (invariantes): {inv[:6]}')
            import dash_server as _ds   # (fase 3) e o SERVIDOR conferiu depois de CADA mudanca (PRISMA_CHECK=1): nenhuma torta no meio
            hits, _ds._inv['hits'][:] = list(_ds._inv['hits']), []
            if hits:
                raise AssertionError(f'mudanca no servidor deixou o estado TORTO (invariantes, {len(hits)}x): {hits[:3]}')
        finally:
            c.mods = 0
    run.__name__, run.__doc__ = f.__name__, f.__doc__
    return gesto(run)


def scr(c, js):   # um ponto do mundo (expressao JS que da' [x, y]) na tela
    return c.js(f"const p = ({js}); return G6.scr(p[0], p[1])")


def wire_pt(c, cond):
    """um ponto de um fio (cond = expressao JS sobre w) que esta' EXPOSTO: o jogo acha o fio ali e nada do HTML cobre"""
    return c.js(f"""const w = G6.scene.wires.find(w => {cond}); if (!w) return null;
      const A = [w.a.x + w.ap[0], w.a.y + w.ap[1]], B = [w.b.x + w.bp[0], w.b.y + w.bp[1]], t = cableCfg().t, sag = t * (150 + Math.hypot(B[0] - A[0], B[1] - A[1])) * 0.8, C = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 + sag];
      for (let u = 0.15; u < 0.9; u += 0.025){{ const a = (1 - u) * (1 - u), b = 2 * (1 - u) * u, q = u * u, p = G6.scr(a * A[0] + b * C[0] + q * B[0], a * A[1] + b * C[1] + q * B[1]);
        const k = G6.pick({{ clientX: p[0], clientY: p[1] }}); if (k && k.kind === 'wire' && k.w === w && document.elementFromPoint(p[0], p[1]) === document.getElementById('gcv')) return p; }} return null""")


NK = lambda f: f"G6.scene.nodes.find(n => n.an && /{f}/.test(n.an.file))"   # o no' do atomo f (Contornar | Matiz)
SRC = "G6.scene.wires.find(w => (w.par || w.b).an && /Contornar/.test((w.par || w.b).an.file)).a"   # a fonte que alimenta a corrente


# ---------------------------------------------------------------- rodada 5 (2026-12-23): o MAPA é a única vista (o G6 saiu). Os
# ajudantes leem os DADOS da mesa e o DOM do mapa (Shadow DOM: MAPAV.sh). Caixa = `.bx[data-id=<rótulo>]` (A1, B2…), linha de controle =
# `[data-k="<rótulo>|<ci>"]`, extra da lente = `.le [data-x]`, bloco do Q = `[data-q]`; MAPAV.dados() = {T, G, L, foco, painel},
# MAPAV.estado() = o que o teclado vê; MAPAV.focaEm(rótulo, ci), MAPAV.act(ação). Mais: _mapa_monta / _mapa_aj (lá embaixo).
KX = lambda f: f"Object.keys(lastBindings).find(k => atomNode(k) && rowOf(k) && /{f}/.test((stackOf(k)[0] || {{}}).file || ''))"   # a CHAVE do nó do átomo f
RX = lambda f: (f"(d => Object.keys(d.G.nos).find(r => d.T.un[r].kind === 'atom' && /{f}/.test((stackOf(d.T.un[r].key)[d.T.un[r].j] || {{}}).file || '')))"
                "(MAPAV.dados())")   # o RÓTULO da caixa do átomo f no mapa
RK = lambda key: f"(d => Object.keys(d.G.nos).find(r => d.T.un[r].key === ({key})))(MAPAV.dados())"   # o rótulo da (1a) caixa da chave
SRCK = f"chKey(lastOverlays.find(o => '@' + o.id === rowOf({KX('Contornar')}).file))"   # a chave da FONTE que alimenta a corrente
OUTK = lambda src=SRCK: f"chKey(outRows().find(o => (o.layers || []).some(L => nodeKeyOfRef(L.from) === ({src}))))"   # a saída que lê src


def mx(c, sel, i=0):
    """o meio de um elemento do MAPA (Shadow DOM), rolado pra vista; None se não achou"""
    return c.js(f"const e = MAPAV.sh.querySelectorAll({json.dumps(sel)})[{i}]; if (!e) return null; e.scrollIntoView({{block: 'nearest', inline: 'nearest'}});"
                " const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")


def caixa(c, r):   # o meio do TÍTULO da caixa r (rótulo): clique escolhe, 2 cliques abrem a lente
    p = mx(c, f'.bx[data-id="{r}"] h3')
    assert p, f'não achei a caixa {r} no mapa'
    return p


def foca(c, r, ci=0, painel=None):
    """o foco na caixa r (rótulo, ou expressão JS entre parênteses), controle ci; painel = 'lente' | 'qm' abre o painel"""
    rr = r if r.startswith('(') else json.dumps(r)
    c.js(f"MAPAV.focaEm({rr}, {ci}); return 1")
    time.sleep(0.25)
    if painel and c.js("return MAPAV.estado().painel") != painel:
        c.js(f"MAPAV.act({json.dumps(painel)}); return 1")
        time.sleep(0.3)
    return c.js("return MAPAV.estado()")


def linha(c, r, ci):   # o meio da LINHA do controle ci da caixa r (na caixa ou na lente aberta)
    p = mx(c, f'.painel [data-k="{r}|{ci}"]') or mx(c, f'[data-k="{r}|{ci}"]')
    assert p, f'não achei a linha {r}|{ci} no mapa'
    return p


def ci_de(c, r, nome):   # o índice do controle pelo NOME (o que a linha mostra: "limiar", "opac."…) na caixa r
    rr = r if r.startswith('(') else json.dumps(r)
    return c.js(f"const d = MAPAV.dados(), n = d.G.nos[{rr}]; if (!n) return null; const L = [...(n.cs || []), ...(n.en || []).map(e => e.c)];"
                f" const i = L.findIndex(k => k.n === {json.dumps(nome)} || (k._o || {{}}).kn === {json.dumps(nome)}); return i < 0 ? null : i")


@v6
def t_v6_jogo(c):
    """/v6 (o canvas dos modulos como jogo): a MESMA cena, sem DOM de nos; roda = zoom na camera (sem layout); clique escolhe"""
    r = c.js("return { nos: G6.scene.nodes.length, cabos: G6.scene.wires.length, dom: document.querySelectorAll('#cv-in .bx').length }")
    assert r['cabos'] > 0 and r['dom'] == 0, f'cena do jogo: {r}'
    c.js("G6.fit(true); G6.zoom(0.3); return 1")
    z0 = c.js("return G6.cam.z")
    x, y = c.js("""const r = document.getElementById('gcv').getBoundingClientRect();   // um ponto onde o JOGO esta' embaixo (sem inspetor/programa por cima)
      for (let fy = 0.5; fy < 0.95; fy += 0.1) for (let fx = 0.2; fx < 0.9; fx += 0.1){ const x = r.left + r.width * fx, y = r.top + r.height * fy;
        if (document.elementFromPoint(x, y) === document.getElementById('gcv')) return [x, y]; } return [r.left + 60, r.bottom - 60]""")
    for _ in range(4):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=-120)
        time.sleep(0.03)
    time.sleep(0.5)
    z1 = c.js("return G6.cam.z")
    assert z1 > z0 * 1.5, f'a roda nao aproximou: {z0} -> {z1}'
    k = c.js("const n = G6.scene.nodes[0]; G6.zoom(1); G6.cam.x = n.x - 40; G6.cam.y = n.y - 40; return n.key")
    time.sleep(0.2)
    x0, y0 = c.js("const r = document.getElementById('gcv').getBoundingClientRect(); return [r.left + 80, r.top + 80]")
    c.click(x0, y0)
    time.sleep(0.3)
    assert c.js("return mkBase(sel.key)") == k, 'clique nao escolheu o no'
    assert c.js("return G6.stats && G6.stats.fps > 0"), 'o laco nao esta desenhando'


@v6
def t6_mover(c):
    """/v6: arrastar o no' por qualquer parte move ele (grade de 12), os cabos vao junto, e grava (o stream nao desfaz)"""
    k, x0, y0 = c.js(f"const n = {NK('Matiz')}; return [n.key, n.x, n.y]")
    a = scr(c, f"[{x0} + 120, {y0} + 60]")
    c.drag([a, (a[0] + 90, a[1] + 50), (a[0] + 150, a[1] + 75)])
    time.sleep(0.6)
    r = c.js(f"const o = rowOf({json.dumps(k)}), n = G6.scene.by[{json.dumps(k)}]; return [o.xy, [n.x, n.y]]")
    z = c.js("return G6.cam.z")
    assert abs(r[0][0] - (x0 + 150 / z)) <= 12 and abs(r[0][1] - (y0 + 75 / z)) <= 12, f'nao andou como o mouse: {r} (de {x0},{y0}, z {z})'
    assert r[1] == r[0], f'o desenho nao seguiu os dados: {r}'
    assert c.js(f"return mkBase(sel.key)") != k, 'arrastar nao deveria escolher'


@v6
def t6_puxar_ponta_e_ligar(c):
    """/v6: puxar a ENTRADA ligada solta a ponta (no vazio = fio tirado); da SAIDA com Shift sai um cabo NOVO que liga numa entrada"""
    mid = c.js(f"return rowOf({NK('Matiz')}.key).id")
    a = scr(c, f"G6.inAt({NK('Matiz')}, 'a', 0)")
    e = c.js(f"return {FREE}")
    c.drag([a, ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2), e])
    time.sleep(0.5)
    assert c.js(f"return !nodeKeyOfRef(rowById({json.dumps(mid)}).file)"), 'soltar a ponta no vazio nao tirou o fio'
    assert c.js("return !document.querySelector('.nmenu, .wheel')"), 'fio PEGO solto no vazio abriu o menu (devia so tirar)'
    o = scr(c, f"G6.outAt({SRC})")
    b = scr(c, f"G6.inAt(G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)), 'a', 0)")
    c.mods = 8   # (12-06, 3a) OUT com cabo: Shift = cabo NOVO
    c.drag([o, ((o[0] + b[0]) / 2, (o[1] + b[1]) / 2 + 40), b])
    c.mods = 0
    time.sleep(0.5)
    r = c.js(f"return nodeKeyOfRef(rowById({json.dumps(mid)}).file) === {SRC}.key")
    assert r, 'o cabo novo da fonte nao ligou na entrada A do Matiz'


@v6
def t6_clique_pega_cabo(c):
    """/v6 (VCV): clique numa saida com cabo PEGA o ultimo cabo (fica grudado); clicar no vazio = tira; Esc no meio = volta
    (2026-12-06, 3a: sem tecla = pega; Shift/Ctrl = cabo NOVO — t6_out_pega_cabo)"""
    o = scr(c, f"G6.outAt({NK('Matiz')})")
    n0 = c.js("return outRows().filter(o => (o.layers || []).length).length")
    c.click(*o)
    time.sleep(0.3)
    assert c.js("return !!(cable && cable.sticky)"), 'o clique nao deixou o cabo grudado'
    c.key('Escape')
    time.sleep(0.3)
    assert not c.js("return !!cable") and c.js("return outRows().filter(o => (o.layers || []).length).length") == n0, 'Esc nao voltou o cabo'
    c.click(*o)
    time.sleep(0.3)
    e = scr(c, f"[{NK('Matiz')}.x + 120, {NK('Matiz')}.y + 640]")
    c.click(*e)
    time.sleep(0.5)
    assert c.js("return outRows().filter(o => (o.layers || []).length).length") == n0 - 1, 'clicar no vazio nao tirou o cabo pego'


@v6
def t6_out_pega_cabo(c):
    """/v6 (2026-12-06, 3a, pedido: "puxar um cabo que ja' sai de um OUT pega esse cabo; cabo novo = com Shift ou Ctrl"): ARRASTAR do OUT
    com cabo = pega a PONTA desse cabo (a do OUT, como no VCV) e leva pra OUTRO OUT; Shift ou Ctrl = cabo NOVO (o antigo fica);
    Ctrl+clique = cabo novo na mao"""
    sk = json.dumps(c.js(f"return {SRC}.key"))   # (congelada: pegar o cabo muda quem alimenta o Contornar)
    S = f"G6.scene.by[{sk}]"
    nw = lambda: c.js(f"return G6.scene.wires.filter(w => w.a.key === {sk}).length")
    nm = lambda: c.js(f"return G6.scene.wires.filter(w => w.a.key === {NK('Matiz')}.key).length")
    w0, m0 = nw(), nm()
    assert w0 >= 1, 'a fonte do teste devia ja ter cabo'
    o = scr(c, f"G6.outAt({S})")
    b = scr(c, f"G6.outAt({NK('Matiz')})")
    c.drag([o, ((o[0] + b[0]) / 2, (o[1] + b[1]) / 2 + 40), b])
    time.sleep(0.6)
    assert (nw(), nm()) == (w0 - 1, m0 + 1), f'arrastar do OUT com cabo PEGA o cabo e leva a ponta pro outro OUT: {(w0, m0)} -> {(nw(), nm())}'
    c.js("undo(); return 1"); time.sleep(0.6)
    assert (nw(), nm()) == (w0, m0), 'Ctrl+Z desfaz'
    for mods, port in ((8, 'a'), (2, 'm')):
        o = scr(c, f"G6.outAt({S})")
        b = scr(c, f"G6.inAt({NK('Matiz')}, '{port}', 0)")
        n0 = nw()
        c.mods = mods
        c.drag([o, ((o[0] + b[0]) / 2, (o[1] + b[1]) / 2 + 40), b])
        c.mods = 0
        time.sleep(0.6)
        assert nw() == n0 + 1, f'{"Shift" if mods == 8 else "Ctrl"}+arrastar do OUT = cabo NOVO (o antigo fica): {n0} -> {nw()}'
    o2 = scr(c, f"G6.outAt({NK('Matiz')})")
    n1 = c.js(f"return G6.scene.wires.filter(w => w.a.key === {NK('Matiz')}.key).length")
    c.mods = 2
    c.click(*o2)
    c.mods = 0
    time.sleep(0.3)
    assert c.js("return !!(cable && cable.sticky && !cable.pickedOut)"), 'Ctrl+clique no OUT devia deixar um cabo NOVO na mao'
    c.key('Escape')
    time.sleep(0.3)
    assert c.js(f"return G6.scene.wires.filter(w => w.a.key === {NK('Matiz')}.key).length") == n1, 'Esc no cabo novo mexeu nos cabos que ja existiam'


@v6
def t6_in_ate_o_out(c):
    """/v6 (2026-12-17, bug: "se eu arrasto um cabo de um IN para um OUT, além de não conectar ele desconecta o IN do módulo destino"): o cabo
    pego de um IN e solto num OUT = esse OUT entra NO IN de onde ele saiu, e o modulo do OUT nao ganha cabo; no mesmo OUT = nada muda"""
    c.js("const S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), r = '@' + ensureRowId(S), x = S.xy[0], y = S.xy[1] + 900, f = lastShaderList.find(f => /Lente/.test(f));"
         "const A = looseNode([x, y], prepItems([{ file: f }]), r), B = looseNode([x + 700, y], prepItems([{ file: f }]), r), M = newMix('mix', r, [x + 1400, y]); window.IDS = [S.id, A.id, B.id]; return 1")
    time.sleep(0.8)
    c.js("window.ND = i => G6.scene.nodes.find(n => (rowOf(n.key) || {}).id === IDS[i]); window.MX = () => G6.scene.nodes.find(n => n.kind !== 'src' && (rowOf(n.key) || {}).kind === 'mix' && n.y >= ND(1).y - 50);"
         "window.LIDOS = () => JSON.stringify(lastOverlays.map(o => [o.id, inputsOf(o).map(w => [w.port, w.i ?? null, w.ref])])); return 1")
    c.js("const a = ND(1), m = MX(); G6.frameBox(a.x - 60, a.y - 60, m.x + m.w + 60, a.y + a.h + 200); return 1")
    time.sleep(1.0)
    le = lambda: {k: v for k, v in json.loads(c.js("return LIDOS()"))}
    S, A, B = c.js("return IDS")
    out = lambda i: scr(c, f"G6.outAt(ND({i}))")
    def puxa(a, b, clique):
        if clique:
            c.click(*a); time.sleep(0.25); c.click(*b)
        else:
            c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 60), b])
        time.sleep(0.6)
    mid = c.js("return rowOf(MX().key).id")
    for clique in (False, True):
        ini = le()
        puxa(scr(c, "G6.inAt(ND(2), 'a', 0)"), out(1), clique)   # IN do B -> OUT do A
        r = le()
        assert r[B] == [['a', None, '@' + A]], f'o IN devia ler o OUT onde o cabo foi solto (clique={clique}): {r[B]}'
        assert r[A] == ini[A], f'o modulo do OUT nao podia mudar de entrada: {ini[A]} -> {r[A]}'
        assert c.js("return stackOf(ND(2).key).length") == 1, 'o efeito do modulo sumiu na troca'
        puxa(scr(c, "G6.inAt(ND(2), 'a', 0)"), out(1), clique)   # o MESMO OUT: nada muda
        assert le() == r, 'solto no mesmo OUT mudou a mesa'
        c.js("undo(); return 1"); time.sleep(0.6)
        assert le() == ini, f'um Ctrl+Z devia voltar tudo: {ini} -> {le()}'
        i = ini[mid][0][1]
        puxa(scr(c, f"G6.inAt(MX(), 'L', {i})"), out(2), clique)   # jack do MIXER -> OUT do B
        r = le()
        assert r[mid] == [['L', i, '@' + B]] and r[B] == ini[B], f'jack do mixer: {ini[mid]} -> {r[mid]}; B: {r[B]}'
        c.js("undo(); return 1"); time.sleep(0.6)
        assert le() == ini, 'Ctrl+Z do mixer'
    c.mods = 8   # cabo NOVO (Shift no OUT) solto noutro OUT: nao entra no IN daquele modulo
    ini = le(); puxa(out(1), out(2), False); c.mods = 0
    assert le() == ini, f'OUT -> OUT mudou a mesa: {ini} -> {le()}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    assert not errors(c), errors(c)


@v6
def t6_fio_escolhe_delete(c):
    """/v6: clique no cabo ESCOLHE ele (por cima, grosso); Delete tira so' ele; clicar no vazio solta a escolha"""
    p = wire_pt(c, "w.a.kind === 'src' && w.b.kind === 'out'")
    assert p, 'sem trecho exposto do fio fonte -> saida'
    c.click(*p)
    time.sleep(0.3)
    assert c.js("return !!selWire && selWire.t === 'L'"), f'clique no cabo nao escolheu: {c.js("return selWire")}'
    n0 = c.js("return lastOverlays.length")
    c.key('Delete')
    time.sleep(0.4)
    assert c.js("return !selWire") and c.js("return lastOverlays.length") == n0, 'Delete no fio apagou um no ou o fio ficou escolhido'
    assert c.js("return !G6.scene.wires.some(w => w.a.kind === 'src' && w.b.kind === 'out')"), 'o fio nao saiu'


@v6
def t6_cabo_hover_devagar(c):
    """(2026-12-04) mouse num cabo: os OUTROS perdem o brilho DEVAGAR (nao de uma vez) e o do mouse GANHA brilho; saindo, tudo volta"""
    lv0 = c.js("const l = [tema.leve, tema.auto]; tema.leve = 0; tema.auto = 0; return l")   # leve = na hora (o teste e' do devagar)
    try:
        p = wire_pt(c, "w.a.kind === 'src' && w.b.kind === 'out'")
        assert p, 'sem trecho exposto do fio fonte -> saida'
        me, outros = c.js("const w = G6.scene.wires.find(w => w.a.kind === 'src' && w.b.kind === 'out');"
                          "return [w.sig, G6.scene.wires.filter(o => o !== w && !o.off).map(o => o.sig)]")
        assert outros, 'precisa de outro cabo na cena'
        lv = lambda: c.js(f"return [{json.dumps(me)}, ...{json.dumps(outros)}].map(s => G6.cabLv(s))")
        c.mouse('mouseMoved', *p)
        time.sleep(0.1)
        r = lv()
        assert c.js("return !!hoverWire"), 'o mouse no cabo nao virou hover'
        assert all(0.05 < o[0] < 0.9 for o in r[1:]), f'os outros apagaram de uma vez (ou nem comecaram): {r[1:]}'
        time.sleep(1.2)
        r = lv()
        assert r[0][0] == 0 and r[0][1] > 0.97, f'o cabo do mouse nao ganhou brilho: {r[0]}'
        assert all(o[0] > 0.97 and o[1] == 0 for o in r[1:]), f'os outros nao terminaram de apagar: {r[1:]}'
        c.mouse('mouseMoved', 5, 5)   # sai do canvas (a barra de cima): o hover acaba
        time.sleep(1.0)
        r = lv()
        assert all(o[0] < 0.03 and o[1] < 0.03 for o in r), f'saindo, nao voltou tudo: {r}'
    finally:
        c.js(f"tema.leve = {lv0[0]}; tema.auto = {lv0[1]}; return 1")


@v6
def t6_retangulo_grupo(c):
    """/v6: retangulo no VAZIO pega varios; arrastar um = o grupo anda junto"""
    r = c.js(f"const a = {NK('Contornar')}, b = {NK('Matiz')}; return [a.key, b.key, a.x, a.y, b.x, b.y, b.x + b.w, b.y + b.h]")
    p0 = scr(c, f"[{r[2]} - 30, {r[3]} - 30]")
    p1 = scr(c, f"[{r[6]} + 20, {r[7]} + 20]")
    c.drag([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2), p1])
    time.sleep(0.3)
    ms = c.js("return [...msel]")
    assert r[0] in ms and r[1] in ms, f'o retangulo nao pegou os dois: {ms}'
    g = scr(c, f"[{r[4]} + 120, {r[5]} + 60]")
    c.drag([g, (g[0] + 60, g[1] + 60), (g[0] + 120, g[1] + 120)])
    time.sleep(0.5)
    a, b = c.js(f"return [rowOf({json.dumps(r[0])}).xy, rowOf({json.dumps(r[1])}).xy]")
    assert a[0] - r[2] == b[0] - r[4] and a[1] - r[3] == b[1] - r[5] and a[0] != r[2], f'o grupo nao andou junto: {a} {b} (de {r[2:6]})'


@v6
def t6_ctrl_duplica(c):
    """/v6: Ctrl+arrastar = copia SEM fios; o original fica no lugar"""
    k, x0, y0 = c.js(f"const n = {NK('Matiz')}; return [n.key, n.x, n.y]")
    n0 = c.js("return lastOverlays.length")
    a = scr(c, f"[{x0} + 120, {y0} + 60]")
    c.mods = 2
    c.drag([a, (a[0] + 60, a[1] + 150), (a[0] + 80, a[1] + 300)])
    c.mods = 0
    time.sleep(0.5)
    assert c.js("return lastOverlays.length") == n0 + 1, 'nao copiou'
    assert c.js(f"return rowOf({json.dumps(k)}).xy") == [x0, y0], 'o original saiu do lugar'
    cp = c.js("return lastOverlays[lastOverlays.length - 1]")
    assert c.js(f"return inputsOf(rowOf(chKey(lastOverlays[lastOverlays.length - 1]))).filter(w => nodeKeyOfRef(w.ref)).length") == 0, f'a copia veio com fio: {cp}'


@v6
def t6_cabo_de_controle(c):
    """/v6: do jack do CONTROLADOR ate' um knob = o knob passa a seguir ele (o cabo aparece)"""
    k = c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return n.key")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")   # o controlador nasce embaixo: tudo na vista
    time.sleep(0.3)
    cid, kn = c.js(f"const c = G6.scene.ctls[0], n = {NK('Matiz')}; return [c.id, n.knobs[0].n]")
    n0 = c.js(f"return mvUses({json.dumps(cid)}).length")
    a = scr(c, f"(c => [c.x + c.out[0], c.y + c.out[1]])(G6.scene.ctls[0])")
    b = scr(c, f"(n => [n.x + n.knobs[0].x, n.y + n.knobs[0].y])({NK('Matiz')})")
    c.drag([a, ((a[0] + b[0]) / 2, a[1] - 80), b])
    time.sleep(0.6)
    assert c.js(f"return mvUses({json.dumps(cid)}).length") == n0 + 1, 'o knob nao ligou no controlador'
    assert c.js(f"return G6.scene.cvs.filter(v => v.c.id === {json.dumps(cid)}).length") == n0 + 1, 'o cabo de controle nao aparece'


@v6
def t6_cabo_clique_clique(c):
    """/v6 (2026-11-26, "arrastar os cabos no note e' muito ruim"): CLIQUE PEGA, CLIQUE SOLTA em todo cabo. Imagem: o clique tremido do
    touchpad (anda 6 px) deixa o cabo na mao; clique na entrada liga. Controle: clique no jack do alterador = cabo na mao; a roda so' faz
    zoom (o knob embaixo nao gira); clique no knob liga; direito cancela; clique no CENTRO do knob ligado pega a ponta, no vazio tira;
    Shift+clique junta knobs e o clique no vazio liga os juntados"""
    c.js("warpOK = false; return 1")
    mid, sk = c.js(f"return [rowOf({NK('Matiz')}.key).id, {SRC}.key]")
    o = scr(c, f"G6.outAt({SRC})")
    c.mods = 8   # (12-06, 3a) OUT com cabo: Shift = cabo NOVO
    c.drag([o, (o[0] + 6, o[1] + 2)])
    c.mods = 0
    time.sleep(0.3)
    assert c.js("return !!(cable && cable.sticky)"), 'o clique tremido (6 px) na saida nao deixou o cabo na mao'
    b = scr(c, f"G6.inAt({NK('Matiz')}, 'a', 0)")
    c.click(*b)
    time.sleep(0.5)
    assert c.js(f"return !cable && nodeKeyOfRef(rowById({json.dumps(mid)}).file) === {json.dumps(sk)}"), 'o 2o clique na entrada A nao ligou o cabo da mao'

    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid = c.js("return G6.scene.ctls[0].id")
    uses = lambda: c.js(f"return mvUses({json.dumps(cid)}).length")
    n0 = uses()
    cout = "(c => [c.x + c.out[0], c.y + c.out[1]])(G6.scene.ctls[0])"
    c.click(*scr(c, cout))
    time.sleep(0.3)
    assert c.js("return !!(G6.hand() && G6.hand().sticky)"), 'clique no jack do alterador nao deixou o cabo na mao'
    K = NK('Matiz')
    v0, z0 = c.js(f"return [{CT(K, 'knob')}.get(), G6.cam.z]")
    x, y = scr(c, CTXY(K, 'knob'))
    for _ in range(3):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=-100)
        time.sleep(0.03)
    time.sleep(0.5)
    v1, z1 = c.js(f"return [{CT(K, 'knob')}.get(), G6.cam.z]")
    assert z1 > z0 * 1.2 and abs(v1 - v0) < 1e-6, f'com o cabo na mao a roda devia so dar zoom: z {z0} -> {z1}, knob {v0} -> {v1}'
    assert c.js("return !!(G6.hand() && G6.hand().sticky)"), 'o zoom soltou o cabo da mao'
    c.click(*scr(c, CJXY(K)))
    time.sleep(0.5)
    assert uses() == n0 + 1 and not c.js("return G6.hand()"), f'o clique no knob nao ligou: {uses()} (era {n0})'

    c.click(*scr(c, cout))
    time.sleep(0.3)
    c.click(*c.js(f"return {FREE}"), button='right')
    time.sleep(0.3)
    assert not c.js("return G6.hand()") and uses() == n0 + 1, 'o direito nao cancelou o cabo da mao'

    c.click(*scr(c, CJXY(K)))   # o CENTRO do knob ligado = o jack: pega a ponta
    time.sleep(0.3)
    h = c.js("return G6.hand()")
    assert h and h['sticky'] and h['from'], f'clique no centro do knob ligado nao pegou a ponta: {h}'
    c.click(*c.js(f"return {FREE}"))
    time.sleep(0.5)
    assert uses() == n0 and not c.js("return G6.hand()"), 'clique no vazio com a ponta na mao nao tirou a ligacao'

    c.click(*scr(c, cout))
    time.sleep(0.3)
    c.mods = 8
    c.click(*scr(c, CJXY(K)))
    c.mods = 0
    time.sleep(0.3)
    h = c.js("return G6.hand()")
    assert h and h['sticky'] and h['n'] == 1 and uses() == n0, f'Shift+clique devia juntar o knob e manter o cabo na mao: {h}'
    c.click(*c.js(f"return {FREE}"))
    time.sleep(0.5)
    assert uses() == n0 + 1 and not c.js("return G6.hand()"), 'o clique no vazio nao ligou o knob juntado'



BODY = lambda node: f"(n => [n.x + n.G.sx + n.G.sw / 2, n.y + n.G.sy + n.G.sh / 2])({node})"   # o meio da TELA do modulo (arrasta; nao e' controle)


@v6
def t6_fio_recebe_modulo(c):
    """/v6 (fase 0): modulo SOLTO arrastado ate' um fio entra no MEIO dele (o fio acende antes); modulo LIGADO passando por cima de um fio
    so' anda (nao religa nada); quem estava em cima abre espaco (nada se sobrepoe depois)"""
    src_id, out_key = c.js("""const w = G6.scene.wires.find(w => w.a.kind === 'src' && w.b.kind === 'out'); return [rowOf(w.a.key).id || ensureRowId(rowOf(w.a.key)), w.b.key]""")
    mid = c.js(f"return rowOf({NK('Matiz')}.key).id")
    up0 = c.js(f"return rowById({json.dumps(mid)}).file")
    p = wire_pt(c, "w.a.kind === 'src' && w.b.kind === 'out'")
    assert p, 'sem trecho exposto do fio fonte -> saida'
    a = scr(c, BODY(NK('Matiz')))   # LIGADO por cima do fio: so' anda
    c.drag([a, ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2), p])
    time.sleep(0.6)
    assert c.js(f"return rowById({json.dumps(mid)}).file") == up0, 'modulo LIGADO solto num fio religou (devia so andar)'
    c.js(f"G6.fit(true); return 1")
    time.sleep(0.3)
    lid = c.js("""const f = 'presets/atomos/Matiz.frag', w = G6.world({ clientX: 40, clientY: 40 });
      const ov = looseNode([Math.max(160, w[0]), Math.max(160, w[1])], prepItems([{ file: f }])); G6.dirty(); return ov.id""")
    time.sleep(0.6)
    assert c.js(f"const k = chKey(rowById({json.dumps(lid)})); return !!G6.scene.by[k]"), 'o modulo solto nao apareceu'
    p = wire_pt(c, "w.a.kind === 'src' && w.b.kind === 'out'")
    a = scr(c, BODY(f"G6.scene.by[chKey(rowById({json.dumps(lid)}))]"))
    hot = c.drag([a, ((a[0] + p[0]) / 2, (a[1] + p[1]) / 2), p, (p[0] + 1, p[1])], check=lambda i: c.js("return G6.hotWire()"))
    time.sleep(0.6)
    assert hot[-1], f'o fio nao acendeu com o modulo solto em cima: {hot}'
    r = c.js(f"""const o = rowById({json.dumps(lid)}), out = rowOf({json.dumps(out_key)}); return [o.file, (out.layers || []).map(L => L.from)]""")
    assert r[0] == '@' + src_id and '@' + lid in r[1], f'o modulo solto nao entrou no meio do fio fonte -> saida: {r}'
    over = c.js("""const R = G6.scene.nodes.map(n => [n.x, n.y, n.w, n.h]); let k = 0;
      for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++){ const a = R[i], b = R[j]; if (a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1]) k++; } return k""")
    assert over == 0, f'{over} modulos se sobrepondo depois de entrar no fio (os vizinhos nao abriram espaco)'


@v6
def t6_sacudir_solta(c):
    """/v6 (fase 0): SACUDIR um modulo arrastando = ele sai da corrente (quem lia ele passa a ler o que ele lia) e fica sem entrada;
    arrastar normal (sem sacudir) nao solta"""
    mid, cid = c.js(f"return [rowOf({NK('Matiz')}.key).id, rowOf({NK('Contornar')}.key).id]")
    out_key = c.js(f"return G6.scene.wires.find(w => w.b.kind === 'out' && w.a.key === {NK('Matiz')}.key).b.key")
    a = scr(c, BODY(NK('Matiz')))
    c.drag([a, (a[0] + 40, a[1] + 120)])   # arrastar sem sacudir: continua ligado
    time.sleep(0.5)
    assert c.js(f"return nodeKeyOfRef(rowById({json.dumps(mid)}).file) === chKey(rowById({json.dumps(cid)}))"), 'arrastar normal soltou o modulo'
    a = scr(c, BODY(NK('Matiz')))
    pts = [a] + [(a[0] + (60 if i % 2 == 0 else -10), a[1]) for i in range(6)] + [(a[0] + 20, a[1] + 160)]
    c.drag(pts)
    time.sleep(0.6)
    r = c.js(f"""const o = rowById({json.dumps(mid)}), out = rowOf({json.dumps(out_key)}); return [nodeKeyOfRef(o.file), (out.layers || []).map(L => L.from)]""")
    assert r[0] is None and '@' + cid in r[1], f'sacudir nao soltou da corrente / a corrente nao fechou: {r}'


@v6
def t6_touchpad_rola(c):
    """/v6 (fase 0): no TOUCHPAD dois dedos ROLAM a vista (o zoom fica); a PINCA (wheel + Ctrl, como o Chromium manda) da' zoom"""
    x, y = c.js(f"return {FREE}")
    x0, y0, z0 = c.js("return [G6.cam.x, G6.cam.y, G6.cam.z]")
    for _ in range(6):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=6, deltaY=9.5)
        time.sleep(0.02)
    time.sleep(0.4)
    x1, y1, z1 = c.js("return [G6.cam.x, G6.cam.y, G6.cam.z]")
    assert z1 == z0 and x1 > x0 and y1 > y0, f'dois dedos deviam rolar sem zoom: ({x0},{y0},{z0}) -> ({x1},{y1},{z1})'
    for _ in range(6):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=-8, modifiers=2)
        time.sleep(0.02)
    time.sleep(0.5)
    z2 = c.js("return G6.cam.z")
    assert z2 > z1 * 1.2, f'a pinca nao deu zoom: {z1} -> {z2}'



@v6
def t6_teclas_e_desfazer(c):
    """/v6 (os testes do canvas HTML portados): clique no VAZIO tira a escolha (Delete depois nao apaga nada); Delete apaga o escolhido e
    Ctrl+Z volta; Ctrl+D duplica sem fios (a copia fica escolhida); Ctrl+A escolhe todos e Esc tira"""
    k = c.js(f"return {NK('Matiz')}.key")
    c.click(*scr(c, BODY(NK('Matiz'))))
    time.sleep(0.4)
    assert c.js("return mkBase(sel.key)") == k, 'o clique nao escolheu o modulo'
    c.click(*c.js(f"return {FREE}"))
    time.sleep(0.3)
    assert not c.js("return sel.key"), 'clique no vazio nao tirou a escolha'
    g0 = graph(c)
    c.key('Delete')
    time.sleep(0.3)
    assert graph(c) == g0, 'Delete apagou algo sem nada escolhido'
    n0 = c.js("return lastOverlays.length")
    c.click(*scr(c, BODY(NK('Matiz'))))
    time.sleep(0.4)
    c.key('Delete')
    time.sleep(0.4)
    assert c.js("return lastOverlays.length") == n0 - 1, 'Delete nao apagou o modulo escolhido'
    c.key('z', 2)
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0, 'Ctrl+Z nao trouxe de volta'
    c.js("G6.dirty(); return 1")
    time.sleep(0.4)
    c.click(*scr(c, BODY(NK('Matiz'))))
    time.sleep(0.4)
    k = c.js("return mkBase(sel.key)")
    c.key('d', 2)
    time.sleep(0.5)
    nk = c.js("return sel.key")
    assert c.js("return lastOverlays.length") == n0 + 1 and nk and nk != k, f'Ctrl+D nao duplicou / a copia nao ficou escolhida: {nk}'
    assert c.js(f"return rowOf({json.dumps(nk)}).file").startswith('@-'), 'a copia veio com fio'
    c.click(*c.js(f"return {FREE}"))
    c.key('a', 2)
    time.sleep(0.3)
    assert c.js("return msel.size") >= c.js("return G6.scene.nodes.length"), 'Ctrl+A nao escolheu todos'
    c.key('Escape')
    time.sleep(0.2)
    assert c.js("return msel.size") == 0, 'Esc nao tirou a escolha'


@v6
def t6_desempenho(c):
    """/v6: o quadro do jogo com a cena fixa fica leve (a media do laco, medida pelo proprio G6)"""
    time.sleep(1.2)
    st = c.js("return G6.stats")
    print('      desempenho:', json.dumps(st))
    assert st and st['fps'] > 0 and st['ms'] < 16, f'quadro pesado: {st}'



SRCN = "G6.scene.nodes.find(n => n.kind === 'src' && rowOf(n.key) && rowOf(n.key).id === SID)"


@v6
def t6_uma_fonte_um_arquivo(c):
    """/v6 (2026-12-16, pedido: "no source da' pra selecionar mais de um video, nao quero isso: sempre um unico video"): a fonte tem UMA tecla
    embaixo da tela (trocar a fonte), sem bandeja nem ▶▶; trocar SUBSTITUI (nada fica guardado na camada) e a corrente que le ela fica;
    uma cena de antes, com bandeja, abre so' com a fonte que toca"""
    key, its, sid = c.js("""const n = G6.scene.nodes.find(n => n.kind === 'src'); return [n.key, srcItems().map(x => x[0]), ensureRowId(rowOf(n.key))]""")
    other = next((f for f in its if f != key), 'default/_teste_outra.png')   # (o ambiente pode ter 1 midia so')
    c.js(f"window.SID = {json.dumps(sid)}; const o = rowOf({json.dumps(key)}); o.tray = [o.file, {json.dumps(other)}]; sendOverlays(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    kinds = c.js(f"return {SRCN}.ctrls.map(c => c.kind)")
    assert kinds.count('addc') == 1 and not {'cart', 'adv'} & set(kinds), f'a fonte devia ter so\' a tecla de trocar: {kinds}'
    readers = c.js(f"return G6.scene.wires.filter(w => w.a.key === {SRCN}.key).length")
    c.js(f"srcGo({SRCN}.key, {json.dumps(other)}, true); return 1")
    time.sleep(0.6)
    assert c.js("return rowById(SID).file") == other, 'trocar a fonte nao trocou o arquivo'
    assert c.js(f"return G6.scene.wires.filter(w => w.a.key === {SRCN}.key).length") == readers, 'trocar a fonte mexeu na corrente'
    h_, w_ = c.js(f"const q = {SRCN}.ctrls.find(c => c.kind === 'addc'); return [q.bh, q.bw]")
    assert h_ >= 24 and w_ >= 120, f'a tecla de trocar e\' pequena demais pro touchpad: {w_}x{h_}'



@v6
def t6_mais_fontes_no_mixer(c):
    """/v6 (12-17, pedido: "uma fonte e' um arquivo so'; se eu quiser mais fontes, ligo uma por uma num mixer"): cabo puxado de um jack VAZIO do
    mixer e solto no vazio = a lista ja' nas FONTES, e a escolhida entra naquele jack (1 Ctrl+Z desfaz tudo); fonte da roda solta EM CIMA do
    mixer entra no 1o jack livre; mixer cheio nao recebe; a SAIDA segue com UMA entrada"""
    mid = c.js("const yb = Math.max(...G6.scene.nodes.map(n => n.y + n.h)); const m = newMix('mix', null, [900, yb + 260], 2); G6.frameBox(300, yb + 160, 1400, yb + 800); return m.id")
    time.sleep(1.0)
    M = f"G6.scene.nodes.find(n => rowOf(n.key) && rowOf(n.key).id === {json.dumps(mid)})"
    nl = lambda: c.js(f"return (rowById({json.dumps(mid)}).layers || []).map(L => [L.slot, (rowOf(nodeKeyOfRef(L.from)) || {{}}).kind || (isTapKey((rowOf(nodeKeyOfRef(L.from)) || {{}}).file) ? 'no' : 'fonte')])")
    a = c.js(f"""const n = {M}; for (let y = n.y; y < n.y + n.h; y += 4) for (let x = n.x - 12; x < n.x + 60; x += 4){{ const s = G6.scr(x, y), k = G6.pick({{ clientX: s[0], clientY: s[1] }});
      if (k && k.kind === 'in' && k.port === 'L' && k.idx === 901) return s; }} return null""")
    assert a, 'nao achei o 2o jack do mixer'
    e = [a[0] - 190, a[1] + 60]
    n0 = c.js("return lastOverlays.length")
    c.drag([a, [(a[0] + e[0]) / 2, a[1] + 50], e])
    time.sleep(0.5)
    r = c.js("const w = document.querySelector('.wheel'); return w ? [w.querySelector('.wh-mid').textContent, w.querySelector('.wh-s.on span').textContent, [...w.querySelectorAll('.wh-s span')].map(x => x.textContent)] : null")
    assert r and r[0].startswith('entra em') and r[1] == 'Fontes' and 'saída' not in r[2], f'a lista devia abrir nas Fontes: {r}'
    press_item(c)
    time.sleep(0.7)
    assert nl() == [[1, 'fonte']] and c.js("return lastOverlays.length") == n0 + 1, f'a fonte nao entrou no jack de onde o cabo saiu: {nl()}'
    c.key('z', 2)
    time.sleep(0.6)
    assert nl() == [] and c.js("return lastOverlays.length") == n0, 'um Ctrl+Z devia desfazer a fonte E o cabo'
    # da roda, solta EM CIMA do mixer (a zona vem do jogo; o arrasto e' o mesmo startDrag da biblioteca)
    for k in (1, 2):
        c.js("window.SF = srcItems()[0][0]; openWheel({ clientX: innerWidth / 2, clientY: 120 }); [...document.querySelectorAll('.wheel .wh-s')][0].click(); return 1")
        time.sleep(0.3)
        x, y = c.js("const r = document.querySelector('.wh-list .nm-it').getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]")
        to = c.js(f"const n = {M}; return G6.scr(n.x + n.w / 2, n.y + n.h / 2)")
        c.drag([[x, y], to])
        time.sleep(0.7)
        assert len(nl()) == k and all(q[1] == 'fonte' for q in nl()), f'fonte solta no mixer nao entrou no jack livre: {nl()}'
    assert c.js(f"return G6.zones({{ kind: 'src' }}).filter(z => z.type === 'mixin' && rowOf(z.key).id === {json.dumps(mid)}).length") == 0, 'mixer cheio ainda chama fonte'
    ov = c.js(f"const R = lastOverlays.filter(o => o.xy && (o.id === {json.dumps(mid)} || rowById({json.dumps(mid)}).layers.some(L => L.from === '@' + o.id))).map(rectOfNode); let k = 0; "
              "for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++){ const a = R[i], b = R[j]; if (a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1]) k++; } return k")
    assert ov == 0, 'as fontes novas nasceram umas em cima das outras'
    c.js(f"const o = outRows()[0]; plug('@{mid}', {{ key: chKey(o), port: 'L', idx: 0 }}); return 1")
    assert c.js("return Math.max(...outRows().map(o => (o.layers || []).length))") == 1, 'a saida devia seguir com UMA entrada'


@v6
def t6_ao_vivo_na_borda(c):
    """/v6 (2026-12-16, pedido: "diminua o delay"): mexer num knob manda o 1o valor NA HORA (antes esperava 40 ms), depois no maximo um pedido a
    cada ~25 ms, e o ULTIMO valor sempre chega"""
    r = c.js("""const of = window.fetch, t = [], vs = []; window.fetch = (u, o) => { if (u === '/mesa'){ t.push(performance.now()); vs.push(o.body); }
        return Promise.resolve(new Response('{}', { status: 200 })); };
      const k = Object.keys(lastBindings).find(k => (lastBindings[k].shaders || []).length), it = lastBindings[k].shaders[0], fx0 = it.fx, t0 = performance.now();
      try { for (let i = 0; i <= 40; i++){ it.fx = { ...fx0, _t: i }; sendBindingsLive(); await new Promise(r => setTimeout(r, 5)); }
        const fim = performance.now(); await new Promise(r => setTimeout(r, 60)); it.fx = fx0;
        return { p: t[0] - t0, n: t.length, dur: fim - t0, gap: Math.min(...t.slice(1).map((x, i) => x - t[i])), ult: vs[vs.length - 1].includes('"_t":40') };
      } finally { window.fetch = of; it.fx = fx0; }""")
    assert r['p'] < 8, f"o 1o valor esperou {r['p']:.1f} ms pra sair"
    assert r['gap'] > 18 and r['n'] <= r['dur'] / 25 + 3, f'pedidos demais: {r}'
    assert r['ult'], f'o ultimo valor nao foi: {r}'


def _evt(c, pred):   # um ALVO de evento (G6.evTargets) na tela
    p = c.js(f"const t = G6.evTargets().find(t => {pred}); return t ? G6.scr(t.at[0], t.at[1]) : null")
    assert p, f'sem alvo de evento: {pred}'
    return p


@v6
def t6_evento_cabo(c):
    """/v6 (fase 3): RELOGIO E SOM = os eventos como jacks QUADRADOS. Clique no jack + clique no LIGA = liga/desliga a cada kick; arrastar
    do jack ate' o gatilho de um alterador = ele dispara nesse evento (o knob que ele move tambem);
    num seletor = a proxima opcao; clique no cabo de evento + Delete tira; Esc cancela o cabo na mao"""
    c.js("warpOK = false; return 1")
    k = c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return n.key")
    time.sleep(0.6)
    c.js(f"const m = {NK('Matiz')}, yb = Math.max(...G6.scene.nodes.map(n => n.y + n.h), ...G6.scene.ctls.map(c => c.y + c.h)); newEvm([m.x, yb + 220]); return 1")   # embaixo de tudo: o cabo passa no vazio
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.5)
    mk = c.js(f"return {NK('Matiz')}.key")
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")   # o aviso nao cobre o jack
    j0 = scr(c, "G6.evJack(0)")
    assert c.js(f"const k = G6.pick({{ clientX: {j0[0]}, clientY: {j0[1]} }}); return [k && k.kind, document.elementFromPoint({j0[0]}, {j0[1]}).id]") == ['evj', 'gcv'], \
        c.js(f"const k = G6.pick({{ clientX: {j0[0]}, clientY: {j0[1]} }}); return [k && k.kind, document.elementFromPoint({j0[0]}, {j0[1]}).id, G6.cam.z]")
    c.click(*scr(c, "G6.evJack(0)"))   # kick
    time.sleep(0.3)
    assert c.js("return G6.evHandOn()"), 'clique no jack quadrado nao deixou o cabo de evento na mao'
    c.key('Escape')
    time.sleep(0.2)
    assert not c.js("return G6.evHandOn()"), 'Esc nao cancelou o cabo de evento'
    c.click(*scr(c, "G6.evJack(0)"))
    time.sleep(0.3)
    c.click(*_evt(c, f"t.t === 'led' && t.key === {json.dumps(mk)}"))
    time.sleep(0.5)
    assert c.js(f"return (stackOf({json.dumps(mk)})[0].acao || {{}}).alterna") == 'kick', 'o LIGA nao ficou ligado no kick'
    a = scr(c, "G6.evJack(4)")   # batida -> o gatilho do alterador (arrastando)
    b = _evt(c, "t.t === 'ctl'")
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 30), b])
    time.sleep(0.6)
    r = c.js(f"const s = ctlStore()[0].mod.sinal, m = stackOf({json.dumps(k)})[0].mod[knobsOf(stackOf({json.dumps(k)})[0].file)[0]]; return [s.modo, s.ev.src, m.ev.src]")
    assert r == ['disparo', 'batida', 'batida'], f'o alterador (e o knob dele) nao passou a disparar na batida: {r}'
    has_opt = c.js("return G6.evTargets().some(t => t.t === 'opt')")
    if has_opt:
        okey, on = c.js("const t = G6.evTargets().find(t => t.t === 'opt'); return [t.key, t.n]")
        c.click(*scr(c, "G6.evJack(5)"))   # compasso -> um seletor
        time.sleep(0.3)
        c.click(*_evt(c, f"t.t === 'opt' && t.key === {json.dumps(okey)} && t.n === {json.dumps(on)}"))
        time.sleep(0.5)
        assert c.js(f"return (stackOf({json.dumps(okey)})[0].acao || {{}})['opcao:' + {json.dumps(on)}]") == 'compasso', 'o seletor nao ficou ligado no compasso'
    p = c.js(f"""const l = G6.evLinks().find(l => l.del && l.del.t === 'led' && l.del.key === {json.dumps(mk)}), a = G6.evJack(0), b = l.at;
      const t = cableCfg().t, sag = t * (150 + Math.hypot(b[0] - a[0], b[1] - a[1])) * 0.8, C = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + sag];
      for (let u = 0.3; u < 0.8; u += 0.02){{ const q = [(1 - u) * (1 - u) * a[0] + 2 * (1 - u) * u * C[0] + u * u * b[0], (1 - u) * (1 - u) * a[1] + 2 * (1 - u) * u * C[1] + u * u * b[1]], s = G6.scr(q[0], q[1]);
        const k = G6.pick({{ clientX: s[0], clientY: s[1] }}); if (k && k.kind === 'ewire' && k.l.del.t === 'led' && document.elementFromPoint(s[0], s[1]) === document.getElementById('gcv')) return s; }} return null""")
    assert p, 'nao achei um trecho exposto do cabo de evento do LIGA'
    c.click(*p)
    time.sleep(0.3)
    c.key('Delete')
    time.sleep(0.5)
    assert not c.js(f"return (stackOf({json.dumps(mk)})[0].acao || {{}}).alterna"), 'clique no cabo de evento + Delete nao tirou a ligacao'
    assert c.js(f"return rowOf({json.dumps(mk)}) !== null"), 'Delete apagou o modulo em vez do cabo'
    cid = c.js("return G6.scene.ctls[0].id")   # o COMPARADOR do alterador (saida quadrada da direita) -> o LIGA do Matiz
    c.click(*scr(c, "(c => [c.x + c.L.cmp[0], c.y + c.L.cmp[1]])(G6.scene.ctls[0])"))   # (E2: o ½ mora na placa OUT)
    time.sleep(0.3)
    assert c.js("return G6.evHandOn()"), 'clique no comparador nao deixou o cabo de evento na mao'
    c.click(*_evt(c, f"t.t === 'led' && t.key === {json.dumps(mk)}"))
    time.sleep(0.5)
    assert c.js(f"return (stackOf({json.dumps(mk)})[0].acao || {{}}).alterna") == 'cmp:' + cid, 'o comparador nao ligou no LIGA'



@v6
def t6_evento_sem_modulo(c):
    """(fase 5, stress: a _pele_unica falhava depois do _evento_cabo) cabo de EVENTO sem módulo de origem — evento de SEÇÃO/pad, ou o
    RELÓGIO E SOM fora da cena — desenha a plaqueta com o nome e o dash SEGUE VIVO. Antes o código da plaqueta tinha ido parar dentro
    de um comentário: o quadro lançava ReferenceError e o laço do dash morria (nada mais redesenhava nem lia o SSE)"""
    c.js(f"const n = {NK('Matiz')}; stackOf(n.key)[0].acao = {{ alterna: 'secao:drop' }}; sendBindings(true); cvSig = ''; renderBoxes(); G6.fit(true); return 1")
    time.sleep(0.8)
    f0 = c.js("return G6.stats && G6.stats.fps !== undefined ? performance.now() : 0")
    n0 = c.js("return new Promise(ok => { let n = 0; const s0 = G6.stats; const t0 = performance.now(); const f = () => { if (G6.stats !== s0) n++; "
              "if (performance.now() - t0 < 600) requestAnimationFrame(f); else ok(n); }; requestAnimationFrame(f); })")
    assert f0 and n0 > 0, 'o laço do canvas parou de desenhar com um cabo de evento sem módulo de origem'
    assert c.js("return G6.evLinks().some(l => l.ev === 'secao:drop')"), 'o cabo do evento de seção nem apareceu'
    c.js(f"const n = {NK('Matiz')}; delete stackOf(n.key)[0].acao; sendBindings(true); cvSig = ''; renderBoxes(); return 1")


@v6
def t6_pele_unica(c):
    """/v6 (fase 4): BLACKOUT sob TAMPA (1o clique levanta, o 2o aperta; ligado, 1 clique desliga); segurar Esc e soltar antes de 2 s NAO
    fecha (o anel some); cabo de IMAGEM = azuis, de SINAL = ambar; o visual tem um tema so' (o botao saiu)"""
    b = c.js("const r = document.getElementById('blk').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]")
    c.click(*b)
    time.sleep(0.2)
    assert c.js("const x = document.getElementById('blk'); return [!!x.dataset.open, x.classList.contains('on')]") == [True, False], 'o 1o clique devia so levantar a tampa'
    c.click(*b)
    time.sleep(0.4)
    assert c.js("return document.getElementById('blk').classList.contains('on')"), 'o 2o clique (tampa levantada) nao ligou o blackout'
    c.click(*b)
    time.sleep(0.4)
    assert not c.js("return document.getElementById('blk').classList.contains('on')"), 'blackout ligado: 1 clique devia desligar (a tampa nao segura a volta)'
    c.send('Input.dispatchKeyEvent', type='keyDown', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    time.sleep(0.5)
    assert c.js("return !!document.getElementById('esc-ring')"), 'segurando Esc o anel nao apareceu'
    c.send('Input.dispatchKeyEvent', type='keyUp', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    time.sleep(0.2)
    assert not c.js("return !!document.getElementById('esc-ring')"), 'soltar o Esc antes de 2 s nao cancelou'
    c.js(f"const n = {NK('Matiz')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    r = c.js("return [G6.scene.wires.every(w => CABLE_IMG.includes(w.col)), G6.scene.cvs.length > 0 && G6.scene.cvs.every(v => CABLE_CV.includes(v.col))]")
    assert r == [True, True], f'cor do cabo por tipo (imagem azul, sinal ambar): {r}'
    assert c.js("return !document.getElementById('tema-btn')"), 'o botao de tema continua na tela'   # (repaginada: saiu do arquivo)


@v6
def t6_reabrir_no_blackout(c):
    """/v6 (2026-12-18, "tudo deve manter as configuracoes ao reabrir"): fechar com o BLACKOUT ligado e reabrir: continua ligado, e soltar volta pro
    brilho de ANTES dele (voltava em 100%: um clarao no telao)"""
    c.js("delete lastGrade.fxamt; lastGrade.master = 0.4; syncMaster(); sendGrade(true); blackout(); return 1")
    time.sleep(0.6)
    c.send('Page.reload')
    time.sleep(4)
    try:
        assert c.js("return masterVal()") == 0, 'o blackout ligado devia continuar ligado'
        c.js("blackout(); return 1")
        assert c.js("return masterVal()") == 0.4, 'soltar o blackout devia voltar pro brilho de antes'
    finally:
        c.js("preBlack = 1; LS.set('v6preBlack', 1); delete lastGrade.master; syncMaster(); sendGrade(true); return 1")
        time.sleep(0.4)


@v6
def t6_grade_um_por_vez(c):
    """(2026-12-22) o fader MASTER ao vivo e o BLACKOUT logo depois: dois /output-grade no ar ao mesmo tempo = o servidor (threads) gravava às
    vezes o mais VELHO por último (o telão acendia; t6_reabrir_no_blackout falhava 1 em 3). Um por vez; o do meio sai com o valor de agora"""
    c.js("""window.__gq = {voo: 0, max: 0, corpos: []}; const f0 = window.__fetch0 = window.fetch;
      window.fetch = (u, o) => { if (u !== '/output-grade' || !o || o.method !== 'POST') return f0(u, o);
        const q = window.__gq; q.voo++; q.max = Math.max(q.max, q.voo); q.corpos.push(JSON.parse(o.body));
        return new Promise(r => setTimeout(r, 150)).then(() => f0(u, o)).finally(() => q.voo--); };
      delete lastGrade.fxamt; lastGrade.master = 0.4; syncMaster(); sendGrade(false); sendGrade(true); blackout(); return 1""")
    try:
        time.sleep(1.2)
        q = c.js("return window.__gq")
        assert q['max'] == 1, f"{q['max']} /output-grade no ar ao mesmo tempo (devia ser 1)"
        assert len(q['corpos']) == 2, f"o do meio devia juntar os dois que esperaram: {len(q['corpos'])} pedidos"
        ult = q['corpos'][-1]
        assert ult['save'] and ult['grade'].get('master') == 0, f'o último devia ser o BLACKOUT gravado: {ult}'
        assert c.js("return fetch('/output-grade').then(r => r.json()).then(d => d.grade.master)") == 0, 'o servidor ficou com o brilho velho'
    finally:
        c.js("window.fetch = window.__fetch0; preBlack = 1; LS.set('v6preBlack', 1); delete lastGrade.master; syncMaster(); sendGrade(true); return 1")
        time.sleep(0.4)


@v6
def t6_vazio_abre_menu(c):
    """/v6: cabo NOVO solto no VAZIO abre o menu (o no' nasce ali, ja' ligado)"""
    o = scr(c, f"G6.outAt({SRC})")
    e = c.js(f"return {FREE}")
    assert e, 'sem vazio no canvas'
    c.mods = 8   # (12-06, 3a) OUT com cabo: Shift = cabo NOVO
    c.drag([o, ((o[0] + e[0]) / 2, (o[1] + e[1]) / 2 + 60), e])
    c.mods = 0
    time.sleep(0.4)
    m = c.js("const m = document.querySelector('.wheel'); if (!m) return null; const r = m.getBoundingClientRect(); return [r.left, r.top]")   # (12-05) a roda = painel
    assert m, 'soltar no vazio nao abriu o menu'
    w = c.js(f"return G6.world({{clientX: {e[0]}, clientY: {e[1]}}})")
    n0 = c.js("return lastOverlays.length")
    b = c.js("const b = document.querySelector('.wheel .nm-list .nm-it'); const r = b.getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]")   # a MESMA lista da roda (C11)
    c.click(*b)
    time.sleep(0.5)
    r = c.js("const o = lastOverlays[lastOverlays.length - 1]; return [lastOverlays.length, o.xy, (inputsOf(o).map(w => nodeKeyOfRef(w.ref)))[0] || null]")
    assert r[0] == n0 + 1, f'escolher no menu nao criou o no: {r}'
    assert abs(r[1][0] - w[0]) < 60 and abs(r[1][1] - w[1]) < 60, f'o no nao nasceu onde o cabo foi solto: {r[1]} x {w}'
    assert r[2] == c.js(f"return {SRC}.key"), f'o no novo nao veio ligado na fonte: {r}'


@v6
def t6_borda_rola(c):
    """/v6: arrastando, SEGURAR na borda faz a vista andar (e o no' vai junto); so' passar perto (< 200 ms) nao rola"""
    k, x0, y0 = c.js(f"const n = {NK('Matiz')}; return [n.key, n.x, n.y]")
    a = scr(c, f"[{x0} + 120, {y0} + 60]")
    R = c.js("const r = document.getElementById('gcv').getBoundingClientRect(); return [r.right, r.top + r.height / 2]")
    cx0 = c.js("return G6.cam.x")
    c.mouse('mouseMoved', *a)
    c.mouse('mousePressed', a[0], a[1], 'left', 1, 1)
    for i in range(1, 9):
        c.mouse('mouseMoved', a[0] + (R[0] - 10 - a[0]) * i / 8, a[1] + (R[1] - a[1]) * i / 8, 'left', 0, 1)
        time.sleep(0.02)
    time.sleep(0.8)
    c.mouse('mouseMoved', R[0] - 11, R[1], 'left', 0, 1)
    time.sleep(0.05)
    c.mouse('mouseReleased', R[0] - 11, R[1], 'left', 1, 0)
    time.sleep(0.4)
    cx1, xy = c.js(f"return [G6.cam.x, rowOf({json.dumps(k)}).xy]")
    assert cx1 > cx0 + 100, f'segurar na borda nao rolou a vista: {cx0} -> {cx1}'
    sx = c.js(f"return G6.scr(...rowOf({json.dumps(k)}).xy)[0]")
    z = c.js("return G6.cam.z")
    assert abs(sx - (R[0] - 11 - 120 * z)) < 20, f'o no nao foi junto com a vista (ficou pra tras): tela x {sx}, mouse {R[0] - 11}, pega a {120 * z:.0f} px'


# ---------------------------------------------------------------- /v6 migracao 2: knobs, fader, liga
CT = lambda node, kind, extra='': f"(n => n.ctrls.find(c => c.kind === '{kind}'{extra}))({node})"   # um controle do no'
CTXY = lambda node, kind, extra='': f"(n => {{ const c = n.ctrls.find(c => c.kind === '{kind}'{extra}); return c.kind === 'fader' && c.vert ? [n.x + c.x, n.y + c.y1 - (c.y1 - c.y0) * c.get()] : c.kind === 'fader' ? [n.x + c.x0 + (c.x1 - c.x0) * c.get(), n.y + c.y] : c.kind === 'knob' ? [n.x + c.x, n.y + c.y + 18] : [n.x + c.x, n.y + c.y]; }})({node})"   # knob: a SAIA (o centro e' o jack)
CJXY = lambda node, extra='': f"(n => {{ const c = n.ctrls.find(c => c.kind === 'knob'{extra}); return [n.x + c.x, n.y + c.y]; }})({node})"   # o JACK no centro do knob


@v6
def t6_knob_gira(c):
    """/v6: knob = arrasto RELATIVO pra cima (200 px = tudo, como o dash5); grava; o valor so' aparece girando; 2 cliques = padrao"""
    c.js("warpOK = false; return 1")   # sem /warp no teste
    n = c.js(f"return {CT(NK('Matiz'), 'knob')}.kn.n")
    v0 = c.js(f"return {CT(NK('Matiz'), 'knob')}.get()")
    x, y = scr(c, CTXY(NK('Matiz'), 'knob'))
    mid = c.drag([(x, y), (x, y - 20), (x, y - 40)], check=lambda i: c.js("return activeDrag"))
    time.sleep(0.4)
    v1 = c.js(f"return {CT(NK('Matiz'), 'knob')}.get()")
    assert abs((v1 - v0) - min(0.2, 1 - v0)) < 0.02, f'40 px pra cima nao deu +0.2: {v0} -> {v1}'
    assert mid and mid[0].startswith('bar:'), f'girando, o knob nao estava ativo: {mid}'
    assert c.js("return activeDrag") == '', 'soltou e continuou ativo'
    assert c.js(f"const k = {NK('Matiz')}.key, s = stackOf(k)[0]; return fxVal(k, s, {json.dumps(n)})") == round(v1, 3), 'nao gravou no atomo'
    c.click(x, y)
    c.click(x, y)
    time.sleep(0.3)
    assert abs(c.js(f"return {CT(NK('Matiz'), 'knob')}.get()") - c.js(f"return {CT(NK('Matiz'), 'knob')}.dflt")) < 1e-3, '2 cliques nao voltou ao padrao'


@v6
def t6_knob_jack(c):
    """/v6: o KNOB e' o JACK do cabo de controle: ligado, vira jack (nao gira); apertar e arrastar PEGA o cabo — noutro knob a ligacao muda
    de knob, no vazio sai"""
    k, n = c.js(f"const nd = {NK('Matiz')}, s = stackOf(nd.key)[0]; return [nd.key, knobsOf(s.file)[0]]")
    c.js(f"applyPreset({json.dumps(k)}, 0, {json.dumps(n)}, 'respira'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.5)
    mid = c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(n)}].id")
    assert c.js(f"return !!{CT(NK('Matiz'), 'knob', f' && c.kn.n === {json.dumps(n)}')}.md"), 'knob ligado nao virou jack'
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    k2, n2 = c.js(f"const nd = {NK('Contornar')}; return [nd.key, nd.knobs[0].n]")
    a = scr(c, CJXY(NK('Matiz'), f' && c.kn.n === {json.dumps(n)}'))
    b = scr(c, f"(nd => [nd.x + nd.knobs[0].x, nd.y + nd.knobs[0].y])({NK('Contornar')})")
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40), b])
    time.sleep(0.6)
    r = c.js(f"return [!!(stackOf({json.dumps(k)})[0].mod || {{}})[{json.dumps(n)}], ((stackOf({json.dumps(k2)})[0].mod || {{}})[{json.dumps(n2)}] || {{}}).id]")
    assert not r[0] and r[1] == mid, f'arrastar o knob-jack nao levou a ligacao pro outro knob: {r} (id {mid})'
    a = scr(c, f"(nd => [nd.x + nd.knobs[0].x, nd.y + nd.knobs[0].y])({NK('Contornar')})")
    e = c.js(f"return {FREE}")
    c.drag([a, ((a[0] + e[0]) / 2, (a[1] + e[1]) / 2), e])
    time.sleep(0.6)
    assert not c.js(f"return !!(stackOf({json.dumps(k2)})[0].mod || {{}})[{json.dumps(n2)}]"), 'solto no vazio, o cabo nao saiu'


@v6
def t6_fader_liga(c):
    """/v6: o fader de opacidade (HORIZONTAL, embaixo da tela) vai pra esquerda e grava; a bolinha LIGA (canto de cima) desliga/liga; a roda no knob mexe o knob"""
    c.js("warpOK = false; return 1")
    k = c.js(f"return {NK('Matiz')}.key")
    assert c.js(f"return !{CT(NK('Matiz'), 'fader')}.vert && {CT(NK('Matiz'), 'led')}.x < 30 && {CT(NK('Matiz'), 'led')}.y < 30"), 'liga fora do canto / fader nao horizontal'
    x, y = scr(c, CTXY(NK('Matiz'), 'fader'))
    c.drag([(x, y), (x - 40, y), (x - 80, y)])
    time.sleep(0.4)
    op = c.js(f"return stackOf({json.dumps(k)})[0].opacity")
    assert op is not None and op < 0.8, f'o fader nao baixou a opacidade: {op}'
    lx, ly = scr(c, CTXY(NK('Matiz'), 'led'))
    off0 = bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0"))
    c.click(lx, ly)
    time.sleep(0.3)
    assert bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0")) != off0, 'clique no liga nao mudou'
    c.click(lx, ly)
    time.sleep(0.3)
    assert bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0")) == off0, 'o liga nao voltou'
    z0, v0 = c.js(f"return [G6.cam.z, {CT(NK('Matiz'), 'knob')}.get()]")
    kx, ky = scr(c, CTXY(NK('Matiz'), 'knob'))
    for _ in range(3):   # (fase 0) ALT + roda no knob = gira; a vista fica
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=kx, y=ky, deltaX=0, deltaY=-100, modifiers=1)
        time.sleep(0.03)
    time.sleep(0.5)
    z1, v1 = c.js(f"return [G6.cam.z, {CT(NK('Matiz'), 'knob')}.get()]")
    assert z1 == z0 and v1 > v0, f'Alt + roda no knob: zoom {z0}->{z1}, valor {v0}->{v1}'
    for _ in range(3):   # SEM Alt a roda nunca mexe no show: zoom
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=kx, y=ky, deltaX=0, deltaY=-100)
        time.sleep(0.03)
    time.sleep(0.5)
    z2, v2 = c.js(f"return [G6.cam.z, {CT(NK('Matiz'), 'knob')}.get()]")
    assert z2 > z1 * 1.2 and abs(v2 - v1) < 1e-6, f'roda sem Alt em cima do knob devia dar zoom e nao girar: zoom {z1}->{z2}, valor {v1}->{v2}'


@v6
def t6_saida_fader_olho(c):
    """/v6: a entrada da SAIDA tem fader (quanto entra) e olho (liga/desliga) como no dash5; MIDI: o knob do no' esta' registrado (CTRL)"""
    c.js("warpOK = false; return 1")
    ok = c.js("return G6.scene.nodes.some(n => n.kind === 'out' && n.ctrls.some(c => c.kind === 'eye'))")
    assert ok, 'a saida nao tem fader/olho'
    OUT = "G6.scene.nodes.find(n => n.kind === 'out' && n.ctrls.some(c => c.kind === 'eye'))"
    k = c.js(f"return {OUT}.key")
    x, y = scr(c, CTXY(OUT, 'fader'))
    c.drag([(x, y), (x - 40, y), (x - 70, y)])
    time.sleep(0.4)
    op = c.js(f"return rowOf({json.dumps(k)}).layers[0].opacity")
    assert op is not None and op < 0.9, f'o fader da entrada nao mexeu: {op}'
    ex, ey = scr(c, CTXY(OUT, 'eye'))
    c.click(ex, ey)
    time.sleep(0.3)
    assert c.js(f"return !!rowOf({json.dumps(k)}).layers[0].off"), 'o olho nao desligou a entrada'
    ids = c.js(f"return {NK('Matiz')}.ctrls.filter(c => c.id).map(c => c.id)")
    assert ids and all(c.js(f"return !!CTRL[{json.dumps(i)}]") for i in ids), f'os controles do no nao estao no CTRL (MIDI): {ids}'
    c.js(f"CTRL[{json.dumps(ids[-1])}].set(0.25); return 1")
    assert abs(c.js(f"return {NK('Matiz')}.ctrls.find(c => c.id === {json.dumps(ids[-1])}).get()") - 0.25) < 1e-3, 'o MIDI (CTRL.set) nao mexeu o controle'


# ---------------------------------------------------------------- /v6 migracao 3: o inspetor
INSP = "(() => { const r = document.getElementById('insp').getBoundingClientRect(); return document.getElementById('insp').hidden ? null : [r.left, r.top, r.right, r.bottom]; })()"


MENU = "[...document.querySelectorAll('.ctxm .nm-it b')].map(b => b.textContent.replace(/^(✓ |\\u2003)/, '').replace(/[ ▸…]+$/, ''))"


def menu_click(c, label):   # clica no item do menu do modulo pelo ROTULO (sem o ✓/▸)
    i = c.js(f"return {MENU}.indexOf({json.dumps(label)})")
    assert i >= 0, f'o menu nao tem "{label}": {c.js("return " + MENU)}'
    c.js(f"[...document.querySelectorAll('.ctxm .nm-it')][{i}].click(); return 1")
    time.sleep(0.25)


@v6
def t6_menu_modulo(c):
    """/v6 (revisao de design, fase 1): o painel grande SAIU. Clique so' ESCOLHE; 2 cliques no corpo = ENQUADRAR (de novo = volta);
    DIREITO parado no modulo = o MENU DO MODULO (verbo + 1 linha, ✓ estado, ▸ escolha); DIREITO num knob › movimento = o POPOVER pequeno
    ao lado (mexer o knob nao fecha; a vista anda e ele vai junto; clique no vazio / Esc fecham). Nenhum gesto abre o painel antigo."""
    c.js("warpOK = false; return 1")
    k = c.js(f"return {NK('Matiz')}.key")
    b = scr(c, f"(n => [n.x + n.w / 2, n.y + n.G.sy + 30])({NK('Matiz')})")   # a tela do no' (corpo, sem controle)
    c.click(*b)
    time.sleep(0.6)
    assert c.js("return mkBase(sel.key)") == k, 'clique nao escolheu'
    assert c.js(f"return {INSP}") is None, 'um clique abriu o painel'
    z0 = c.js("return [G6.cam.x, G6.cam.y, G6.cam.z]")
    c.click(*b)
    time.sleep(0.12)
    c.click(*b)
    time.sleep(1.0)
    assert c.js(f"return {INSP}") is None, '2 cliques abriram o painel (agora = enquadrar)'
    r = c.js("""const n = """ + NK('Matiz') + """, R = document.getElementById('gcv').getBoundingClientRect(), [sx, sy] = G6.scr(n.x + n.w / 2, n.y + n.h / 2);
      return [Math.round(sx - (R.left + R.width / 2)), Math.round(sy - (R.top + R.height / 2)), G6.cam.z]""")
    assert abs(r[0]) < 40 and abs(r[1]) < 40 and r[2] > z0[2] * 1.2, f'2 cliques nao enquadraram o Matiz: {r} (zoom antes {z0[2]})'
    b2 = scr(c, f"(n => [n.x + n.w / 2, n.y + n.G.sy + 30])({NK('Matiz')})")
    c.click(*b2)
    time.sleep(0.12)
    c.click(*b2)
    time.sleep(1.0)
    z1 = c.js("return [G6.cam.x, G6.cam.y, G6.cam.z]")
    assert abs(z1[2] - z0[2]) < 0.02 and abs(z1[0] - z0[0]) < 20, f'2 cliques de novo nao voltaram a vista: {z0} -> {z1}'
    # DIREITO parado no corpo = o MENU DO MODULO
    c.click(*b, 'right')
    time.sleep(0.3)
    assert c.js(f"return {INSP}") is None, 'o direito abriu o painel'
    its = c.js(f"return {MENU}")
    for want in ('enquadrar', 'mistura', 'espelhar', 'variações', 'duplicar', 'apagar'):
        assert want in its, f'o menu do atomo nao tem "{want}": {its}'
    assert c.js("return document.querySelector('.ctxm .ctx-h b').textContent").strip(), 'o menu sem titulo'
    menu_click(c, 'mistura')
    its = c.js(f"return {MENU}")
    assert 'soma' in its and c.js("return document.querySelector('.ctxm .nm-it.ckon b').textContent").endswith('normal'), f'submenu da mistura: {its}'
    menu_click(c, 'soma')
    assert c.js(f"return stackOf({json.dumps(k)})[0].blend") == 'soma', 'a mistura nao mudou pelo menu'
    assert not c.js("return !!document.querySelector('.ctxm')"), 'o menu nao fechou depois de escolher'
    # DIREITO num KNOB › movimento = o POPOVER (pequeno, ao lado do no')
    kn = c.js(f"const n = {NK('Matiz')}, q = n.ctrls.find(q => q.kind === 'knob' || q.kind === 'rot'); return q.kn.n")
    c.click(*scr(c, CTXY(NK('Matiz'), 'knob')), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert its[0] == 'movimento' and 'aprender MIDI' in its and 'o módulo' in its, f'menu do knob: {its}'
    menu_click(c, 'movimento')
    time.sleep(0.3)
    p0 = c.js(f"return {INSP}")
    assert p0 and p0[2] - p0[0] <= 320, f'o popover nao abriu (ou e grande): {p0}'
    nr = c.js("const r = G6.selRect(); return [r.left, r.right]")
    assert p0[0] >= nr[1] - 1 or p0[2] <= nr[0] + 1, f'o popover cobre o no: {p0} no {nr}'
    assert c.js("return document.querySelectorAll('#insp .pset .chip').length") >= 3, 'o popover sem os presets'
    c.js("document.querySelector('#insp .pset .chip').click(); return 1")
    time.sleep(0.4)
    assert c.js(f"return !!(stackOf({json.dumps(k)})[0].mod || {{}})[{json.dumps(kn)}]"), 'o preset do popover nao ligou o movimento'
    assert c.js(f"return {INSP}"), 'ligar o preset fechou o popover'
    x, y = scr(c, CTXY(NK('Matiz'), 'knob'))
    c.drag([(x, y), (x, y - 20)])
    time.sleep(0.3)
    assert c.js(f"return {INSP}"), 'girar um knob do proprio no fechou o popover'
    p0 = c.js(f"return {INSP}")
    e = c.js("""const r = document.getElementById('gcv').getBoundingClientRect(), g = document.getElementById('gcv');
      for (let fy = 0.9; fy > 0.1; fy -= 0.05) for (let fx = 0.05; fx < 0.6; fx += 0.05){ const x = r.left + r.width * fx, y = r.top + r.height * fy;
        if (document.elementFromPoint(x, y) === g && !G6.pick({ clientX: x, clientY: y })) return [x, y]; } return null""")
    assert e, 'sem vazio no canvas'
    c.mouse('mouseMoved', *e)
    c.mouse('mousePressed', e[0], e[1], 'middle', 1, 4)
    for i in range(1, 7):
        c.mouse('mouseMoved', e[0] - i * 10, e[1], 'middle', 0, 4)
        time.sleep(0.03)
    c.mouse('mouseReleased', e[0] - 60, e[1], 'middle', 1, 0)
    time.sleep(0.3)
    p1 = c.js(f"return {INSP}")
    assert p1 and abs((p0[0] - p1[0]) - 60) < 4, f'a vista andou 60 px e o popover nao foi junto: {p0} -> {p1}'
    c.click(*e)
    time.sleep(0.3)
    assert c.js(f"return {INSP}") is None, 'clique no vazio nao fechou o popover'
    # SAIDA: direito no FADER da entrada › movimento e eventos (presets + entra/sai) e a mistura da ENTRADA
    out = "G6.scene.nodes.find(n => rowOf(n.key) && rowOf(n.key).kind === 'out' && (rowOf(n.key).layers || []).length)"
    ok = c.js(f"const n = {out}; G6.frameBox(n.x, n.y, n.x + n.w, n.y + n.h); return n.key")
    time.sleep(0.9)
    c.click(*scr(c, CTXY(out, 'fader')), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert its[:2] == ['movimento e eventos', 'mistura desta entrada'], f'menu do fader da entrada: {its}'
    menu_click(c, 'mistura desta entrada')
    menu_click(c, 'tela')
    assert c.js(f"return rowOf({json.dumps(ok)}).layers[0].blend") == 'tela', 'a mistura da entrada nao mudou'
    c.click(*scr(c, CTXY(out, 'fader')), 'right')
    time.sleep(0.3)
    menu_click(c, 'movimento e eventos')
    time.sleep(0.3)
    assert c.js(f"return {INSP}") and c.js("return document.querySelectorAll('#insp .lmov select').length") == 2, 'o popover da entrada sem entra em / sai em'
    c.key('Escape')
    time.sleep(0.3)
    assert c.js(f"return {INSP}") is None, 'Esc nao fechou o popover'
    # SAIDA: corpo › renomear (o campo no proprio menu)
    c.click(*scr(c, f"(n => [n.x + n.w / 2, n.y + 14])({out})"), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    for want in ('renomear', 'virar mistura', 'no palco', 'posição e tamanho no palco'):
        assert want in its, f'o menu da saida nao tem "{want}": {its}'
    menu_click(c, 'renomear')
    c.js("const q = document.querySelector('.ctxm input'); q.value = 'palco A'; q.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return 1")
    time.sleep(0.3)
    assert c.js(f"return mixName(rowOf({json.dumps(ok)}))") == 'palco A', 'renomear pelo menu nao gravou'


@v6
def t6_menu_nada_sem_caminho(c):
    """(fase 1) cada acao do PAINEL antigo tem um lugar (INVENTARIO.md): o menu do modulo oferece cada uma no tipo certo, e
    as de cena antiga so' aparecem quando a cena tem. Chama o construtor do menu com os dados de cada caso."""
    k = c.js(f"return {NK('Matiz')}.key")
    L = lambda: c.js(f"return nodeMenuItems({json.dumps(k)}, 0).filter(x => x && x !== '-').map(x => x[0])")
    base = L()
    assert not any('cena antiga' in x for x in base), f'item de cena antiga sem a cena ter: {base}'
    c.js(f"const s = stackOf({json.dumps(k)})[0]; s.in = 'src'; s.kick = 1; s.region = 'subject'; return 1")
    leg = L()
    c.js(f"const s = stackOf({json.dumps(k)})[0]; delete s.in; delete s.kick; delete s.region; return 1")
    assert sum('cena antiga' in x for x in leg) == 3, f'os 3 consertos de cena antiga: {leg}'
    src = c.js("return G6.scene.nodes.find(n => !n.an && !isNodeKey(n.key)).key")
    its = c.js(f"return nodeMenuItems({json.dumps(src)}, -1).filter(x => x && x !== '-').map(x => x[0])")
    for want in ('tirar do ar', 'preencher a tela', 'auto-nível'):
        assert want in its, f'o menu da fonte nao tem "{want}": {its}'
    a0 = c.js(f"return !!rowOf({json.dumps(src)}).auto")
    c.js(f"nodeMenuItems({json.dumps(src)}, -1).find(x => x && x[0] === 'auto-nível')[2](); return 1")
    assert c.js(f"return !!rowOf({json.dumps(src)}).auto") != a0, 'auto-nível pelo menu nao trocou'
    c.js(f"nodeMenuItems({json.dumps(src)}, -1).find(x => x && x[0] === 'auto-nível')[2](); return 1")
    # ALTERADOR: direito no corpo › "sinal" = o popover com o editor (o mesmo do knob); apagar tira
    c.js("newCtl({ kind: 'lfo' }, G6.viewPt(0.3, 0.7)); return 1")
    time.sleep(0.6)
    j = c.js("return ctlStore().length - 1")
    cid = c.js(f"return ctlStore()[{j}].id")
    c.js(f"const q = G6.scene.ctls.find(q => q.id === {json.dumps(cid)}); G6.frameBox(q.x, q.y, q.x + q.w, q.y + q.h); return 1")
    time.sleep(0.9)
    c.click(*scr(c, f"(q => [q.x + 30, q.y + 12])(G6.scene.ctls.find(q => q.id === {json.dumps(cid)}))"), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert its[:2] == ['sinal', 'enquadrar'] and 'apagar' in its, f'menu do alterador: {its}'
    menu_click(c, 'sinal')
    time.sleep(0.3)
    assert c.js(f"return {INSP}") and c.js("return !!document.querySelector('#insp .modbox')"), 'o popover do sinal nao abriu'
    c.key('Escape')
    time.sleep(0.2)
    c.click(*scr(c, f"(q => [q.x + 30, q.y + 12])(G6.scene.ctls.find(q => q.id === {json.dumps(cid)}))"), 'right')
    time.sleep(0.3)
    menu_click(c, 'apagar')
    assert not c.js(f"return ctlStore().some(q => q.id === {json.dumps(cid)})"), 'apagar pelo menu nao tirou o alterador'


MENUS_SEM_CORTE = r"""
const bad = [], cut = el => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1; let n = 0;
const look = (m, where) => { for (const el of m.querySelectorAll('.ctx-h b, .ctx-h small, .nm-it b, .nm-it small')){ n++;
  if (cut(el)) bad.push(where + ' | ' + el.textContent); } m.remove(); };
const subs = (items, where, d = 0) => { if (d > 1) return; for (const it of items) if (it && it !== '-' && it[3] && it[3].sub){ const s = it[3].sub();
  look(ctxMenu({ clientX: 300, clientY: 60 }, s, { t: it[0], d: it[1] }), where + ' › ' + it[0]); subs(s, where + ' › ' + it[0], d + 1); } };
const st = window.setTimeout; window.setTimeout = () => 0;   // ctxMenu arma o "fechar fora/Esc" num setTimeout: aqui nao (o menu sai na hora)
try {
  for (const nd of G6.scene.nodes){ const j = nd.an ? 0 : -1, m = menuOf(nd.key, j); if (!m) continue;
    look(m, 'módulo ' + visName(nd.key)); subs(nodeMenuItems(nd.key, j), 'módulo ' + visName(nd.key)); }
  ctlStore().forEach((q, j) => { const m = menuOf(CTL_KEY, j); if (m) look(m, 'alterador ' + j); });
  for (const k of [EV_KEY, MAO_KEY]){ const m = menuOf(k, -1); if (m) look(m, k); }
  const an = G6.scene.nodes.find(q => q.an), kn = an && (an.ctrls.find(q => q.kind === 'knob' || q.kind === 'rot') || {}).kn;
  const out = G6.scene.nodes.find(q => (rowOf(q.key) || {}).kind === 'out' && (rowOf(q.key).layers || []).length);
  const ctl = [kn && [{ key: an.key, j: 0, n: kn.n }, 'x', 'knob'], out && [{ layer: 1, key: out.key, i: 0 }, 'x', 'entrada']].filter(Boolean);
  for (const [kt, mid, w] of ctl){ const it = ctrlMenuItems(kt, mid); look(ctxMenu({ clientX: 300, clientY: 60 }, it, { t: w, d: '' }), w); subs(it, w); }
  for (const sc of lastScenes.slice(0, 3)) for (const [d, x] of [['NO AR', { activeScene: sc.name }], ['PRÓXIMA', {}], ['3ª da lista', {}]]){
    const a0 = activeScene; if (x.activeScene) activeScene = x.activeScene; else if (activeScene === sc.name) activeScene = '';
    const it = sceneMenuItems(sc); activeScene = a0;
    look(ctxMenu({ clientX: 300, clientY: 60 }, it, { t: sc.name, d }), 'cena ' + sc.name + ' (' + d + ')'); subs(it, 'cena ' + sc.name); }
  for (const f of Object.keys(lastMeta)) look(ctxMenu({ clientX: 300, clientY: 60 }, [], { t: fxName(f), d: atomHead(f) }), 'título do átomo ' + fxName(f));
} finally { window.setTimeout = st; document.querySelectorAll('.nmenu').forEach(x => x.remove()); }
return { n, bad };"""


@v6
def t6_menus_sem_corte(c):
    """(revisão de design 2b, 2026-12-05, pedido: legibilidade 1º — os menus cortavam a explicação com "…"): TODO menu do botão
    direito — cada tipo de módulo, cada submenu ▸, o direito num knob e numa entrada, cena (no ar / próxima / outra) e o título
    de CADA átomo — mostra rótulo e explicação INTEIROS na largura do menu (o que não cabe em 2 linhas é encurtado no texto)."""
    if not c.js("return ctlStore().length"):
        c.js("newCtl({ kind: 'lfo' }, G6.viewPt(0.3, 0.7)); return 1")
        time.sleep(0.6)
    r = c.js(MENUS_SEM_CORTE)
    assert r['n'] > 150, f'mediu pouco texto ({r["n"]}): os menus nao abriram?'
    assert not r['bad'], f'{len(r["bad"])} texto(s) cortado(s) nos menus:\n  ' + '\n  '.join(r['bad'][:40])


@v6
def t6_contrato_dos_modulos(c):
    """(revisão de design, fase 3, 2026-12-05) o CONTRATO dos módulos (dash_data.MODULES, servido no /vocab) é o que o canvas TEM: cada
    módulo de verdade (fonte, átomos com B / memória / seletor, mistura, saída, alterador, relógio e som, MÃO) só tem portas, controles,
    família e itens de menu que estão no contrato — porta/controle/verbo novo entra no contrato primeiro."""
    import dash_data as D
    assert c.js("return VOCAB.modules") == json.loads(json.dumps(D.MODULES)), 'o /vocab nao serve o contrato do dash_data'
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src); let i = 0;
      for (const f of ['Misturar', 'Reação', 'Paleta', 'Contornar'].map(n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'))).filter(Boolean))
        newNode(ref, [40 + 700 * i++, 1400], newModule(f));
      newCtl({ kind: 'lfo' }, [40, 2000]); newCtl({ kind: 'adsr' }, [40, 2400]); newEvm([800, 2000]); newMao([1600, 2000]); tidy(); cvSig = ''; renderBoxes(); return 1""")
    time.sleep(1.2)
    r = c.js("""const M = VOCAB.modules, KIND = { src: 'fonte', atom: 'atomo', mix: 'mistura', out: 'saida' }, bad = [], seen = new Set();
      const norm = t => t.replace(/^(✓ |\\u2003)/, '').replace(/[ ▸…]+$/, '');
      const st = window.setTimeout; window.setTimeout = () => 0;
      const menu = (key, j) => { const m = menuOf(key, j); if (!m) return []; const L = [...m.querySelectorAll('.nm-it b')].map(b => norm(b.textContent)); m.remove(); return L; };
      try {
        for (const n of G6.scene.nodes){ const k = KIND[n.an ? 'atom' : n.L && n.L.kind ? n.L.kind : 'src']; seen.add(k); const C = M[k];
          const ports = Object.entries(n.ports || {}).filter(([p, v]) => Array.isArray(v) ? v.length : v).map(([p]) => p);
          if (n.cvj && Object.keys(n.cvj).length) ports.push('cv');
          for (const p of ports) if (!(p in C.entra) && !(p in C.sai)) bad.push(`${k} ${n.name}: porta ${p}`);
          for (const q of new Set((n.ctrls || []).map(q => q.kind))) if (!C.controles.includes(q)) bad.push(`${k} ${n.name}: controle ${q}`);
          if (!C.fam.includes(n.fam || 'outros')) bad.push(`${k} ${n.name}: familia ${n.fam}`);
          for (const t of menu(n.key, n.an ? 0 : -1)) if (!C.menu.includes(t)) bad.push(`${k} ${n.name}: menu "${t}"`); }
        ctlStore().forEach((q, j) => { const k = isAdsrCtl(q) ? 'adsr' : 'alterador'; seen.add(k); for (const t of menu(CTL_KEY, j)) if (!M[k].menu.includes(t)) bad.push(`${k}: menu "${t}"`); });
        if ((G6.scene.evms || []).length){ seen.add('evento'); for (const t of menu(EV_KEY, -1)) if (!M.evento.menu.includes(t)) bad.push(`evento: menu "${t}"`);
          const ev = EV_JACKS.map(x => x[0]).sort().join(), ct = Object.keys(M.evento.sai).sort().join(); if (ev !== ct) bad.push(`evento: jacks ${ev} != ${ct}`); }
        if ((G6.scene.maos || []).length){ seen.add('mao'); for (const t of menu(MAO_KEY, -1)) if (!M.mao.menu.includes(t)) bad.push(`mao: menu "${t}"`); }
        const an = G6.scene.nodes.find(q => q.an), kn = an && (an.ctrls.find(q => q.kind === 'knob' || q.kind === 'rot') || {}).kn;
        const out = G6.scene.nodes.find(q => (rowOf(q.key) || {}).kind === 'out' && (rowOf(q.key).layers || []).length);
        for (const it of [...(kn ? ctrlMenuItems({ key: an.key, j: 0, n: kn.n }, 'x') : []), ...(out ? ctrlMenuItems({ layer: 1, key: out.key, i: 0 }, 'x') : [])])
          if (!VOCAB.ctrl_menu.includes(it[0])) bad.push(`controle: menu "${it[0]}"`);
      } finally { window.setTimeout = st; document.querySelectorAll('.nmenu').forEach(x => x.remove()); }
      return { bad, seen: [...seen].sort() }""")
    assert r['seen'] == sorted(D.MODULES), f'o teste nao viu todo tipo de modulo: {r["seen"]}'
    assert not r['bad'], f'{len(r["bad"])} coisa(s) do canvas fora do CONTRATO (dash_data.MODULES):\n  ' + '\n  '.join(r['bad'][:30])



@v6
def t6_alvos_midi_dos_dados(c):
    """(rodada 5, 2026-12-23) os ALVOS DO MIDI dos módulos saem dos DADOS (regAlvos; era o build do G6, que registrava enquanto desenhava): todo
    controle que o mapa mostra tem alvo, a fonte de vídeo tem marca/agulha/▶/⇄/⏸ e o ▶▶ da lista, a imagem o fundo, o alterador a frequência,
    o botão e o ADSR os knobs; mexer pelo alvo muda a mesa; a escolha anda pra próxima opção; módulo apagado perde os alvos"""
    _mapa_monta(c, """const vf = (lastMedia.find(m => m.kind === 'video') || {}).file, ja = lastOverlays.find(o => o.file === vf);
      window.__vidId = ja ? ensureRowId(ja) : 'c' + rid(); if (!ja) entraNo({ file: vf, opacity: 1, id: __vidId, n: nextNo(), xy: [40, 2600] });
      rowOf(lastOverlays.find(o => o.id === __vidId).file).lista = [vf];
      lastMedia = [...lastMedia, { name: 'zz-alvo', file: 'default/zz-alvo.svg', kind: 'image', fit: 'fit', transition: '' }]; mediaTouched = now();
      window.__imgId = 'c' + rid(); entraNo({ file: 'default/zz-alvo.svg', opacity: 1, id: __imgId, n: nextNo(), xy: [40, 3000] });
      window.__esc = lastShaderList.find(f => isAtomFile(f) && metaOf(f).atom && Object.keys(metaOf(f).escolha || {}).length);
      newNode('@' + __mkId.Grao, [2800, 1400], newModule(__esc)); window.__escKey = chKey(lastOverlays[lastOverlays.length - 1]);
      newCtl({ kind: 'lfo' }, [40, 2000]); window.__lfo = ctlStore()[ctlStore().length - 1].id;
      newCtl({ kind: 'btn' }, [400, 2000]); window.__btn = ctlStore()[ctlStore().length - 1].id;
      newCtl({ kind: 'adsr' }, [800, 2000]); window.__adsr = ctlStore()[ctlStore().length - 1].id;""")
    try:
        time.sleep(1.3)
        r = c.js("""const d = MAPAV.dados(), falta = [];
          for (const r of Object.keys(d.G.nos)) for (const k of [...(d.G.nos[r].cs || []), ...(d.G.nos[r].en || []).map(e => e.c)]) if (k._o.id && !CTRL[k._o.id]) falta.push(r + ' ' + k.n + ' ' + k._o.id);
          const v = __vidId, quer = ['vini:' + v, 'vpos:' + v, 'vgo:' + v, 'vrev:' + v, 'vpau:' + v, 'vnext:' + v, 'fundo:' + __imgId, 'frq:' + __lfo, 'btn:' + __btn, 'bk:' + __btn + ':q',
            ...['a', 'd', 's', 'r'].map(k => 'bk:' + __adsr + ':' + k)];
          return { falta, semAlvo: quer.filter(id => !CTRL[id]), n: Object.keys(d.G.nos).length }""")
        assert r['n'] >= 6, f'o mapa devia ter as caixas da cena: {r}'
        assert not r['falta'], f"controle do mapa sem alvo MIDI: {r['falta'][:8]}"
        assert not r['semAlvo'], f"alvos que faltam: {r['semAlvo']}"
        # mexer pelo alvo muda a mesa: um knob (cont), a escolha (trig = a próxima), o ADSR
        r = c.js("""const s = stackOf(__mk.Paleta)[0], n = nodeKnobList(s).knobs.find(n => n !== 'opacity'), id = `bar:${__mk.Paleta}:${s.id || 0}:${n}`;
          CTRL[id].set(0.3); const k = Math.round(fxVal(__mk.Paleta, stackOf(__mk.Paleta)[0], n) * 100);
          const e = stackOf(__escKey)[0], en = Object.keys(metaOf(__esc).escolha)[0], eid = `bar:${__escKey}:${e.id || 0}:${en}`, N = metaOf(__esc).escolha[en].length;
          const i0 = Math.floor(fxVal(__escKey, e, en) * N); CTRL[eid].fire(); const i1 = Math.floor(fxVal(__escKey, stackOf(__escKey)[0], en) * N);
          CTRL['bk:' + __adsr + ':a'].set(0.8); const a = adsrOf(__adsr).a;
          return { k, kind: CTRL[eid].kind, i0, i1, N, a }""")
        assert r['k'] == 30, f'o alvo do knob devia mudar o valor: {r}'
        assert r['kind'] == 'trig' and r['i1'] == (r['i0'] + 1) % r['N'], f'a escolha pelo MIDI devia ir pra próxima opção: {r}'
        assert abs(r['a'] - 0.8) < 1e-6, f'o alvo do ADSR devia mudar o "sobe": {r}'
        # apagou o módulo = o alvo some (no máximo 1 s)
        gone = c.js("const s = stackOf(__escKey)[0], id = `bar:${__escKey}:${s.id || 0}:${Object.keys(metaOf(__esc).escolha)[0]}`; removeRow(__escKey); renderBoxes(); return id")
        time.sleep(1.3)
        assert not c.js(f"return !!CTRL[{json.dumps(gone)}]"), 'o módulo apagado devia perder o alvo do MIDI'
    finally:
        c.js("MAPAV.liga(false); lastMedia = lastMedia.filter(m => m.file !== 'default/zz-alvo.svg'); for (const o of lastOverlays.filter(o => o.file === 'default/zz-alvo.svg')) removeRow(chKey(o)); return 1")


@v6
def t6_mapa_topo(c):
    """(painel novo, PROMPT 3 rodada 2, 2026-12-22) o MAPA.topo sobre a mesa VIVA do dash: todo módulo de imagem que o canvas de hoje
    desenha (fonte, átomo, mistura, saída) vira uma caixa do mapa ou um solto, com a mesma chave; os alteradores, eventos e a MÃO NÃO
    (moram no Q, DECISOES 12-22); e o LY.monta monta a mesa na medida do clicável. O layout por dentro: tests/mapa_layout.py (node)."""
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src); let i = 0;
      for (const f of ['Misturar', 'Paleta', 'Contornar'].map(n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'))).filter(Boolean))
        newNode(ref, [40 + 700 * i++, 1400], newModule(f));
      newCtl({ kind: 'lfo' }, [40, 2000]); newEvm([800, 2000]); newMao([1600, 2000]); cvSig = ''; renderBoxes(); return 1""")
    time.sleep(1)
    r = c.js("""const T = MAPA.topo(lastOverlays, lastBindings, catOf), chaves = new Set(Object.values(T.un).map(u => u.key));
      const desenha = G6.scene.nodes.map(n => n.key), falta = desenha.filter(k => !chaves.has(k));
      const G = MAPA.veste(T, (u, r) => ({ nm: r, cs: [] }), (u, x, de) => ({ nm: de, md: 'normal', c: { n: 'opac.', v: 100, q: 'mao', r: '' } }));
      const L = MAPA.LY.monta(G, { foco: Object.keys(G.nos)[0], Wm: 1406, Hm: 687 });
      return { falta, caixas: Object.keys(G.nos).length, soltos: G.soltos.length, monta: !!L, ctl: [...chaves].filter(k => /^~|^ctl/.test(k)),
        nos: desenha.length }""")
    assert not r['falta'], f"o canvas desenha módulos que o mapa perdeu: {r['falta']}"
    assert not r['ctl'], f"alterador no mapa (devia morar no Q): {r['ctl']}"
    assert r['monta'], 'o LY.monta não montou a mesa viva'
    assert r['caixas'] + r['soltos'] >= r['nos'], r

@v6
def t6_mapa_desenho(c):
    """(painel novo, PROMPT 3 rodada 3, 2026-12-22) o MAPA NOVO desenhado no dash: o botão "mapa novo" troca as colunas pelo mapa (e volta)
    e fica guardado (reabrir = como estava); toda caixa do grafo aparece (ou dobrada), nenhuma em cima de outra nem fora do mapa, cada
    uma com a tela da prévia; o controle ligado num alterador mostra a etiqueta dele; 2 cliques numa caixa abre a LENTE e a barra dela
    arrasta o valor de verdade (o mesmo dado do canvas); a escolha troca no clique; "quem mexe" lista os movimentos; com o canvas
    escondido, um módulo novo segue virando alvo do MIDI (o G6 monta a cena mesmo escondido)."""
    sh = "MAPAV.sh"
    try:
        c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
          const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
          const antes = new Set(lastOverlays.map(chKey)), novo = m => { newNode(ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
            (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
          window.__mk = {}; novo('Paleta'); novo('Contornar'); newCtl({ kind: 'lfo' }, [40, 2000]); cvSig = ''; renderBoxes(); return 1""")
        time.sleep(0.6)
        c.js("linkMv(__mk.Paleta, 0, 'matiz', ctlStore()[ctlStore().length - 1].id); return 1")
        time.sleep(0.4)
        c.click(*c.js("const r = document.getElementById('mapa-btn').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]"))
        time.sleep(0.8)
        r = c.js(f"""const d = MAPAV.dados(), sh = {sh}, cx = [...sh.querySelectorAll('.bx')], m = sh.getElementById('main').getBoundingClientRect();
          const R = e => {{ const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }}, cai = cx.map(R), ruim = [];
          for (let i = 0; i < cai.length; i++){{ const a = cai[i]; if (a[0] < m.left - 1 || a[2] > m.right + 1 || a[1] < m.top - 1 || a[3] > m.bottom + 1) ruim.push('fora ' + cx[i].dataset.id);
            for (let j = i + 1; j < cai.length; j++){{ const b = cai[j]; if (a[0] < b[2] - 1 && b[0] < a[2] - 1 && a[1] < b[3] - 1 && b[1] < a[3] - 1) ruim.push(cx[i].dataset.id + ' x ' + cx[j].dataset.id); }} }}
          return {{ mapa: document.body.classList.contains('mapa'), grid: getComputedStyle(document.getElementById('grid')).display, ls: LS.get('mapaNovo'),
            faltam: Object.keys(d.G.nos).filter(r => !d.L.caixas[r] && !(d.L.rep || {{}})[r]), ruim, nos: Object.keys(d.G.nos).length,
            telas: sh.querySelectorAll('.bx:not(.dobra) .th canvas').length, cheias: sh.querySelectorAll('.bx:not(.dobra)').length,
            lfo: [...sh.querySelectorAll('.tg.alt')].map(e => e.textContent) }}""")
        assert r['mapa'] and r['grid'] == 'none' and r['ls'] is True, f'o botão devia trocar as colunas pelo mapa e guardar: {r}'
        assert r['nos'] >= 4 and not r['faltam'], f"caixa do grafo sem lugar no mapa: {r['faltam']}"
        assert not r['ruim'], f"caixa em cima de caixa / fora do mapa: {r['ruim'][:4]}"
        assert r['telas'] == r['cheias'], f"toda caixa tem a tela da prévia: {r['telas']} de {r['cheias']}"
        assert any(t.startswith('LFO') for t in r['lfo']), f"o matiz ligado no LFO devia mostrar a etiqueta dele: {r['lfo']}"
        def dois(m):   # 2 cliques no título da caixa do módulo novo m (o rótulo dela pela chave)
            x, y = c.js(f"""const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk['{m}']);
              const b = {sh}.querySelector(`.bx[data-id="${{r}}"] h3`).getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]""")
            c.click(x, y)
            c.click(x, y, clicks=2)
        dois('Contornar')
        time.sleep(0.5)
        bar = c.js(f"""const r = [...{sh}.querySelectorAll('.painel .r')].find(r => r.querySelector('.n').textContent === 'limiar');
          const b = r.querySelector('.bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]""")
        assert bar, 'a lente da caixa devia abrir com 2 cliques'
        c.drag([(bar[0] + bar[2] * 0.2, bar[1]), (bar[0] + bar[2] * 0.75, bar[1])])
        time.sleep(0.4)
        v = c.js("return knobV(__mk.Contornar, stackOf(__mk.Contornar)[0], 'limiar')")
        assert abs(v - 0.75) < 0.03, f'arrastar a barra da lente devia levar o limiar a 0,75: {v}'
        dois('Paleta')
        time.sleep(0.5)
        op = c.js(f"""const r = [...{sh}.querySelectorAll('.painel .r')].find(r => r.querySelector('.n').textContent === 'paleta');
          const o = r && r.querySelector('[data-op="2"]'); if (!o) return null; const b = o.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]""")
        assert op, 'a escolha da paleta devia aparecer na lente com as opções'
        c.click(*op)
        time.sleep(0.4)
        v = c.js("return knobV(__mk.Paleta, stackOf(__mk.Paleta)[0], 'paleta')")
        assert abs(v - 0.625) < 0.01, f'clicar na 3ª opção devia escolher "mar" (0,625): {v}'
        c.click(*c.js(f"const r = {sh}.querySelector('[data-a=qm]').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]"))
        time.sleep(0.5)
        q = c.js(f"return [...{sh}.querySelectorAll('.nq .tg')].map(e => e.textContent)")
        assert any(t.startswith('LFO') for t in q), f'"quem mexe" devia listar o LFO: {q}'
        c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src), antes = new Set(lastOverlays.map(chKey));
          newNode(ref, [2100, 1400], newModule(lastShaderList.find(x => x.endsWith('/Grao.frag')))); window.__gk = lastOverlays.map(chKey).find(k => !antes.has(k)); return 1""")
        time.sleep(0.6)
        ok = c.js("return !!__gk && Object.keys(CTRL).some(id => id.startsWith('bar:' + __gk + ':'))")
        assert ok, 'com o canvas escondido, o módulo novo devia virar alvo do MIDI (CTRL bar:…)'
        v6_open(c)   # REABRIR = como estava
        time.sleep(0.6)
        assert c.js("return document.body.classList.contains('mapa') && MAPAV.on"), 'reabrir o dash devia voltar no mapa novo'
        c.click(*c.js("const r = document.getElementById('mapa-btn').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]"))
        time.sleep(0.6)
        r = c.js("return { grid: getComputedStyle(document.getElementById('grid')).display, mapa: getComputedStyle(document.getElementById('mapa')).display, ls: LS.get('mapaNovo') }")
        assert r['grid'] != 'none' and r['mapa'] == 'none' and r['ls'] is False, f'o botão de novo devia voltar ao canvas: {r}'
    finally:
        c.js("MAPAV.liga(false); return 1")


def tecm(c, key, code=None, vk=0, mods=0, sobe=True):   # uma tecla de verdade (CDP), com o code certo (Digit1, ArrowLeft…); mods: 2 Ctrl, 8 Shift
    code = code or ('Key' + key.upper() if len(key) == 1 and key.isalpha() else key)
    vk = vk or (ord(key.upper()) if len(key) == 1 else {'Enter': 13, 'Escape': 27, 'Delete': 46, 'ArrowLeft': 37, 'ArrowUp': 38, 'ArrowRight': 39, 'ArrowDown': 40}.get(key, 0))
    c.send('Input.dispatchKeyEvent', type='keyDown', key=key, code=code, windowsVirtualKeyCode=vk, modifiers=mods)
    if sobe:
        c.send('Input.dispatchKeyEvent', type='keyUp', key=key, code=code, windowsVirtualKeyCode=vk, modifiers=mods)
    time.sleep(0.12)


@v6
def t6_mapa_teclado(c):
    """(painel novo, PROMPT 3 rodada 4, 2026-12-22) o TECLADO do mapa novo (as teclas do clicável aprovado): setas andam entre as caixas e os
    controles; − = mudam o valor de verdade (Shift = 10); 1–5 pulam pro nível; Z abre a lente, Q quem mexe (← → escolhe), Esc fecha;
    Ctrl+K = a paleta (digitar filtra, Enter vai até a etapa); Enter = ligar um efeito DEPOIS (no meio do fio: quem lia a etapa passa a ler o
    novo); 0 liga/desliga; Shift+Del apaga; X pausa e Del solta o movimento; M = learn de um tiro no controle em foco; B segurado = o
    botão do controle; ? = as teclas, nenhuma com dois donos; P (PRÉ) e as letras de cena seguem no teclado de sempre."""
    sh = "MAPAV.sh"
    a0, cenas_feitas = c.js("return activeScene"), False
    try:
        c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
          const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
          const antes = new Set(lastOverlays.map(chKey)), novo = m => { newNode(ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
            (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
          window.__mk = {}; novo('Paleta'); novo('Contornar'); newCtl({ kind: 'lfo' }, [40, 2000]); newCtl(ctlItems().find(i => i.name === 'botão').spec, [400, 2000]);
          window.__lfo = ctlStore()[ctlStore().length - 2].id; window.__bot = ctlStore()[ctlStore().length - 1].id; cvSig = ''; renderBoxes(); return 1""")
        time.sleep(0.6)
        c.js("""linkMv(__mk.Paleta, 0, 'matiz', __lfo); linkMv(__mk.Contornar, 0, 'espessura', __bot);
          const antes = new Set(lastOverlays.map(chKey)); newNode('@' + ensureRowId(rowOf(__mk.Contornar)), [1500, 1400], newModule(lastShaderList.find(x => x.endsWith('/Grao.frag'))));
          __mk.Grao = lastOverlays.map(chKey).find(k => !antes.has(k)); MAPAV.liga(true); return 1""")   # (o Grão lê o Contornar: o Enter liga no meio desse fio)
        time.sleep(0.9)
        rot = lambda m: c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk['{m}'])")
        est = lambda: c.js("return MAPAV.estado()")
        # foco e setas
        c.js(f"MAPAV.focaEm({json.dumps(rot('Contornar'))}); return 1"); time.sleep(0.3)
        e0 = est()
        assert e0['foco']['id'] == rot('Contornar') and e0['foco']['ci'] == 0, f'focaEm devia pôr o foco na caixa: {e0}'
        tecm(c, 'ArrowDown')
        assert est()['foco']['ci'] == 1, f'↓ devia ir pro 2º controle: {est()}'
        tecm(c, 'ArrowUp')
        k = est()['k']
        assert k and est()['foco']['ci'] == 0, f'↑ devia voltar pro 1º controle: {est()}'
        # − = : o valor
        acha = "return knobsOf(stackOf(__mk.Contornar)[0].file).find(n => knobLabel(n) === MAPAV.estado().k.n && !(stackOf(__mk.Contornar)[0].mod || {})[n]) || null"
        nome = c.js(acha)
        for _ in range(6):   # desce até um knob comum sem movimento (o 1º é a opacidade = o fader; a espessura segue o botão)
            if nome:
                break
            tecm(c, 'ArrowDown'); nome = c.js(acha)
        assert nome, f"o Contornar devia ter um knob sem movimento: {est()}"
        N = json.dumps(nome)
        v0 = c.js(f"return knobV(__mk.Contornar, stackOf(__mk.Contornar)[0], {N})")
        if v0 > 0.8:
            tecm(c, '-', 'Minus', 189, 8); tecm(c, '-', 'Minus', 189, 8); tecm(c, '-', 'Minus', 189, 8)
            v0 = c.js(f"return knobV(__mk.Contornar, stackOf(__mk.Contornar)[0], {N})")
        tecm(c, '=', 'Equal', 187)
        v1 = c.js(f"return knobV(__mk.Contornar, stackOf(__mk.Contornar)[0], {N})")
        tecm(c, '+', 'Equal', 187, 8)
        v2 = c.js(f"return knobV(__mk.Contornar, stackOf(__mk.Contornar)[0], {N})")
        assert abs(v1 - v0 - 0.01) < 0.002 and abs(v2 - v1 - 0.10) < 0.002, f'= devia subir 1 e Shift+= 10: {v0} → {v1} → {v2}'
        time.sleep(0.5)
        assert c.js(f"return Math.abs(lastBindings[__mk.Contornar].shaders[0].fx[{N}] - {v2}) < 0.002"), 'o valor mudado pela tecla devia ir pros dados (gravado)'
        # → ← andam entre caixas; 1–5 = nível
        tecm(c, 'ArrowLeft')
        assert est()['foco']['id'] != rot('Contornar'), f'← devia sair da caixa: {est()}'
        tecm(c, '5', 'Digit5', 53)
        nv = c.js("const d = MAPAV.dados(); return d.G.nos[d.foco.id].nv")
        assert nv == 5, f'5 devia pular pra SAÍDA: nível {nv}'
        tecm(c, '1', 'Digit1', 49)
        assert c.js("const d = MAPAV.dados(); return d.G.nos[d.foco.id].nv") == 1, '1 devia pular pra uma FONTE'
        # Z, Q, Esc
        tecm(c, 'z')
        assert est()['painel'] == 'lente', f'Z devia abrir a lente: {est()}'
        tecm(c, 'z')
        assert est()['painel'] is None, 'Z de novo devia fechar a lente'
        tecm(c, 'q')
        e = est(); assert e['painel'] == 'qm', f'Q devia abrir quem mexe: {e}'
        n_mv = c.js(f"return {sh}.querySelectorAll('.nq').length")
        if n_mv > 1:
            q0 = e['qmSel']; tecm(c, 'ArrowRight')
            assert est()['qmSel'] == (q0 + 1) % n_mv, f'→ no Q devia escolher o próximo movimento: {est()}'
        tecm(c, 'Escape')
        assert est()['painel'] is None, 'Esc devia fechar quem mexe'
        # Ctrl+K: a paleta acha a etapa
        tecm(c, 'k', mods=2)
        assert (est()['pal'] or {}).get('modo') == 'tudo', f'Ctrl+K devia abrir a paleta: {est()}'
        c.send('Input.insertText', text=rot('Contornar') + ' contornar'); time.sleep(0.3)
        assert est()['pal']['n'] >= 1, f'digitar devia filtrar: {est()}'
        tecm(c, 'Enter'); time.sleep(0.3)
        assert est()['pal'] is None and est()['foco']['id'] == rot('Contornar'), f'Enter na paleta devia ir até o Contornar: {est()}'
        # Enter: ligar um efeito DEPOIS, no meio do fio
        leitores = c.js("""const d = MAPAV.dados(), U = d.T.un, uid = r => U[r].uid, quem = r => Object.keys(U).filter(x => U[x].a === uid(r) || U[x].b === uid(r) || (U[x].L || []).some(l => l.a === uid(r))).map(x => (U[x].it ? U[x].it.id : U[x].key) + '|' + U[x].file), cont = Object.keys(d.G.nos).find(r => U[r].key === __mk.Contornar); return quem(cont)""")
        assert leitores, 'alguém devia ler o Contornar (a saída da faixa)'
        tecm(c, 'Enter')
        assert (est()['pal'] or {}).get('modo') == 'ligar', f'Enter devia abrir a lista de efeitos: {est()}'
        c.send('Input.insertText', text='neon'); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(0.6)
        r = c.js("""const d = MAPAV.dados(), U = d.T.un, uid = r => U[r].uid, quem = r => Object.keys(U).filter(x => U[x].a === uid(r) || U[x].b === uid(r) || (U[x].L || []).some(l => l.a === uid(r))).map(x => (U[x].it ? U[x].it.id : U[x].key) + '|' + U[x].file), cont = Object.keys(d.G.nos).find(r => U[r].key === __mk.Contornar); const u = U[d.foco.id];
          return { file: u.file || '', le: u.a === uid(cont), depois: quem(d.foco.id), key: u.key, j: u.j }""")
        assert r['file'].endswith('/Neon.frag') and r['le'], f'o Neon devia nascer em foco, lendo o Contornar: {r}'
        assert sorted(r['depois']) == sorted(leitores), f'quem lia o Contornar devia passar a ler o Neon: {leitores} → {r["depois"]}'
        NK_, NJ = json.dumps(r['key']), r['j']
        # 0 liga/desliga; Shift+Del apaga
        tecm(c, '0', 'Digit0', 48); time.sleep(0.4)
        assert c.js(f"return (stackOf({NK_})[{NJ}] || {{}}).off") == 1, '0 devia desligar a etapa em foco'
        tecm(c, '0', 'Digit0', 48); time.sleep(0.4)
        assert not c.js(f"return (stackOf({NK_})[{NJ}] || {{}}).off"), '0 de novo devia ligar'
        tecm(c, 'Delete', 'Delete', 46, 8); time.sleep(0.6)
        assert not c.js("return Object.values(lastBindings).some(b => (b.shaders || []).some(s => /Neon\\.frag$/.test(s.file) && s.id && !window.__tinha))"), 'Shift+Del devia apagar o Neon'
        assert sorted(c.js("""const d = MAPAV.dados(), U = d.T.un, uid = r => U[r].uid, quem = r => Object.keys(U).filter(x => U[x].a === uid(r) || U[x].b === uid(r) || (U[x].L || []).some(l => l.a === uid(r))).map(x => (U[x].it ? U[x].it.id : U[x].key) + '|' + U[x].file), cont = Object.keys(d.G.nos).find(r => U[r].key === __mk.Contornar); return quem(cont)""")) == sorted(leitores), 'apagar o Neon devia fechar o fio de volta no Contornar'
        # X pausa, Del solta (o matiz da Paleta no LFO)
        c.js("const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk.Paleta), ci = d.G.nos[r].cs.findIndex(k => k._o.id.endsWith(':matiz')); MAPAV.focaEm(r, ci); return 1")
        time.sleep(0.3)
        assert est()['k']['q'] == 'alt', f'o matiz devia estar no LFO: {est()["k"]}'
        tecm(c, 'x'); time.sleep(0.3)
        assert c.js("return stackOf(__mk.Paleta)[0].mod.matiz.pausa") == 1, 'X devia pausar o movimento do controle em foco'
        tecm(c, 'x'); time.sleep(0.3)
        assert not c.js("return stackOf(__mk.Paleta)[0].mod.matiz.pausa"), 'X de novo devia soltar a pausa'
        tecm(c, 'Delete'); time.sleep(0.4)
        assert not c.js("return !!(stackOf(__mk.Paleta)[0].mod || {}).matiz"), 'Del devia soltar o movimento do controle'
        # L = quem mexe aqui: liga de volta no LFO que já está na cena
        tecm(c, 'l'); time.sleep(0.3)
        assert (est()['pal'] or {}).get('modo') == 'mexe', f'L devia abrir "quem mexe aqui": {est()}'
        c.send('Input.insertText', text='já na cena lfo'); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(0.5)
        assert c.js("return ((stackOf(__mk.Paleta)[0].mod || {}).matiz || {}).id") == c.js("return __lfo"), 'L › o LFO da cena devia ligar no matiz'
        assert est()['k']['q'] == 'alt', f'o controle devia mostrar o LFO de novo: {est()["k"]}'
        # M = learn de um tiro no controle em foco
        tecm(c, 'm'); time.sleep(0.3)
        r = c.js("return [!!MIDI.um, MIDI.armed, MAPAV.estado().k.id]")
        assert r[0] and r[1] == r[2], f'M devia armar o learn de um tiro no controle em foco: {r}'
        tecm(c, 'm'); time.sleep(0.3)
        assert not c.js("return MIDI.learn"), 'M de novo devia desistir'
        # B segurado = o botão do controle em foco (a espessura do Contornar segue o botão)
        c.js("const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk.Contornar), ci = d.G.nos[r].cs.findIndex(k => k._o.id.endsWith(':espessura')); MAPAV.focaEm(r, ci); return 1")
        time.sleep(0.3)
        tecm(c, 'b', sobe=False); time.sleep(0.2)
        assert c.js("return btnHeld(__bot).on") is True, 'B segurado devia apertar o botão do controle em foco'
        c.send('Input.dispatchKeyEvent', type='keyUp', key='b', code='KeyB', windowsVirtualKeyCode=66); time.sleep(0.2)
        assert c.js("return btnHeld(__bot).on") is False, 'soltar o B devia soltar o botão'
        # ? = as teclas (nenhuma com dois donos); Esc fecha
        tecm(c, '?', 'Slash', 191, 8)
        assert est()['aj'] and c.js("return MAPAV.donoRepetido()") is None, 'a lista de teclas abre, nenhuma com dois donos'
        tecm(c, 'Escape')
        assert not est()['aj'], 'Esc devia fechar a lista de teclas'
        # trocar a imagem da fonte pela paleta (Ctrl+K › "trocar a fonte" › o arquivo)
        assert c.js("return lastMedia.length") >= 1, 'a pasta de mídia dos gestos devia ter um arquivo'
        c.js("""const d = MAPAV.dados(), U = d.T.un; if (!Object.keys(d.G.nos).some(r => U[r].kind === 'src' && !isTapKey(U[r].file) && lastMedia.some(m => m.file !== U[r].file))){
          entraNo({ file: 'webcam:/dev/video0', opacity: 1, id: 'c' + rid(), n: nextNo(), xy: [40, 2600] }); sendOverlays(true); } return 1""")   # (a suíte pode ter deixado a cena sem fonte de arquivo)
        time.sleep(0.5)
        alvo = c.js("""const d = MAPAV.dados(), U = d.T.un, r = Object.keys(d.G.nos).find(r => U[r].kind === 'src' && !isTapKey(U[r].file) && lastMedia.some(m => m.file !== U[r].file));
          const o = r && lastMedia.find(m => m.file !== U[r].file); return r ? [r, U[r].row.id || '', o.file] : null""")
        assert alvo, 'a cena de teste devia ter uma fonte de arquivo e outra mídia'
        if alvo:
            c.js(f"if (!rowOf(MAPAV.dados().T.un[{json.dumps(alvo[0])}].key).id) ensureRowId(rowOf(MAPAV.dados().T.un[{json.dumps(alvo[0])}].key)); MAPAV.focaEm({json.dumps(alvo[0])}); return 1")
            rid_ = c.js(f"return MAPAV.dados().T.un[{json.dumps(alvo[0])}].row.id"); time.sleep(0.3)
            tecm(c, 'k', mods=2); c.send('Input.insertText', text='trocar a fonte'); time.sleep(0.3); tecm(c, 'Enter'); time.sleep(0.3)
            assert (est()['pal'] or {}).get('modo') == 'fonte', f'"trocar a fonte" na paleta devia abrir a lista de mídia: {est()}'
            c.send('Input.insertText', text=alvo[2]); time.sleep(0.3); tecm(c, 'Enter')
            ok = False
            for _ in range(20):
                if c.js(f"return (lastOverlays.find(o => o.id === {json.dumps(rid_)}) || {{}}).file") == alvo[2]:
                    ok = True; break
                time.sleep(0.15)
            assert ok, f'a fonte em foco devia passar a mostrar {alvo[2]}'
        # P (PRÉ) e GO (Espaço) seguem no teclado de sempre, com o mapa aberto (duas cenas de teste)
        cenas_do_pre(c, 'mt-a', 'mt-b'); cenas_feitas = True
        c.js("MAPAV.liga(true); return 1"); time.sleep(0.5)
        tecm(c, 'p'); time.sleep(0.8)
        assert c.js("return PRE.quer") is True, 'P devia ligar o PRÉ com o mapa aberto'
        tecm(c, 'p'); time.sleep(0.8)
        assert c.js("return PRE.quer") is False, 'P de novo devia sair do PRÉ'
        c.js("cueScene('mt-b'); return 1"); time.sleep(0.6)
        tecm(c, ' ', 'Space', 32); time.sleep(1.5)
        assert c.js("return noAr") == 'mt-b', f'Espaço (GO) devia pôr a PRÓXIMA no ar com o mapa aberto: {c.js("return [noAr, lastCue]")}'
    finally:
        c.js("MAPAV.liga(false); if (MIDI.learn) setLearn(false); if (PRE.quer) preLiga(false); return 1")
        if cenas_feitas:
            tira_cenas(c, a0, 'mt-a', 'mt-b')


@v6
def t6_mapa_q_blocos(c):
    """(painel novo, falta antes da rodada 5, 2026-12-22) o Q com os BLOCOS DE VERDADE: um bloco por fonte de movimento — o alterador (também o
    solto, sem alvo), o botão com ADSR, o ADSR no fio, o evento com as ações dele e a MÃO; Z no bloco abre a LENTE DELE: o LFO com o que faz,
    a forma, a frequência (− = muda a parada; "conta em" troca batidas ↔ Hz), a faixa de cada alvo (− = anda, [ ] abre e fecha, ⇅ inverte, X pausa
    só ela, Del solta só ela); o botão com o APERTA, o jeito, a curva e os knobs da forma; a entrada do ADSR pela lista; o evento troca pela lista
    e Del solta; a MÃO com os faders e os pads como linhas; Shift+Del no Q tira o bloco; 2 cliques num bloco abrem a lente; arrastar a barra
    da lente muda o valor; M na linha da frequência arma o learn dela. Tudo conferido nos DADOS (gravados)."""
    sh = "MAPAV.sh"
    tinha_mao = c.js("return maoStore().length > 0")
    def foto(nome):   # FOTOQ=<pasta>: as fotos de cada estado (conferir o desenho a olho)
        if os.environ.get('FOTOQ'):
            time.sleep(0.4); open(os.path.join(os.environ['FOTOQ'], nome + '.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    try:
        c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
          const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
          const antes = new Set(lastOverlays.map(chKey)), novo = m => { newNode(ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
            (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
          window.__mk = {}; novo('Paleta'); novo('Contornar');
          newCtl({ kind: 'lfo' }, [40, 2000]); window.__lfo = ctlStore()[ctlStore().length - 1].id;
          newCtl(ctlItems().find(i => i.name === 'botão').spec, [400, 2000]); window.__bot = ctlStore()[ctlStore().length - 1].id;
          newCtl({ kind: 'adsr' }, [800, 2000]); window.__adsr = ctlStore()[ctlStore().length - 1].id;
          newCtl({ kind: 'lfo' }, [1200, 2000]); window.__solto = ctlStore()[ctlStore().length - 1].id; cvSig = ''; renderBoxes(); return 1""")
        time.sleep(0.6)
        c.js("""linkMv(__mk.Paleta, 0, 'matiz', __lfo); linkMv(__mk.Contornar, 0, 'espessura', __bot); linkAdsr(__adsr, __lfo);
          const s = stackOf(__mk.Contornar)[0]; s.acao = Object.assign({}, s.acao, { alterna: 'kick' }); sendBindings(true); MAPAV.liga(true); return 1""")
        time.sleep(0.9)
        est = lambda: c.js("return MAPAV.estado()")
        def bloco(chave):   # ← → até o bloco (no Q ou na lente do bloco)
            for _ in range(30):
                if (est()['bloco'] or {}).get('chave') == chave:
                    return
                tecm(c, 'ArrowRight')
            raise AssertionError(f'não achei o bloco {chave}: {est()["blocos"]}')
        def linha(pre):   # ↑ ↓ até a linha da lente que começa com pre ("tipo:nome")
            for _ in range(40):
                e = est()['ql']
                i = next((k for k, t in enumerate(e['linhas']) if t.startswith(pre)), None)
                assert i is not None, f'a lente devia ter a linha {pre}: {e["linhas"]}'
                if e['ci'] == i:
                    return
                tecm(c, 'ArrowDown' if e['ci'] < i else 'ArrowUp')
            raise AssertionError(f'não cheguei na linha {pre}')
        sinal = lambda v: c.js(f"return (ctlStore().find(x => x.id === {v}) || {{}}).mod.sinal")
        # Q: os blocos de verdade
        c.js(f"MAPAV.focaEm(Object.keys(MAPAV.dados().G.nos)[0]); return 1"); time.sleep(0.2)
        tecm(c, 'q'); time.sleep(0.3)
        e = est(); ch = e['blocos']
        assert e['painel'] == 'qm', f'Q devia abrir quem mexe: {e}'
        foto('1-q')
        for k in ['c:' + c.js("return __lfo"), 'c:' + c.js("return __bot"), 'c:' + c.js("return __adsr"), 'c:' + c.js("return __solto"), 'ev:kick']:
            assert k in ch, f'o Q devia ter o bloco {k} (também o alterador solto e o evento): {ch}'
        # o LFO: Z abre a lente DELE
        bloco('c:' + c.js("return __lfo"))
        assert est()['bloco']['alvos'] == 1, f'o LFO move 1 (o matiz): {est()["bloco"]}'
        tecm(c, 'z'); time.sleep(0.3)
        e = est()
        assert e['painel'] == 'qml' and e['ql'], f'Z no Q devia abrir a lente do bloco: {e}'
        for pre in ['esc:faz', 'lista:forma', 'passos:frequência', 'esc:conta em', 'faixa:']:
            assert any(t.startswith(pre) for t in e['ql']['linhas']), f'a lente do LFO devia ter {pre}: {e["ql"]["linhas"]}'
        assert c.js(f"return !!{sh}.querySelector('.painel.ql .qv canvas')"), 'a lente do LFO devia mostrar o traço do sinal'
        foto('2-lfo')
        linha('passos:frequência')
        r0 = sinal('__lfo')['lfo'].get('r', 4)
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        r1 = sinal('__lfo')['lfo']['r']
        assert r1 == r0 / 2, f'= na frequência devia ir pra parada mais rápida: {r0} → {r1}'
        assert c.js("return stackOf(__mk.Paleta)[0].mod.matiz.lfo.r") == r1, 'a frequência nova devia chegar no knob ligado (o mesmo movimento)'
        tecm(c, 'm'); time.sleep(0.3)
        r = c.js("return [!!MIDI.um, MIDI.armed]")
        assert r[0] and r[1] == 'frq:' + c.js("return __lfo"), f'M na linha da frequência devia armar o learn dela: {r}'
        tecm(c, 'm'); time.sleep(0.3)
        linha('esc:conta em')
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        assert sinal('__lfo')['lfo'].get('hz'), f'"conta em" = segundos devia pôr o LFO em Hz: {sinal("__lfo")}'
        tecm(c, '-', 'Minus', 189); time.sleep(0.5)
        assert not sinal('__lfo')['lfo'].get('hz') and sinal('__lfo')['lfo'].get('r'), 'de novo devia voltar pra batidas'
        # a faixa do alvo: − = anda, [ ] fecha, ⇅ inverte, X pausa só ela, Del solta só ela
        linha('faixa:')
        lh = lambda: c.js("const m = stackOf(__mk.Paleta)[0].mod.matiz; return [m.lo, m.hi]")
        lo0, hi0 = lh()
        if max(lo0, hi0) > 0.9:
            tecm(c, '-', 'Minus', 189, 8); tecm(c, '-', 'Minus', 189, 8); time.sleep(0.5); lo0, hi0 = lh()
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        lo1, hi1 = lh()
        assert abs(lo1 - lo0 - 0.01) < 0.002 and abs(hi1 - hi0 - 0.01) < 0.002, f'= na faixa devia andar a faixa inteira: {[lo0, hi0]} → {[lo1, hi1]}'
        tecm(c, '[', 'BracketLeft', 219); time.sleep(0.5)
        lo2, hi2 = lh()
        assert abs((hi2 - lo2) - (hi1 - lo1 - 0.02)) < 0.003, f'[ devia fechar a faixa 2: {[lo1, hi1]} → {[lo2, hi2]}'
        x, y = c.js(f"const b = {sh}.querySelector('.painel.ql .r.cf [data-qa=inv]').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")
        c.click(x, y); time.sleep(0.5)
        lo3, hi3 = lh()
        assert lo3 > hi3, f'⇅ devia inverter a faixa: {[lo2, hi2]} → {[lo3, hi3]}'
        tecm(c, 'x'); time.sleep(0.4)
        assert c.js("return stackOf(__mk.Paleta)[0].mod.matiz.pausa") == 1, 'X na linha da faixa devia pausar SÓ essa ligação'
        tecm(c, 'x'); time.sleep(0.4)
        tecm(c, 'Delete'); time.sleep(0.5)
        assert not c.js("return !!(stackOf(__mk.Paleta)[0].mod || {}).matiz"), 'Del na linha da faixa devia soltar essa ligação'
        assert c.js("return ctlStore().some(x => x.id === __lfo)"), 'soltar a faixa não tira o alterador'
        c.js("undo(); return 1"); time.sleep(0.5)
        assert c.js("return ((stackOf(__mk.Paleta)[0].mod || {}).matiz || {}).id") == c.js("return __lfo"), 'Ctrl+Z devia voltar a ligação'
        # o botão com ADSR: a curva, o APERTA (B), o jeito, os knobs da forma
        bloco('c:' + c.js("return __bot"))
        e = est()
        assert e['painel'] == 'qml', f'← → na lente do bloco segue na lente: {e}'
        for pre in ['apertar:aperto', 'esc:jeito', 'esc:forma', 'num:quanto', 'num:sobe', 'num:assenta', 'num:nível', 'num:cai', 'faixa:']:
            assert any(t.startswith(pre) for t in e['ql']['linhas']), f'a lente do botão devia ter {pre}: {e["ql"]["linhas"]}'
        time.sleep(0.3)
        assert c.js(f"return !!{sh}.querySelector('.painel.ql .qv .cv svg rect')"), 'o botão com ADSR devia mostrar a curva'
        foto('3-botao')
        tecm(c, 'b', sobe=False); time.sleep(0.2)
        assert c.js("return btnHeld(__bot).on") is True, 'B na lente do botão devia apertar'
        c.send('Input.dispatchKeyEvent', type='keyUp', key='b', code='KeyB', windowsVirtualKeyCode=66); time.sleep(0.2)
        assert c.js("return btnHeld(__bot).on") is False, 'soltar o B devia soltar'
        linha('num:sobe')
        a0 = c.js("return btnOf(__bot).a")
        tecm(c, '=', 'Equal', 187); time.sleep(0.6)
        assert abs(c.js("return btnOf(__bot).a") - a0 - 0.01) < 0.002, 'o "sobe" devia subir 1 (gravado na receita)'
        linha('esc:jeito')
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        assert c.js("return btnOf(__bot).g") == 0, 'o jeito devia virar "disparar"'
        # arrastar a barra do "quanto" na lente
        linha('num:quanto')
        bar = c.js(f"const b = {sh}.querySelector('.painel.ql .r.cf .bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
        c.drag([(bar[0] + bar[2] * 0.9, bar[1]), (bar[0] + bar[2] * 0.4, bar[1])]); time.sleep(0.5)
        assert abs(c.js("return btnOf(__bot).q") - 0.4) < 0.03, f'arrastar o "quanto" devia levar a 0,4: {c.js("return btnOf(__bot).q")}'
        # o ADSR no fio: a entrada pela lista
        bloco('c:' + c.js("return __adsr"))
        linha('lista:entrada')
        foto('4-adsr')
        assert sinal('__adsr').get('ent') == c.js("return __lfo"), 'o ADSR lia o LFO'
        tecm(c, 'Enter'); time.sleep(0.3)
        assert (est()['pal'] or {}).get('modo') == 'opcao', f'Enter na lista devia abrir as opções: {est()}'
        c.send('Input.insertText', text='nenhuma'); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(0.5)
        assert not sinal('__adsr').get('ent'), 'escolher "nenhuma" devia tirar a entrada do ADSR'
        # o evento: a lista troca o evento (o bloco segue), Del solta
        bloco('ev:kick')
        e = est()
        assert e['ql']['linhas'][0].startswith('lista:') and 'LIGA' in e['ql']['linhas'][0], f'a lente do evento devia listar a ação: {e["ql"]}'
        foto('5-evento')
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        assert c.js("return stackOf(__mk.Contornar)[0].acao.alterna") == 'caixa', 'a lista devia trocar kick → caixa'
        assert est()['bloco']['chave'] == 'ev:caixa', f'o bloco escolhido devia seguir o evento: {est()["bloco"]}'
        tecm(c, 'Delete'); time.sleep(0.5)
        assert not c.js("return !!(stackOf(__mk.Contornar)[0].acao || {}).alterna"), 'Del na ação devia soltar o evento'
        # a MÃO: faders e pads como linhas
        tecm(c, 'Escape'); time.sleep(0.2)
        assert est()['painel'] == 'qm', 'Esc na lente do bloco volta pro Q'
        c.js("MAPAV.act('mao'); return 1"); time.sleep(0.6)
        e = est()
        assert e['painel'] == 'qml' and e['bloco']['tipo'] == 'mao', f'"a MÃO" devia pôr ela na cena e abrir o bloco: {e}'
        for pre in ['num:fader M1', 'num:fader M4', 'apertar:pad 1', 'apertar:pad 4']:
            assert any(t.startswith(pre) for t in e['ql']['linhas']), f'a MÃO devia ter {pre}: {e["ql"]["linhas"]}'
        linha('num:fader M1')
        foto('6-mao')
        m0 = c.js("return macroV[0]")
        if m0 > 0.9:
            tecm(c, '-', 'Minus', 189, 8); time.sleep(0.4); m0 = c.js("return macroV[0]")
        tecm(c, '=', 'Equal', 187); time.sleep(0.5)
        assert abs(c.js("return macroV[0]") - m0 - 0.01) < 0.002, 'o fader M1 devia subir 1'
        # o solto: Shift+Del no Q tira o bloco; 2 cliques num bloco abrem a lente
        tecm(c, 'z'); time.sleep(0.2)
        bloco('c:' + c.js("return __solto"))
        assert est()['bloco']['alvos'] == 0, 'o alterador solto não move nada'
        tecm(c, 'Delete', 'Delete', 46, 8); time.sleep(0.5)
        assert not c.js("return ctlStore().some(x => x.id === __solto)"), 'Shift+Del no Q devia tirar o bloco (o alterador)'
        x, y = c.js(f"const b = {sh}.querySelector('.qb .nq').getBoundingClientRect(); return [b.x + b.width / 2, b.y + 10]")
        c.click(x, y); c.click(x, y, clicks=2); time.sleep(0.4)
        assert est()['painel'] == 'qml', f'2 cliques num bloco deviam abrir a lente dele: {est()}'
        tecm(c, 'q'); time.sleep(0.2)
        assert est()['painel'] is None, 'Q fecha tudo'
    finally:
        c.js(f"MAPAV.liga(false); if (MIDI.learn) setLearn(false); {'' if tinha_mao else 'if (maoStore().length) removeMao();'} return 1")


@v6
def t6_mapa_l_eventos(c):
    """(painel novo, falta antes da rodada 5, 2026-12-22) o L ("quem mexe aqui") com os EVENTOS e a entrada do MIX: no seletor, "kick → a próxima
    opção" (acao opcao); no knob, "golpe → pula" (um alterador pulsa nesse evento); sem controle, na etapa, "caixa → liga e desliga" (acao alterna);
    na entrada do mixer, um movimento da cena (a opacidade dela segue) e "chimbal → entra e sai"; com a MÃO na cena, "MÃO · fader M2" liga o
    fader e a lente da MÃO mostra a faixa dele; o pad da lente dispara o evento. O Q mostra o bloco de cada evento com as ações."""
    sh = "MAPAV.sh"
    tinha_mao = c.js("return maoStore().length > 0")
    try:
        c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
          const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
          const antes = new Set(lastOverlays.map(chKey)), novo = m => { newNode(ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
            (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
          window.__mk = {}; novo('Paleta'); novo('Contornar'); newCtl({ kind: 'lfo' }, [40, 2000]); window.__lfo = ctlStore()[ctlStore().length - 1].id;
          cvSig = ''; renderBoxes(); MAPAV.liga(true); return 1""")
        time.sleep(0.9)
        est = lambda: c.js("return MAPAV.estado()")
        def foca(js_ci, m):   # o foco num controle da caixa do módulo m (js_ci: expressão com cs = os controles dela)
            c.js(f"const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk['{m}']), cs = [...(d.G.nos[r].cs || [])]; MAPAV.focaEm(r, {js_ci}); return 1"); time.sleep(0.3)
        def L(txt):
            tecm(c, 'l'); time.sleep(0.3)
            assert (est()['pal'] or {}).get('modo') == 'mexe', f'L devia abrir "quem mexe aqui": {est()}'
            c.send('Input.insertText', text=txt); time.sleep(0.3)
            assert est()['pal']['n'] >= 1, f'"{txt}" devia achar um item no L'
            tecm(c, 'Enter'); time.sleep(0.6)
        # o seletor: kick → a próxima opção
        foca("cs.findIndex(k => k._o.id.endsWith(':paleta'))", 'Paleta')
        L('kick próxima opção')
        assert c.js("return (stackOf(__mk.Paleta)[0].acao || {})['opcao:paleta']") == 'kick', 'L › kick devia ligar o seletor no kick'
        # o knob: golpe → pula
        foca("cs.findIndex(k => k._o.id.endsWith(':limiar'))", 'Contornar')
        L('golpe pula')
        m = c.js("return (stackOf(__mk.Contornar)[0].mod || {}).limiar || null")
        assert m and m.get('modo') == 'disparo' and m.get('ev', {}).get('src') == 'golpe', f'L › golpe devia pôr um "pulsa" no golpe: {m}'
        # a etapa: caixa → liga e desliga
        L('caixa liga e desliga')
        assert c.js("return (stackOf(__mk.Contornar)[0].acao || {}).alterna") == 'caixa', 'L › caixa devia ligar e desligar o efeito'
        # a entrada do mixer: um movimento da cena e um evento
        mx = c.js("""const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].kind === 'mix' && (d.G.nos[r].en || []).length); if (!r) return null;
          MAPAV.focaEm(r, (d.G.nos[r].cs || []).length); const u = d.T.un[r]; return [u.key, d.G.nos[r].en[0].c._o.id]""")
        assert mx, 'a cena devia ter um mixer com entrada'
        time.sleep(0.3)
        L('já na cena lfo')
        assert c.js(f"const o = rowOf({json.dumps(mx[0])}); return (o.layers || []).some(L => ((L.mod || {{}}).opacity || {{}}).id === __lfo)"), 'L na entrada do mix devia ligar o LFO na opacidade dela'
        L('chimbal entra e sai')
        assert c.js(f"const o = rowOf({json.dumps(mx[0])}); return (o.layers || []).some(L => (L.acao || {{}}).alterna === 'chimbal')"), 'L › chimbal devia fazer a entrada entrar e sair'
        # o Q: um bloco por evento, com as ações
        tecm(c, 'q'); time.sleep(0.4)
        ch = est()['blocos']
        for k in ['ev:kick', 'ev:caixa', 'ev:chimbal']:
            assert k in ch, f'o Q devia ter o bloco {k}: {ch}'
        tecm(c, 'q'); time.sleep(0.2)
        # a MÃO: o fader M2 pelo L, a faixa dele na lente da MÃO, o pad pela lente
        c.js("MAPAV.act('mao'); MAPAV.act('qm'); return 1"); time.sleep(0.4)
        foca("cs.findIndex(k => k._o.id.endsWith(':matiz'))", 'Paleta')
        L('mão fader m2')
        assert c.js("return ((stackOf(__mk.Paleta)[0].mod || {}).matiz || {}).id") == 'mao-m2', 'L › MÃO · fader M2 devia ligar o matiz no fader'
        c.js("MAPAV.act('mao'); return 1"); time.sleep(0.5)
        e = est()
        assert e['bloco']['tipo'] == 'mao' and any(t.startswith('faixa:M2 → ') for t in e['ql']['linhas']), f'a lente da MÃO devia mostrar a faixa do M2: {e["ql"]}'
        c.js("window.__pads = []; window.__pf = padFire; padFire = n => __pads.push(n); return 1")
        for _ in range(20):
            if est()['ql']['linhas'][est()['ql']['ci']].startswith('apertar:pad 3'):
                break
            tecm(c, 'ArrowDown')
        tecm(c, 'Enter'); time.sleep(0.3)
        assert c.js("return __pads") == [3], f'Enter no pad 3 da lente devia disparar o pad 3: {c.js("return __pads")}'
    finally:
        c.js(f"if (window.__pf) padFire = __pf; MAPAV.liga(false); {'' if tinha_mao else 'if (maoStore().length) removeMao();'} return 1")


def _mapa_monta(c, extra_js=''):   # (testes do mapa novo) Paleta e Contornar lendo a 1ª fonte, o Grão lendo o Contornar; o mapa ligado
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
      const antes = new Set(lastOverlays.map(chKey)), novo = (m, r) => { newNode(r || ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
        (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
      window.__mk = {}; novo('Paleta'); novo('Contornar'); novo('Grao', '@' + ensureRowId(rowOf(__mk.Contornar))); window.__srcRef = ref;
      window.__mkId = Object.fromEntries(Object.entries(__mk).map(([m, k]) => [m, ensureRowId(rowOf(k))]));   // (a chave muda quando o que ele lê muda; a fileira fica)
      """ + extra_js + """
      sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.liga(true); return 1""")
    time.sleep(0.9)


def _mapa_aj(c):   # os ajudantes dos testes do mapa novo
    est = lambda: c.js("return MAPAV.estado()")
    rot = lambda m: c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {{}}).id === __mkId['{m}'] && d.T.un[r].kind === 'atom') || null")
    rid = lambda m: c.js(f"return __mkId['{m}']")
    nome = lambda r: c.js(f"const d = MAPAV.dados(); return {json.dumps(r)} + ' ' + ((d.G.nos[{json.dumps(r)}] || {{}}).nm || '')")
    def lente(r, ci=0):   # o foco na caixa r (o rótulo) e Z
        c.js(f"MAPAV.focaEm({json.dumps(r)}, {ci}); return 1"); time.sleep(0.3)
        if est()['painel'] != 'lente':
            tecm(c, 'z'); time.sleep(0.4)
        assert est()['painel'] == 'lente', f'Z devia abrir a lente: {est()}'
    def extra(nm):   # ↓ (↑) até a linha extra nm da lente
        for _ in range(40):
            x = est()['xl']
            assert x and any(t.split(':', 1)[1] == nm for t in x['linhas']), f'a lente devia ter a linha {nm}: {x}'
            if x['em'] == nm:
                return
            nomes = [t.split(':', 1)[1] for t in x['linhas']]
            tecm(c, 'ArrowUp' if x['em'] in nomes and nomes.index(x['em']) > nomes.index(nm) else 'ArrowDown')
        raise AssertionError(f'não cheguei na linha {nm}: {est()}')
    def escolhe(txt):   # a lista aberta (paleta): digita e Enter
        assert (est()['pal'] or {}).get('modo') in ('opcao', 'fonte'), f'devia abrir a lista: {est()}'
        c.send('Input.insertText', text=txt); time.sleep(0.3)
        assert est()['pal']['n'] >= 1, f'"{txt}" devia achar um item na lista'
        tecm(c, 'Enter'); time.sleep(0.6)
    def xy(sel):   # o meio de um elemento do mapa (Shadow DOM), rolado pra vista
        r = c.js(f"const e = MAPAV.sh.querySelector({json.dumps(sel)}); if (!e) return null; e.scrollIntoView({{block: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")
        assert r, f'não achei {sel} no mapa'
        return r
    return est, rot, rid, nome, lente, extra, escolhe, xy


@v6
def t6_mapa_lente(c):
    """(painel novo, falta antes da rodada 5, 2026-12-22) a LENTE da etapa com o que o canvas fazia por fios e teclas: "recebe de" escolhível
    (Enter abre as saídas que cabem ali; o que vem DEPOIS = laço, marcado; escolher religa a entrada A e o foco segue a caixa); o MIX com uma linha
    por entrada (0 e o botão ligam e desligam SÓ a entrada; Enter = a mistura, de onde vem, tirar; "+ entrada" liga mais uma); a SAÍDA com "recebe
    de"; a fonte de VÍDEO com a barra (arrastar = a marca, Shift+= anda 10) e ▶ ⏸ ⇄; a fonte de IMAGEM com o fundo (sem, claro, escuro); a linha
    "fonte" abre a lista (câmeras, telas, mídia; o clique também). Tudo conferido nos DADOS."""
    img = 'default/zz-lente.svg'
    def foto(nome):   # FOTOL=<pasta>: as fotos de cada estado (conferir o desenho a olho)
        if os.environ.get('FOTOL'):
            time.sleep(0.5); open(os.path.join(os.environ['FOTOL'], nome + '.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    try:
        _mapa_monta(c, f"""const vf = (lastMedia.find(m => m.kind === 'video') || {{}}).file; window.__vid = vf; window.__vidId = 'c' + rid(); window.__imgId = 'c' + rid();
          lastMedia = [...lastMedia, {{ name: 'zz-lente', file: '{img}', kind: 'image', fit: 'fit', transition: '' }}]; mediaTouched = now();
          const ja = lastOverlays.find(o => o.file === vf);   // (o fixture guarda as fontes: o vídeo de um teste anterior = a MESMA chave; um 2º some na mescla)
          if (ja){{ window.__vidId = ensureRowId(ja); delete ja.ini; delete ja.pausa; delete ja.rev; }} else entraNo({{ file: vf, opacity: 1, id: __vidId, n: nextNo(), xy: [40, 2600] }});
          entraNo({{ file: '{img}', opacity: 1, id: __imgId, n: nextNo(), xy: [40, 3000] }});""")
        est, rot, rid, nome, lente, extra, escolhe, xy = _mapa_aj(c)
        assert c.js("return !!__vid"), 'a pasta de mídia dos gestos devia ter um vídeo'
        cont, crid, prid = rot('Contornar'), rid('Contornar'), rid('Paleta')
        # "recebe de" do Contornar: o Grão (que lê ele) aparece como laço; escolher a Paleta religa a entrada A
        lente(cont)
        extra('recebe de')
        foto('1-recebe-de')
        tecm(c, 'Enter'); time.sleep(0.3)
        assert (est()['pal'] or {}).get('modo') == 'opcao', f'Enter em "recebe de" devia abrir a lista: {est()}'
        foto('2-recebe-de-lista')
        c.send('Input.insertText', text='quadro anterior'); time.sleep(0.3)
        assert est()['pal']['n'] >= 1, 'o Grão (lê o Contornar) devia aparecer na lista marcado como laço'
        tecm(c, 'Escape'); time.sleep(0.2)
        assert not est()['pal'], 'Esc devia fechar a lista'
        c.click(*xy('.le [data-x] .ls')); time.sleep(0.3)   # (o clique na linha também abre)
        escolhe(nome(rot('Paleta')))
        assert c.js(f"return lastOverlays.find(o => o.id === '{crid}').file") == '@' + prid, 'escolher a Paleta devia ligar a entrada A do Contornar nela'
        assert c.js("const d = MAPAV.dados(); return (d.T.un[d.foco.id].row || {}).id") == crid and est()['painel'] == 'lente', 'o foco e a lente deviam seguir o Contornar (a chave mudou)'
        # o MIX: uma linha por entrada
        mx = c.js("""const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].kind === 'mix' && (d.G.nos[r].en || []).length); if (!r) return null;
          return [r, d.T.un[r].key, (d.G.nos[r].cs || []).length, d.G.nos[r].en.length]""")
        assert mx, 'a cena devia ter um mixer com entrada'
        tecm(c, 'z'); time.sleep(0.3)
        lente(mx[0], mx[2])
        assert c.js("return MAPAV.sh.querySelectorAll('.le [data-ea=\"olho\"]').length") == mx[3], 'cada entrada do mix devia ter a linha dela com liga/desliga'
        f0 = c.js(f"return rowOf({json.dumps(mx[1])}).layers[0].from")
        foto('3-mix')
        Lf = lambda: c.js(f"return rowOf({json.dumps(mx[1])}).layers.find(L => L.from === {json.dumps(f0)}) || null")
        tecm(c, '0', 'Digit0', 48); time.sleep(0.3)
        assert Lf().get('off') == 1, f'0 numa entrada devia desligar SÓ a entrada: {Lf()}'
        tecm(c, '0', 'Digit0', 48); time.sleep(0.3)
        assert not Lf().get('off'), '0 de novo devia ligar a entrada'
        c.click(*xy('.le [data-ea="olho"]')); time.sleep(0.4)
        assert Lf().get('off') == 1, 'o botão "ligada" devia desligar a entrada'
        c.click(*xy('.le [data-ea="olho"]')); time.sleep(0.4)
        assert not Lf().get('off'), 'o botão de novo devia ligar a entrada'
        tecm(c, 'Enter'); time.sleep(0.3)
        foto('4-entrada-lista')
        escolhe('mistura soma')
        assert Lf().get('blend') == 'soma', f'Enter na entrada › mistura soma: {Lf()}'
        c.click(*xy('.le [data-ea="mist"]')); time.sleep(0.3)
        escolhe('mistura normal')
        assert 'blend' not in Lf(), 'mistura normal devia voltar ao padrão'
        n0 = c.js(f"return rowOf({json.dumps(mx[1])}).layers.length")
        tecm(c, 'Enter'); time.sleep(0.3)
        escolhe('tirar esta entrada')
        assert c.js(f"return rowOf({json.dumps(mx[1])}).layers.length") == n0 - 1 and not Lf(), 'tirar esta entrada devia tirar a entrada do mix'
        extra('+ entrada')
        tecm(c, 'Enter'); time.sleep(0.3)
        escolhe(nome(rot('Contornar')))
        assert c.js(f"return rowOf({json.dumps(mx[1])}).layers.some(L => L.from === '@{crid}')"), '"+ entrada" devia ligar o Contornar numa entrada livre do mix'
        # a SAÍDA: "recebe de" troca o que vai pro palco (e volta)
        tecm(c, 'z'); time.sleep(0.3)
        so = c.js("""const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].kind === 'out' && (d.T.un[r].L || []).length === 1); if (!r) return null;
          const u = d.T.un[r], a = Object.keys(d.T.un).find(x => d.T.un[x].uid === u.L[0].a); return [r, u.key, u.row.layers[0].from, a]""")
        assert so, 'a cena devia ter uma saída com uma entrada'
        lente(so[0])
        extra('recebe de')
        tecm(c, 'Enter'); time.sleep(0.3)
        escolhe(nome(rot('Contornar')))
        assert c.js(f"return rowOf({json.dumps(so[1])}).layers[0].from") == '@' + crid, '"recebe de" na saída devia pôr o Contornar no palco'
        tecm(c, 'Enter'); time.sleep(0.3)
        escolhe(nome(so[3]))
        assert c.js(f"return rowOf({json.dumps(so[1])}).layers.length") == 1, 'a saída segue com UMA entrada'
        # a fonte de VÍDEO: a barra (a marca), ▶ ⏸ ⇄
        tecm(c, 'z'); time.sleep(0.3)
        vr = c.js("const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {}).id === __vidId && d.T.un[r].kind === 'src')")
        lente(vr)
        assert est()['xl']['linhas'] == ['lista:fonte', 'video:vídeo'], f'a fonte de vídeo: a linha da fonte e a do vídeo (sem fundo): {est()["xl"]}'
        V = lambda: c.js("return lastOverlays.find(o => o.id === __vidId)")
        extra('vídeo')
        tecm(c, '+', 'Equal', 187, mods=8); time.sleep(0.6)
        foto('5-video')
        assert abs((V().get('ini') or 0) - 0.10) < 0.011, f'Shift+= no vídeo devia andar a marca 10: {V().get("ini")}'
        bx, by = xy('.le [data-x] .vb'); w = c.js("return MAPAV.sh.querySelector('.le [data-x] .vb').getBoundingClientRect().width")
        c.drag([(bx - w * 0.3, by), (bx + w * 0.1, by)]); time.sleep(0.5)
        assert abs((V().get('ini') or 0) - 0.6) < 0.04, f'arrastar na barra devia pôr a marca onde soltou (~0,6): {V().get("ini")}'
        for b, campo in (('pau', 'pausa'), ('rev', 'rev')):
            c.click(*xy(f'.le [data-xa="{b}"]')); time.sleep(0.4)
            assert V().get(campo) == 1, f'o botão {b} devia ligar {campo}: {V()}'
            c.click(*xy(f'.le [data-xa="{b}"]')); time.sleep(0.4)
            assert not V().get(campo), f'o botão {b} de novo devia desligar {campo}'
        c.js("window.__vg = 0; window.__vidGo0 = vidGo; vidGo = k => { __vg++; }; return 1")
        try:
            tecm(c, 'Enter'); time.sleep(0.3)
            c.click(*xy('.le [data-xa="go"]')); time.sleep(0.3)
            assert c.js("return __vg") == 2, f'Enter na linha do vídeo e o ▶ deviam tocar da marca: {c.js("return __vg")}'
        finally:
            c.js("vidGo = __vidGo0; return 1")
        # a fonte de IMAGEM: o fundo (sem → claro → escuro), a linha "fonte" troca a imagem (o foco segue a fileira)
        tecm(c, 'z'); time.sleep(0.3)
        ir = c.js("const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {}).id === __imgId && d.T.un[r].kind === 'src')")
        lente(ir)
        I = lambda: c.js("return lastOverlays.find(o => o.id === __imgId)")
        extra('fundo')
        tecm(c, '=', 'Equal', 187); time.sleep(0.3)
        assert I().get('fundo') == 'claro', f'= no fundo devia ir pra claro: {I()}'
        foto('6-fundo')
        tecm(c, '=', 'Equal', 187); time.sleep(0.3)
        assert I().get('fundo') == 'escuro', '= de novo devia ir pra escuro'
        c.click(*xy('.le [data-x] [data-xo="0"]')); time.sleep(0.4)
        assert 'fundo' not in I(), 'clicar em "sem fundo" devia tirar o fundo'
        extra('fonte')
        tecm(c, 'Enter'); time.sleep(0.3)
        assert (est()['pal'] or {}).get('modo') == 'fonte', f'Enter na linha da fonte devia abrir a lista de fontes: {est()}'
        assert c.js("return MAPAV.estado().pal.n") >= c.js("return lastMedia.length"), 'a lista da fonte tem toda a mídia (e as câmeras e telas)'
        escolhe(c.js("return __vid"))
        assert I()['file'] == c.js("return __vid"), 'escolher o vídeo na lista devia trocar a fonte'
        assert c.js("const d = MAPAV.dados(); return (d.T.un[d.foco.id].row || {}).id") == c.js("return __imgId"), 'o foco devia seguir a fonte trocada'
    finally:
        c.js(f"MAPAV.liga(false); lastMedia = lastMedia.filter(m => m.file !== '{img}'); for (const o of lastOverlays.filter(o => o.file === '{img}')) removeRow(chKey(o)); return 1")


@v6
def t6_mapa_menu(c):
    """(painel novo, falta antes da rodada 5, 2026-12-22) o MENU DA ETAPA no mapa pelo direito do mouse (o canvas tinha; o mapa só pela tecla Menu):
    direito na caixa = o menu dela, com "abrir na lente" no lugar de "enquadrar"; os itens que eram GESTO viraram menu: "entrar no mix" (era soltar
    no mixer), "máscara" (era soltar na zona da máscara), "soltar da corrente" (era sacudir: a corrente se fecha e ele vai pros SOLTOS); clicar
    num solto na prateleira liga ele de volta DEPOIS da etapa em foco; direito numa linha = o menu do controle ("quem mexe aqui", aprender MIDI,
    o módulo ▸); Shift+F10 segue abrindo o da etapa em foco."""
    try:
        _mapa_monta(c)
        est, rot, rid, nome, lente, extra, escolhe, xy = _mapa_aj(c)
        menu = lambda: c.js("return [...document.querySelectorAll('.nmenu.ctxm .nm-it b')].map(b => b.textContent)")
        def item(txt):
            r = c.js(f"const b = [...document.querySelectorAll('.nmenu.ctxm .nm-it')].find(b => b.querySelector('b').textContent.startsWith({json.dumps(txt)})); if (!b) return null; const q = b.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]")
            assert r, f'o menu devia ter "{txt}": {menu()}'
            c.click(*r); time.sleep(0.5)
        def direito(r, sel='h3'):
            c.click(*xy(f'.bx[data-id="{r}"] {sel}'), button='right'); time.sleep(0.4)
            assert menu(), f'o direito em {r} devia abrir o menu'
        cont, crid, prid, grid_ = rot('Contornar'), rid('Contornar'), rid('Paleta'), rid('Grao')
        k0 = c.js("return __mk.Contornar")
        direito(cont)
        m = menu()
        if os.environ.get('FOTOL'):
            time.sleep(0.4); open(os.path.join(os.environ['FOTOL'], '7-menu.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
        for t in ('abrir na lente', 'soltar da corrente', 'entrar no mix', 'máscara'):
            assert any(x.startswith(t) for x in m), f'o menu da caixa devia ter "{t}": {m}'
        assert not any(x.startswith('enquadrar') for x in m), f'no mapa não há vista: "enquadrar" vira "abrir na lente": {m}'
        item('abrir na lente')
        assert est()['painel'] == 'lente' and est()['foco']['id'] == cont, f'"abrir na lente" devia abrir a lente do Contornar: {est()}'
        tecm(c, 'z'); time.sleep(0.3)
        # entrar no mix (um mixer com entrada livre)
        mx = c.js("""const m = lastOverlays.find(o => o.kind === 'mix'); if (!m) return null; if (m.jacks && freeSlot(m) < 0){ unplug({ key: chKey(m), port: 'L', idx: 0 }); }
          return [chKey(m), mixName(m)]""")
        assert mx, 'a cena devia ter um mixer'
        time.sleep(0.4)
        direito(cont); item('entrar no mix'); item(mx[1])
        assert c.js(f"return rowOf({json.dumps(mx[0])}).layers.some(L => L.from === '@{crid}')"), '"entrar no mix" devia ligar o Contornar numa entrada do mixer'
        # máscara
        mk = c.js("return fxName(lastShaderList.find(f => isMaskFile(f) && isAtomFile(f) && metaOf(f).atom && f !== LUMA && !metaOf(f).oculto))")
        assert mk, 'devia haver um átomo de máscara'
        n0 = c.js("return lastOverlays.length")
        direito(cont); item('máscara'); item(mk)
        assert c.js("return lastOverlays.length") == n0 + 1, 'a máscara devia nascer como nó'
        assert c.js(f"const o = lastOverlays.find(o => o.id === '{crid}'), nv = lastOverlays[lastOverlays.length - 1]; return ((matteOf(chKey(o)) || {{}}).items || []).some(x => (x.ins || [])[0] === '@' + nv.id)"), \
            'o nó da máscara devia entrar na "másc" do Contornar'
        # soltar da corrente: o Grão passa a ler o que o Contornar lia; ele vai pros SOLTOS
        f0 = c.js(f"return lastOverlays.find(o => o.id === '{crid}').file")
        direito(rot('Contornar')); item('soltar da corrente')
        assert c.js(f"return lastOverlays.find(o => o.id === '{crid}').file") == '@-', 'soltar da corrente devia deixar o Contornar sem entrada'
        assert c.js(f"return lastOverlays.find(o => o.id === '{grid_}').file") == f0, 'quem lia o Contornar (o Grão) devia passar a ler o que ele lia'
        assert not c.js(f"return rowOf({json.dumps(mx[0])}).layers.some(L => L.from === '@{crid}')"), 'o mix que lia ele também passa a ler o de antes'
        sol = c.js(f"const d = MAPAV.dados(); return d.G.soltos.find(r => (d.T.un[r].row || {{}}).id === '{crid}') || null")
        assert sol, f'o Contornar devia aparecer nos SOLTOS: {c.js("return MAPAV.dados().G.soltos")}'
        # clicar no solto (com o foco na Paleta) liga ele depois dela
        c.js(f"MAPAV.focaEm({json.dumps(rot('Paleta'))}); return 1"); time.sleep(0.4)
        if os.environ.get('FOTOL'):
            xy(f'[data-solto="{sol}"]'); time.sleep(0.4); open(os.path.join(os.environ['FOTOL'], '8-soltos.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
        c.click(*xy(f'[data-solto="{sol}"]')); time.sleep(0.6)
        assert c.js(f"return lastOverlays.find(o => o.id === '{crid}').file") == '@' + prid, 'clicar no solto devia ligar ele depois da Paleta'
        assert c.js("const d = MAPAV.dados(); return (d.T.un[d.foco.id].row || {}).id") == crid, 'o foco devia ir pro que entrou'
        # direito numa linha = o menu do controle
        cont = rot('Contornar')
        c.click(*xy(f'.bx[data-id="{cont}"] .r'), button='right'); time.sleep(0.4)
        m = menu()
        for t in ('quem mexe aqui', 'aprender MIDI', 'o módulo'):
            assert any(x.startswith(t) for x in m), f'o menu do controle devia ter "{t}": {m}'
        item('quem mexe aqui')
        assert (est()['pal'] or {}).get('modo') == 'mexe', f'"quem mexe aqui" devia abrir o L: {est()}'
        tecm(c, 'Escape'); time.sleep(0.2)
        # Shift+F10 = o menu da etapa em foco
        tecm(c, 'F10', 'F10', 121, mods=8); time.sleep(0.4)
        assert any(x.startswith('abrir na lente') for x in menu()), f'Shift+F10 devia abrir o menu da etapa: {menu()}'
        tecm(c, 'Escape'); time.sleep(0.2)
        assert not menu(), 'Esc devia fechar o menu'
    finally:
        c.js("for (const x of document.querySelectorAll('.nmenu')) x.remove(); MAPAV.liga(false); return 1")


def outra_aba(path, body, base):
    """um POST como se fosse OUTRA aba (id proprio + a base dela), direto no servidor dos gestos"""
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}{path}', data=json.dumps(body).encode(), method='POST',
                                 headers={'Content-Type': 'application/json', 'X-Prisma-Client': 'outra-aba', 'X-Prisma-Base': str(base)})
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.status, r.headers.get('X-Prisma-Merged')


@v6
def t6_duas_abas_mesclam(c):
    """(revisão de design, fase 3, 2026-12-05: "duas abas mexendo ao mesmo tempo não se desfazem") esta aba mexe numa fileira a
    partir da mesa que ela TEM; antes de ela adotar, OUTRA aba (ou o pad do MIDI) mexeu noutra fileira e numa pilha. O servidor
    MESCLA (cada uma fica com a sua) em vez de a lista inteira da última apagar a da outra; depois esta aba adota a mesa junta."""
    import dash_server as DS
    rows = c.js("return lastOverlays.filter(o => !o.kind && o.id).slice(0, 2).map(o => o.id)")
    assert len(rows) == 2, f'a cena fixa devia ter 2 fileiras com id: {rows}'
    time.sleep(1.2)   # a aba em dia com o servidor
    base = c.js("mediaTouched = now(); return revBase.ov")   # daqui a 600 ms esta aba NAO adota (o "toque" dela)
    assert base == DS.rev_now(), f'a base da aba ({base}) devia ser a revisão do servidor ({DS.rev_now()})'
    other = [dict(o, opacity=0.31) if o.get('id') == rows[1] else o for o in DS._current_layers('overlays', 'OVERLAYS')]
    assert outra_aba('/overlays', {'overlays': other, 'save': False}, DS.rev_now()) == (200, None)   # a outra: fileira 2
    c.js(f"lastOverlays.find(o => o.id === {json.dumps(rows[0])}).opacity = 0.62; postOverlays(false); return 1")   # esta: fileira 1
    time.sleep(0.4)
    cur = {o['id']: o.get('opacity') for o in DS._current_layers('overlays', 'OVERLAYS') if o.get('id') in rows}
    assert cur == {rows[0]: 0.62, rows[1]: 0.31}, f'uma aba desfez a outra (devia juntar): {cur}'
    assert c.js("return revHold.ov"), 'mesclado: a aba devia esperar adotar a mesa junta antes de avançar a base'
    time.sleep(1.6)   # o SSE manda a mesa de novo (1 s) e a aba adota
    js = c.js(f"return [lastOverlays.find(o => o.id === {json.dumps(rows[0])}).opacity, lastOverlays.find(o => o.id === {json.dumps(rows[1])}).opacity, revHold.ov]")
    assert js == [0.62, 0.31, False], f'a aba nao adotou a mesa junta: {js}'


@v6
def t6_troca_de_cena_nao_vaza(c):
    """(fase 3) um gesto calculado na cena ANTERIOR (a aba ainda nao viu a troca) nao mescla na cena nova: 409, nada aplicado, a aba
    avisa e adota a cena nova (antes: a lista velha da aba sobrescrevia a cena que acabou de entrar)"""
    import dash_server as DS
    cur = c.js("return activeScene")
    other = next((s['name'] for s in DS._read_scenes() if s.get('name') != cur), None)
    if not other:
        c.js("scenePost('/scene-new', { name: 'barreira' }); return 1")
        time.sleep(0.8)
        other = 'barreira'
    time.sleep(1.2)
    c.js("mediaTouched = now(); window.__toasts = []; window.__T = toast; toast = (m, k) => { __toasts.push(String(m)); return __T(m, k); }; return 1")
    DS.apply_scene(other)                     # a cena troca (o GO / o motor); esta aba "no meio de um gesto": ainda nao adotou
    r = c.js("""const o = lastOverlays.find(o => !o.kind); if (o) o.opacity = 0.11;
      return post('/overlays', { overlays: lastOverlays, save: false }).then(() => 'aceitou', e => String(e))""")
    assert r == 'conflito', f'o gesto da cena anterior devia ser recusado (409): {r}'
    toasts = c.js("toast = window.__T; return __toasts")
    assert any('mesa mudou' in m for m in toasts), f'a aba nao avisou: {toasts}'
    time.sleep(1.6)
    js, py = c.js("return lastOverlays"), DS._current_layers('overlays', 'OVERLAYS')
    assert js == py, f'a aba nao adotou a cena nova:\n aba {js}\n servidor {py}'
    DS.apply_scene(cur)
    time.sleep(1.2)


@v6
def t6_nao_salvou_avisa(c):
    """(2026-12-18) o disco recusou a gravacao: o painel AVISA e tenta de novo com o valor de agora, ate' gravar (antes: calado)"""
    r = c.js("""const of = window.fetch, vs = []; let ruim = 1; const ot = toast, av = []; toast = (m, k) => { av.push(m); ot(m, k); };
      window.fetch = (u, o) => { if (u !== '/mesa') return of(u, o); vs.push(JSON.parse(o.body));
        return ruim ? Promise.resolve(new Response('disco cheio', { status: 400 })) : of(u, o); };
      const o = lastOverlays.find(o => !o.kind), v0 = o.opacity;
      try { o.opacity = 0.44; sendOverlays(true); await new Promise(r => setTimeout(r, 250)); const t1 = av.join(' | ');
        o.opacity = 0.46; mediaTouched = now() + 5000; ruim = 0; await new Promise(r => setTimeout(r, 3300)); const t2 = av.slice(-3).join(' | ');
        const n = vs.length; await new Promise(r => setTimeout(r, 3300));
        return { t1, t2, n, depois: vs.length, ult: (vs[n - 1].overlays || []).find(o => !o.kind).opacity, save: vs[n - 1].save };
      } finally { window.fetch = of; toast = ot; o.opacity = v0; mediaTouched = now(); sendOverlays(true); }""")
    assert 'NÃO SALVOU' in r['t1'] and 'disco cheio' in r['t1'], f'nao avisou: {r}'
    assert r['ult'] == 0.46 and r['save'] and 'agora salvou' in r['t2'], f'nao tentou de novo com o valor de agora: {r}'
    assert r['depois'] == r['n'], f'continuou mandando depois de gravar: {r}'


@v6
def t6_painel_no_arquivo(c):
    """(2026-12-18, "corrige o mapa MIDI") o mapa MIDI vai pro arquivo da pasta de dados NA HORA, e ao abrir vale o mais novo: 1) o navegador
    fechou antes de gravar o dele (volta o do arquivo); 2) perfil novo, sem nada; 3) o arquivo ainda nao existe (o mapa de hoje vai pra ele);
    4) recarregar logo depois de mexer, antes de o arquivo saber (vale o daqui)"""
    import copias
    import dash_server as DS
    arq = copias.painel_de(DS._cfg['tuning_path'])
    le = lambda: json.load(open(arq, encoding='utf-8')) if os.path.exists(arq) else {}
    mapa = lambda: c.js("return MIDI.map")
    antes = c.js("const a = [MIDI.map, MIDI.scenes]; MIDI.scenes = {}; return JSON.parse(JSON.stringify(a))")
    try:
        c.js("MIDI.map = { 'cc/1/7': 'master' }; saveMidi(); return 1")
        velho = c.js("return [localStorage.getItem('v2midiMap'), localStorage.getItem('painelT')]")
        time.sleep(0.05)
        c.js("MIDI.map['note/1/3'] = 'cue:go'; saveMidi(); return 1")   # (mexe no MESMO objeto, como o learn)
        novo = {'cc/1/7': 'master', 'note/1/3': 'cue:go'}
        t0 = time.time()
        while time.time() - t0 < 2 and le().get('v2midiMap', {}).get('v') != novo:
            time.sleep(0.02)
        assert le().get('v2midiMap', {}).get('v') == novo and time.time() - t0 < 1, f'o mapa nao foi pro arquivo na hora: {le().get("v2midiMap")}'
        c.js(f"const [a, t] = {json.dumps(velho)}; localStorage.setItem('v2midiMap', a); localStorage.setItem('painelT', t); return 1")
        v6_open(c)
        assert mapa() == novo, f'o navegador voltou com o mapa velho: {mapa()}'
        c.js("localStorage.clear(); return 1")
        v6_open(c)
        assert mapa() == novo, f'perfil novo: o mapa nao veio do arquivo: {mapa()}'
        os.remove(arq)
        c.js("localStorage.removeItem('painelT'); return 1")
        v6_open(c)
        time.sleep(0.4)
        assert mapa() == novo and le()['v2midiMap']['v'] == novo, 'o mapa de antes deste arquivo existir nao foi pra ele'
        c.js("LS.srv = false; MIDI.map = { 'cc/1/9': 'fxamt' }; saveMidi(); return 1")
        v6_open(c)
        time.sleep(0.4)
        assert mapa() == {'cc/1/9': 'fxamt'} == le()['v2midiMap']['v'], f'recarregar perdeu a ultima mudanca: {mapa()}'
    finally:
        c.js(f"const [m, s] = {json.dumps(antes)}; MIDI.map = m; MIDI.scenes = s; saveMidi(); return 1")


@v6
def t6_cena_fica_como_deixei(c):
    """(2026-12-18, pedido: "ao mudar de cena muitas vezes as coisas não estão como eu deixei") 1) mexer e trocar ANTES de o gesto gravar
    (o fader do MIDI so' grava 0,3 s depois de parar): a cena que sai guarda a mexida; 2) a mensagem com a mesa nova se perde (a aba so' le
    a ultima por quadro): mexer logo depois da troca nao grava a cena velha por cima da nova"""
    import dash_server as DS
    cur = c.js("return activeScene")
    other = next((s['name'] for s in DS._read_scenes() if s.get('name') != cur), None)
    if not other:
        c.js("scenePost('/scene-new', { name: 'como deixei' }); return 1")
        time.sleep(0.8)
        other, cur = cur, 'como deixei'
    time.sleep(1.2)
    op = lambda nm: next(o for o in DS._find_scene(nm)['sources'] if not o.get('kind'))['opacity']
    c.js("lastOverlays.find(o => !o.kind).opacity = 0.37; return post('/mesa', { overlays: lastOverlays, save: false }).then(() => 1)")
    antes = json.dumps(DS._find_scene(other), sort_keys=True)
    DS.apply_scene(other)
    assert op(cur) == 0.37, f'a cena que saiu perdeu a ultima mexida: {op(cur)}'
    assert json.dumps(DS._find_scene(other), sort_keys=True) == antes, 'a cena que entrou mudou sozinha'
    time.sleep(1.3)
    # a mensagem com a mesa nova se perde: so' chegam as que nao trazem camadas/pilhas
    c.js("""window.__P = process; process = function(s){ if (rawD){ const d = JSON.parse(rawD); delete d.overlays; delete d.bindings; rawD = JSON.stringify(d); } return window.__P(s); }; return 1""")
    try:
        antes = json.dumps(DS._find_scene(cur)['sources'], sort_keys=True)
        DS.apply_scene(cur)
        time.sleep(0.9)
        r = c.js("""return post('/mesa', { overlays: lastOverlays, bindings: lastBindings, save: true }).then(() => 'aceitou', e => String(e))""")
        assert r == 'conflito', f'a aba ainda tinha a mesa da cena velha e o servidor aceitou por cima da nova: {r}'
        assert json.dumps(DS._find_scene(cur)['sources'], sort_keys=True) == antes, 'a cena nova foi gravada com a mesa da velha'
    finally:
        c.js("process = window.__P; return 1")
    time.sleep(1.5)
    assert c.js("return lastOverlays") == DS._current_layers('overlays', 'OVERLAYS'), 'a aba nao adotou a cena nova depois'
    c.js("lastOverlays.find(o => !o.kind).opacity = 1; return post('/mesa', { overlays: lastOverlays, save: true }).then(() => 1)")


@v6
def t6_cor_da_cena_nao_vaza(c):
    """(2026-12-18, "acabou de desconfigurar uma cena sozinha") a IMAGEM DA CENA mexida logo antes da troca: a aba adota a da cena nova na
    hora, e o proximo toque nao grava a cor da velha nela. E a lista de disponiveis (que vazava do mesmo jeito) nao existe mais no dash"""
    import dash_server as DS
    cur = c.js("return activeScene")
    other = next((s['name'] for s in DS._read_scenes() if s.get('name') != cur), None)
    if not other:
        c.js("scenePost('/scene-new', { name: 'cor' }); return 1")
        time.sleep(0.8)
        other, cur = cur, 'cor'
    time.sleep(1.0)
    antes, minha = DS._find_scene(other).get('grade') or {}, DS._current_scene_grade()
    try:
        c.js("lastSGrade = { on: 1, fx: { contraste: 0.91 } }; sendSGrade(true); return 1")
        time.sleep(0.1)
        c.js("sgTouched = now(); return 1")   # a mao ainda no knob quando a cena troca
        DS.apply_scene(other)
        time.sleep(0.25)                      # menos que o TOUCH_MS
        assert c.js("return lastSGrade.fx") == (antes.get('fx') or {}), 'a aba ficou com a cor da cena velha'
        c.js("sendSGrade(true); return 1")
        time.sleep(0.3)
        assert ((DS._find_scene(other).get('grade') or {}).get('fx') or {}) == (antes.get('fx') or {}), f'a cor da cena velha foi pra nova (era {antes})'
        assert DS._find_scene(cur)['grade']['fx']['contraste'] == 0.91, 'a cena que saiu perdeu a cor dela'
        assert c.js("return typeof ensurePool + typeof setPool") == 'undefinedundefined'
    finally:
        DS.apply_scene(cur)
        DS.set_scene_grade(minha, save=True)
        time.sleep(1.0)


@v6
def t6_esc_na_saida_anel(c):
    """(2026-12-05, bug: "segurar Esc pra fechar na tela de saida buga o dash, nao fecha tudo junto") o Esc segurado NA JANELA DE
    SAIDA enche o MESMO anel no dash (o native manda output.esc 0..1 pelo SSE; a saida e' do publico: nada aparece la'); soltar = o
    anel some; segurar aqui no dash continua sendo o anel dele. (O fechar em si: tests/fechar_motor.py, no motor de verdade.)"""
    c.js("""window.__P = process; process = function(s){ if (rawD){ const d = JSON.parse(rawD); d.output = Object.assign({}, d.output, { esc: window.__esc });
      rawD = JSON.stringify(d); } return window.__P(s); }; window.__esc = 0.6; return 1""")
    try:
        time.sleep(0.5)
        r = c.js("const r = document.getElementById('esc-ring'); return r ? [r.dataset.out, getComputedStyle(r).getPropertyValue('--u').trim(), r.textContent] : null")
        assert r and r[0] == '1' and r[1] == '0.6' and 'saída' in r[2], f'Esc segurado na saída sem o anel no dash: {r}'
        c.js("window.__esc = 1; return 1")
        time.sleep(0.3)
        assert 'fechando' in c.js("return document.getElementById('esc-ring').textContent"), 'em 1 o anel devia dizer que está fechando'
        c.js("window.__esc = 0; return 1")
        time.sleep(0.3)
        assert not c.js("return !!document.getElementById('esc-ring')"), 'soltou o Esc na saída e o anel ficou no dash'
    finally:
        c.js("process = window.__P; return 1")


@v6
def t6_popover_seguir(c):
    """(revisão de design 2b, 2026-12-05, pedido: o "seguir" do popover parecia REPETIR os presets — mesmos nomes): a parte de baixo
    diz "andar junto com um que já está na cena" e cada ficha diz DE ONDE vem (o alterador, com a cor do cabo dele | o knob que já
    move), com outro desenho (borda tracejada); um toque liga o MESMO movimento. O popover abre do lado que cobre MENOS módulos."""
    if not c.js("return ctlStore().some(q => mvUses(((q.mod || {}).sinal || {}).id).length)"):   # um alterador LIGADO num knob
        c.js("newCtl({ kind: 'lfo' }, G6.viewPt(0.3, 0.7)); return 1")
        time.sleep(0.6)
        c.js(f"""const q = ctlStore()[ctlStore().length - 1], k = {NK('Matiz')}.key; linkMv(k, 0, knobsOf(stackOf(k)[0].file)[0], q.mod.sinal.id); return 1""")
        time.sleep(0.6)
    t = c.js("""for (const n of G6.scene.nodes){ if (!n.an) continue; const s = stackOf(n.key)[0];
        const k = knobsOf(s.file).find(k => !(s.mod || {})[k]); if (k) return [n.key, k]; } return null""")
    assert t, 'sem knob livre na cena'
    c.js(f"const n = G6.scene.by[{json.dumps(t[0])}]; G6.frameBox(n.x - 300, n.y - 200, n.x + n.w + 300, n.y + n.h + 200); return 1")
    time.sleep(0.9)
    c.js(f"openPop({{ kind: 'mov', key: {json.dumps(t[0])}, j: 0, n: {json.dumps(t[1])} }}); return 1")
    time.sleep(0.5)
    r = c.js("""const ip = document.getElementById('insp'), m = ip.querySelector('.mvlinks'); if (ip.hidden || !m) return { open: !ip.hidden, links: !!m };
      const ch = [...m.querySelectorAll('.chip.mvlink')].map(b => ({ b: b.querySelector('b').textContent, s: b.querySelector('small').textContent,
        dash: getComputedStyle(b).borderStyle, dot: getComputedStyle(b.querySelector('.dot')).backgroundColor, tip: b.title }));
      const presets = [...ip.querySelectorAll('.pset .chip')].map(b => getComputedStyle(b).borderStyle);
      return { open: true, links: true, title: m.querySelector('.lbl').textContent, ch, presets, ctl: mvList().filter(x => x.ctl && x.uses.length).length }""")
    assert r['open'] and r['links'], f'o popover sem a parte "seguir": {r}'
    assert 'junto' in r['title'] and 'cena' in r['title'], f'o título do "seguir" não diz o que é: {r["title"]}'
    assert r['ch'] and all(x['s'] for x in r['ch']), f'ficha do "seguir" sem dizer de onde vem: {r["ch"]}'
    assert all(x['dash'] == 'dashed' for x in r['ch']) and all(p != 'dashed' for p in r['presets']), f'"seguir" com o MESMO desenho dos presets: {r}'
    alt = [x for x in r['ch'] if 'alterador' in x['s']]
    assert len(alt) >= r['ctl'] >= 1, f'o alterador ligado não aparece como alterador: {r["ch"]}'
    assert all(x['dot'] not in ('', 'rgba(0, 0, 0, 0)') for x in alt), f'ficha do alterador sem a cor do cabo: {alt}'
    # o LADO: o escolhido cobre no maximo o que o outro cobriria
    s = c.js("""const ip = document.getElementById('insp').getBoundingClientRect(), r = G6.selRect(), W = document.getElementById('cvw').getBoundingClientRect();
      const cov = (L, T) => G6.boxRects().reduce((a, b) => a + Math.max(0, Math.min(L + ip.width, b.right) - Math.max(L, b.left)) * Math.max(0, Math.min(T + ip.height, b.bottom) - Math.max(T, b.top)), 0);
      const xr = r.right + 16, xl = r.left - ip.width - 16, other = Math.abs(ip.left - xr) < 2 ? xl : xr;
      return [Math.round(cov(ip.left, ip.top)), other >= W.left + 8 && other + ip.width <= W.right - 8 ? Math.round(cov(other, ip.top)) : null]""")
    assert s[1] is None or s[0] <= s[1], f'o popover abriu do lado que cobre MAIS módulos: {s[0]} px² (o outro lado: {s[1]})'
    n0 = c.js(f"return mvUses({json.dumps(c.js('return mvList().find(x => x.ctl && x.uses.length).id'))}).length")
    i = next(k for k, x in enumerate(r['ch']) if 'alterador' in x['s'])
    c.js(f"document.querySelectorAll('#insp .chip.mvlink')[{i}].click(); return 1")
    time.sleep(0.4)
    n1 = c.js("return mvList().find(x => x.ctl && x.uses.length).uses.length")
    assert n1 == n0 + 1, f'um toque no "seguir" não ligou o knob no alterador: {n0} -> {n1}'
    c.key('Escape')


# ---------------------------------------------------------------- /v6 migracao 4: sem filhos (teclas no card) + a roda
def press_item(c, i=0):   # um item da lista da roda, com o mouse de verdade (o item escuta pointerdown)
    x, y = c.js(f"const r = document.querySelectorAll('.wh-list .nm-it')[{i}].getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]")
    c.click(x, y)


def open_sector(c):   # o 1o setor de atomos (o 0 e' Fontes)
    c.js("[...document.querySelectorAll('.wheel .wh-s')][1].click(); return 1")
    time.sleep(0.3)


@v6
def t6_teclas_no_card(c):
    """/v6: SEM filhos — a escolha do Contornar (fundo: imagem | preto) vira TECLAS no proprio card (maior); clique troca o valor; o MIDI (trig) segue"""
    r = c.js(f"const n = {NK('Contornar')}; return [n.w, n.wide ? n.wide.items.map(i => i.n) : null, n.ctrls.filter(c => c.kind === 'btn').map(c => c.t), n.key]")
    assert r[1], f'o Contornar nao tem a area de teclas: {r}'
    assert r[0] >= 350, f'o card nao alargou pras teclas: {r[0]}'
    assert c.js("return !document.querySelector('.fil')"), 'tem filho no /v6'
    k, n = r[3], r[1][0]
    v0 = c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, {json.dumps(n)})")
    other = c.js(f"const n = {NK('Contornar')}, b = n.ctrls.filter(c => c.kind === 'btn'), i = b.findIndex(c => !c.on()); return i")
    x, y = scr(c, f"(n => {{ const c = n.ctrls.filter(c => c.kind === 'btn')[{other}]; return [n.x + c.x, n.y + c.y]; }})({NK('Contornar')})")
    c.click(x, y)
    time.sleep(0.3)
    v1 = c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, {json.dumps(n)})")
    assert v1 != v0, f'a tecla nao trocou a escolha: {v0} -> {v1}'
    assert c.js(f"return {NK('Contornar')}.ctrls.filter(c => c.kind === 'btn')[{other}].on()"), 'a tecla clicada nao acendeu'
    sid = c.js(f"return stackOf({json.dumps(k)})[0].id || 0")
    tid = f"bar:{k}:{sid}:{n}"
    assert c.js(f"return (CTRL[{json.dumps(tid)}] || {{}}).kind") == 'trig', f'a escolha nao esta no MIDI: {tid}'


@v6
def t6_roda_vazio(c):
    """/v6: 2 cliques no VAZIO abrem a roda; escolher um atomo = no' novo ALI (sem entrada)"""
    e = c.js(f"return {FREE}")
    assert e, 'sem vazio'
    w = c.js(f"return G6.world({{clientX: {e[0]}, clientY: {e[1]}}})")
    c.click(*e)
    c.click(*e)
    time.sleep(0.4)
    assert c.js("return !!document.querySelector('.wheel')"), '2 cliques no vazio nao abriram a roda'
    assert c.js("return document.querySelector('.wheel .wh-mid').textContent") != 'no fio', 'a roda achou um fio no vazio'
    open_sector(c)
    n0 = c.js("return lastOverlays.length")
    press_item(c)
    time.sleep(0.5)
    r = c.js("const o = lastOverlays[lastOverlays.length - 1]; return [lastOverlays.length, o.xy]")
    assert r[0] == n0 + 1, 'escolher na roda nao criou o no'
    assert abs(r[1][0] + BOX_W / 2 - w[0]) < 140 and abs(r[1][1] - w[1]) < 140, f'o no nao nasceu onde a roda abriu: {r[1]} x {w}'


BOX_W = 232


@v6
def t6_roda_no_fio(c):
    """/v6: 2 cliques no CABO abrem a roda "no fio"; o atomo escolhido entra NO MEIO do fio"""
    m = c.js("""const w = G6.scene.wires.find(w => w.a.kind === 'src' && w.b.kind === 'out'); if (!w) return null;   // um trecho do cabo que NAO esta' embaixo de um no'
      const A = [w.a.x + w.ap[0], w.a.y + w.ap[1]], B = [w.b.x + w.bp[0], w.b.y + w.bp[1]], t = cableCfg().t, sag = t * (150 + Math.hypot(B[0] - A[0], B[1] - A[1])) * 0.8, C = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2 + sag];
      for (let u = 0.15; u < 0.9; u += 0.025){ const a = (1 - u) * (1 - u), b = 2 * (1 - u) * u, q = u * u, p = G6.scr(a * A[0] + b * C[0] + q * B[0], a * A[1] + b * C[1] + q * B[1]);
        const k = G6.pick({ clientX: p[0], clientY: p[1] }); if (k && k.kind === 'wire' && document.elementFromPoint(p[0], p[1]) === document.getElementById('gcv')) return p; } return null""")
    assert m, 'sem o fio fonte -> saida'
    out = c.js("return G6.scene.wires.find(w => w.a.kind === 'src' && w.b.kind === 'out').b.key")
    c.click(*m)
    c.click(*m)
    time.sleep(0.4)
    assert c.js("return !!document.querySelector('.wheel')"), '2 cliques no cabo nao abriram a roda'
    assert c.js("return document.querySelector('.wheel .wh-mid').textContent") == 'no fio', 'a roda nao esta no fio'
    open_sector(c)
    press_item(c)
    time.sleep(0.5)
    r = c.js(f"const o = rowOf({json.dumps(out)}), sk = nodeKeyOfRef(o.layers[0].from); return [sk, atomNode(sk), nodeKeyOfRef(rowOf(sk).file)]")
    assert r[1] and r[2] == c.js(f"return {SRC}.key"), f'o atomo nao entrou no meio do fio (fonte -> atomo -> saida): {r}'


@v6
def t6_lista_arrasta_pro_card(c):
    """/v6: um atomo da lista ARRASTADO ate' um card (zona acesa) = no' novo DEPOIS dele"""
    e = c.js(f"return {FREE}")
    c.click(*e)
    c.click(*e)
    time.sleep(0.4)
    open_sector(c)
    mid = c.js(f"return rowOf({NK('Matiz')}.key).id")
    x, y = c.js("const r = document.querySelectorAll('.wh-list .nm-it')[0].getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]")
    t = scr(c, f"(n => [n.x + n.w / 2, n.y + n.G.sy + 40])({NK('Matiz')})")
    n0 = c.js("return lastOverlays.length")
    hot = c.drag([(x, y), ((x + t[0]) / 2, (y + t[1]) / 2), (t[0] - 24, t[1]), t], check=lambda i: c.js("return drag && drag.hot ? drag.hot.type : null"))   # (painel da roda, 12-05) o ultimo trecho = ja' em cima do card
    time.sleep(0.5)
    assert hot and hot[-1] == 'after', f'a zona do card nao acendeu: {hot}'
    r = c.js(f"const o = lastOverlays[lastOverlays.length - 1]; return [lastOverlays.length, o.file]")
    assert r[0] == n0 + 1 and r[1] == '@' + mid, f'nao virou um no depois do Matiz: {r}'


# ---------------------------------------------------------------- o JOGO e' o principal: os gestos do v5 que faltavam no t6
def click_node(c, nk):   # clique no corpo (a tela) do no' nk (expressao JS)
    c.click(*scr(c, f"(n => [n.x + n.G.sx + n.G.sw / 2, n.y + n.G.sy + n.G.sh / 2])({nk})"))


@v6
def t6_teclado(c):
    """/v6: Delete apaga o escolhido e Ctrl+Z volta; Ctrl+A escolhe todos e Esc tira (Delete depois nao apaga); Ctrl+D copia o escolhido (sem fios)"""
    n0 = c.js("return lastOverlays.length")
    k = c.js(f"return {NK('Matiz')}.key")
    click_node(c, NK('Matiz'))
    time.sleep(0.6)
    assert c.js("return mkBase(sel.key)") == k, 'clique nao escolheu'
    c.key('Delete')
    time.sleep(0.4)
    assert c.js("return lastOverlays.length") == n0 - 1, 'Delete nao apagou o no'
    c.key('z', 2)
    time.sleep(0.5)
    assert c.js("return lastOverlays.length") == n0, 'Ctrl+Z nao trouxe de volta'
    c.key('a', 2)
    time.sleep(0.3)
    m = c.js("return msel.size")
    assert m == c.js("return G6.scene.nodes.length + G6.scene.ctls.length"), f'Ctrl+A nao pegou todos: {m}'
    c.key('Escape')
    time.sleep(0.2)
    c.key('Delete')
    time.sleep(0.3)
    assert c.js("return msel.size") == 0 and c.js("return lastOverlays.length") == n0, 'Esc nao tirou a escolha (ou Delete apagou)'
    click_node(c, NK('Matiz'))
    time.sleep(0.6)
    c.key('d', 2)
    time.sleep(0.5)
    assert c.js("return lastOverlays.length") == n0 + 1, 'Ctrl+D nao copiou'
    assert c.js("return mkBase(sel.key)") not in ('', k), 'a copia nao ficou escolhida'


@v6
def t6_barra_zoom(c):
    """/v6: os botoes da barra (- / + / % / caber tudo) e as teclas +/- mexem a CAMERA do jogo; o rotulo mostra o zoom"""
    c.js("G6.zoom(0.5); return 1")
    time.sleep(0.3)
    c.js("document.getElementById('cvz-in').click(); return 1")
    time.sleep(0.6)
    z1 = c.js("return G6.cam.z")
    assert abs(z1 - 0.625) < 0.02, f'+ da barra nao aproximou 25%: {z1}'
    assert c.js("return document.getElementById('cvz-n').textContent").startswith(str(round(z1 * 100))), 'o rotulo nao acompanhou'
    c.js("document.getElementById('cvz-n').click(); return 1")
    time.sleep(0.6)
    assert abs(c.js("return G6.cam.z") - 1) < 0.02, 'clique no % nao voltou a 100%'
    c.key('-')
    time.sleep(0.6)
    assert abs(c.js("return G6.cam.z") - 0.8) < 0.02, 'tecla - nao afastou'
    c.js("document.getElementById('cvz-fit').click(); return 1")
    time.sleep(0.15)
    assert c.js("return G6.flying()"), 'o caber tudo devia VOAR (animado), nao pular'
    time.sleep(0.8)
    r = c.js("""const r = document.getElementById('gcv').getBoundingClientRect(); return G6.scene.nodes.every(n => { const a = G6.scr(n.x, n.y), b = G6.scr(n.x + n.w, n.y + n.h);
      return a[0] >= r.left - 1 && a[1] >= r.top - 1 && b[0] <= r.right + 1 && b[1] <= r.bottom + 1; })""")
    assert r, 'caber tudo deixou no fora da vista'


@v6
def t6_botoes_parados(c):
    """/v6 (REPAGINADA 2026-11-27, B "cantos"): a barra do canvas SAIU; a VISTA e' uma pilula no canto de baixo a' direita (desfazer, zoom,
    caber, ⋯). O ⋯ abre POR CIMA dela (arrumar, cabos, programa) sem mexer em nenhum botao; o zoom muda o rotulo sem empurrar; clicar fora fecha"""
    assert c.js("return !document.getElementById('cv-h') && !document.getElementById('cable-btn') && !document.getElementById('pv-btn')"), 'a barra do canvas devia ter saido'
    r = c.js("const n = document.getElementById('cv-nav').getBoundingClientRect(), w = document.getElementById('gcv').getBoundingClientRect(); return [n.right <= w.right, n.bottom <= w.bottom, n.bottom > w.bottom - 40, n.left > w.left + w.width / 2]")
    assert r == [True] * 4, f'a pilula devia morar no canto de baixo a direita: {r}'
    pos = "return ['undo-btn', 'cvz-out', 'cvz-in', 'cvz-fit', 'nav-more'].map(i => { const r = document.getElementById(i).getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width)]; })"
    p0 = c.js(pos)
    c.click(*center(c, '#nav-more'))
    time.sleep(0.3)
    assert c.js("return !document.getElementById('nav-menu').hidden"), 'o menu ⋯ nao abriu'
    assert c.js(pos) == p0, f'abrir o menu mexeu nos botoes: {p0} -> {c.js(pos)}'
    r = c.js("const a = document.getElementById('nav-menu').getBoundingClientRect(), b = document.getElementById('cv-nav').getBoundingClientRect(); return [a.bottom <= b.top + 1, a.right <= b.right + 1, a.width > 200, !!document.querySelector('#nav-menu #tidy-btn'), !!document.querySelector('#nav-menu #cable-t'), document.querySelectorAll('#pv-seg button').length]")
    assert r == [True, True, True, True, True, 3], f'o menu devia abrir em cima da pilula com arrumar, cabos e programa: {r}'
    c.js("G6.zoom(0.3); return 1")
    time.sleep(0.4)
    c.js("G6.zoom(1); return 1")
    time.sleep(0.4)
    assert c.js(pos) == p0, 'o rotulo do zoom mudou de largura e empurrou os botoes'
    c.click(40, 140)   # o vazio do canvas, longe do menu
    time.sleep(0.3)
    assert c.js("return document.getElementById('nav-menu').hidden"), 'clicar fora nao fechou o menu'


@v6
def t6_saida_reabrir(c):
    """/v6 (2026-12-15) HDMI que cai e volta: escolher o MESMO monitor de novo nao dispara 'change' no <select> — o botao "↻ reabrir"
    manda o pedido de saida igual com again: 1 (o native reabre a janela); os outros pedidos de saida nao levam again. (2026-12-17) os monitores
    sao CARTOES: o telao novo diz "novo: usar", o clique ocupa ele em tela cheia; o que esta' no cabo e apagado oferece ligar; "numa janela" volta
    pra janela do tamanho de antes"""
    r = c.js("const real = window.fetch, got = []; window.fetch = (u, o) => { if (u === '/output') got.push(JSON.parse(o.body)); return Promise.resolve(new Response('{}')); };"
             " try { document.getElementById('out-again').click(); document.getElementById('out-w').dispatchEvent(new Event('change')); } finally { window.fetch = real; }"
             " return [got.length, got[0] && got[0].again, got[0] && got[0].monitor === outMon, got[1] && ('again' in got[1])]")
    assert r == [2, 1, True, False], f'o botao reabrir devia mandar o pedido de saida com again (e so\' ele): {r}'
    import dash_server
    mons = [{'name': 'HDMI-0', 'w': 3840, 'h': 2160, 'x': 0, 'y': 0, 'primary': True, 'label': ''}, {'name': 'DP-1', 'w': 1920, 'h': 1080, 'x': 3840, 'y': 0, 'primary': False, 'label': 'Grecko LED'}]
    ds0 = dash_server._cfg.get('on_set_output')
    ped = []
    def aplica(o):
        ped.append(o)
        m = next((x for x in mons if x['name'] == o['monitor']), None)
        dash_server._state['output'] = dict(dash_server._state['output'], monitor=o['monitor'], fullscreen=int(bool(o['fullscreen'])), window_w=m['w'] if m else o['w'], window_h=m['h'] if m else o['h'])
    dash_server._cfg['on_set_output'] = aplica
    dash_server._state['output'] = {'monitors': mons, 'monitor': '', 'fullscreen': 0, 'window_w': 800, 'window_h': 450, 'fps': 60, 'fps_target': 60}
    try:
        c.js("ledBusy = true; ledNow = %s; outApag = ['DP-3']; window.fetch0 = window.fetch; window._sg = 0; window.fetch = (u, o) => { if (u !== '/tela') return window.fetch0(u, o); if (o) window._sg = JSON.parse(o.body).segurar; return Promise.resolve(new Response(JSON.stringify({ s: window._sg ? 0 : 900, inibida: window._sg, segura: window._sg }))); }; openDrawer('eq', 'telao'); return 1" % json.dumps(mons[1]))
        time.sleep(0.8)
        r = c.js("return [[...document.querySelectorAll('#out-mons .mon-c')].map(b => [b.querySelector('b').textContent, b.querySelector('em').textContent, b.classList.contains('on')]), EQ_TRI.telao.s.textContent, document.querySelector('#ck-tela').className, document.querySelector('#ck-apaga').innerText]")
        assert r[0] == [['Grecko LED', 'novo: usar', False], ['monitor deste PC', '', False], ['monitor DP-3', 'ligar', False], ['numa janela', 'no ar', True]], f'os cartoes: {r[0]}'
        assert r[1] == 'telão novo' and 'off' in r[2] and '15 min' in r[3] and 'segurar' in r[3], f'a luz e o conferido: {r}'
        c.click(*center(c, '#ck-segura'))
        time.sleep(0.3)
        assert 'segurando' in c.js("return document.querySelector('#ck-apaga').innerText"), 'segurar acesa'
        c.click(*center(c, '#out-mons .mon-c', 0))
        time.sleep(3.2)
        r = c.js("return [document.querySelector('#out-mons .mon-c').innerText, EQ_TRI.telao.s.textContent, document.querySelector('#ck-tela').innerText, document.getElementById('out-jan').hidden]")
        assert (ped[-1]['monitor'], ped[-1]['fullscreen'], ped[-1]['w'], ped[-1]['h']) == ('DP-1', True, 1920, 1080), f'o clique ocupa o telao: {ped[-1]}'
        assert 'no ar' in r[0] and r[1] == 'Grecko LED · 1920×1080' and 'tamanho certo' in r[2] and r[3], f'no ar no telao: {r}'
        c.click(*center(c, '#out-mons .mon-c', 3))
        time.sleep(0.4)
        assert (ped[-1]['monitor'], ped[-1]['fullscreen'], ped[-1]['w']) == ('', False, 800), f'numa janela = o tamanho de antes: {ped[-1]}'
        assert c.js("return document.getElementById('out-jan').hidden") is False, 'numa janela mostra o tamanho'
    finally:
        dash_server._cfg['on_set_output'] = ds0
        dash_server._state.pop('output', None)
        c.js("window.fetch = window.fetch0 || window.fetch; ledBusy = false; ledNow = null; ledSig = null; outApag = []; telaInfo = null; openDrawer(''); return 1")


@v6
def t6_programa_monitor(c):
    """/v6 (REPAGINADA 2026-11-27): o PROGRAMA = um monitor preso no canto de BAIXO a' direita, EM CIMA da pilula (nao cobre a pilula);
    ▾ recolhe numa aba NO AR no mesmo canto; clicar na aba traz de volta; "fundo" pelo menu ⋯"""
    c.js("setPvw({ st: 'win' }); return 1")
    time.sleep(0.6)
    r = c.js("const a = document.getElementById('pvw').getBoundingClientRect(), b = document.getElementById('cv-nav').getBoundingClientRect(); return [!document.getElementById('pvw').hidden, a.bottom <= b.top + 1, Math.abs(a.right - b.right) < 3, a.width > 150]")
    assert r == [True, True, True, True], f'o monitor devia ficar no canto de baixo, em cima da pilula: {r}'
    c.click(*center(c, '#pvw-x'))
    time.sleep(0.4)
    r = c.js("const t = document.getElementById('pvw-tab'), a = t.getBoundingClientRect(), b = document.getElementById('cv-nav').getBoundingClientRect(); return [document.getElementById('pvw').hidden, !t.hidden, a.bottom <= b.top + 1]")
    assert r == [True, True, True], f'▾ devia recolher numa aba NO AR em cima da pilula: {r}'
    c.click(*center(c, '#pvw-tab'))
    time.sleep(0.4)
    assert c.js("return !document.getElementById('pvw').hidden && document.getElementById('pvw-tab').hidden"), 'a aba nao trouxe o monitor de volta'
    c.click(*center(c, '#nav-more'))
    time.sleep(0.3)
    c.click(*center(c, '#pv-seg button[data-st="bg"]'))
    time.sleep(0.4)
    assert c.js("return document.getElementById('pvw').classList.contains('bg')"), 'o menu ⋯ nao pos o programa de fundo'
    c.js("setPvw({ st: 'off' }); navPop(false); return 1")


@v6
def t6_cena_vai_volta(c):
    """/v6 (REPAGINADA 2026-11-27, pedido: "controle de cena tipo vai e volta e atribuir cenas pro MIDI"): ◀ / ▶ na barra de cima trocam pra
    cena de antes / a seguinte da lista (da' a volta); a PROXIMA aparece do lado e acende o GO; Equipamento › Controle tem um botao de
    MIDI learn por cena (e ◀ ▶ GO) que arma o learn sem fechar a gaveta"""
    for nm in ('vv-a', 'vv-b'):
        if not c.js(f"return lastScenes.some(s => s.name === {json.dumps(nm)})"):
            c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1")
            time.sleep(0.8)
    names = c.js("return lastScenes.map(s => s.name)")
    assert len(names) >= 2, f'precisava de 2 cenas: {names}'
    a0 = c.js("return activeScene")
    i0 = names.index(a0) if a0 in names else -1
    c.click(*center(c, '#sc-next'))
    for _ in range(20):
        time.sleep(0.15)
        if c.js("return activeScene") != a0:
            break
    a1 = c.js("return activeScene")
    assert a1 == names[(i0 + 1) % len(names)], f'▶ devia ir pra seguinte: {a0} -> {a1} ({names})'
    c.click(*center(c, '#sc-prev'))
    for _ in range(20):
        time.sleep(0.15)
        if c.js("return activeScene") != a1:
            break
    assert c.js("return activeScene") == names[i0 % len(names)], '◀ devia voltar'
    c.js(f"cueScene({json.dumps(names[-1])}); return 1")
    time.sleep(0.5)
    r = c.js("return [document.getElementById('cue-name').textContent, document.getElementById('go-top').classList.contains('ready')]")
    assert r == [names[-1], True], f'a PROXIMA devia aparecer na barra e acender o GO: {r}'
    c.js("cueScene(''); openDrawer('eq', 'controle'); return 1")
    time.sleep(0.6)
    c.js("document.querySelector('#midi-box .eq-dob[data-d=cenas]').open = true; return 1")
    n = c.js("return document.querySelectorAll('#midi-box .mscenes button').length")
    assert n == 7 + len(names), f'um botao de MIDI por cena + ◀▶ PROXIMA (o BANK, 12-06) + ‹ › pagina + ◀ ▶ + GO: {n}'
    c.click(*center(c, '#midi-box .mscenes button', 4))
    time.sleep(0.3)
    r = c.js("return [MIDI.learn, MIDI.armed, drawer]")
    assert r == [True, 'scene:prev', 'eq'], f'o botao devia armar o learn pra ◀ sem fechar a gaveta: {r}'
    c.js("setLearn(false); openDrawer(''); return 1")


@v6
def t6_midi_learn_claro(c):
    """/v6 (2026-12-02, pedido: "mapear os knobs nao funciona · deixe mais claro o que esta' sendo mapeado · por que meu MIDI esta' apagado ·
    o 1o Esc pra sair do MIDI nao ter a animacao do segure Esc"): learn = BARRA fixa com o passo (escolha | mexa pra X | feito CC → X) e a
    ultima mensagem que chegou; clicar no knob do canvas arma; o CC chega e mapeia; nota mapeada ACENDE o LED (manda nota de volta);
    o 1o Esc so' sai do learn (sem o anel de fechar)"""
    c.js("""window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),
      outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([...m]) }]]), onstatechange: null };
      MIDI.map = {}; LED.sent = {}; setLearn(true); return 1""")
    time.sleep(0.2)
    assert 'clique no controle' in c.js("return document.getElementById('midi-bar').textContent"), 'o learn devia mostrar a barra com o 1o passo'
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    lab = c.js(f"return alvoNome({json.dumps(kid)})")   # "matiz do Matiz"
    c.click(*scr(c, CTXY(NK('Matiz'), 'knob')))
    time.sleep(0.3)
    r = c.js("return [MIDI.armed, document.getElementById('midi-bar').textContent, document.getElementById('midi-bar').className]")
    assert r[0] == kid and lab in r[1] and 'GIRE' in r[1] and r[2] == 'armed', f'clicar no knob devia armar e a barra dizer o alvo: {r} ({lab})'
    c.js("midiMsg({ data: [0xB0, 16, 64] }); return 1")
    time.sleep(0.2)
    r = c.js("return [midiMap()['cc/1/16'], document.getElementById('midi-bar').textContent, document.getElementById('midi-bar').className]")
    assert r[0] == kid and 'CC 16' in r[1] and lab in r[1] and r[2] == 'ok', f'o CC devia mapear e a barra confirmar: {r}'
    assert 'chegou: knob 1 de cima (CC 16)' in r[1] and '✓ knob 1 de cima →' in r[1], f'a barra devia mostrar a ultima mensagem que chegou, com o nome da PECA do MIDI Mix: {r[1]}'
    c.js("midiArm('blackout'); midiMsg({ data: [0xB0, 17, 64] }); return 1")   # o caso real: knob encostado com o BLACKOUT armado
    time.sleep(0.2)
    r = c.js("return [midiMap()['cc/1/17'] || null, MIDI.armed, document.getElementById('midi-bar').textContent]")
    assert r[0] is None and r[1] == 'blackout' and 'BOTÃO' in r[2], f'knob nao pode virar o botao do BLACKOUT (e a barra avisa): {r}'
    c.js("midiMsg({ data: [0x90, 1, 127] }); midiMsg({ data: [0x80, 1, 0] }); return 1")
    time.sleep(0.4)
    assert c.js("return midiMap()['note/1/1']") == 'blackout', 'a nota devia mapear o BLACKOUT'
    c.js("setLearn(false); midiMsg({ data: [0x90, 1, 127] }); return 1")
    time.sleep(0.5)
    on = c.js("return document.getElementById('blk').classList.contains('on')")
    c.js("midiMsg({ data: [0x90, 1, 127] }); return 1")
    time.sleep(0.5)
    assert on and not c.js("return document.getElementById('blk').classList.contains('on')"), 'o botao mapeado devia ligar e desligar o BLACKOUT'
    c.js("setLearn(true); return 1")
    assert c.js("return window._sent.some(m => m[0] === 0x90 && m[1] === 1 && m[2] === 127)"), f'nota mapeada devia acender o LED: {c.js("return window._sent")}'
    c.send('Input.dispatchKeyEvent', type='keyDown', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    time.sleep(0.4)
    r = c.js("return [MIDI.learn, !!document.getElementById('esc-ring'), !!document.getElementById('midi-bar')]")
    c.send('Input.dispatchKeyEvent', type='keyUp', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    assert r == [False, False, False], f'o 1o Esc devia so sair do learn, sem o anel de fechar: {r}'
    # SEND ALL (MIDI Mix) = a RAJADA de todos os CCs vira um botao: aprende numa acao (nao num knob) e dispara 1 vez por rajada
    burst = "for (let i = 0; i < 33; i++) midiMsg({ data: [0xB0, 16 + i, 64] }); return 1"
    c.js("window._f = 0; CTRL['t:x'] = { kind: 'trig', fire: () => { window._f++; }, label: 'teste' }; setLearn(true); midiArm('t:x'); return 1")
    c.js(burst); time.sleep(0.3)
    r = c.js("return [midiMap()['sendall/0/0'] || null, Object.entries(midiMap()).filter(([k]) => k.startsWith('cc/')).map(([k, v]) => v).includes('t:x'), MIDI.miss]")
    assert r[:2] == ['cue:go', False] and 'fixos' in r[2], f'a rajada do SEND ALL e\' o botao SEND ALL (nao um CC) e, no MIDI Mix, ele e\' FIXO (= GO; 12-06): o learn recusa: {r}'
    c.js("setLearn(false); window._go = CTRL['cue:go']; CTRL['cue:go'] = CTRL['t:x']; return 1"); time.sleep(0.6)   # (SEND ALL = GO fixo: conta pelo GO)
    c.js(burst); time.sleep(0.2)
    assert c.js("return window._f") == 1, f'uma rajada = um disparo: {c.js("return window._f")}'
    c.js("CTRL['cue:go'] = window._go; return 1")
    c.js("MIDI.map = {}; saveMidi(); return 1")


@v6
def t6_midi_cenas(c):
    """/v6 (2026-12-02, pedido: "botoes que representam cada cena · knobs lembrados por cena"; 2026-12-05, pedido: "esquecer a ideia de
    sets e usar so' cenas"): ◀ ▶ andam na lista INTEIRA (da' a volta); o botao de uma cena (learn) vale em TODAS as cenas; o knob mapeado
    numa cena nao vale na outra; os mapas guardados POR BANCO viram globais UMA vez (sem tirar um global) e « banco » vira a pagina"""
    a0 = c.js("return activeScene")
    NOMES = ('st-a', 'st-b')
    for nm in NOMES:
        if not c.js(f"return lastScenes.some(s => s.name === {json.dumps(nm)})"):
            c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1")
            time.sleep(0.8)
    for i, nm in enumerate(NOMES):   # as do teste no topo da lista (o ambiente pode ter outras cenas depois)
        c.js(f"scenePost('/scene-move', {{ name: {json.dumps(nm)}, to: {i} }}); return 1"); time.sleep(0.4)
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null };"
         "MIDI.map = {}; MIDI.scenes = {}; saveMidi(); return 1")
    assert c.js("return lastScenes.slice(0, 2).map(s => s.name)") == ['st-a', 'st-b'], 'arrastar (/scene-move) devia por as do teste no topo'
    c.js("goScene('st-a'); return 1"); time.sleep(0.8)
    c.js("sceneStep(1); return 1"); time.sleep(0.8)
    assert c.js("return activeScene") == 'st-b', '▶ devia ir pra seguinte da lista'
    c.js("goScene('st-a'); return 1"); time.sleep(0.8)
    c.js("sceneStep(-1); return 1"); time.sleep(0.8)
    r = c.js("return [activeScene, lastScenes[lastScenes.length - 1].name]")
    assert r[0] == r[1], f'◀ na 1a devia dar a volta pra ULTIMA da lista: {r}'
    # botao EXTRA de cena (MUTE 2 = nota 4; REC ARM = nota 3 e' automatico): global, vale em qualquer cena
    c.js("goScene('st-a'); return 1"); time.sleep(0.8)
    c.js("setLearn(true); midiArm('scene:st-b'); midiMsg({ data: [0x90, 4, 127] }); setLearn(false); return 1"); time.sleep(0.3)
    assert c.js("return MIDI.map['note/1/4'] || null") == 'scene:st-b', 'o botao de cena devia ficar no mapa GLOBAL'
    c.js("midiMsg({ data: [0x90, 4, 127] }); return 1"); time.sleep(0.9)
    assert c.js("return activeScene") == 'st-b', 'o botao mapeado devia tocar a cena'
    # knob mapeado NESTA cena
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    c.js(f"setLearn(true); midiArm({json.dumps(kid)}); midiMsg({{ data: [0xB0, 19, 30] }}); return 1"); time.sleep(0.3)
    c.js("setLearn(false); return 1")
    assert c.js("return (MIDI.scenes['st-b'] || {})['cc/1/19']") == kid, 'o knob do modulo devia ficar guardado NA CENA'
    c.js("goScene('st-a'); return 1"); time.sleep(0.9)
    r = c.js("return [midiMap()['cc/1/19'] || null, midiMap()['note/1/4'] || null]")
    assert r == [None, 'scene:st-b'], f'o knob mapeado na st-b nao vale na st-a; o botao de cena vale: {r}'
    # MIGRACAO (uma vez): mapas POR BANCO -> globais (sem tirar um global); « banco » -> a pagina dos REC ARM
    r = c.js("""MIDI.map = { 'note/1/4': 'scene:st-b', 'note/1/25': 'set:prev', 'note/1/26': 'set:next' }; MIDI.scenes = { 'st-a': { 'note/1/10': 'set:next' } };
      LS.set('v6midiSet', { velho: { 'note/1/7': 'scene:st-a', 'note/1/4': 'scene:st-a' } }); LS.set('v6semBancos', false); midiSemBancos();
      const r = [MIDI.map['note/1/7'], MIDI.map['note/1/4'], MIDI.map['note/1/25'], MIDI.map['note/1/26'], MIDI.scenes['st-a']['note/1/10'], JSON.stringify(LS.get('v6midiSet', null))];
      MIDI.map['note/1/7'] = 'x'; midiSemBancos(); r.push(MIDI.map['note/1/7']); return r""")
    assert r == ['scene:st-a', 'scene:st-b', 'page:prev', 'page:next', 'page:next', '{}', 'x'], f'migracao dos mapas por banco: {r}'
    r = c.js("const b = document.getElementById('blk').getBoundingClientRect(); return [!!document.getElementById('set-name'), Math.round(b.right) <= innerWidth, document.documentElement.scrollWidth <= innerWidth]")
    assert r == [False, True, True], f'sem o nome do banco no botao da cena e a barra de cima continua cabendo: {r}'
    c.js("cueScene(''); MIDI.map = {}; MIDI.scenes = {}; saveMidi(); return 1")
    time.sleep(0.4)
    c.js(f"goScene({json.dumps(a0)}); return 1"); time.sleep(1.0)   # devolve a cena de antes (os testes seguintes contam com os nos dela)
    for nm in NOMES:
        c.js(f"scenePost('/scene-del', {{ name: {json.dumps(nm)} }}).catch(() => 0); return 1"); time.sleep(0.4)


@v6
def t6_rec_arm(c):
    """/v6 (2026-12-02, pedido: "os 8 REC ARM escolhem as cenas 1..8 do banco, na ordem, automatico · ordem com arrasta e solta · sem o
    (N)"; 2026-12-05: os bancos sairam, e' a LISTA): REC ARM n = a n-esima cena da lista (sem learn) e apertar = PROXIMA (nunca no ar);
    LED vazio/tem/no ar (pisca lento)/PROXIMA (pisca rapido); arrastar reordena (o clique de depois e' engolido) e os REC ARM seguem;
    tremido de 5 px ainda e' clique; o learn recusa REC ARM; mais de 8 cenas = paginas (BANK ◀ ▶ = page:prev/next; o SOLO ficou livre)"""
    a0 = c.js("return activeScene")
    NOMES = ('st-a', 'st-b', 'st-c')
    for nm in NOMES:
        if not c.js(f"return lastScenes.some(s => s.name === {json.dumps(nm)})"):
            c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1")
            time.sleep(0.8)
    for i, nm in enumerate(NOMES):   # as do teste no topo da lista (o ambiente pode ter outras cenas depois)
        c.js(f"scenePost('/scene-move', {{ name: {json.dumps(nm)}, to: {i} }}); return 1"); time.sleep(0.4)
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };"
         "MIDI.map = {}; MIDI.scenes = {}; LS.set('v6recCenas', false); Object.assign(LEDCFG, { air: 'lento', cue: 'rapido' }); return 1")   # (12-06: cena = aceso por padrao; aqui o pisca)
    # por PADRAO os REC ARM nao sao cenas; (12-06: "que seja sempre o mutador") sao o mutador do fader e o learn RECUSA
    r = c.js("setLearn(true); midiArm('cue:go'); midiMsg({ data: [0x90, 3, 127] }); const r = [recAuto(), midiMap()['note/1/3'] || null, MIDI.miss]; setLearn(false); MIDI.map = {}; saveMidi(); return r")
    assert r[0] == {} and r[1] == 'recmod:1' and 'mutador do fader 1' in r[2], f'REC ARM fora do modo cenas = mutador fixo (o learn recusa): {r}'
    c.js("LS.set('v6recCenas', true); MIDI.map = { 'note/1/3': 'scene:st-a', 'note/1/4': 'scene:st-b' }; MIDI.scenes = {}; recMigrate(); return 1")
    assert c.js("return [MIDI.map['note/1/3'] || null, MIDI.map['note/1/4']]") == [None, 'scene:st-b'], 'o mapa velho no REC ARM devia sair (e o do MUTE ficar)'
    c.js("MIDI.map = {}; saveMidi(); goScene('st-a'); return 1"); time.sleep(0.9)
    assert c.js("return lastScenes.length") < 8, 'o teste conta com uma posicao vazia (REC ARM 8)'
    r = c.js("return [lastScenes.slice(0, 3).map(s => s.name), midiMap()['note/1/3'], midiMap()['note/1/6'], midiMap()['note/1/24']]")
    assert r == [['st-a', 'st-b', 'st-c'], 'rec:1', 'rec:2', 'rec:8'], f'REC ARM 1..8 = as cenas da lista pela posicao: {r}'
    c.js("midiMsg({ data: [0x90, 6, 127] }); midiMsg({ data: [0x80, 6, 0] }); return 1"); time.sleep(0.6)
    assert c.js("return [lastCue, activeScene]") == ['st-b', 'st-a'], 'REC ARM 2 devia marcar a 2a cena como PROXIMA (sem por no ar)'
    c.js("window._sent = []; return 1"); time.sleep(1.3)
    led = c.js("const o = {}; for (const m of window._sent) (o[m[2]] = o[m[2]] || []).push(m[3]); return o")
    on_air, cue, empty = led.get('3', []), led.get('6', []), led.get('24', [])
    assert 127 in on_air and 0 in on_air and 127 in cue and 0 in cue and len(cue) > len(on_air), f'LED: no ar pisca lento, PROXIMA pisca rapido: {led}'
    assert 127 not in empty, f'LED de posicao vazia devia ficar apagado: {led}'
    c.js("window._sent = []; midiLeds(true); return 1")
    assert c.js("const s = window._sent.filter(m => m[2] === 9); return s.length ? s[s.length - 1][3] : null") == 127, 'a 3a cena da lista: o REC ARM 3 aceso'
    c.js("document.getElementById('cn-btn').click(); return 1"); time.sleep(0.4)
    assert c.js("return [!!document.getElementById('bank-tabs'), !!document.getElementById('sc-lib')]") == [False, False], 'as fichas de banco e o "todas as cenas" sairam'
    # arrastar st-c pro topo: reordena, nao poe nada no ar, os REC ARM seguem
    pc = c.js("const p = document.querySelector('.pad[data-sc=\"st-c\"]').getBoundingClientRect(); return [p.left + 40, p.top + p.height / 2]")
    pa = c.js("const p = document.querySelector('.pad[data-sc=\"st-a\"]').getBoundingClientRect(); return [p.left + 40, p.top + 4]")
    c.drag([pc, pa])
    time.sleep(0.9)
    r = c.js("return [lastScenes.slice(0, 3).map(s => s.name), activeScene, recScene(0).name, document.querySelectorAll('#sc-ins').length]")
    assert r == [['st-c', 'st-a', 'st-b'], 'st-a', 'st-c', 0], f'arrastar devia reordenar sem por no ar e o REC ARM 1 seguir: {r}'
    # tremido de 5 px = ainda e' clique (fase 2: o clique marca a PROXIMA, nao poe no ar)
    c.js("cueScene(''); return 1"); time.sleep(0.5)
    pb = c.js("const p = document.querySelector('.pad[data-sc=\"st-b\"]').getBoundingClientRect(); return [p.left + 40, p.top + p.height / 2]")
    c.drag([pb, [pb[0] + 3, pb[1] + 4]])
    time.sleep(0.9)
    r = c.js("return [activeScene, lastCue, lastScenes.slice(0, 3).map(s => s.name)]")
    assert r == ['st-a', 'st-b', ['st-c', 'st-a', 'st-b']], f'tremido pequeno devia ser clique (PROXIMA, sem por no ar e sem arrastar): {r}'
    # 2 cliques = no ar (a lista e' recriada no 1o: o duplo e' por tempo)
    time.sleep(0.6)
    pb = c.js("const p = document.querySelector('.pad[data-sc=\"st-b\"]').getBoundingClientRect(); return [p.left + 40, p.top + p.height / 2]")
    c.click(*pb); time.sleep(0.15); c.click(*pb)
    time.sleep(1.0)
    assert c.js("return activeScene") == 'st-b', '2 cliques numa cena deviam por no ar'
    c.js("document.body.classList.remove('cn-open'); return 1")
    # o learn recusa REC ARM; outro botao vira botao EXTRA (global)
    c.js("setLearn(true); midiArm('scene:st-a'); midiMsg({ data: [0x90, 3, 127] }); return 1"); time.sleep(0.2)
    r = c.js("return [midiMap()['note/1/3'], MIDI.miss, MIDI.armed]")
    assert r[0] == 'rec:1' and 'REC ARM' in r[1] and r[2] == 'scene:st-a', f'o learn devia recusar o REC ARM: {r}'
    c.js("midiMsg({ data: [0x90, 4, 127] }); setLearn(false); return 1"); time.sleep(0.2)
    assert c.js("return MIDI.map['note/1/4']") == 'scene:st-a', 'o MUTE 2 devia virar o botao extra da st-a'
    # DESENHO DO MIDI MIX (Equipamento › Controle): o alvo de cada controle agora, LEDs iguais ao aparelho, o controle mexido pisca
    c.js("openDrawer('eq', 'controle'); cueScene('st-a'); return 1"); time.sleep(0.8)
    r = c.js("""const d = document.querySelector('#midi-box .mixdraw'); if (!d) return null; const C = MXD.cells;
      const T = k => C[k].querySelector('span').textContent;
      return [T('note/1/3'), T('note/1/6'), T('note/1/9'), T('note/1/12'), T('note/1/4'),
        (recScene(3) || { name: '—' }).name, C['sendall/0/0'].classList.contains('on'), d.getBoundingClientRect().width <= document.getElementById('eq').getBoundingClientRect().width,
        document.querySelector('#eq').scrollWidth <= document.querySelector('#eq').clientWidth + 1]""")
    assert r and r[:3] == ['st-c', 'st-a', 'st-b'] and r[3] == r[5] and r[4] == 'st-a' and r[6:] == [True, True, True], f'(12-06: SEND ALL = GO, fixo) o desenho devia mostrar o alvo de cada botao (REC ARM = a cena da posicao): {r}'
    time.sleep(1.1)
    seen = c.js("""return new Promise(ok => { const el = MXD.cells['note/1/6'], v = new Set(); const t = setInterval(() => v.add(el.classList.contains('lit')), 30);
      setTimeout(() => { clearInterval(t); ok([...v].sort()); }, 700); })""")
    assert seen == [False, True], f'o LED da PROXIMA (REC ARM 2) devia piscar no desenho: {seen}'
    if os.environ.get('SHOT'):
        open(os.environ['SHOT'], 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    c.js("midiMsg({ data: [0xB0, 46, 10] }); return 1")
    assert c.js("return MXD.cells['cc/1/46'].classList.contains('hit')"), 'o knob mexido (CC 46 = coluna 5) devia piscar no desenho'
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    # DIGITAL = FISICO: o desenho fica na posicao do aparelho; o ponto azul = o valor do app; longe = anel laranja (soft takeover)
    c.js("MIDI.takeover = true; midiMsg({ data: [0xB0, 19, 0] }); midiMsg({ data: [0xB0, 20, 127] }); return 1"); time.sleep(0.3)
    r = c.js("""const C = MXD.cells, i = k => C[k].querySelector('i');
      return [i('cc/1/19').style.getPropertyValue('--f'), i('cc/1/20').style.getPropertyValue('--a'), C['cc/1/19'].classList.contains('unk'), C['cc/1/21'].classList.contains('unk') || MIDI.phys['cc/1/21'] != null]""")
    assert r == ['40px', '135deg', False, True], f'o fader 1 (CC 19 = 0) devia ficar embaixo e o knob 2 (CC 20 = 127) todo pra direita: {r}'
    c.js(f"MIDI.scenes[activeScene] = {{ 'cc/1/47': {json.dumps(kid)} }}; saveMidi(); return 1"); time.sleep(0.2)
    av = c.js(f"return CTRL[{json.dumps(kid)}].get()")
    far_v = 0 if av > 0.5 else 1
    c.js(f"MIDI.pick = {{}}; midiMsg({{ data: [0xB0, 47, {far_v * 127}] }}); return 1"); time.sleep(0.3)
    r = c.js("const el = MXD.cells['cc/1/47']; return [el.classList.contains('tv'), el.classList.contains('off'), el.querySelector('span').dataset.why]")
    assert r[0] and r[1] and 'pegar' in r[2], f'knob fisico longe do valor do app: ponto azul + anel laranja + dica de pegar: {r}'
    c.js(f"midiMsg({{ data: [0xB0, 47, {round(av * 127)}] }}); return 1"); time.sleep(0.3)
    assert not c.js("return MXD.cells['cc/1/47'].classList.contains('off')"), 'passou pelo valor: pegou, o anel laranja sai'
    c.js("MIDI.scenes[activeScene] = {}; saveMidi(); return 1")
    # fiel ao aparelho: a coluna da direita = SEND ALL, BANK LEFT, BANK RIGHT, SOLO; os nomes impressos; 9 colunas
    r = c.js("""const d = document.querySelector('.mixdraw'), C = MXD.cells, col = k => [...d.children].indexOf(C[k]) - 1;
      return [getComputedStyle(d).gridTemplateColumns.split(' ').length, col('sendall/0/0') % 9, col('note/1/25') % 9, col('note/1/27') % 9, col('cc/1/62') % 9,
        C['note/1/3'].querySelector('em').textContent, C['note/1/1'].querySelector('em').textContent]""")
    assert r == [9, 8, 8, 8, 8, 'REC ARM', 'MUTE'], f'o desenho devia seguir o aparelho (coluna da direita, rotulos): {r}'
    # NOME FISICO de cada mensagem + o selo nas listas
    r = c.js("return [hwName('cc/1/19'), hwName('cc/1/47'), hwName('cc/1/16'), hwName('note/1/9'), hwName('note/1/4'), hwName('note/1/26'), hwName('cc/1/62'), hwName('sendall/0/0')]")
    assert r == ['fader 1', 'knob 5 do meio', 'knob 1 de cima', 'REC ARM 3', 'MUTE 2', 'BANK RIGHT', 'fader MASTER', 'SEND ALL'], f'nomes das pecas do MIDI Mix: {r}'
    r = c.js("const m = [...document.querySelectorAll('#midi-box .mrow .hw')]; return [m.length, m.length ? m[0].querySelector('img').naturalWidth > 0 : false, m.map(x => x.textContent)]")
    assert r[0] >= 1 and r[1] and 'MUTE 2' in r[2], f'as listas de mapas deviam mostrar o selo + o nome da peca: {r}'
    # LED configuravel: PROXIMA = aceso (sem piscar)
    c.js("cueScene('st-a'); return 1"); time.sleep(0.5)
    c.js("const s = [...document.querySelectorAll('.led-cfg select')][LED_ESTADOS.findIndex(e => e[0] === 'cue')]; window._sent = []; s.value = 'aceso'; s.onchange(); return 1"); time.sleep(0.8)
    r = c.js("return [...new Set(window._sent.filter(m => m[2] === 6).map(m => m[3]))]")
    assert r == [127], f'PROXIMA configurada como ACESO nao devia piscar: {r}'
    c.js("Object.assign(LEDCFG, LED_PADRAO); LS.set('v6recLed', {}); return 1")
    # DE LONGE: os selos das pecas ligadas aparecem embaixo do modulo
    c.js(f"MIDI.scenes[activeScene] = {{ 'cc/1/47': {json.dumps(kid)} }}; saveMidi(); document.querySelector('#eq-x, #eq .x') && 0; openDrawer(''); window._hw = []; const o = hwImg; window._hwo = o; hwImg = k => (window._hw.push(k), o(k)); G6.fit(true); G6.zoom(0.3); return 1")
    time.sleep(0.8)
    if os.environ.get('SHOT2'):
        c.js("MIDI.scenes[activeScene]['note/1/1'] = 'blackout'; saveMidi(); return 1"); time.sleep(0.4)
        open(os.environ['SHOT2'], 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    r = c.js("const r = [...new Set(window._hw)]; hwImg = window._hwo; return r")
    assert 'cc/1/47' in r, f'de longe o selo do knob 5 do meio devia aparecer no modulo: {r}'
    c.js("G6.zoom(1); return 1")
    c.js("cueScene(''); openDrawer(''); return 1"); time.sleep(0.3)
    # mais de 8: paginas (BANK ▶ = page:next troca a pagina; o SOLO nao faz nada sozinho)
    r = c.js("""const keep = lastScenes; lastScenes = Array.from({ length: 11 }, (_, i) => ({ name: 'f' + i })); MIDI.page = 0;
      MIDI.map = { 'note/1/40': 'page:prev', 'note/1/41': 'page:next' };   // (12-06: BANK e' fixo = PROXIMA; a pagina vai por learn)
      const r = [recScene(0).name, recPages()]; midiRun('note/1/27', 0, true); r.push(recScene(0).name); midiRun('note/1/27', 0, false);
      midiRun('note/1/41', 0, true); r.push(recScene(0).name, !!recScene(2), !!recScene(3)); midiRun('note/1/40', 0, true); r.push(recScene(0).name);
      lastScenes = keep; MIDI.page = 0; sceneSig = ''; renderScenes(); return r""")
    assert r == ['f0', 2, 'f0', 'f8', True, False, 'f0'], f'11 cenas: BANK ▶ = pagina 2 (cenas 9-11), BANK ◀ volta; SOLO sozinho nao mexe: {r}'
    c.js("cueScene(''); MIDI.map = {}; MIDI.scenes = {}; LS.set('v6recCenas', false); saveMidi(); return 1")
    time.sleep(0.4)
    c.js(f"goScene({json.dumps(a0)}); return 1"); time.sleep(1.0)
    for nm in NOMES:
        c.js(f"scenePost('/scene-del', {{ name: {json.dumps(nm)} }}).catch(() => 0); return 1"); time.sleep(0.4)


@v6
def t6_saude_na_boia(c):
    """/v6 (REPAGINADA 2026-11-27): os avisos de saude sairam da barra (os chips) e moram NA BOIA: o numero de problemas em cima dela e a
    lista no titulo; clique = o diagnostico"""
    assert c.js("return !document.getElementById('ann') && !document.querySelector('#top .hc')"), 'os chips de saude deviam ter saido da barra'
    r = c.js("renderHealth.sig = ''; renderHealth(); const bad = healthRows.filter(r => SEV[r.sev] > 0).length, n = document.querySelector('#sos-btn .cnt'); return [bad, n ? n.textContent : null, n ? n.hidden : null]")
    assert r[1] == (str(r[0]) if r[0] else '') and r[2] == (not r[0]), f'a boia devia mostrar quantos problemas: {r}'


@v6
def t6_mao(c):
    """/v6 (REPAGINADA 2026-11-27, as macros: "viram o modulo MAO"): o modulo da roda (Mao) tem 4 faders M1-M4 e 4 pads. Arrastar o fader
    muda a macro; clique no jack do fader + clique num knob = o knob segue a macro (faixa de/ate' dentro da MAO); o pad manda pad:N na hora;
    escolher + Delete tira a MAO e solta os knobs"""
    c.js("const yb = Math.max(...G6.scene.nodes.map(n => n.y + n.h)); newMao([40, yb + 40]); G6.fit(true); return 1")
    time.sleep(0.8)
    assert c.js("return [maoStore().length, ctlStore().filter(c => isMaoId(c.id)).length, G6.scene.maos.length, G6.scene.ctls.filter(c => c.mao).length].join()") == '1,4,1,4', 'a MAO nao nasceu inteira'
    c.js("newMao([0, 0]); return 1")
    assert c.js("return maoStore().length") == 1, 'so\' uma MAO por cena'
    c.js("G6.zoom(1); const m = G6.scene.maos[0], r = document.getElementById('gcv').getBoundingClientRect(); G6.cam.x = m.x - 200; G6.cam.y = m.y - 200; G6.dirty(); return 1")
    time.sleep(0.5)
    a = scr(c, "(m => [m.x + 85, m.y + 118])(G6.scene.maos[0])")
    b = scr(c, "(m => [m.x + 85, m.y + 52])(G6.scene.maos[0])")
    c.drag([a, b])
    time.sleep(0.4)
    assert c.js("return macroV[1]") > 0.8, f'arrastar o fader M2 pra cima devia subir a macro: {c.js("return macroV")}'
    c.js("window.__grid = []; const f0 = window.fetch; window.fetch = (u, o) => { if (String(u).includes('/grid')) __grid.push(o && o.body); return f0(u, o); }; return 1")
    c.click(*scr(c, "(m => [m.x + 230, m.y + 60])(G6.scene.maos[0])"))
    time.sleep(0.3)
    assert any('pad:1' in (x or '') for x in c.js("return __grid")), 'o pad 1 nao mandou o evento'
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    K = NK('Matiz')
    c.click(*scr(c, "(m => [m.x + 39, m.y + 166])(G6.scene.maos[0])"))
    time.sleep(0.3)
    assert c.js("return !!(G6.hand() && G6.hand().sticky)"), 'clique no jack do fader nao deixou o cabo na mao'
    c.click(*scr(c, CTXY(K, 'knob')))
    time.sleep(0.6)
    kn = c.js(f"const n = {K}; return ((stackOf(n.key)[0].mod || {{}})[knobsOf(n.an.file)[0]] || {{}}).id || ''")
    assert kn == 'mao-m1', f'o knob devia seguir o M1: {kn!r}'
    assert c.js("return G6.scene.maos[0].rows.length === 1 && G6.scene.cvs.some(v => v.c.id === 'mao-m1')"), 'a faixa/cabo do M1 nao apareceu'
    c.click(*scr(c, "(m => [m.x + 150, m.y + 20])(G6.scene.maos[0])"))
    time.sleep(0.3)
    assert c.js("return msel.has('mao:' + G6.scene.maos[0].id)"), 'clicar no corpo devia escolher a MAO'
    c.key('Delete')
    time.sleep(0.6)
    r = c.js(f"const n = {K}; return [maoStore().length, ctlStore().filter(c => isMaoId(c.id)).length, !!((stackOf(n.key)[0].mod || {{}})[knobsOf(n.an.file)[0]])]")
    assert r == [0, 0, False], f'Delete devia tirar a MAO e soltar o knob: {r}'


@v6
def t6_envelope_e2(c):
    """/v6 (REPAGINADA 2026-11-27, E2): o GATILHO (entrada de evento) mora na coluna da esquerda com o nome em plaqueta; as DUAS saidas
    (sinal redondo e o ½ quadrado) juntas na placa OUT da direita; o evento sem modulo (secao) vira o NOME do gatilho; o gatilho e' alvo"""
    c.js(f"const n = {NK('Matiz')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.5)
    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[1], 'drop'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    r = c.js("""return G6.scene.ctls.filter(c => !c.mao).map(c => [c.L.gin[0] > 0 && c.L.gin[0] < 50, c.L.out[0] === c.L.cmp[0], c.L.out[0] > c.w - 40, c.L.cmp[1] > c.L.out[1],
      c.L.gin[0] < c.L.scr.x && c.L.out[0] > c.L.scr.x + c.L.scr.w, c.trig])""")
    assert len(r) == 2 and all(x[:5] == [True] * 5 for x in r), f'gatilho a esquerda, sinal e ½ juntos na placa OUT: {r}'
    assert sorted(x[5] for x in r) == ['drop', 'gatilho'], f'o evento sem modulo (secao drop) devia virar o nome do gatilho: {r}'
    assert c.js("const c = G6.scene.ctls.find(c => !c.mao); return G6.evTargets().some(t => t.t === 'ctl' && t.id === c.id && Math.abs(t.at[0] - c.x - c.L.gin[0]) < 1)"), 'o gatilho devia ser alvo de cabo de evento'



@v6
def t6_peles(c):
    """/v6 (PELES 2026-11-27, "faça todas podendo mudar" + "faça tudo escuro"): o menu ⋯ troca a pele na hora (lembrada); cada pele desenha sem
    erro, e' ESCURA (corpo dos modulos e mesa) e cumpre o contraste prometido (texto >= 4,5:1, ponteiro >= 3:1); 'Hoje' volta ao de sempre"""
    ids = c.js("return Object.keys(SKINS)")
    assert len(ids) >= 10, ids
    c.click(*center(c, '#nav-more'))
    time.sleep(0.3)
    assert c.js("return document.querySelectorAll('#skin-list button').length") == len(ids), 'o menu devia listar as peles'
    c.click(*center(c, '#skin-list button[data-skin="neon"]'))
    time.sleep(0.6)
    assert c.js("return [document.body.dataset.skin, document.body.classList.contains('skinned'), LS.get('v6skin', '')].join()") == 'neon,true,neon', 'o clique nao trocou a pele'
    c.js("navPop(false); return 1")
    for sk in ids:
        c.js(f"setSkin({json.dumps(sk)}); return 1")
        time.sleep(0.5)
        bad = c.js("return skinContrast(SK.id).filter(r => r[1] < r[2])")
        assert not bad, f'{sk}: contraste abaixo do minimo: {bad}'
        if sk != 'atual':
            dk = c.js("return [relL(SK.mod.base[0]), relL(SK.mod.base[1])]")
            assert max(dk) < 0.2, f'{sk}: os modulos deviam ser escuros: {dk}'
        assert c.js("return G6.stats.fps > 0 && G6.scene.nodes.length > 0"), f'{sk}: o quadro parou'
    c.js("setSkin('atual'); return 1")
    time.sleep(0.4)
    assert c.js("return [document.body.dataset.skin, document.body.classList.contains('skinned'), !!SK.mod].join()") == 'atual,false,false', 'Hoje devia voltar ao de sempre'


OUT_SRC = "G6.scene.nodes.find(n => n.kind === 'out' && inputsOf(rowOf(n.key)).some(w => nodeKeyOfRef(w.ref) === ({SRC}).key))".replace('{SRC}', SRC)


@v6
def t6_cabo_cor_fixa(c):
    """/v6 (2026-11-26, pedido: "ao pegar um cabo ele muda de cor, isso nao deve acontecer"): pegar a ponta de um cabo de IMAGEM = a mao tem
    a cor DELE; ligado noutra entrada, continua com ela. Cabo de CONTROLE: pegar no centro do knob = a mao com a cor dele; noutro knob, a mesma"""
    w0 = f"G6.scene.wires.find(w => w.b === {NK('Matiz')} && w.wid.t === 'a')"
    col0 = c.js(f"return {w0}.col")
    c.click(*scr(c, f"G6.inAt({NK('Matiz')}, 'a', 0)"))
    time.sleep(0.3)
    assert c.js("return !!(cable && cable.sticky)"), 'clique na entrada ligada nao pegou a ponta'
    assert c.js("return cable.col") == col0, f'a mao mudou a cor do cabo: {col0} -> {c.js("return cable.col")}'
    out2 = c.js(f"return {OUT_SRC}.key")
    c.click(*scr(c, f"(n => [n.x + n.ports.L[0][0], n.y + n.ports.L[0][1]])(G6.scene.by[{json.dumps(out2)}])"))
    time.sleep(0.6)
    col1 = c.js(f"return (G6.scene.wires.find(w => w.b.key === {json.dumps(out2)} && w.a === {NK('Contornar')}) || {{}}).col")
    assert col1 == col0, f'ligado noutra entrada o cabo trocou de cor: {col0} -> {col1}'

    c.js(f"const n = {NK('Matiz')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cc0 = c.js(f"return G6.scene.cvs.find(v => v.n === {NK('Matiz')}).col")
    c.click(*scr(c, CJXY(NK('Matiz'))))
    time.sleep(0.3)
    assert c.js("return G6.hand() && G6.hand().col") == cc0, f'a mao do cabo de controle mudou de cor: {cc0} -> {c.js("return G6.hand() && G6.hand().col")}'
    c.click(*scr(c, CJXY(NK('Contornar'))))
    time.sleep(0.6)
    cc1 = c.js(f"return (G6.scene.cvs.find(v => v.n === {NK('Contornar')}) || {{}}).col")
    assert cc1 == cc0, f'o cabo de controle ligado noutro knob trocou de cor: {cc0} -> {cc1}'


@v6
def t6_inverter_alterador(c):
    """/v6 (2026-11-26, pedido: "botao no envelope pra inverter o sinal: o que sobe no kick passa a descer"): a tecla do alterador vira a faixa
    de TODAS as ligacoes (de > ate'); ligacao nova de um invertido ja' nasce invertida; de novo = volta"""
    kn = c.js(f"const n = {NK('Matiz')}, k = knobsOf(n.an.file)[0]; applyPreset(n.key, 0, k, 'pulsa'); cvSig = ''; renderBoxes(); return k")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid = c.js("return G6.scene.ctls[0].id")
    lohi = lambda: c.js(f"return mvUseLoHi(ctlRowsOf({json.dumps(cid)})[0])")
    lo, hi = lohi()
    assert lo < hi, f'o pulsa devia nascer subindo: {lo} {hi}'
    b = scr(c, "(c => [c.x + c.L.inv[0], c.y + c.L.inv[1]])(G6.scene.ctls[0])")
    c.click(*b)
    time.sleep(0.5)
    lo2, hi2 = lohi()
    assert abs(lo2 - hi) < 1e-3 and abs(hi2 - lo) < 1e-3, f'a tecla nao inverteu a faixa: {lo},{hi} -> {lo2},{hi2}'
    assert c.js(f"return ctlInverted({json.dumps(cid)})"), 'o alterador nao ficou invertido'
    c.js(f"const n = {NK('Contornar')}; linkMv(n.key, 0, knobsOf(n.an.file)[0], {json.dumps(cid)}); return 1")
    time.sleep(0.4)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert len(r) == 2 and all(a > b_ for a, b_ in r), f'a ligacao nova de um invertido devia nascer invertida: {r}'
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    c.click(*scr(c, "(c => [c.x + c.L.inv[0], c.y + c.L.inv[1]])(G6.scene.ctls[0])"))
    time.sleep(0.5)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert all(a < b_ for a, b_ in r), f'a 2a vez nao voltou ao normal: {r}'
    # (2026-12-02, pedido: "selecionar qual das entradas inverter"): a teclinha ↗/↘ de CADA linha inverte so' aquela ligacao
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    c.click(*scr(c, "(c => [c.x + c.L.rows[1].ix, c.y + c.L.rows[1].y])(G6.scene.ctls[0])"))
    time.sleep(0.5)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert r[0][0] < r[0][1] and r[1][0] > r[1][1], f'a tecla da 2a linha devia inverter SO ela: {r}'
    assert not c.js(f"return ctlInverted({json.dumps(cid)})"), 'com uma so invertida o INVERTER de cima fica apagado'
    c.click(*scr(c, "(c => [c.x + c.L.rows[1].ix, c.y + c.L.rows[1].y])(G6.scene.ctls[0])"))
    time.sleep(0.5)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert all(a < b_ for a, b_ in r), f'de novo = volta ao normal: {r}'


@v6
def t6_forca_no_fader(c):
    """/v6 (2026-12-18, pedido: "mudar opacidade por força nos modulos que tem essa propriedade"): o fader embaixo da tela = a FORCA onde ela e' o
    "quanto" (o knob dela sai da fileira); o cabo do alterador (no fader e na tela) e o arrasto mexem nela; a opacidade so' aparece, como knob, em
    cena antiga que a deixou mexida; quem desenha (Linhas), a forca de dois lados (Torcer) e o Brilhar (// fader: opacidade: "nesse nao fazia
    sentido trocar") seguem com a opacidade"""
    k = c.js(f"return {NK('Matiz')}.key"); K = json.dumps(k); N = f"G6.scene.by[{K}]"
    def vira(f, extra=''):
        c.js(f"const s = stackOf({K})[0]; s.file = 'presets/atomos/{f}.frag'; s.fx = {{}}; s.opacity = 1; delete s.mod; {extra}; sendBindings(true); cvSig = ''; renderBoxes(); G6.fit(true); return 1")
        time.sleep(0.6)
        return c.js(f"const n = {N}, f = n.ctrls.find(q => q.kind === 'fader'); return {{ id: f.id.split(':').pop(), jack: n.ctrls.find(q => q.kind === 'cvj' && !q.kn).n, kn: n.knobs.map(q => q.n), v: f.get(), lbl: n.L.hfader.lbl }}")
    for f, kn in (('Onda', ['tamanho', 'velocidade']), ('Esticar', [])):
        r = vira(f)
        assert r['id'] == r['jack'] == 'forca' and r['kn'] == kn and r['lbl'] == 'força', f'{f}: o fader devia ser a forca: {r}'
    for f in ('Linhas', 'Torcer', 'Matiz', 'Raios', 'Vinheta', 'Grao', 'Afiar', 'Paleta', 'Tingir', 'Niveis', 'Limiar'):
        r = vira(f)
        assert r['id'] == r['jack'] == 'opacity' and 'opacity' not in r['kn'] and not r['lbl'], f'{f}: o fader devia seguir a opacidade: {r}'
        assert f in ('Linhas', 'Torcer', 'Matiz') or 'forca' in r['kn'], f'{f}: a forca devia seguir knob: {r}'
    # Brilhar: a forca e' knob e o som pode mexer nela com o fader LIVRE
    r = vira('Brilhar', "s.opacity = 0.8; s.mod = { forca: { b: ['agudo'], lo: 0, hi: 0.46, modo: 'segue', seg: { a: 10, r: 200 }, id: 'brl' } }")
    assert r['id'] == r['jack'] == 'opacity' and r['kn'] == ['forca', 'limiar', 'tamanho'] and not r['lbl'], f'Brilhar: o fader e a opacidade, a forca e knob: {r}'
    x, y = scr(c, CTXY(N, 'fader'))
    c.drag([(x, y), (x - 30, y), (x - 60, y)]); time.sleep(0.5)
    v = c.js(f"const s = stackOf({K})[0]; return [s.opacity, (s.mod.forca || {{}}).id]")
    assert v[0] < 0.7 and v[1] == 'brl', f'com o som na forca, o fader do Brilhar devia mexer na opacidade: {v}'
    r = vira('Onda', 's.fx = { forca: 0.5 }')
    x, y = scr(c, CTXY(N, 'fader'))
    c.drag([(x, y), (x - 30, y), (x - 60, y)]); time.sleep(0.5)
    v = c.js(f"const s = stackOf({K})[0]; return [s.fx.forca, s.opacity ?? 1]")
    assert v[0] < 0.4 and v[1] == 1, f'arrastar o fader devia baixar a forca, nao a opacidade: {v}'
    # cena antiga: a opacidade mexida aparece como knob, com o valor; em 100% (e sem alterador) some
    assert 'opacity' in vira('Onda', 's.opacity = 0.4')['kn'], 'a opacidade guardada ficou escondida'
    c.js(f"const q = {N}.ctrls.find(q => q.kind === 'knob' && q.kn.n === 'opacity'); q.set(1); q.io.commit(); renderBoxes(); return 1"); time.sleep(0.5)
    assert 'opacity' not in c.js(f"return {N}.knobs.map(q => q.n)"), 'de volta em 100%, o knob da opacidade devia sumir'
    # o cabo de um alterador: no fader e na tela do modulo = a forca
    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); G6.fit(true); return 1"); time.sleep(0.7)
    for alvo in (CTXY(N, 'fader'), f"(n => [n.x + n.L.scr.x + 30, n.y + n.L.scr.y + 30])({N})"):
        c.js(f"delete stackOf({K})[0].mod; sendBindings(true); cvSig = ''; renderBoxes(); return 1"); time.sleep(0.5)
        a, b = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])"), scr(c, alvo)
        c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 60), b]); time.sleep(0.6)
        r = c.js(f"const n = {N}, j = n.ctrls.find(q => q.kind === 'cvj' && !q.kn), v = G6.scene.cvs.find(v => v.n === n); return [Object.keys(stackOf({K})[0].mod || {{}}), v && [v.kn.x - j.x, v.kn.y - j.y]]")
        assert r == [['forca'], [0, 0]], f'o cabo devia ligar na forca e chegar no jack do fader: {r}'


@v6
def t6_sem_fim(c):
    """/v6 (2026-12-18, pedido: "o girar do polar com algum modulador seja capaz de girar infinito"): a tecla ∞ so' aparece na linha de um knob que
    fecha a volta (// volta: do atomo), marca SO' aquela ligacao (gira = 1), sobrevive a mudar o alterador e nao vai junto pra ligacao nova"""
    k = c.js(f"const n = {NK('Matiz')}, s = stackOf(n.key)[0]; s.file = 'presets/atomos/Polar.frag'; s.fx = {{ giro: 0.5 }}; delete s.mod; applyPreset(n.key, 0, 'giro', 'respira'); cvSig = ''; renderBoxes(); return n.key")
    time.sleep(0.6)
    cid = c.js("return G6.scene.ctls[0].id")
    c.js(f"const n = {NK('Contornar')}; linkMv(n.key, 0, knobsOf(n.an.file)[0], {json.dumps(cid)}); G6.fit(true); return 1")
    time.sleep(0.6)
    rows = c.js("const c = G6.scene.ctls[0]; return c.rg.map((u, i) => [u.n, !!c.L.rows[i].gx])")
    assert len(rows) == 2 and all(gx == (n == 'giro') for n, gx in rows), f'a tecla ∞ so no knob que fecha a volta: {rows}'
    i = [n for n, _ in rows].index('giro')
    PT, MOD = f"(c => [c.x + c.L.rows[{i}].gx, c.y + c.L.rows[{i}].y])(G6.scene.ctls[0])", f"return stackOf({json.dumps(k)})[0].mod.giro"
    antes = c.js(MOD)
    c.click(*scr(c, PT))
    time.sleep(0.6)
    m = c.js(MOD)
    assert m.get('gira') == 1 and [m['lo'], m['hi']] == [antes['lo'], antes['hi']], f'a tecla devia ligar o sem fim e deixar a faixa: {antes} -> {m}'
    import dash_server as _ds
    srv = [x for b in _ds._state['bindings'].values() for s in b.get('shaders') or () for x in (s.get('mod') or {}).values() if x.get('gira')]
    assert len(srv) == 1, f'o servidor devia ter UMA ligacao sem fim: {srv}'
    c.js(f"frqSet({json.dumps(cid)}, 2, true); return 1")   # mudar a receita viaja; a marca e' da ligacao
    time.sleep(0.5)
    r = c.js(f"const L = []; forEachMod((m, w) => {{ if (m.id === {json.dumps(cid)}) L.push([w.n, m.gira || 0, m.lfo.r]); }}); return L")
    assert sorted(x[1] for x in r) == [0, 0, 1] and all(x[2] == 2 for x in r), f'so o giro gira, e todos na frequencia nova: {r}'
    c.click(*scr(c, PT))
    time.sleep(0.5)
    assert 'gira' not in c.js(MOD), 'de novo = volta a ser vai e volta'


@v6
def t6_trocar_fonte(c):
    """/v6 (2026-11-26, pedido: "trocar a fonte de algo que ja' existe direto no canvas"): a tecla TROCAR embaixo da tela abre ali a lista de
    fontes (a que toca marcada); escolher outra = ela entra no LUGAR da que estava; Esc fecha"""
    ADD = f"(n => {{ const q = n.ctrls.find(c => c.kind === 'addc'); return [n.x + q.x, n.y + q.y]; }})({SRC})"
    c.click(*scr(c, ADD))
    time.sleep(0.4)
    r = c.js("const l = document.querySelector('.nmenu.wh-list'); return l ? [l.querySelector('.nm-h').textContent, l.querySelectorAll('.nm-it').length, l.querySelectorAll('.nm-it.cur').length] : null")
    n_src, has = c.js(f"return [srcItems().length, srcItems().some(x => x[0] === rowOf({SRC}.key).file)]")
    assert r and r[0] == 'trocar a fonte' and r[1] == n_src and r[2] == (1 if has else 0), f'a tecla TROCAR devia abrir a lista de TODAS as fontes ({n_src}), a que toca marcada ({has}): {r}'
    if r[1] - r[2] >= 1:
        sid, f0 = c.js(f"const o = rowOf({SRC}.key); return [o.id, o.file]")
        c.js("tpCfg.quant = ''; return 1")
        i = c.js("return [...document.querySelectorAll('.nmenu.wh-list .nm-it')].findIndex(b => !b.classList.contains('cur'))")
        c.click(*center(c, '.nmenu.wh-list .nm-it', i))
        time.sleep(0.6)
        f1 = c.js(f"return rowById({json.dumps(sid)}).file")
        assert f1 != f0, 'escolher outra fonte nao trocou o leitor'
    else:
        print("      (nenhuma outra fonte no ambiente: a troca em si nao foi testada)")
        c.key('Escape')
        time.sleep(0.3)
        assert not c.js("return !!document.querySelector('.nmenu.wh-list')"), 'Esc nao fechou a lista'


@v6
def t6_modo_unico(c):
    """/v6 (2026-11-26, pedido: "abandonar o TOCAR: toca nessa tela mesmo, tipo um VCV"): sem TOCAR|MONTAR, F1 nao muda nada, sem o botao
    MISTURA (o mixer vem da roda), SOCORRO = so' o icone sem tampa"""
    r = c.js("return [document.body.dataset.mode, !!document.getElementById('mode-seg'), !!document.getElementById('add-mix'), document.getElementById('sos-btn').textContent.replace(/\\d+/g, '').trim(), !!document.getElementById('sos-btn').dataset.guard]")
    assert r == ['montar', False, False, '', False], f'modo unico / barra: {r}'
    c.key('F1')
    time.sleep(0.3)
    assert c.js("return document.body.dataset.mode === 'montar' && document.getElementById('gcv').getBoundingClientRect().width > 300"), 'F1 mexeu na tela'


@v6
def t6_equipamento_abas(c):
    """/v6 (revisao 2026-11-26; a lista 'a esquerda em 2026-12-17): cada parte do EQUIPAMENTO desenha o que mostra — o CONTROLE ja' abriu VAZIO
    (o onEqShow esperava outros nomes); a ajuda das teclas sem TOCAR"""
    for id_ in c.js("return EQ_LIN.filter(l => l[1]).map(l => l[0])"):
        c.js(f"openDrawer('eq', {json.dumps(id_)}); return 1")
        time.sleep(0.2)
        r = c.js("return [eqTab, [...document.querySelectorAll('#eq section')].filter(s => s.offsetParent).reduce((t, s) => t + s.textContent.trim().length, 0), document.querySelector('#eq .db').scrollWidth - document.querySelector('#eq .db').clientWidth]")
        assert r[0] == id_ and r[1] > 20, f'a parte {id_} abriu vazia: {r}'
        assert r[2] <= 1, f'a parte {id_} rola pro lado: {r}'
    c.js("openDrawer('eq', 'midi'); openDrawer('eq', 'teclas'); return 1")
    time.sleep(0.5)
    r = c.js("return [document.getElementById('midi-box').children.length, document.querySelectorAll('#keyhelp b').length, document.getElementById('keyhelp').textContent]")
    assert r[0] > 0 and r[1] > 5, f'a aba CONTROLE abriu vazia: midi {r[0]}, teclas {r[1]}'
    assert 'TOCAR' not in r[2] and 'MONTAR' not in r[2], 'a ajuda das teclas ainda fala de TOCAR/MONTAR'
    c.js("openDrawer(''); return 1")


@v6
def t6_equipamento_luzes(c):
    """(2026-12-17, desenho aprovado) a LISTA do Equipamento responde "o que falta pra funcionar aqui": cada linha do lugar tem a luz E uma
    frase (nunca so' a cor), o clique (de mouse) abre a parte, o stream troca a luz sem recriar o botao, e os nomes de antes ainda abrem"""
    import dash_server
    st = dash_server._state
    def ve(id_):
        return c.js(f"const e = EQ_TRI[{json.dumps(id_)}]; return [e.l.hidden ? null : e.l.className.replace('eqt-luz ', ''), e.s.textContent]")
    mons = [{'name': 'HDMI-0', 'w': 3840, 'h': 2160, 'x': 0, 'y': 0, 'primary': True}, {'name': 'DP-1', 'w': 1920, 'h': 1080, 'x': 3840, 'y': 0, 'primary': False}]
    c.js("window.fetch0 = window.fetch; window.fetch = (u, o) => u === '/tela' ? Promise.resolve(new Response('{}')) : window.fetch0(u, o); telaInfo = null; openDrawer('eq', 'teclas'); ledBusy = true; window._b = EQ_TRI.telao.b; return 1")   # o /outputs e o /tela leem ESTA maquina
    try:
        casos = [   # (o que o motor diz, o telao no cabo, linha, luz, pedaco da frase)
            ({'output': {'monitors': mons[:1], 'monitor': '', 'window_w': 640}}, None, 'telao', 'off', 'janela'),
            ({'output': {'monitors': mons, 'monitor': 'HDMI-0', 'fullscreen': 1}}, mons[1], 'telao', 'warn', 'telão novo'),
            ({'output': {'monitors': mons, 'monitor': 'DP-1', 'fullscreen': 1}}, mons[1], 'telao', 'ok', 'DP-1 · 1920×1080'),
            ({'output': {'monitors': mons[:1], 'monitor': 'DP-1', 'fullscreen': 1}}, None, 'telao', 'bad', 'DP-1 sumiu'),
            ({'health': {'audio_age': None}}, None, 'som', 'off', 'sem som'),
            ({'health': {'audio_age': 0.1}, 'audio_source': 'mesa'}, None, 'som', 'warn', 'medir silêncio'),
            ({'health': {'audio_age': 9.0}, 'audio_source': 'mesa'}, None, 'som', 'bad', 'parou'),
        ]
        for mot, led, id_, cor, frase in casos:
            st.update(mot)
            c.js(f"ledNow = {json.dumps(led)}; return 1")
            time.sleep(0.4)
            r = ve(id_)
            assert r[0] == cor and frase in r[1], f'{id_} com {mot}: {r}, devia ser {cor} "{frase}"'
        dash_server._tuning.SILENCIO = {'quando': '2026-12-17 18:40', 'amp': 0.01, 'fonte': 'mesa'}   # medido NESTA entrada
        st['health'] = {'audio_age': 0.1}
        time.sleep(0.4)
        assert ve('som')[0] == 'ok', f'silencio medido e som chegando = verde: {ve("som")}'
        st['audio_source'] = 'outra'
        time.sleep(0.4)
        assert ve('som')[0] == 'warn', f'a medida de OUTRA entrada nao vale: {ve("som")}'
        assert ve('luzes') == ['off', 'sem luzes'] and ve('arquivos')[0] is None, 'sem luz nao acende; Arquivos nao e\' do lugar'
        c.click(*center(c, '#eq-tri .eqt-l[data-t="som"]'))
        time.sleep(0.2)
        r = c.js("return [eqTab, document.getElementById('eq-tit').textContent, document.getElementById('eq-audio').offsetParent !== null, window._b === EQ_TRI.telao.b && window._b.isConnected]")
        assert r == ['som', 'Som', True, True], f'o clique na linha abre a parte (e a linha e\' a mesma peca): {r}'
        r = c.js("return ['entrada', 'audio', 'saida', 'telas', 'lib', 'controle', 'nada'].map(t => (setEqTab(t), eqTab))")
        assert r == ['som', 'som', 'telao', 'telao', 'arquivos', 'midi', 'telao'], f'os nomes de antes: {r}'
    finally:
        for k in ('output', 'health', 'audio_source'):
            st.pop(k, None)
        if hasattr(dash_server._tuning, 'SILENCIO'):
            del dash_server._tuning.SILENCIO
        c.js("window.fetch = window.fetch0; ledBusy = false; ledSig = null; ledNow = null; openDrawer(''); return 1")


@v6
def t6_arquivos_pecas(c):
    """(2026-12-17, pedido: "88 efeitos numa lista so'") Arquivos em PECAS: efeitos por familia com a busca, os classicos dobrados, os internos
    fora; renomear/apagar so' na peca ESCOLHIDA, que diz em quais cenas esta'; a transicao roda na peca e o clique escolhe a de sempre"""
    import dash_server
    c.js("LS.set('v6arq', 'efeitos'); arqTab = 'efeitos'; openDrawer('eq', 'arquivos'); return 1")
    time.sleep(0.8)
    r = c.js("""const P = [...document.querySelectorAll('#arq-list .arq-pc')], vis = P.filter(p => p.checkVisibility()), at = lastShaderList.filter(f => isAtomFile(f));
      return [vis.length, at.filter(f => !arqInterno(f)).length, P.some(p => /^(image|.*\\/(Luma|Fundo))\\.frag$/.test(p.dataset.s)), document.querySelectorAll('#arq-fams button').length > 8,
        [...document.querySelectorAll('#eq-lib button')].filter(b => b.offsetParent && /^(renomear|apagar)$/.test(b.textContent)).length, document.querySelector('#arq-list details').open,
        vis.every(p => p.querySelector('.ico use').getAttribute('href').length > 3)]""")
    assert r[0] == r[1] > 30 and r[2:] == [False, True, 0, False, True], f'as pecas dos efeitos: {r}'
    c.click(*center(c, '#arq-fams button[data-fam="cor"]'))
    time.sleep(0.2)
    r = c.js("return [...document.querySelectorAll('#arq-list .arq-pc')].map(p => catOf(p.dataset.s))")
    assert r and set(r) == {'cor'}, f'a familia filtra: {r}'
    c.click(*center(c, '#arq-list .arq-pc[data-s$="/Matiz.frag"]'))
    time.sleep(0.3)
    r = c.js("const t = document.getElementById('arq-tira'); return [t.hidden, t.innerText, document.querySelectorAll('#arq-list .arq-pc.on').length]")
    assert not r[0] and 'Matiz' in r[1] and 'renomear' in r[1] and 'apagar' in r[1] and 'cena' in r[1] and r[2] == 1, f'a tira da peca escolhida: {r}'
    c.click(*center(c, '#arq-q'))
    c.js("const q = document.getElementById('arq-q'); q.value = 'distorção'; q.oninput(); return 1")
    n = c.js("return [document.querySelectorAll('#arq-list .arq-pc').length, document.querySelectorAll('#arq-fams button.on').length]")
    assert 0 < n[0] < r[2] + 60 and n[1] == 0, f'a busca procura em todas as familias (e nos classicos): {n}'
    c.js("const q = document.getElementById('arq-q'); q.value = 'zzzz'; q.oninput(); return 1")
    assert c.js("return document.querySelector('#arq-list').innerText") == 'nada com esse nome'
    c.js("const q = document.getElementById('arq-q'); q.value = ''; q.oninput(); return 1")
    # em quais cenas: o servidor conta (pilha, mascara, transicao)
    T0, S0 = dash_server._tuning, getattr(dash_server._tuning, 'SCENES', [])
    d0 = getattr(T0, 'TRANSITION_DEFAULT', 'none')
    try:
        T0.SCENES = list(S0) + [{'name': 'um', 'sources': [{'file': 'default/a.mp4'}], 'transition': 'wipe.glsl',
                                 'bindings': {'default/a.mp4': {'shaders': [{'file': 'presets/atomos/Nitidez.frag'}], 'fx': {}, 'matte': {'items': [{'file': 'presets/atomos/Degrau.frag'}]}}}}]
        u = dash_server.uso_dos_arquivos()
        assert 'um' in u['default/a.mp4'] and 'um' in u['presets/atomos/Nitidez.frag'] and 'um' in u['presets/atomos/Degrau.frag'] and u['wipe.glsl'] == ['um'], f'uso: {u}'
    finally:
        T0.SCENES = S0
    # transicoes: a peca RODA (a figura muda) e o clique escolhe a de sempre
    c.click(*center(c, '#arq-seg button[data-a="trans"]'))
    time.sleep(0.5)
    r = c.js("return [[...document.querySelectorAll('#arq-list .arq-gt')].map(e => e.textContent), lastTrans.filter(f => !trpGl() || !trpProg(f)), lastTrans.filter(f => !transFrase(f))]")
    assert r[0][:4] == ['Simples', 'Cortina', 'Movimento', 'Desmanchar'] and (r[1] == [] or not c.js("return TRP.gl ? 1 : 0")) and r[2] == [], f'as pecas em familias, todas rodam no painel e dizem o que fazem: {r}'
    muda = c.js("""const c = document.querySelector('#arq-list canvas[data-tr="wipe.glsl"]'), v = new Set();
      for (let i = 0; i < 28; i++){ v.add(c.getContext('2d').getImageData(66, 37, 1, 1).data.join()); await new Promise(r => setTimeout(r, 100)); } return [v.size, TRP.gl ? 1 : 0]""")
    assert muda[0] > 1 or not muda[1], f'a peca da cortina devia passar de uma cor pra outra: {muda}'
    try:
        c.click(*center(c, '#arq-list .arq-pc[data-s="wipe.glsl"]'))
        time.sleep(0.6)
        r = c.js("return [lastTransDefault, document.querySelector('#arq-list .arq-pc.on').dataset.s, document.getElementById('arq-tira').hidden]")
        assert r == ['wipe.glsl', 'wipe.glsl', False] and dash_server._tuning.TRANSITION_DEFAULT == 'wipe.glsl', f'o clique escolhe a de sempre: {r}'
    finally:
        c.js(f"transPost('/transition-default', {{ name: {json.dumps(d0)} }}); return 1")
        time.sleep(0.4)
    c.js("arqTab = 'efeitos'; LS.set('v6arq', 'efeitos'); openDrawer(''); return 1")


@v6
def t6_arquivo_de_cenas(c):
    """(2026-12-17, pedido: "um arquivo com todas as cenas") Arquivos › Cenas: o botao da lista de cenas leva la'; salvar guarda um arquivo; somar poe
    as cenas no fim sem mexer no ar (o MIDI da cena vem junto, com o nome novo); trocar pede confirmacao, deixa so' as do arquivo, guarda as de
    antes nas copias automaticas e o recado sobrevive ao recarregar; arquivo que nao e' de cenas e' recusado"""
    import dash_server
    pasta0, dash_server._CENAS = dash_server._CENAS, tempfile.mkdtemp(prefix='prisma-cenas-')
    nomes = lambda: c.js("return lastScenes.map(s => s.name)")
    bt = lambda txt: c.js(f"const b = [...document.querySelectorAll('#arq-list [data-cen=\"show.prisma\"] button')].findIndex(b => b.textContent.includes({json.dumps(txt)})); return b")
    clica = lambda txt: c.click(*center(c, '#arq-list [data-cen="show.prisma"] button', bt(txt)))
    def recado(que, quanto=12.0):   # o recado da pagina; salvar e abrir levam o tempo do que ha' dentro (e na suite a maquina esta' cheia)
        t0 = time.time()
        while time.time() - t0 < quanto:
            t = c.js("const e = document.querySelector('#arq-list .cen-msg'); return e && e.innerText")
            if t and que in t:
                return t
            time.sleep(0.1)
        raise AssertionError(f'sem o recado "{que}": ' + str(c.js("return [cenMsg, cenArq, arqTab, drawer, document.getElementById('toast').textContent]")))
    midi0 = c.js("return [MIDI.map, MIDI.scenes]")
    try:
        antes = nomes()
        ativa = c.js("return activeScene")
        c.js(f"MIDI.scenes[{json.dumps(ativa)}] = {{ 'cc/1/77': 'bar:@x:y:z' }}; saveMidi(); return 1")
        c.click(*center(c, '#cn-btn'))
        time.sleep(0.4)
        c.click(*center(c, '#sc-arq'))
        time.sleep(0.8)
        r = c.js("return [drawer, eqTab, arqTab, document.getElementById('cen-salvar').textContent, document.querySelectorAll('#arq-list [data-cen]').length]")
        assert not c.js("return document.body.classList.contains('cn-open')"), 'a lista de cenas ficou por cima da pagina (o clique no nome do arquivo escolhia uma cena)'
        assert r[:3] == ['eq', 'arquivos', 'cenas'] and r[3].startswith('salvar a') and r[4] == 0, f'a pagina Cenas: {r}'
        c.click(*center(c, '#cen-nome'))
        c.send('Input.insertText', text='show')
        c.click(*center(c, '#cen-salvar'))
        recado('Salvo')
        time.sleep(0.3)
        r = c.js("return [document.querySelector('#arq-list .cen-msg').innerText, [...document.querySelectorAll('#arq-list [data-cen] summary b')].map(b => b.textContent), document.getElementById('cen-nome').value]")
        assert r[0].startswith('Salvo: “show”') and r[1:] == [['show'], ''], f'salvar: {r}'
        c.click(*center(c, '#arq-list [data-cen="show.prisma"] summary'))
        time.sleep(0.3)
        clica('somar')
        recado('Entr')
        time.sleep(0.4)
        dois = nomes()
        assert dois[:len(antes)] == antes and len(dois) == 2 * len(antes) and c.js("return activeScene") == ativa, f'somar poe no fim e o ar fica: {dois}'
        assert c.js(f"return MIDI.scenes[{json.dumps(ativa + ' 2')}]") == {'cc/1/77': 'bar:@x:y:z'}, 'o MIDI da cena veio com o nome novo'
        # trocar: cancelar nao faz nada; confirmar troca
        clica('trocar')
        time.sleep(0.3)
        assert c.js("return document.getElementById('confirm').open") and nomes() == dois, 'trocar devia perguntar'
        c.click(*center(c, '#confirm-yes'))
        time.sleep(2.5)
        for _ in range(40):
            if c.js("return typeof G6 !== 'undefined' && !!G6 && !!G6.scene && typeof lastScenes !== 'undefined' && lastScenes.length > 0"):
                break
            time.sleep(0.25)
        assert nomes() == antes and c.js("return activeScene") == ativa, f'trocar deixa so\' as do arquivo: {nomes()}'
        assert [x['name'] for x in dash_server._tuning.SCENES] == antes
        c.js("arqTab = 'cenas'; openDrawer('eq', 'arquivos'); return 1")
        recado('Agora valem')
        time.sleep(0.3)
        r = c.js("return [document.querySelector('#arq-list .cen-msg').innerText, cenArq.copias.map(x => x.cenas.length), undoStack.length]")
        assert 'Agora valem as cenas de “show”' in r[0] and r[1] == [len(dois), len(antes)], f'o recado e as copias: {r}'
        c.js("cenEnvia(new File(['nada'], 'lixo.prisma')); return 1")
        time.sleep(0.8)
        r = c.js("return [document.getElementById('toast').textContent, cenArq.lista.length]")
        assert 'não recebeu' in r[0] and r[1] == 1, f'arquivo que nao e de cenas: {r}'
        assert c.js("return [...document.querySelectorAll('#eq .db *')].filter(e => e.offsetParent && e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX === 'visible' && e.clientWidth).map(e => e.className).slice(0, 3)") == [], 'algo vaza da gaveta'
    finally:
        shutil.rmtree(dash_server._CENAS, ignore_errors=True)
        dash_server._CENAS = pasta0
        c.js(f"const [m, s] = {json.dumps(midi0)}; MIDI.map = m; MIDI.scenes = s; saveMidi(); cenMsg = null; cenArq = null; cenAbre.clear(); arqTab = 'efeitos'; LS.set('v6arq', 'efeitos'); openDrawer(''); return 1")


@v6
def t6_svg_vira_fonte(c):
    """(2026-12-17, pedido: "faça compatibilidade com SVG") um .svg enviado em Midia vira um PNG grande, com a transparencia e a proporcao dele, e
    entra ENCAIXADO (nao estica); sem viewBox tambem serve; SVG quebrado diz que esta' quebrado"""
    import cv2
    import dash_server
    nomes = lambda: c.js("return lastMedia.map(m => [m.name, m.kind, m.fit])")
    feitos = []
    manda = lambda nome, txt: c.js(f"openDrawer('eq', 'arquivos'); arqTab = 'midia'; uploadFiles([new File([{json.dumps(txt)}], {json.dumps(nome)}, {{ type: 'image/svg+xml' }})]); return 1")
    try:
        for nome, txt, wh in (('zz-teste-a.svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><rect width="50" height="50" fill="#ff0000"/></svg>', (2560, 1280)),
                              ('zz-teste-b.svg', '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="60"><circle cx="15" cy="30" r="15" fill="#00ff00"/></svg>', (1280, 2560))):
            feitos.append(nome[:-4])
            manda(nome, txt)
            for _ in range(30):
                time.sleep(0.2)
                if any(n[0] == nome[:-4] for n in nomes()):
                    break
            assert [nome[:-4], 'image', 'fit'] in nomes(), f'o SVG nao entrou encaixado: {nomes()}'
            im = cv2.imread(os.path.join(dash_server._MEDIA, next(m['file'] for m in dash_server._read_media() if m['name'] == nome[:-4])), cv2.IMREAD_UNCHANGED)
            assert (im.shape[1], im.shape[0]) == wh and im.shape[2] == 4, f'{nome}: {im.shape}'
            if nome == 'zz-teste-a.svg':
                assert tuple(im[640, 640]) == (0, 0, 255, 255) and im[640, 1900][3] == 0, 'vermelho de um lado, vazio do outro'
        n = len(nomes())
        manda('zz-ruim.svg', '<svg><rect')
        time.sleep(0.8)
        assert 'quebrado' in c.js("return document.getElementById('toast').textContent") and len(nomes()) == n, 'SVG quebrado devia avisar'
    finally:
        for n in feitos:
            try:
                dash_server.delete_media(n)
            except ValueError:
                pass
        c.js("arqTab = 'efeitos'; openDrawer(''); loadMedia(); return 1")


@v6
def t6_midi_desenho_clica(c):
    """(2026-12-17, desenho do Equipamento) o DESENHO do MIDI Mix e' clicavel: diz o que a peca faz, tira, e "escolher o alvo" fecha a gaveta, o
    proximo controle clicado na tela vira o alvo (so' do tipo certo) e a pagina volta; "trocar" substitui, "+ outro" soma; o que e' fixo nao
    oferece nada; e a lista dos mapas nao herda mais o tracejado da mascara"""
    c.js("""MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null };
      MIDI.map = { 'note/1/1': 'blackout' }; MIDI.scenes = {}; MIDI.gone = []; LEDCFG.intro = 0; LS.set('v6recCenas', false); openDrawer('eq', 'midi'); saveMidi(); return 1""")
    time.sleep(0.4)
    alvo = "return document.getElementById('mx-alvo').innerText.replace(/\\s+/g, ' ')"
    cel = lambda k: center(c, '.mx-c', c.js(f"return [...document.querySelectorAll('.mx-c')].indexOf(MXD.cells[{json.dumps(k)}])"))
    try:
        c.click(*cel('note/1/1'))
        assert c.js(alvo).startswith('MUTE 1 → BLACKOUT') and 'trocar' in c.js(alvo), f'MUTE 1: {c.js(alvo)}'
        c.click(*cel('sendall/0/0'))
        assert c.js(alvo) == 'SEND ALL → GO (fixo)', f'o fixo nao oferece nada: {c.js(alvo)}'
        c.click(*cel('cc/1/47'))
        assert 'não faz nada ainda' in c.js(alvo) and 'escolher o alvo' in c.js(alvo), f'peca livre: {c.js(alvo)}'
        c.click(*center(c, '#mx-alvo .btn'))
        time.sleep(0.3)
        assert c.js("return [drawer, MIDI.learn, MIDI.pickFor]") == ['', True, 'cc/1/47'], 'escolher o alvo fecha a gaveta e espera o clique na tela'
        c.click(*center(c, '#blk'))
        time.sleep(0.2)
        assert c.js("return MIDI.learn && !!MIDI.miss && midiMap()['cc/1/47'] === undefined"), 'knob nao vira botao'
        c.click(*center(c, '#faders .fader.master'))
        time.sleep(0.4)
        r = c.js("return [drawer, eqTab, MIDI.learn, MIDI.map['cc/1/47'], MXD.cells['cc/1/47'].classList.contains('esc')]")
        assert r == ['eq', 'midi', False, 'master', True] and 'Master' in c.js(alvo), f'o alvo pegou e a pagina voltou na peca: {r} {c.js(alvo)}'
        c.js("[...document.querySelectorAll('#mx-alvo .btn')].find(b => b.textContent === '+ outro').click(); learnArm('fxamt'); return 1")
        time.sleep(0.2)
        assert c.js("return MIDI.map['cc/1/47']") == ['master', 'fxamt'], 'mais um no mesmo knob'
        c.js("[...document.querySelectorAll('#mx-alvo .btn')].find(b => b.textContent === 'trocar').click(); learnArm('macro:1'); return 1")
        time.sleep(0.2)
        assert c.js("return MIDI.map['cc/1/47']") == 'macro:1', 'trocar = sai o de antes'
        c.click(*center(c, '#mx-alvo .ib.del'))
        time.sleep(0.2)
        assert c.js("return MIDI.map['cc/1/47'] || null") is None and 'não faz nada' in c.js(alvo), 'tirar ali mesmo'
        c.js("document.querySelector('#midi-box .eq-dob[data-d=mapas]').open = true; return 1")
        time.sleep(0.2)
        r = c.js("const m = document.querySelector('#midi-box .mrow .hwk'); return [getComputedStyle(m).borderTopStyle, document.querySelector('#midi-box .eq-dob[data-d=mapas] summary span').textContent]")
        assert r == ['none', '1 ligado'], f'a linha do mapa com o tracejado da mascara: {r}'
        c.js("saveMidi(); return 1")
        assert c.js("return document.querySelector('#midi-box .eq-dob[data-d=mapas]').open"), 'a linha aberta continua aberta quando a pagina se refaz'
    finally:
        c.js("setLearn(false); MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; LEDCFG.intro = 1; saveMidi(); openDrawer(''); return 1")


@v6
def t6_luzes_vazio(c):
    """(2026-12-17, desenho do Equipamento) LUZES sem aparelho = tres caminhos e mais nada; com a 1a luz aparecem o mapa e a lista"""
    c.js("openDrawer('eq', 'luzes'); return 1")
    time.sleep(0.6)
    ve = "return ['.lz-nao', '#lz-map', '#lz-list'].map(q => document.querySelector(q).checkVisibility())"
    assert c.js(ve) == [True, False, False], f'vazio: {c.js(ve)}'
    c.click(*center(c, '.lz-nao .lz-cam'))
    time.sleep(0.3)
    assert c.js("return document.getElementById('lz-scan').checkVisibility()"), 'achar com a camera abre o mapeamento'
    c.click(*center(c, '.lz-nao .lz-add'))
    time.sleep(1.0)
    assert c.js(ve) == [False, True, True] and c.js("return EQ_TRI.luzes.s.textContent") == '1 aparelho, desligado', 'com a 1a luz'
    c.js("lzCfg.fixtures = []; lzSend(); openDrawer(''); return 1")
    time.sleep(0.5)


@v6
def t6_lugar(c):
    """(2026-12-17, desenho do Equipamento) LUGAR: embaixo da lista, um nome guarda telao + som + camera + luzes; abrir pergunta dizendo o que troca,
    volta tudo e ocupa o monitor do lugar se ele estiver ligado (senao avisa); a casa de antes aparece como lugar e so' mexe no telao"""
    import dash_server
    T0 = dash_server._tuning
    c.js("openDrawer('eq', 'teclas'); return 1")
    time.sleep(0.5)
    try:
        dash_server.set_bands_off(['Air'])
        dash_server.set_pixel_map({'on': 0, 'w': 800, 'h': 600})
        dash_server._state['output'] = {'monitor': 'DP-9', 'fullscreen': 1, 'monitors': [], 'window_w': 800, 'window_h': 600}
        c.click(*center(c, '#eq-lug .btn'))
        c.js("const i = document.querySelector('#eq-lug input'); i.value = 'galpão'; return 1")
        c.send('Input.dispatchKeyEvent', type='keyDown', key='Enter', code='Enter', windowsVirtualKeyCode=13)
        c.send('Input.dispatchKeyEvent', type='keyUp', key='Enter', code='Enter', windowsVirtualKeyCode=13)
        time.sleep(0.8)
        r = c.js("return [lugarAtual, document.querySelector('#eq-lug select').value, lugPartes('galpão')]")
        assert r == ['galpão', 'galpão', 'telão, som, câmera, luzes'], f'guardar: {r}'
        dash_server.set_bands_off([])
        dash_server.set_pixel_map({'on': 0, 'w': 1920, 'h': 1080})
        dash_server._state['output']['monitor'] = ''
        dash_server._write_var('CASAS', {'praça': {'screens': [], 'pixel_map': {'on': 0, 'w': 640, 'h': 480}, 'grade': {}}}, 'x')
        time.sleep(0.5)
        c.js("const s = document.querySelector('#eq-lug select'); s.value = 'galpão'; s.onchange(); return 1")
        time.sleep(0.2)
        assert 'telão, som, câmera, luzes' in c.js("return document.getElementById('confirm-msg').textContent"), 'a pergunta diz o que troca'
        assert T0.PIXEL_MAP['w'] == 1920, 'nada muda antes do sim'
        c.click(*center(c, '#confirm-yes'))
        time.sleep(1.2)
        assert T0.BANDS_OFF == ['Air'] and T0.PIXEL_MAP['w'] == 800, f'abrir devolve o som e o telao: {T0.BANDS_OFF} {T0.PIXEL_MAP}'
        assert 'DP-9 não está ligado' in c.js("return document.getElementById('toast').textContent"), 'o monitor do lugar sumiu: avisa'
        r = c.js("return lugares.map(x => [x.nome, x.partes.join()])")
        assert ['praça', 'telao'] in r, f'a casa de antes e' + "' lugar: {r}"
        c.js("lugarPost('abrir', 'praça'); return 1")
        time.sleep(0.8)
        assert T0.PIXEL_MAP['w'] == 640 and T0.BANDS_OFF == ['Air'], 'a casa de antes so mexe no telao'
        w = c.js("const t = document.getElementById('eq-tri'); return [t.scrollHeight - t.clientHeight, document.getElementById('eq-lug').getBoundingClientRect().bottom <= innerHeight]")
        assert w[0] <= 1 and w[1], f'o lugar cabe embaixo da lista: {w}'
    finally:
        c.js("lugarPost('apagar', 'galpão').then(() => lugarPost('apagar', 'praça')); openDrawer(''); return 1")
        time.sleep(0.8)
        dash_server.set_bands_off([])
        dash_server._state.pop('output', None)


@v6
def t6_camera(c):
    """(2026-12-17, desenho do Equipamento) CAMERA: a luz diz se a escolhida sumiu; a lista troca pelo NOME (grava CAM_NAME so' naquela fonte) e diz
    em quantas cenas ela esta'; a escolhida desligada continua na lista, e nenhuma outra entra no lugar"""
    import dash_server, plat
    real, T0 = (plat.list_cams, plat.cam_name, plat.cam_modes), dash_server._tuning
    cams = {'/dev/video0': 'Webcam interna', '/dev/video2': 'C922 Pro Stream Webcam'}
    plat.list_cams, plat.cam_name = (lambda: sorted(cams)), (lambda d: cams.get(d, ''))
    plat.cam_modes = lambda d: [(1280, 720, 0.0)] if d == '/dev/video2' else []
    cenas0, dash_server._read_scenes = dash_server._read_scenes, lambda: [{'name': 'x', 'sources': [{'file': 'webcam:/dev/video0'}]}]   # (a cena do teste pode estar com um video)
    dash_server._cam_modo.clear()
    try:
        c.js("camInfo = null; camSig = ''; openDrawer('eq', 'camera'); return 1")
        time.sleep(0.8)
        ve = "return [EQ_TRI.camera.l.className, EQ_TRI.camera.s.textContent, document.getElementById('cam-box').innerText, [...document.querySelectorAll('#cam-box select option')].map(o => o.value)]"
        r = c.js(ve)
        assert 'ok' in r[0] and r[1] == 'Webcam interna' and 'sem nome guardado' in r[2] and r[3] == ['', 'Webcam interna', 'C922 Pro Stream Webcam'], f'como esta: {r}'
        c.js("const s = document.querySelector('#cam-box select'); s.value = 'C922 Pro Stream Webcam'; s.onchange(); return 1")
        time.sleep(0.6)
        r = c.js(ve)
        assert T0.CAM_NAME == {'/dev/video0': 'C922 Pro Stream Webcam'} and r[1] == 'C922' and '1280×720, pedindo 60' in r[2], f'trocada pelo nome: {r}'
        del cams['/dev/video2']
        c.js("document.querySelector('#cam-box .btn').click(); return 1")
        time.sleep(0.8)
        r = c.js(ve)
        assert 'bad' in r[0] and r[1] == 'C922 sumiu' and 'não está ligada' in r[2] and r[3][-1] == 'C922 Pro Stream Webcam', f'sumiu: {r}'
    finally:
        dash_server._read_scenes = cenas0
        plat.list_cams, plat.cam_name, plat.cam_modes = real
        dash_server.set_camera('/dev/video0', '')
        c.js("openDrawer(''); return 1")


@v6
def t6_enter_lista(c):
    """/v6: ENTER abre a lista de modulos ONDE ESTA' O MOUSE; Esc fecha; escolher = o no' nasce ali"""
    e = c.js(f"return {FREE}")
    c.mouse('mouseMoved', *e)
    time.sleep(0.1)
    c.key('Enter')
    time.sleep(0.3)
    w = c.js("const w = document.querySelector('.wheel'); if (!w) return null; const r = w.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]")
    assert w, 'Enter nao abriu a lista'
    assert abs(w[0] - e[0]) < 260 and abs(w[1] - e[1]) < 260, f'a lista nao abriu onde esta o mouse: {w} x {e}'
    c.key('Escape')
    c.js("closeWheel(); return 1")


@v6
def t6_mascara_vira_no(c):
    """/v6: o no' tem a zona de MASCARA (soltar um atomo de mascara nele); solto = no' de mascara ligado na 'másc' dele"""
    k = c.js(f"return {NK('Matiz')}.key")
    f = c.js("return lastShaderList.find(f => isMaskFile(f) && f !== LUMA && /Cor|Brilho/.test(f))")
    assert f, 'sem atomo de mascara'
    z = c.js(f"return G6.zones({{ kind: 'mask', file: {json.dumps(f)} }}).filter(z => z.key === {json.dumps(k)}).length")
    assert z == 1, 'o jogo nao monta a zona de mascara no no'
    n0 = c.js("return lastOverlays.length")
    c.js(f"maskNode({json.dumps(k)}, {json.dumps(f)}); return 1")   # (= o soltar na zona: dragDrop -> maskNode)
    time.sleep(0.4)
    assert c.js("return lastOverlays.length") == n0 + 1, 'nao criou o no de mascara'
    ok = c.js(f"""const nv = lastOverlays[lastOverlays.length - 1], m = matteOf({json.dumps(k)}) || {{}}; return (m.items || []).some(x => (x.ins || [])[0] === '@' + nv.id)""")
    assert ok, 'o no de mascara nao esta na másc do alvo'
    assert c.js(f"return !!G6.scene.wires.find(w => w.b.key === {json.dumps(k)} && w.wid.t === 'm')"), 'o cabo da mascara nao aparece na másc'


@v6
def t6_midi_mapa_de_modulo_abre(c):
    """/v6: abrir com atalhos MIDI de MODULO (botao, camada, video, knob) no mapa global nao derruba o painel (17/12: "os botoes nao funcionam")"""
    mapa = {'cc/1/62': 'master', 'cc/1/19': 'btn:zz1', 'cc/1/23': 'frq:zz1', 'note/1/1': 'hold:zz1', 'note/1/4': 'bk:zz1',
            'cc/1/27': 'lay:+o1:@zz2', 'cc/1/31': 'row:webcam:/dev/video0', 'note/1/7': 'vgo:zz3', 'note/1/10': 'vpau:zz3',
            'cc/1/49': 'bar:webcam:/dev/video0:zz4:forca', 'note/1/13': ['btn:zz1', 'vrev:zz3']}
    antes = c.js("return localStorage.getItem('v2midiMap')")
    c.js(f"localStorage.setItem('v2midiMap', {json.dumps(json.dumps(mapa))}); return 1")
    try:
        c.events.clear()
        c.send('Page.reload')
        vivo = False
        for _ in range(60):
            time.sleep(0.15)
            try:
                if c.js("return !!(G6 && G6.scene && G6.scene.nodes.length)"):
                    vivo = True
                    break
            except RuntimeError:
                pass
        err = errors(c)
        assert not err, 'erro de JS ao abrir: ' + err[0]
        assert vivo, 'o painel nao desenhou a mesa (o script morreu na abertura?)'
        assert c.js("return MIDI.pronto === true && typeof ctlStore === 'function' && Array.isArray(lastOverlays)"), 'o script nao chegou ao fim'
        time.sleep(0.5)
        assert c.js("return midiKeyOf('master')") == 'cc/1/62', 'o atalho global que existe (master) sumiu'
        assert c.js("return midiKeyOf('btn:zz1') === undefined"), 'atalho de botao que nao existe nesta cena ficou valendo'
        assert c.js("return JSON.parse(localStorage.getItem('v2midiMap'))['cc/1/19']") == 'btn:zz1', 'abrir APAGOU o atalho guardado'
        assert c.js("const b = document.getElementById('blk'); return !!b && typeof escRing === 'function'"), 'o fim do script nao rodou'
    finally:
        c.js(f"const a = {json.dumps(antes)}; if (a == null) localStorage.removeItem('v2midiMap'); else localStorage.setItem('v2midiMap', a); return 1")


@v6
def t6_abre_sem_painel(c):
    """/v6: abrir o app = painel FECHADO, mesmo com um no' escolhido da ultima vez (a escolha volta)"""
    k = c.js(f"return {NK('Matiz')}.key")
    c.js(f"localStorage.setItem('v5sel', JSON.stringify({{ key: {json.dumps(k)}, j: 0 }})); return 1")
    c.send('Page.reload')
    for _ in range(60):
        time.sleep(0.15)
        try:
            if c.js("return !!(G6 && G6.scene && G6.scene.nodes.length)"):
                break
        except RuntimeError:
            pass
    time.sleep(0.6)
    assert c.js("return mkBase(sel.key)") == k, 'a escolha nao voltou'
    assert c.js("return document.getElementById('insp').hidden"), 'abriu com o painel aberto'


def slow_drag(c, a, b, wait=0.25, steps=15):
    """arrasto com RITMO DE GENTE: aperta, ESPERA (o stream chega no meio), e so' entao anda (os testes rapidos nao pegavam o bug)"""
    c.mouse('mouseMoved', *a)
    c.mouse('mousePressed', a[0], a[1], 'left', 1, 1)
    time.sleep(wait)
    for i in range(1, steps + 1):
        c.mouse('mouseMoved', a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps, 'left', 0, 1)
        time.sleep(0.03)
    c.mouse('mouseReleased', b[0], b[1], 'left', 1, 0)


@v6
def t6_ritmo_humano(c):
    """/v6 (bug "drag and drop bugado"): arrastando com ritmo de gente (o stream chega entre apertar e andar), o no' e o controlador FICAM
    onde foram soltos e o cabo LIGA — antes o no' voltava pro lugar"""
    for i in range(3):
        k, x0, y0 = c.js(f"const n = {NK('Matiz')}; return [n.key, n.x, n.y]")
        a = scr(c, f"(n => [n.x + n.G.sx + n.G.sw / 2, n.y + n.G.sy + n.G.sh / 2])({NK('Matiz')})")
        slow_drag(c, a, (a[0] + 50, a[1] + 30))
        time.sleep(0.7)   # mais stream depois de soltar
        xy = c.js(f"return rowOf({json.dumps(k)}).xy")
        assert xy != [x0, y0], f'tentativa {i}: o no voltou pro lugar'
    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid, cx0 = c.js("const k = G6.scene.ctls[0]; return [k.id, k.x]")
    a = scr(c, "(k => [k.x + 60, k.y + 80])(G6.scene.ctls[0])")
    slow_drag(c, a, (a[0] + 40, a[1] + 10))
    time.sleep(0.7)
    assert c.js(f"return ctlStore().find(x => x.id === {json.dumps(cid)}).xy[0]") != cx0, 'o controlador voltou pro lugar'
    mid = c.js(f"return rowOf({NK('Matiz')}.key).id")
    o = scr(c, f"G6.outAt({SRC})")
    b = scr(c, f"G6.inAt({NK('Matiz')}, 'm', 0)")
    c.mods = 8   # (12-06, 3a) OUT com cabo: Shift = cabo NOVO
    slow_drag(c, o, b)
    c.mods = 0
    time.sleep(0.7)
    ok = c.js(f"const m = matteOf({NK('Matiz')}.key) || {{}}; return (m.items || []).some(x => nodeKeyOfRef((x.ins || [])[0] || '') === {SRC}.key)")
    assert ok, 'o cabo em ritmo de gente nao ligou na másc'


@v6
def t6_oscilador_opacidade(c):
    """/v6: o cabo de um CONTROLADOR (oscilador) liga no FADER de opacidade do atomo (ele vira knob-jack "opacidade") e no fader de uma
    ENTRADA da saida/mixer (vira jack: faixa + valor vivo); arrastar dali pro vazio tira"""
    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid = c.js("return G6.scene.ctls[0].id")
    k = c.js(f"return {NK('Matiz')}.key")
    a = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])")
    b = scr(c, CTXY(NK('Matiz'), 'fader'))
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 60), b])
    time.sleep(0.6)
    r = c.js(f"const s = stackOf({json.dumps(k)})[0], n = {NK('Matiz')}; return [((s.mod || {{}}).opacity || {{}}).id, n.knobs.some(q => q.n === 'opacity'), !!(n.ctrls.find(c => c.kind === 'fader') || {{}}).md]")
    assert r[0] == cid, f'o fader de opacidade do atomo nao recebeu o oscilador: {r}'
    assert not r[1] and r[2], f'ligada, a opacidade tem que continuar FADER (com a faixa), sem virar knob: {r}'
    OUT = "G6.scene.nodes.find(n => n.kind === 'out' && n.ctrls.some(c => c.kind === 'fader' && c.lay))"
    ok_ = c.js(f"return !!{OUT}")
    assert ok_, 'sem saida com entrada ligada'
    ok_ = c.js(f"const n = {OUT}; return n.key")
    a = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])")
    b = scr(c, f"(n => {{ const f = n.ctrls.find(c => c.kind === 'fader' && c.lay); return [n.x + (f.x0 + f.x1) / 2, n.y + f.y]; }})(G6.scene.by[{json.dumps(ok_)}])")
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 60), b])
    time.sleep(0.6)
    r = c.js(f"const o = rowOf({json.dumps(ok_)}); return [((o.layers[0].mod || {{}}).opacity || {{}}).id, G6.scene.cvs.filter(v => v.kn.layer != null).length]")
    assert r[0] == cid and r[1] >= 1, f'a entrada da saida nao recebeu o oscilador (ou o cabo nao aparece): {r}'
    j = scr(c, f"(n => {{ const f = n.ctrls.find(c => c.kind === 'cvj' && c.lay); return [n.x + f.x, n.y + f.y]; }})(G6.scene.by[{json.dumps(ok_)}])")
    e = c.js(f"return {FREE}")
    c.drag([j, ((j[0] + e[0]) / 2, (j[1] + e[1]) / 2), e])
    time.sleep(0.6)
    assert not c.js(f"return !!(rowOf({json.dumps(ok_)}).layers[0].mod || {{}}).opacity"), 'arrastar o jack da entrada pro vazio nao tirou o oscilador'


# ---------------------------------------------------------------- /v6 rodada 6
# AS PECAS de cada modulo (o desenho: circulo = [x, y, r] | retangulo = [x, y, w, h], no mundo relativo ao modulo) e a AREA UTIL (hzUseful)
PARTS = r"""const parts = (n) => { const P = [], C = (x, y, r, t) => P.push({ t, c: [x, y, r] }), R = (x, y, w, h, t) => P.push({ t, r: [x, y, w, h] });
    const L = n.L || {};
    for (const c of n.ctrls){
      if (c.kind === 'knob'){ C(c.x, c.y, HZ.KRING, 'knob ' + c.kn.n); const w = lblW(knobLabel(c.kn.n).slice(0, 11)); R(c.x - w / 2, c.kn.lblY, w, HZ.LBL, 'rotulo ' + c.kn.n); }
      else if (c.kind === 'fader' && c.vert){ R(c.x - 11, c.y0 - 9, 22, c.y1 - c.y0 + 18, 'fader'); }
      else if (c.kind === 'fader'){ R(c.x0 - 9, c.y - 11, c.x1 - c.x0 + 18, 22, 'fader'); }
      else if (c.kind === 'btn') R(c.x - c.bw / 2, c.y - c.bh / 2, c.bw, c.bh + 1, 'tecla ' + c.t);
      else if (c.kind === 'notch') R(c.x0 - 9, c.y - 11, c.x1 - c.x0 + 18, 22, 'fader de entalhes');
      else C(c.x, c.y, c.r, c.kind); }
    for (const [p, q] of Object.entries(n.ports)) if (p !== 'L' && q) C(q[0], q[1], HZ.JR + 1, 'jack ' + p);
    for (const q of n.ports.L || []) C(q[0], q[1], HZ.JR + 1, 'jack L');
    for (const r_ of L.rail || []){ const w = lblW({ a: 'in', b: 'B', m: 'másc' }[r_.p]); R(r_.x - w / 2, r_.y - HZ.JR - 3 - HZ.LBL, w, HZ.LBL, 'rotulo ' + r_.p); }
    if (L.tab) R(L.tab.x, L.tab.y, L.tab.w, L.tab.h, 'aba OUT');
    if (L.scr) for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) C(L.scr.x + 9 + dx * (L.scr.w - 18), L.scr.y + 9 + dy * (L.scr.h - 18), 9, 'tela (canto de raio 9)');
    if (L.wide) R(L.wide.x - 8, L.wide.y, L.wide.w + 16, L.wide.h - 4, 'teclas');
    if (L.vu) R(L.vu[0] - 2, L.vu[1] - 2, 62, 34, 'VU');
    return P; };
  const ctlParts = (c) => { const L = c.L, P = [{ t: 'jack', c: [c.out[0], c.out[1], HZ.JR + 1] }, { t: 'osciloscopio', r: [L.scr.x - 3, L.scr.y - 3, L.scr.w + 6, L.scr.h + 6] }];
    L.rows.forEach((r_, i) => P.push({ t: 'faixa ' + i, r: [r_.lx, r_.y - 8, r_.x1 - r_.lx, 16] })); return P; };
  const inside = (U, p) => { const e = 0.5;
    const pts = p.c ? null : [[p.r[0], p.r[1]], [p.r[0] + p.r[2], p.r[1]], [p.r[0], p.r[1] + p.r[3]], [p.r[0] + p.r[2], p.r[1] + p.r[3]]];
    const inRR = (x, y, r) => { if (x - r < U.x - e || y - r < U.y - e || x + r > U.x + U.w + e || y + r > U.y + U.h + e) return false;
      const cx = Math.max(U.x + U.r, Math.min(U.x + U.w - U.r, x)), cy = Math.max(U.y + U.r, Math.min(U.y + U.h - U.r, y));
      return Math.hypot(x - cx, y - cy) + r <= U.r + e || (x >= U.x + U.r && x <= U.x + U.w - U.r) || (y >= U.y + U.r && y <= U.y + U.h - U.r); };
    return p.c ? inRR(p.c[0], p.c[1], p.c[2]) : pts.every(([x, y]) => inRR(x, y, 0)); };
  const bad = [];
  for (const n of G6.scene.nodes){ if (!n.L) continue; const U = hzUseful(n.fam, n.w, n.h);
    for (const p of parts(n)) if (!inside(U, p)) bad.push(`${n.name} (${n.fam}): ${p.t} ${JSON.stringify(p.c || p.r)} fora de ${JSON.stringify(U)}`); }
  for (const c of G6.scene.ctls){ const U = hzUseful('fonte', c.w, c.h); for (const p of ctlParts(c)) if (!inside(U, p)) bad.push(`alterador ${c.name}: ${p.t} fora`); }"""


@v6
def t6_dentro_do_relevo(c):
    """/v6 (rodada 6, item 4): NADA invade o relevo — todo knob/jack/fader/tecla/rotulo de TODO modulo (cada atomo da biblioteca, fonte,
    mixer 2/4/8, saida, alterador com 0, 1 e 3 ligacoes) cabe na AREA UTIL (gabinete - bisel da familia - 8 px); grade de 4 px; texto >= 10 px"""
    r = c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const files = lastShaderList.filter(f => /presets\\/atomos\\//.test(f)); let i = 0, made = [];
      for (const f of files){ const o = newNode(ref, [40 + (i % 6) * 700, 900 + Math.floor(i / 6) * 420], newModule(f)); made.push(o); i++; }
      const m2 = newMix('mix', ref, [40, 9000], 2), m8 = newMix('mix', ref, [800, 9000], 8), m4 = newMix('mix', ref, [1600, 9000], 4);
      const mz = made.find(o => tvKnobs(chKey(o), stackOf(chKey(o))[0]).length >= 3) || made[0], ks = tvKnobs(chKey(mz), stackOf(chKey(mz))[0]);
      applyPreset(chKey(mz), 0, ks[0], 'respira');   // alterador com 1 ligacao (e o knob ligado)
      const m1 = made.find(o => o !== mz && tvKnobs(chKey(o), stackOf(chKey(o))[0]).length >= 1); applyPreset(chKey(m1), 0, tvKnobs(chKey(m1), stackOf(chKey(m1))[0])[0], 'pulsa');
      const id = stackOf(chKey(m1))[0].mod[tvKnobs(chKey(m1), stackOf(chKey(m1))[0])[0]].id; linkMv(chKey(mz), 0, ks[1], id); linkLayerMv(chKey(m2), 0, id);   // 3 ligacoes
      binding(CTL_KEY, true).shaders.push({ file: 'ctl', opacity: 1, id: 'vsolto', xy: [40, 9600], mod: { sinal: { b: ['lfo'], lfo: { forma: 'seno', bat: 4 } } } });   // 0 ligacoes
      tidy(); sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); G6.dirty(); return files.length""")
    time.sleep(1.0)
    n = c.js("return G6.scene.nodes.length")
    assert n >= r + 5, f'cena incompleta: {n} nos pra {r} atomos'
    res = c.js(PARTS + """
      const counts = G6.scene.ctls.map(c => c.rg.length).sort(), fams = [...new Set(G6.scene.nodes.map(n => n.fam))].sort();
      const kn = [...new Set(G6.scene.nodes.filter(n => n.kind === 'atom').map(n => n.knobs.length))].sort(), wide = G6.scene.nodes.some(n => n.wide), B = G6.scene.nodes.some(n => n.ports.b);
      const off4 = G6.scene.nodes.filter(n => n.L && (n.w % 4 || n.h % 4)).map(n => n.name);
      return { bad: bad.slice(0, 12), nbad: bad.length, counts, fams, kn, wide, B, off4 }""")
    assert not res['nbad'], f"{res['nbad']} pecas invadem o relevo:\n        " + '\n        '.join(res['bad'])
    assert {0, 1, 3} <= set(res['counts']), f'faltou alterador com 0/1/3 ligacoes: {res["counts"]}'
    assert {0, 1, 2, 3} <= set(res['kn']) and res['wide'] and res['B'], f'faltou variante (knobs {res["kn"]}, teclas {res["wide"]}, B {res["B"]})'
    assert len(res['fams']) >= 9, f'familias: {res["fams"]}'
    assert not res['off4'], f'tamanho fora da grade de 4 px: {res["off4"]}'
    ov = c.js("""const R = [...lastOverlays.filter(o => o.xy).map(rectOfNode), ...ctlStore().filter(c => c.xy).map(c => [c.xy[0], c.xy[1], ...ctlWH(c)])], out = [];
      for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++){ const a = R[i], b = R[j];
        if (a[0] < b[0] + b[2] && a[0] + a[2] > b[0] && a[1] < b[1] + b[3] && a[1] + a[3] > b[1]) out.push([a, b]); } return out.length""")
    assert ov == 0, f'depois de ARRUMAR, {ov} pares de modulos se sobrepoem'


@v6
def t6_fader_ao_lado_da_tela(c):
    """/v6 (2026-11-18): o fader de opacidade e' HORIZONTAL, embaixo da tela (a largura dela), e o JACK do alterador fica (12-06, 3a) na
    PONTA DIREITA do fader, embaixo da tela; o cabo do alterador solto no JACK liga a opacidade (o cabo chega NO jack); ligado,
    o fader NAO arrasta (mostra a faixa); mixer: o jack da camada fica na ponta do fader, antes do olho; MIDI: o id bar:...:opacity continua"""
    c.js("warpOK = false; return 1")
    g = c.js(f"""const n = {NK('Matiz')}, f = n.ctrls.find(c => c.kind === 'fader'), j = n.ctrls.find(c => c.kind === 'cvj'), S = n.L.scr;
      return {{ vert: !!f.vert, l: f.x0 - S.x, r: S.x + S.w - f.x1, dy: f.y - (S.y + S.h), jx: j && S.x + S.w - j.x, jgap: j && j.x - f.x1, jy: j && j.y - f.y, id: f.id, midi: !!CTRL[f.id] }}""")
    assert not g['vert'] and 0 <= g['l'] <= 16 and 0 <= g['r'] <= 40 and 0 < g['dy'] <= 20, f'o fader nao esta embaixo da tela, na largura dela: {g}'
    assert g['jy'] == 0 and 0 <= g['jx'] <= 16 and g['jgap'] >= 12, f'o jack nao esta na ponta direita do fader, embaixo da tela: {g}'
    assert g['id'].endswith(':opacity') and g['midi'], f'o id do fader mudou ou saiu do MIDI: {g}'
    c.js(f"const n = {NK('Contornar')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    k = c.js(f"return {NK('Matiz')}.key")
    a = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])")
    b = scr(c, f"(n => {{ const j = n.ctrls.find(c => c.kind === 'cvj'); return [n.x + j.x, n.y + j.y]; }})({NK('Matiz')})")
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 60), b])
    time.sleep(0.6)
    r = c.js(f"""const n = {NK('Matiz')}, j = n.ctrls.find(c => c.kind === 'cvj'), v = G6.scene.cvs.find(v => v.n === n && v.kn.n === 'opacity');
      return [!!((stackOf({json.dumps(k)})[0].mod || {{}}).opacity), v ? [v.kn.x - j.x, v.kn.y - j.y] : null]""")
    assert r[0] and r[1] == [0, 0], f'o cabo nao ligou/nao chega no jack embaixo do fader: {r}'
    op0 = c.js(f"return stackOf({json.dumps(k)})[0].opacity ?? 1")
    x, y = scr(c, CTXY(NK('Matiz'), 'fader'))
    c.drag([(x, y), (x - 30, y), (x - 60, y)])
    time.sleep(0.4)
    assert c.js(f"return stackOf({json.dumps(k)})[0].opacity ?? 1") == op0, 'ligado, o fader ainda arrasta'
    m = c.js("""const n = G6.scene.nodes.find(n => n.kind === 'out' && n.ctrls.some(c => c.kind === 'eye')), f = n.ctrls.find(c => c.kind === 'fader'),
      j = n.ctrls.find(c => c.kind === 'cvj'), e = n.ctrls.find(c => c.kind === 'eye'); return [f.x1, j.x, e.x, j.y === e.y]""")
    assert m[0] < m[1] < m[2] and m[3], f'mixer/saida: o jack da camada tem que ficar entre o fader e o olho: {m}'


@v6
def t6_knob_jack_peca(c):
    """/v6 (rodada 6, item 1): KNOB + JACK numa peca so' (variante A) — arrastar na SAIA gira; o cabo so' vem DE FORA (do alterador) PRA
    DENTRO do knob (2026-11-18): arrastar do CENTRO de um knob livre NAO solta cabo (gira); ligado, a saia NAO gira (a faixa e' do
    alterador) e a roda nao mexe; o cabo chega no centro; as duas zonas tem alvo >= 24 px a 100%"""
    c.js("warpOK = false; return 1")
    assert c.js("return 2 * HZ.KJ >= 24 && 2 * (HZ.KR - HZ.KJ) >= 24"), 'zonas do knob-jack pequenas demais'
    K = NK('Contornar')
    n = c.js(f"return {K}.knobs[1].n")
    sel = f" && c.kn.n === {json.dumps(n)}"
    v0 = c.js(f"return {CT(K, 'knob', sel)}.get()")
    x, y = scr(c, CTXY(K, 'knob', sel))
    c.drag([(x, y), (x, y - 20), (x, y - 40)])
    time.sleep(0.3)
    v1 = c.js(f"return {CT(K, 'knob', sel)}.get()")
    assert v1 > v0 + 0.1, f'arrastar na saia nao girou: {v0} -> {v1}'
    c.js(f"const n = {NK('Matiz')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid = c.js("return G6.scene.ctls[0].id")
    k = c.js(f"return {K}.key")
    a = scr(c, CJXY(K, sel))
    b = scr(c, "(k => [k.x + k.w / 2, k.y + k.L.scr.y + 10])(G6.scene.ctls[0])")
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40), b])   # DE DENTRO do knob pra fora: nao liga
    time.sleep(0.6)
    assert not c.js(f"return !!((stackOf({json.dumps(k)})[0].mod || {{}})[{json.dumps(n)}])"), 'arrastar de dentro do knob ate o alterador ligou (so de fora pra dentro)'
    a, b = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])"), scr(c, CJXY(K, sel))
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40), b])   # DE FORA (o jack do alterador) PRA DENTRO: liga
    time.sleep(0.6)
    r = c.js(f"return [((stackOf({json.dumps(k)})[0].mod || {{}})[{json.dumps(n)}] || {{}}).id, (G6.scene.cvs.find(v => v.n.key === {json.dumps(k)} && v.kn.n === {json.dumps(n)}) || {{}}).kn]")
    assert r[0] == cid, f'puxar do alterador ate o knob nao ligou: {r}'
    kn = c.js(f"return {CT(K, 'knob', sel)}")
    assert r[1] and abs(r[1]['cvy'] - r[1]['y']) < 1, f'o cabo nao chega no CENTRO do knob: {r[1]}'
    lohi0 = c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(n)}]")
    c.js(f"const p = {CTXY(K, 'knob', sel)}; G6.zoom(1); G6.cam.x = p[0] - 300; G6.cam.y = p[1] - 200; G6.dirty(); return 1")   # a 100%: a SAIA e o centro (jack) separados
    time.sleep(0.3)
    x, y = scr(c, CTXY(K, 'knob', sel))
    assert c.js(f"const k = G6.pick({{ clientX: {x}, clientY: {y} }}); return k && k.kind === 'ctrl' && k.c.kind === 'knob' && k.zone !== 'jack'"), 'a saia nao e a zona de girar'
    c.drag([(x, y), (x, y - 30), (x, y - 60)])
    for _ in range(3):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=-100, modifiers=1)
        time.sleep(0.03)
    time.sleep(0.4)
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(n)}]") == lohi0, 'ligado, o knob ainda edita a faixa (saia ou roda)'



def _alt_setup(c):
    """Matiz com o 1o knob ligado (pulsa) -> o alterador; camera a 100% nele. Devolve (key, knob, ctl id)"""
    c.js("warpOK = false; return 1")
    k, n = c.js(f"const nd = {NK('Matiz')}; return [nd.key, knobsOf(nd.an.file)[0]]")
    c.js(f"applyPreset({json.dumps(k)}, 0, {json.dumps(n)}, 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    cid = c.js("const c = G6.scene.ctls[0]; G6.zoom(1); G6.cam.x = c.x - 200; G6.cam.y = c.y - 160; G6.dirty(); return c.id")
    time.sleep(0.4)
    return k, n, cid


RG = lambda: "(c => [c, c.L.rows[0]])(G6.scene.ctls[0])"


def _rg(c, k, n):
    return c.js(f"const m = stackOf({json.dumps(k)})[0].mod[{json.dumps(n)}]; return [m.lo, m.hi]")


def _rgpt(c, v):   # o ponto da linha 0 do alterador no valor v (0..1), na tela
    return scr(c, f"(([c, R]) => [c.x + R.x0 + (R.x1 - R.x0) * {v}, c.y + R.y])({RG()})")


@v6
def t6_alterador_faixa(c):
    """/v6 (rodada 6, item 3): a FAIXA de/ate muda NO ALTERADOR — ponta esquerda = de, direita = ate, MEIO = as duas juntas (a largura
    fica), roda = abre/fecha em volta do meio, 2 cliques = a padrao; o knob ligado e o painel dele so' MOSTRAM"""
    k, n, cid = _alt_setup(c)
    c.js(f"const s = stackOf({json.dumps(k)})[0]; s.mod[{json.dumps(n)}] = Object.assign({{}}, s.mod[{json.dumps(n)}], {{ lo: 0.3, hi: 0.7 }}); sendBindings(true); return 1")
    time.sleep(0.5)
    assert _rg(c, k, n) == [0.3, 0.7], f'faixa inicial: {_rg(c, k, n)}'
    ww = c.js(f"const [c, R] = {RG()}; return (R.x1 - R.x0) * G6.cam.z")
    assert c.js(f"const [c, R] = {RG()}; return R.y + {11} <= c.h") and c.js("return CTL6.ROW >= 12"), 'linha da faixa sem alvo'
    a = _rgpt(c, 0.3)
    assert c.js(f"const k = G6.pick({{ clientX: {a[0]}, clientY: {a[1]} }}); return k.kind === 'ctl' && k.row && k.row.which") == 'lo', 'a ponta esquerda nao e o DE'
    c.drag([a, (a[0] + ww * 0.05, a[1]), (a[0] + ww * 0.1, a[1])])
    time.sleep(0.3)
    lo, hi = _rg(c, k, n)
    assert abs(lo - 0.4) < 0.03 and abs(hi - 0.7) < 1e-6, f'arrastar a ponta esquerda: {lo, hi}'
    b = _rgpt(c, hi)
    c.drag([b, (b[0] + ww * 0.05, b[1]), (b[0] + ww * 0.15, b[1])])
    time.sleep(0.3)
    lo2, hi2 = _rg(c, k, n)
    assert abs(lo2 - lo) < 1e-6 and abs(hi2 - 0.85) < 0.03, f'arrastar a ponta direita: {lo2, hi2}'
    m = _rgpt(c, (lo2 + hi2) / 2)
    assert c.js(f"const k = G6.pick({{ clientX: {m[0]}, clientY: {m[1]} }}); return k.row.which") == 'mid', 'o meio nao pega as duas'
    c.drag([m, (m[0] - ww * 0.05, m[1]), (m[0] - ww * 0.2, m[1])])
    time.sleep(0.3)
    lo3, hi3 = _rg(c, k, n)
    assert abs((hi3 - lo3) - (hi2 - lo2)) < 0.005 and lo3 < lo2 - 0.15, f'arrastar o MEIO nao moveu as duas juntas: {lo2, hi2} -> {lo3, hi3}'
    m = _rgpt(c, (lo3 + hi3) / 2)
    for _ in range(3):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=m[0], y=m[1], deltaX=0, deltaY=-100, modifiers=1)   # (fase 0) Alt = a roda mexe no controle
        time.sleep(0.03)
    time.sleep(0.5)
    lo4, hi4 = _rg(c, k, n)
    assert hi4 - lo4 > hi3 - lo3 + 0.03 and abs((lo4 + hi4) / 2 - (lo3 + hi3) / 2) < 0.01, f'a roda nao abriu em volta do meio: {lo3, hi3} -> {lo4, hi4}'
    c.click(*m)
    time.sleep(0.08)
    c.click(*m)
    time.sleep(0.4)
    d = c.js(f"const s = stackOf({json.dumps(k)})[0]; return presetRange('pulsa', knobV({json.dumps(k)}, s, {json.dumps(n)}))")
    assert _rg(c, k, n) == d, f'2 cliques nao voltou a faixa padrao: {_rg(c, k, n)} != {d}'
    # o KNOB ligado nao edita (saia e roda) e o painel dele so' mostra
    x, y = scr(c, CTXY(NK('Matiz'), 'knob', f' && c.kn.n === {json.dumps(n)}'))
    c.js(f"const p = {CTXY(NK('Matiz'), 'knob', f' && c.kn.n === {json.dumps(n)}')}; G6.zoom(1); G6.cam.x = p[0] - 300; G6.cam.y = p[1] - 200; G6.dirty(); return 1")
    time.sleep(0.3)
    x, y = scr(c, CTXY(NK('Matiz'), 'knob', f' && c.kn.n === {json.dumps(n)}'))
    r0 = _rg(c, k, n)
    c.drag([(x, y), (x, y - 30), (x, y - 60)])
    c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x, y=y, deltaX=0, deltaY=-100, modifiers=1)
    time.sleep(0.4)
    assert _rg(c, k, n) == r0, 'o knob ligado editou a faixa'
    assert c.js(f"return pieceCtl({json.dumps(k)}, 0, {json.dumps(n)}).classList.contains('ro')"), 'o painel do knob ainda edita a faixa'
    assert c.js(f"return !{CT(NK('Matiz'), 'knob', f' && c.kn.n === {json.dumps(n)}')}.label.includes('alcance')"), 'o knob ligado ainda vira ALCANCE'


@v6
def t6_alterador_arrasta(c):
    """/v6 (rodada 6, item 3): o ALTERADOR arrasta por qualquer parte que nao e' controle (o osciloscopio, o nome) — a linha da faixa nao arrasta"""
    k, n, cid = _alt_setup(c)
    xy0 = c.js(f"return ctlStore().find(c => c.id === {json.dumps(cid)}).xy.slice()")
    a = scr(c, "(c => [c.x + c.L.scr.x + c.L.scr.w / 2, c.y + c.L.scr.y + c.L.scr.h / 2])(G6.scene.ctls[0])")
    assert c.js(f"const k = G6.pick({{ clientX: {a[0]}, clientY: {a[1]} }}); return k.kind === 'ctl' && !k.row"), 'o osciloscopio nao e corpo do alterador'
    c.drag([a, (a[0] + 30, a[1] + 10), (a[0] + 80, a[1] + 40)])
    time.sleep(0.5)
    xy1 = c.js(f"return ctlStore().find(c => c.id === {json.dumps(cid)}).xy")
    assert abs(xy1[0] - xy0[0] - 80) < 12 and abs(xy1[1] - xy0[1] - 40) < 12, f'arrastar pelo osciloscopio nao moveu: {xy0} -> {xy1}'
    r0 = _rg(c, k, n)
    m = _rgpt(c, (r0[0] + r0[1]) / 2)
    c.drag([m, (m[0], m[1] + 30), (m[0], m[1] + 60)])
    time.sleep(0.4)
    assert c.js(f"return ctlStore().find(c => c.id === {json.dumps(cid)}).xy") == xy1, 'a linha da faixa arrastou o alterador'



@v6
def t6_roda_categorias(c):
    """/v6 (rodada 6, item 6; PAINEL em 2026-12-05): a RODA = as familias dos gabinetes — Fontes, cada familia com atomo (com a amostra do
    MATERIAL dela), mascaras, mistura, SAIDA (familia propria), receitas; embaixo o SINAL (os alteradores por familia); nenhuma duplicada,
    nenhuma vazia, todo atomo em UMA familia; o painel inteiro dentro da tela"""
    c.js("const r = document.getElementById('gcv').getBoundingClientRect(); openWheel({ clientX: r.left + r.width * 0.4, clientY: r.top + r.height * 0.5 }); return 1")
    time.sleep(0.5)
    r = c.js("""const S = wheelSectors(), all_ = [...document.querySelectorAll('.wheel .wh-s')], B = all_.filter(b => !b.classList.contains('in')), BI = all_.filter(b => b.classList.contains('in'));
      const all = lastShaderList.filter(f => isAtomFile(f) && metaOf(f).atom && f !== LUMA && !metaOf(f).oculto), seen = {};   // // oculto: (B3) fica fora de proposito
      for (const s of S) for (const it of s.items()) if (it.spec && it.spec.kind === 'mod') seen[it.spec.file] = (seen[it.spec.file] || 0) + 1;
      for (const s of S) if (s.id === 'cat:mascara') for (const it of s.items()) seen[lastShaderList.find(f => fxName(f) === it.t && catOf(f) === 'mascara')] = 1;
      const w = document.querySelector('.wheel').getBoundingClientRect();
      return { l: S.map(s => s.l), n: S.map(s => s.items().length), bg: B.map(b => { const i = b.querySelector('.wh-sw'); return !!(i && i.style.backgroundImage); }),
        inn: BI.map(b => b.querySelector('span').textContent), order: all_.indexOf(BI[0]) > all_.indexOf(B[B.length - 1]),
        dentro: w.left >= 0 && w.top >= 0 && w.right <= innerWidth && w.bottom <= innerHeight,
        falta: all.filter(f => !seen[f]).map(fxName), dup: Object.entries(seen).filter(([f, n]) => n > 1).map(([f]) => f) }""")
    c.js("closeWheel(); return 1")
    L = r['l']
    assert len(L) == len(set(L)), f'familia duplicada: {L}'
    assert all(n > 0 for n in r['n']), f'familia vazia: {list(zip(L, r["n"]))}'
    assert L[0] == 'Fontes' and 'mistura' in L and 'saída' in L and 'máscaras' in L, f'familias: {L}'
    assert r['inn'] == ['Relógio', 'Som', 'Imagem e corpo', 'Mão'], f'sinal (alteradores por familia): {r["inn"]}'
    assert r['order'], 'o SINAL devia vir depois da IMAGEM'
    assert r['dentro'], 'o painel da roda passou da borda da tela'
    assert not ({'Movimentos', 'Misturas', 'mistura e saída', 'outros', 'alteradores'} & set(L)), f'categoria antiga na roda: {L}'
    assert all(r['bg']), f'familia sem a amostra do material: {list(zip(L, r["bg"]))}'
    assert not r['falta'] and not r['dup'], f'atomo fora da roda {r["falta"]} ou em 2 familias {r["dup"]}'


@v6
def t6_protecao_na_barra(c):
    """"a tela escurece do nada" (2026-11-19) = a PROTECAO; desde a fase 0B (2026-12-03) o anti-estrobo SUAVIZA (g fica 1) e o aviso
    diz isso ("ANTI-ESTROBO suavizando · N piscadas/s"); o teto de brilho ainda baixa o master ("PROTEÇÃO −40% · brilho alto").
    Acende na BARRA enquanto age e voltando, some depois de LIM_HOLD; clique abre Equipamento > Telao; forca no painel"""
    r = c.js("renderLimit({ g: 1, why: 'flash', piscadas: 6 }); const b = document.getElementById('lim-top'); return [b.hidden, b.textContent]")
    assert not r[0] and 'ANTI-ESTROBO' in r[1] and '6 piscadas/s' in r[1] and '−' not in r[1], f'anti-estrobo agindo nao apareceu: {r}'
    r = c.js("renderLimit({ g: 0.6, why: 'brilho' }); return document.getElementById('lim-top').textContent")
    assert 'PROTEÇÃO −40%' in r and 'brilho' in r, f'teto de brilho: {r}'
    r = c.js("renderLimit({ g: 0.8, why: '' }); return document.getElementById('lim-top').textContent")
    assert 'voltando' in r, f'voltando (ainda escuro) sumiu: {r}'
    time.sleep(1.8)
    r = c.js("renderLimit({ g: 1, why: '' }); return document.getElementById('lim-top').hidden")
    assert r, 'protecao parada e o aviso continua'
    c.js("renderLimit({ g: 1, why: 'flash', piscadas: 5 }); document.getElementById('lim-top').click(); return 1")
    time.sleep(0.4)
    r = c.js("return [drawer, eqTab, document.querySelector('#eq .eq-dob[data-d=\"prot\"]').open, document.getElementById('lim-flash').checkVisibility()]")
    assert r == ['eq', 'telao', True, True], f'clique nao abriu Equipamento > Telao > Protecao: {r}'
    # (2026-12-17) "protecao ligada" e "a partir de N" sairam: on = 0 gravado abre com os dois desligados, e ligar o anti-estrobo nao traz o teto velho junto
    c.js("post('/limits', { on: 0, flash: 1, bright: 0.5 }); limTouched = -1e9; return 1")
    time.sleep(0.8)
    r = c.js("return [document.getElementById('lim-flash').checked, document.getElementById('prot-res').textContent, document.getElementById('lim-forca-w').hidden]")
    assert r == [False, 'anti-estrobo desligado', True], f'on = 0 gravado: {r}'
    c.js("document.getElementById('lim-flash').click(); return 1")
    time.sleep(0.4)
    r = c.js("return [limCfg, document.getElementById('prot-res').textContent, !!document.querySelector('#lim-forca-w .fader').checkVisibility()]")
    assert r[0]['on'] == 1 and r[0]['flash'] == 1 and r[0]['bright'] == 1 and r[1:] == ['anti-estrobo ligado', True], f'ligar so\' o anti-estrobo: {r}'
    c.js("openDrawer(''); return 1")


@v6
def t6_escureceu_na_boia(c):
    """(fase 0B) CAIXA-PRETA: o native manda {escureceu: retrato} no SSE -> a BOIA conta +1, o SOCORRO diz "a saída escureceu por:"
    com os culpados EM ORDEM e o conserto; "entendi" apaga. Retrato repetido (mesmo n) nao acende de novo."""
    ret = {'n': 7, 'quando': time.time(), 'de': 0.6, 'para': 0.1, 'em_s': 0.4, 'resumo': 'a saída escureceu por: o fader MASTER: 100% → 10%',
           'culpados': [{'id': 'master', 'txt': 'o fader MASTER: 100% → 10%', 'fazer': 'duplo clique no MASTER = 100%'},
                        {'id': 'camada:cam', 'txt': 'a opacidade da camada “cam”: 100% → 50%', 'fazer': 'veja o movimento'}]}
    r = c.js("lastGrade.master = 0.1; renderHealth(Object.assign({}, lastHealthD || {}, { escureceu: %s })); openDrawer('sos'); renderSos.sig = ''; renderSos();"
             "const p = [...document.querySelectorAll('#sos-b .sos-p')].find(x => x.textContent.includes('escureceu'));"
             "return [healthRows.find(r => r.id === 'escuro'), p ? p.textContent : '', p ? [...p.querySelectorAll('.acts button')].map(b => b.textContent) : []]" % json.dumps(ret))
    row, txt, acts = r
    assert row and row['sev'] == 'warn' and 'MASTER' in row['v'], f'linha da saude: {row}'
    assert txt.index('MASTER') < txt.index('camada'), f'culpados fora de ordem: {txt}'
    assert 'master 100%' in acts and 'entendi' in acts, f'acoes: {acts}'
    r = c.js("[...document.querySelectorAll('#sos-b .sos-p')].find(x => x.textContent.includes('escureceu')).querySelector('.acts button:last-child').click();"
             "renderHealth(Object.assign({}, lastHealthD || {}, { escureceu: %s })); return healthRows.find(r => r.id === 'escuro').sev" % json.dumps(ret))
    assert r == 'ok', f'"entendi" nao apagou (ou o mesmo retrato acendeu de novo): {r}'
    c.js("delete lastGrade.master; openDrawer(''); return 1")


@v6
def t6_calibrar_silencio(c):
    """CALIBRAR SILENCIO (2026-11-19): o botao (Audio e popup do tempo) pede a medicao — vira "ouvindo… N s" e trava enquanto o
    native ouve; "limpar" volta ao "ainda não medido". Aqui nao ha native: a medicao fica pendurada ate' o limpar"""
    c.js("document.getElementById('sil-btn').click(); return 1")
    time.sleep(1.2)
    r = c.js("const b = document.getElementById('sil-btn'); return [b.disabled, b.textContent, document.getElementById('sil-st').textContent]")
    assert r[0] and r[1].startswith('ouvindo') and r[2] == 'silêncio, por favor', f'medindo: {r}'
    c.js("silCal('limpar'); return 1")
    time.sleep(1.2)
    r = c.js("const b = document.getElementById('sil-btn'); return [b.disabled, b.textContent, document.getElementById('sil-st').textContent]")
    assert not r[0] and r[1] == 'medir silêncio' and r[2] == 'silêncio ainda não medido aqui', f'limpar: {r}'


@v6
def t6_sem_tempo_a_tela_avisa(c):
    """(2026-12-17, etapa 3: "sem confianca no tempo a tela avisa") com tempo.tem = 0 o visor apaga o BPM, os pontos da batida e a frase; o painel
    do tempo diz que esta' chutando e onde a grade vai; com tempo volta tudo. Aqui o "motor" e' o dict de estado do servidor"""
    import dash_server
    vis = """const on = s => document.querySelectorAll(s).length; return [document.getElementById('m-bpm').textContent, on('#m-dots i.on'),
      on('#m-phr i.cur'), document.getElementById('music').classList.contains('semtempo'), tpTxt,
      (document.getElementById('tp-st') || {}).textContent]"""
    base = {'bpm': 124.0, 'manual': 0, 'key': '', 'key_conf': 0, 'conf1': 0.3, 'bars': 8, 'sil': 0, 'secao': 'intro', 'forced': 0}
    try:
        c.js("if (!document.getElementById('tpop')) tempoPop(); return 1")
        dash_server._state['tempo'] = dict(base, conf=0.97, tem=1)
        time.sleep(0.8)
        r = c.js(vis)
        assert r[:4] == ['124', 1, 1, False] and r[4] == 'detectado · confiança 97%' and r[5] == '124 BPM · detectado · confiança 97%', f'com tempo: {r}'
        dash_server._state['tempo'] = dict(base, conf=0.44, tem=0)
        time.sleep(0.8)
        r = c.js(vis)
        assert r[:4] == ['—', 0, 0, True] and r[5] == '124 BPM · chutando · confiança 44% · grade no bumbo', f'sem tempo: {r}'
        assert c.js("tpCfg.quant = 'bar'; const t = gridTxt(); tpCfg.quant = ''; return t") == 'no próximo bumbo (sem tempo firme)'
    finally:
        dash_server._state.pop('tempo', None)
        c.js("const p = document.getElementById('tpop'); if (p) p.remove(); return 1")


@v6
def t6_tap_fora_da_barra(c):
    """(2026-12-17, pedido: "o TAP nao e' util") o TAP saiu da barra: mora no painel do visor, com x2 e /2; o learn
    pega ele no painel, e o mapa MIDI de antes segue batendo com os dois fechados"""
    import dash_server
    n = lambda: len(dash_server._state.get('tap_q') or [])
    assert c.js("return document.querySelectorAll('#top .tp-tap, #top #tap').length") == 0, 'o TAP ainda esta na barra'
    c.js("""MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null };
      MIDI.map = { 'note/1/7': 'tap' }; MIDI.scenes = {}; MIDI.gone = []; openDrawer(''); return 1""")
    try:
        dash_server._state['tap_q'] = []
        c.js("midiMsg({ data: [0x90, 7, 127] }); return 1")
        time.sleep(0.4)
        assert n() == 1, f'o mapa MIDI de antes bate o TAP com tudo fechado: {n()}'
        c.click(*center(c, '#m-bands'))
        time.sleep(0.3)
        assert c.js("return document.querySelector('#tpop .tp-tap').classList.contains('mapped')"), 'ja mapeado: o TAP do painel nasce marcado'
        for _ in range(2):
            c.click(*center(c, '#tpop .tp-tap'))
        time.sleep(0.4)
        assert n() == 3, f'o TAP do painel: {n()}'
        dash_server._state['tempo_cmd'] = []
        c.js("[...document.querySelectorAll('#tpop .btn')].find(b => b.textContent === '×2').click(); return 1")
        time.sleep(0.4)
        assert n() == 3 and [x[0] for x in dash_server._state['tempo_cmd']] == ['x2'], f"o x2 do painel: {n()} {dash_server._state['tempo_cmd']}"
        c.js("setLearn(true); if (!document.getElementById('tpop')) tempoPop(); return 1")
        time.sleep(0.2)
        c.click(*center(c, '#tpop .tp-tap'))
        time.sleep(0.2)
        assert c.js("return MIDI.armed") == 'tap' and n() == 3, 'com o learn aberto, o clique ESCOLHE o TAP (e nao bate)'
        c.js("midiMsg({ data: [0x90, 8, 127] }); setLearn(false); return 1")
        time.sleep(0.3)
        assert c.js("return [MIDI.map['note/1/8'] || null, MIDI.map['note/1/7'] || null]") == ['tap', None], 'aprendeu a tecla nova'
    finally:
        c.js("setLearn(false); MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; saveMidi(); const p = document.getElementById('tpop'); if (p) p.remove(); return 1")
        dash_server._state.pop('tap_q', None)
        dash_server._state.pop('tempo_cmd', None)


@v6
def t6_alteradores_familias(c):
    """/v6 (2026-11-19, "como podemos reorganizar os alteradores"): a lista dos ALTERADORES vem por FAMILIA (Relogio, Som, Imagem e
    corpo, Mao) com cabecalho; o envelope num ATAQUE por faixa (chimbal) nasce controlador e PASSA pelo servidor; o "quando" do
    editor agrupa os eventos (optgroup) e mostra "sem som" nos do som (caixa/chimbal inclusive)"""
    r = c.js("""const S = wheelSectors().filter(s => s.ring === 'in'), it = S.flatMap(s => s.items());
      return { hs: S.map(s => s.l), n: S.map(s => s.items().length), semG: ctlItems().filter(x => !FAMS.some(f => f[0] === x.g)).map(x => x.name), nomes: it.map(x => x.t) }""")
    assert r['hs'] == ['Relógio', 'Som', 'Imagem e corpo', 'Mão'] and all(r['n']), f'familias na roda: {r["hs"]} {r["n"]}'
    assert not r['semG'], f'alterador sem familia: {r["semG"]}'
    assert 'envelope: chimbal' in r['nomes'] and 'envelope: caixa' in r['nomes'] and 'segue o grave' in r['nomes'], r['nomes']
    c.js("newCtl({ kind: 'ev', src: 'chimbal' }, [40, 40]); return 1")
    time.sleep(1.2)
    m = c.js("const x = ctlStore()[ctlStore().length - 1]; return x && x.mod && x.mod.sinal")
    assert m and m.get('modo') == 'disparo' and m['ev']['src'] == 'chimbal', f'envelope no chimbal nao voltou do servidor: {m}'
    e = c.js("""const j = ctlStore().length - 1, md = ctlStore()[j].mod.sinal, box = modEditor(CTL_KEY, j, 'sinal', md, true);
      const sel = box.querySelector('select optgroup') && box.querySelector('select optgroup').parentElement;
      return { g: [...sel.querySelectorAll('optgroup')].map(o => o.label), v: sel.value,
        semSom: [...box.querySelectorAll('.irow .t')].some(t => t.textContent === 'sem som') }""")
    assert e['g'][:2] == ['Relógio', 'Som'] and e['v'] == 'chimbal', f'"quando" sem grupos: {e}'
    assert e['semSom'], 'evento do som (chimbal) sem a linha "sem som"'
    c.js("removeCtl(ctlStore().length - 1); return 1")



def _fx(c, nk, n):
    return c.js(f"const nd = {nk}, s = stackOf(nd.key)[0]; return Math.floor(fxVal(nd.key, s, {json.dumps(n)}) * metaOf(s.file).escolha[{json.dumps(n)}].length)")


@v6
def t6_seletores(c):
    """/v6 (rodada 6, item 8): ESCOLHA = seletor que APONTA — 5+ opcoes = ROTATIVO (rotulo = direto, arrastar = entalhes, roda = proxima,
    Shift+clique = volta uma); 2-4 = FADER DE ENTALHES (o cursor pula pro entalhe); chave = UMA tecla; alvo >= 24 px; o MESMO id bar: (MIDI);
    o ALTERADOR liga no jack (centro do rotativo) e a escolha CONTINUA seletor, acendendo a opcao viva"""
    c.js("warpOK = false; return 1")
    k = c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const n = newNode(ref, [G6.scene.nodes.reduce((m, n) => Math.max(m, n.x + n.w), 0) + 200, 40], newModule('presets/atomos/Misturar.frag')); cvSig = ''; renderBoxes(); G6.dirty(); return chKey(n)""")
    time.sleep(0.6)
    MX = f"G6.scene.by[{json.dumps(k)}]"
    r = c.js(f"const n = {MX}; return [n.ctrls.filter(c => c.kind === 'rot').length, n.ctrls.filter(c => c.kind === 'btn').map(c => [c.t, c.bw, c.bh, c.sty])]")
    assert r[0] == 1 and len(r[1]) == 5 and all(b[3] == 'S1' for b in r[1]), f'Misturar (5 opcoes) nao virou ROTATIVO: {r}'
    assert all(b[2] >= 24 for b in r[1]), f'opcao com alvo < 24 px: {r[1]}'
    st = c.js(f"const n = {NK('Contornar')}; return [n.ctrls.filter(c => c.kind === 'notch').length, n.ctrls.filter(c => c.kind === 'btn').map(c => c.sty)]")
    assert st[0] == 1 and set(st[1]) == {'S2'}, f'Contornar (2 opcoes) nao virou FADER DE ENTALHES: {st}'
    c.js(f"const n = {MX}; G6.zoom(1); G6.cam.x = n.x - 100; G6.cam.y = n.y - 100; G6.dirty(); return 1")
    time.sleep(0.4)
    BT = lambda t: scr(c, f"(n => {{ const b = n.ctrls.find(c => c.kind === 'btn' && c.t === {json.dumps(t)}); return [n.x + b.x, n.y + b.y]; }})({MX})")
    c.click(*BT('multiplicar'))   # rotulo = direto
    time.sleep(0.3)
    assert _fx(c, MX, 'modo') == 3, f'clique no rotulo nao foi direto: {_fx(c, MX, "modo")}'
    x, y = BT('soma')
    c.send('Input.dispatchMouseEvent', type='mousePressed', x=x, y=y, button='left', clickCount=1, modifiers=8)
    c.send('Input.dispatchMouseEvent', type='mouseReleased', x=x, y=y, button='left', clickCount=1, modifiers=8)
    time.sleep(0.3)
    assert _fx(c, MX, 'modo') == 2, f'Shift+clique nao voltou uma: {_fx(c, MX, "modo")}'
    rx, ry = scr(c, f"(n => {{ const r = n.ctrls.find(c => c.kind === 'rot'); return [n.x + r.x, n.y + r.y + 19]; }})({MX})")   # na SAIA (o centro = jack)
    c.send('Input.dispatchMouseEvent', type='mouseWheel', x=rx, y=ry, deltaX=0, deltaY=100, modifiers=1)   # (fase 0) Alt = a roda mexe no controle
    time.sleep(0.3)
    assert _fx(c, MX, 'modo') == 3, f'a roda nao passou pra proxima: {_fx(c, MX, "modo")}'
    c.drag([(rx, ry), (rx, ry - 25), (rx, ry - 50)])   # arrastar pra cima = passa por entalhes (pra frente)
    time.sleep(0.3)
    assert _fx(c, MX, 'modo') == 4, f'arrastar o rotativo nao passou pelo entalhe: {_fx(c, MX, "modo")}'
    sid = c.js(f"return stackOf({json.dumps(k)})[0].id || 0")
    assert c.js(f"return (CTRL['bar:{k}:{sid}:modo'] || {{}}).kind") == 'trig', 'o seletor saiu do MIDI'
    # FADER DE ENTALHES: arrastar o cursor = pula pro entalhe mais perto
    CK = NK('Contornar')
    c.js(f"const n = {CK}; G6.zoom(1); G6.cam.x = n.x - 100; G6.cam.y = n.y - 100; G6.dirty(); return 1")
    time.sleep(0.4)
    v0 = _fx(c, CK, 'fundo')
    a = scr(c, f"(n => {{ const t = n.ctrls.find(c => c.kind === 'notch'); return [n.x + t.stops[t.live()], n.y + t.y]; }})({CK})")
    b = scr(c, f"(n => {{ const t = n.ctrls.find(c => c.kind === 'notch'); return [n.x + t.stops[1 - t.live()] + 6, n.y + t.y + 4]; }})({CK})")
    c.drag([a, ((a[0] + b[0]) / 2, a[1]), b])
    time.sleep(0.3)
    assert _fx(c, CK, 'fundo') == 1 - v0, f'o cursor nao pulou de entalhe: {v0} -> {_fx(c, CK, "fundo")}'
    # ALTERADOR liga no CENTRO do rotativo; a escolha continua SELETOR e nao muda na mao
    c.js(f"const n = {NK('Matiz')}; applyPreset(n.key, 0, knobsOf(n.an.file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    cid = c.js("return G6.scene.ctls[0].id")
    b = scr(c, f"(n => {{ const r = n.ctrls.find(c => c.kind === 'rot'); return [n.x + r.x, n.y + r.y]; }})({MX})")
    a = scr(c, "(k => [k.x + k.out[0], k.y + k.out[1]])(G6.scene.ctls[0])")   # de FORA (o alterador) PRA DENTRO
    c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40), b])
    time.sleep(0.6)
    assert c.js(f"return ((stackOf({json.dumps(k)})[0].mod || {{}}).modo || {{}}).id") == cid, 'o jack do rotativo nao ligou no alterador'
    r = c.js(f"const n = {MX}; return [n.ctrls.some(c => c.kind === 'rot' && c.md), n.knobs.map(k => k.n), (G6.scene.cvs.find(v => v.n === n && v.kn.n === 'modo') || {{}}).kn]")
    assert r[0] and 'modo' not in r[1], f'ligada, a escolha deixou de ser seletor: {r}'
    rot = c.js(f"const n = {MX}, q = n.ctrls.find(c => c.kind === 'rot'); return [q.x, q.y]")
    assert r[2] and abs(r[2]['x'] - rot[0]) < 1 and abs(r[2]['y'] - rot[1]) < 1, f'o cabo nao chega no centro do rotativo: {r[2]} x {rot}'
    v1 = c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, 'modo')")
    c.js(f"const n = {MX}; G6.zoom(1); G6.cam.x = n.x - 100; G6.cam.y = n.y - 100; G6.dirty(); return 1")
    time.sleep(0.4)
    c.click(*BT('soma'))
    time.sleep(0.3)
    assert c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, 'modo')") == v1, 'ligada, o rotulo ainda troca a opcao na mao'


@v6
def t6_fader_rotulo(c):
    """/v6 (revisao geral R4, 2026-11-27): o rotulo de um fader nunca quebra em 2 linhas nem cobre o valor ('BRILHO MAXIMO' em cima do 100%)"""
    c.js("abreDobra('telao', 'prot'); return 1")
    time.sleep(0.6)
    r = c.js("""return [...document.querySelectorAll('.fader')].filter(f => f.offsetParent && !f.classList.contains('mini')).map(f => {
        const l = f.querySelector('.f-lb'), v = f.querySelector('.f-val'); if (!l || !l.textContent || !v) return null;
        const a = l.getBoundingClientRect(), b = v.getBoundingClientRect();
        return [l.textContent, Math.round(a.height), a.right > b.left + 1 ? 1 : 0, Math.round(f.getBoundingClientRect().width)]; }).filter(Boolean)""")
    c.js("openDrawer(''); return 1")
    assert r, 'nenhum fader com rotulo visivel no Telao'
    bad = [x for x in r if x[1] > 16 or x[2]]
    assert not bad, f'rotulo de fader quebrado ou por cima do valor: {bad}'
    lim = [x for x in r if 'brilho' in x[0].lower()]
    assert lim and lim[0][3] >= 200, f'o fader do brilho maximo encolheu: {lim}'


@v6
def t6_desfazer_por_cena(c):
    """/v6 (revisao geral C4): trocar de cena GUARDA o desfazer daquela cena (antes zerava) e Ctrl+Shift+Z / Ctrl+Y refaz"""
    k0 = c.js("return undoStack.length")
    c.js("const o = lastOverlays.find(o => !o.kind && !isTapKey(o.file)); o.opacity = 0.42; sendOverlays(true); return 1")
    time.sleep(0.3)
    assert c.js("return undoStack.length") == k0 + 1, 'a mudanca nao entrou no desfazer'
    c.key('z', 2)   # Ctrl+Z
    time.sleep(0.3)
    assert c.js("return [undoStack.length, redoStack.length, lastOverlays.find(o => !o.kind && !isTapKey(o.file)).opacity]")[:2] == [k0, 1], 'Ctrl+Z nao foi pro refazer'
    c.key('z', 2 | 8)   # Ctrl+Shift+Z
    time.sleep(0.3)
    r = c.js("return [undoStack.length, redoStack.length, lastOverlays.find(o => !o.kind && !isTapKey(o.file)).opacity]")
    assert r == [k0 + 1, 0, 0.42], f'Ctrl+Shift+Z nao refez: {r}'
    c.js("window._cena0 = activeScene; sceneLeft(_cena0, 'outra cena'); return 1")   # sai pra outra cena: a pilha dela (vazia)
    assert c.js("return undoStack.length") == 0, 'a cena nova herdou o desfazer da outra'
    c.js("sceneLeft('outra cena', _cena0); return 1")   # volta: a pilha de antes
    assert c.js("return undoStack.length") == k0 + 1, 'voltar pra cena perdeu o desfazer dela'


@v6
def t6_cena_segurar(c):
    """/v6 (revisao geral C5): a LETRA de uma cena so' poe no ar SEGURADA (como 1-9); tocada sem querer so' avisa"""
    c.js("window._went = []; window._goScene0 = goScene; goScene = n => _went.push(n); lastScenes.push({name: 'teste q', key: 'q'}); "
         "window._av = []; window._toast0 = toast; toast = (m, k) => { _av.push(m); _toast0(m, k); }; return 1")   # (todos os avisos: o 'telão novo' cobria este)
    try:
        c.key('q')   # toque rapido
        time.sleep(0.7)
        assert c.js("return _went.length") == 0, 'uma letra TOCADA pos a cena no ar'
        assert 'segure Q' in c.js("return _av.join(' | ')"), 'o toque nao avisou que e pra segurar'
        c.send('Input.dispatchKeyEvent', type='keyDown', key='q', code='KeyQ', windowsVirtualKeyCode=81)
        time.sleep(0.7)
        c.send('Input.dispatchKeyEvent', type='keyUp', key='q', code='KeyQ', windowsVirtualKeyCode=81)
        assert c.js("return _went") == ['teste q'], 'segurar a letra nao pos a cena no ar'
    finally:
        c.js("goScene = _goScene0; toast = _toast0; lastScenes = lastScenes.filter(s => s.name !== 'teste q'); return 1")


@v6
def t6_envelope_de_botao(c):
    """/v6 (2026-12-05, pedido: "o botao envelope de botao, que ativa no ratio que eu definir conforme aperto"): o alterador BOTAO (familia
    Mão) — SEGURAR = sobe e fica enquanto segura, cai ao soltar; DISPARAR = cada aperto sobe e cai sozinho; knobs quanto/sobe/cai valem em
    TODA ligacao (mesmo id); o aperto vai pro /btn; MIDI: o botao solta na nota off"""
    assert any(i['name'] == 'botão' and i['g'] == 'mao' for i in c.js("return ctlItems().map(i => ({ name: i.name, g: i.g }))")), 'sem o botão na família Mão'
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    c.js(f"newCtl({{kind: 'btn'}}, {json.dumps(xy)}); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    c.js(f"btnSet({json.dumps(cid)}, b => {{ Object.assign(b, {{ a: 0, d: 0, s: 1, r: 0 }}); delete b.adsr; }}, true); return 1")   # o GATE de antes (12-20: o novo nasce com a forma)
    k, kn = c.js(f"const n = {NK('Matiz')}; return [n.key, knobsOf(n.an.file)[0]]")
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {json.dumps(cid)}); return 1")
    time.sleep(0.6)
    c.js("const c = G6.scene.ctls.find(c => c.L.btn); G6.frameBox(c.x - 40, c.y - 40, c.x + c.w + 40, c.y + c.h + 40); return 1")
    time.sleep(1.0)
    b = c.js("const c = G6.scene.ctls.find(c => c.L.btn); return G6.scr(c.x + c.L.btn.b[0] + 40, c.y + c.L.btn.b[1] + 20)")
    c.mouse('mousePressed', b[0], b[1], 'left', 1, 1)
    time.sleep(0.4)
    r = c.js(f"return [btnHeld({json.dumps(cid)}).on, modLevel(ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal, lastAudio)]")
    assert r[0] and r[1] > 0.9, f'segurando o botao: o sinal devia subir e ficar: {r}'
    c.mouse('mouseReleased', b[0], b[1], 'left', 1, 0)
    time.sleep(1.0)
    r = c.js(f"return [btnHeld({json.dumps(cid)}).on, modLevel(ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal, lastAudio)]")
    assert not r[0] and r[1] < 0.05, f'soltou: o sinal devia cair (gate puro: na hora): {r}'
    q = c.js("const c = G6.scene.ctls.find(c => c.L.btn); return G6.scr(c.x + c.L.btn.k[0][0], c.y + c.L.btn.k[0][1])")
    c.drag([q, (q[0], q[1] + 40), (q[0], q[1] + 60)])
    time.sleep(0.6)
    r = c.js(f"return [ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal.btn.q, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].btn.q]")
    assert r[0] < 0.8 and r[0] == r[1], f'o knob QUANTO (arrastar pra baixo = menos) devia valer na ligacao tambem: {r}'
    m = c.js("const c = G6.scene.ctls.find(c => c.L.btn); return G6.scr(c.x + c.L.btn.m[1][0] + 20, c.y + c.L.btn.m[1][1] + 8)")
    c.click(*m)
    time.sleep(0.5)
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].btn.g") == 0, 'a tecla DISPARAR nao trocou o modo'
    r = c.js(f"const id = {json.dumps(cid)}, s = []; MIDI.map = {{ 'note/1/40': 'btn:' + id }}; midiRun('note/1/40', 0, true); s.push(btnHeld(id).on);"
             "midiRun('note/1/40', 0, false); s.push(btnHeld(id).on); MIDI.map = {}; return s")
    assert r == [True, False], f'MIDI: nota = aperta, nota off = solta: {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_fundo_da_imagem(c):
    """/v6 (2026-12-17, pedido: "quando a fonte e' uma SVG o fundo fica so' o da SVG; um botao para decidir fundo preenchido ou nao, claro ou
    escuro, na fonte"): a fonte de IMAGEM tem a tecla FUNDO ao lado do trocar: sem -> claro -> escuro -> sem (Shift = volta), gravada em
    OVERLAYS[].fundo; video e camera nao tem; as duas teclas nao se cobrem; MIDI learn"""
    import dash_server
    f = 'default/zz-fundo.png'
    c.js(f"lastMedia = [...lastMedia, {{ name: 'zz-fundo', file: '{f}', kind: 'image', fit: 'fit', transition: '' }}]; mediaTouched = now(); "
         f"const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox('{f}', [40, n + 120]); return 1")
    time.sleep(0.8)
    key = c.js(f"return chKey(lastOverlays.find(o => o.file === '{f}'))")
    N = f"G6.scene.nodes.find(n => n.key === {json.dumps(key)})"
    assert c.js("return G6.scene.nodes.filter(n => n.kind === 'src' && (/^(webcam|screen):/.test(rowOf(n.key).file) || (lastMedia.find(m => m.file === rowOf(n.key).file) || {}).kind === 'video'))"
                ".every(n => !n.ctrls.some(q => q.kind === 'fundo'))"), 'camera/tela/video nao tem fundo'
    c.js(f"const n = {N}; G6.frameBox(n.x - 40, n.y - 40, n.x + n.w + 40, n.y + n.h + 40); return 1")
    time.sleep(1.0)
    a, b = c.js(f"return ['addc', 'fundo'].map(k => {{ const q = {N}.ctrls.find(q => q.kind === k); return q && [q.x - q.bw / 2, q.x + q.bw / 2, q.bh]; }})")
    assert b and a[1] <= b[0] and b[2] >= 24, f'a tecla FUNDO devia ficar ao lado da de trocar: {a} {b}'
    K = json.dumps(key)
    at = lambda kind, u=0.5: c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), v = n.ctrls.find(q => q.kind === '{kind}'); "
                                  f"return G6.scr(n.x + (v.x0 != null ? v.x0 + (v.x1 - v.x0) * {u} : v.x), n.y + v.y)")
    val = lambda: (c.js(f"return rowOf({json.dumps(key)}).fundo || ''"), next(o.get('fundo', '') for o in dash_server._state['overlays'] if o.get('file') == f))
    visto = []
    for _ in range(3):
        c.click(*at('fundo'))
        time.sleep(0.5)
        visto.append(val())
    assert visto == [('claro',) * 2, ('escuro',) * 2, ('', '')], f'cada clique devia andar sem -> claro -> escuro -> sem, aqui e no servidor: {visto}'
    oid = c.js(f"return rowOf({json.dumps(key)}).id")
    assert c.js(f"const k = CTRL['fundo:{oid}']; k.fire(); return [k.kind, k.get(), midiLayer('fundo:{oid}')]") == ['trig', 1, 'scene'], 'MIDI learn na tecla FUNDO'


@v6
def t6_lista_da_fonte(c):
    """/v6 (2026-12-20, pedido: "trocar a imagem da fonte com um botão — lista por fonte"): direito no módulo › lista da fonte (o submenu fica
    aberto pra marcar vários) = OVERLAYS[].lista; a tecla ▶▶ embaixo do trocar mostra o de agora / o total e passa pra próxima (dá a volta),
    pelo ponteiro, pelo MIDI (vnext:<id>) e pelo cabo de EVENTO (acao.proxima); a chave muda com o arquivo, o id fica; tudo no servidor"""
    import dash_server as _ds
    fs = ['default/zz-l1.png', 'default/zz-l2.png', 'default/zz-l3.png']
    c.js(f"lastMedia = [...lastMedia, ...{json.dumps(fs)}.map((f, i) => ({{ name: 'zz-l' + (i + 1), file: f, kind: 'image', fit: 'fit', transition: '' }}))]; mediaTouched = now(); "
         f"const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox('{fs[0]}', [40, n + 120]); return 1")
    time.sleep(0.8)
    oid = c.js(f"return lastOverlays.find(o => o.file === '{fs[0]}').id")
    O = json.dumps(oid)
    KEY = f"chKey(lastOverlays.find(o => o.id === {O}))"
    srv = lambda: next((o for o in _ds._current_overlays() if o.get('id') == oid), {})
    assert c.js(f"return G6.scene.nodes.find(n => n.key === {KEY}).ctrls.some(q => q.kind === 'vnext')") is False, 'sem lista, sem a tecla ▶▶'
    c.js("document.querySelectorAll('.nmenu').forEach(x => x.remove()); return 1")
    c.js(f"const m = menuOf({KEY}, -1); [...m.querySelectorAll('.nm-it')].find(b => /^lista da fonte/.test(b.querySelector('b').textContent)).click(); return 1")
    time.sleep(0.3)
    for i in range(3):   # o submenu fica aberto: marca os 3 seguidos
        c.js(f"[...document.querySelector('.nmenu').querySelectorAll('.nm-it')].find(b => / zz-l{i + 1}$|^zz-l{i + 1}$/.test(b.querySelector('b').textContent)).click(); return 1")
        time.sleep(0.25)
    assert c.js("return !!document.querySelector('.nmenu')"), 'marcar não fecha o submenu'
    marcados = c.js("return [...document.querySelector('.nmenu').querySelectorAll('.nm-it.ckon b')].map(b => b.textContent)")
    c.js("document.querySelectorAll('.nmenu').forEach(x => x.remove()); return 1")
    time.sleep(0.6)
    assert marcados == ['1 · zz-l1', '2 · zz-l2', '3 · zz-l3'], f'o submenu numera a ordem: {marcados}'
    assert c.js(f"return rowOf({KEY}).lista") == fs and srv().get('lista') == fs, f"a lista vai pro servidor: {srv().get('lista')}"
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {KEY}); G6.frameBox(n.x - 40, n.y - 40, n.x + n.w + 40, n.y + n.h + 40); return 1")
    time.sleep(1.0)
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    at = lambda: c.js(f"const n = G6.scene.nodes.find(n => n.key === {KEY}), v = n.ctrls.find(q => q.kind === 'vnext'); return v && G6.scr(n.x + v.x, n.y + v.y)")
    sw = c.js(f"const n = G6.scene.nodes.find(n => n.key === {KEY}), a = n.ctrls.find(q => q.kind === 'addc'), v = n.ctrls.find(q => q.kind === 'vnext'); return [a.y + a.bh / 2, v.y - v.bh / 2, v.y + v.bh / 2, n.h]")
    assert at() and sw[0] <= sw[1] and sw[2] < sw[3], f'a tecla ▶▶ embaixo do trocar, dentro do módulo: {sw}'
    assert c.js(f"return listaPos({KEY})") == [1, 3], 'mostra 1/3'
    seq = []
    for _ in range(3):
        c.click(*at())
        time.sleep(0.6)
        seq.append((c.js(f"return [rowOf({KEY}).file, listaPos({KEY})[0]]"), srv().get('file')))
    assert seq == [([fs[1], 2], fs[1]), ([fs[2], 3], fs[2]), ([fs[0], 1], fs[0])], f'cada clique = a próxima (dá a volta), no servidor também: {seq}'
    c.js(f"CTRL['vnext:' + {O}].fire(); return 1")
    time.sleep(0.6)
    assert c.js(f"return [rowOf({KEY}).file, midiLayer('vnext:' + {O}), midiAlvoExiste('vnext:' + {O})]") == [fs[1], 'scene', True] and srv().get('file') == fs[1], 'MIDI: vnext:<id> (camada da cena)'
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {KEY}); newEvm([n.x + n.w + 260, n.y]); return 1")
    time.sleep(0.6)
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {KEY}), e = G6.scene.evms[0]; G6.frameBox(n.x - 40, n.y - 60, Math.max(n.x + n.w, e.x + e.w) + 40, Math.max(n.y + n.h, e.y + e.h) + 40); return 1")
    time.sleep(1.0)
    c.click(*scr(c, "G6.evJack(0)"))   # kick -> a ▶▶
    time.sleep(0.3)
    c.click(*_evt(c, f"t.t === 'vnext' && t.key === {KEY}"))
    time.sleep(0.6)
    assert c.js(f"return (rowOf({KEY}).acao || {{}}).proxima ?? null") == 'kick' and srv().get('acao') == {'proxima': 'kick'}, f"o cabo do kick na ▶▶ = acao.proxima: {srv().get('acao')}"
    assert c.js(f"return G6.evLinks().some(l => l.del && l.del.t === 'vnext')"), 'o cabo aparece'
    c.js(f"removeRow({KEY}); sendOverlays(true); binding(EV_KEY, true).shaders.pop(); mesa('b'); return 1")
    time.sleep(0.5)
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_um_modulo_por_vez(c):
    """/v6 (2026-12-17, bug: "ao adicionar um modulo ele adiciona mais de um"): a pilha mora na chave do que o modulo LE (@-, @fonte#2): a do
    modulo APAGADO ficava la', e o proximo que caia na mesma chave nascia com os efeitos dele (cada um virava um modulo). Agora apagar leva a
    pilha, e quem nasce numa chave com sobra (cenas gravadas antes) nasce limpo"""
    at = lambda nome: f"lastShaderList.find(f => /atomos/.test(f) && fxName(f) === '{nome}')"
    est = lambda: c.js("return [lastOverlays.length, Object.keys(lastBindings).filter(k => isTapKey(k) && !rowOf(k))]")
    def roda(nome):   # 2 cliques no vazio + digitar + Enter, sem nada escolhido
        c.js("sel = { key: '', j: -1 }; selGone = null; msel.clear(); const r = document.getElementById('gcv').getBoundingClientRect(); "
             "const [x, y] = " + FREE + "; openWheel({ clientX: x, clientY: y }); "
             f"const q = document.querySelector('.wh-list input'); q.value = '{nome}'; q.oninput(); return 1")
        time.sleep(0.2)
        c.key('Enter')
        time.sleep(0.7)
    # 1) apagar e por outro no lugar, nos 3 jeitos de apagar
    n0 = est()[0]
    ultimos = lambda: c.js(f"return lastOverlays.slice({n0}).map(o => stackOf(chKey(o)).map(s => fxName(s.file)).join('+') || o.file)")
    def apaga_menu():
        c.js("delModule({ key: chKey(lastOverlays.at(-1)), j: 0 }); return 1")   # = botao direito > apagar
    def apaga_varios():
        roda('Ruído')
        c.js(f"msel = new Set(lastOverlays.slice({n0}).map(chKey)); paintMsel(); return 1")
        c.key('Delete')
    for como, apaga in (('a tecla Delete', lambda: c.key('Delete')), ('o menu', apaga_menu), ('Delete com varios', apaga_varios)):
        roda('Espelhar')
        assert ultimos() == ['Espelhar'], f'{como}: o primeiro modulo: {ultimos()}'
        apaga()
        time.sleep(0.6)
        assert est()[0] == n0, f'{como} nao apagou'
        sobra = est()[1]
        roda('Matiz')
        assert ultimos() == ['Matiz'], f'apagado com {como}: adicionar UM modulo pos {ultimos()} (pilhas sem dono antes: {sobra})'
        apaga_menu()
        time.sleep(0.5)
    roda('Matiz')
    # 2) desfazer o apagar traz o efeito de volta
    c.key('Delete')
    time.sleep(0.5)
    c.key('z', 2)
    time.sleep(0.6)
    assert c.js(f"return lastOverlays.slice({n0}).map(o => stackOf(chKey(o)).map(s => fxName(s.file)).join('+'))") == ['Matiz'], 'Ctrl+Z nao trouxe o efeito'
    # 3) cena gravada ANTES do conserto: a sobra ja' esta' la'; cada jeito de nascer poe UM modulo, so' com o que se pediu
    for faz in ("looseNode([900, 900], prepItems([{ file: F }]), ref)", "newNode(ref, [900, 900], prepItems([{ file: F }])[0])",
                "nodeAfterQ(chKey(S), prepItems([{ file: F }]))", "newNode(ref, [900, 900], null)"):
        r = c.js(f"""const F = {at('Matiz')}, G = {at('Espelhar')}, S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), ref = '@' + ensureRowId(S);
          const same = lastOverlays.filter(o => o.file === ref), d = same.length ? Math.max(...same.map(o => o.dup || 1)) + 1 : 0, k = ref + (d ? '#' + d : '');
          lastBindings[k] = {{ shaders: prepItems([{{ file: G }}]), fx: {{}}, matte: {{ items: [] }} }};
          const n = lastOverlays.length, ov = {faz}; graphFix(); return [lastOverlays.length - n, stackOf(chKey(ov)).map(s => fxName(s.file))]""")
        assert r == [1, [] if 'null' in faz else ['Matiz']], f'{faz}: nasceu {r}'
    # 4) religar um no' VAZIO numa chave com sobra tambem nao herda
    r = c.js(f"""const G = {at('Espelhar')}, o = newNode('@-', [900, 1200], null), S = lastOverlays.find(x => !x.kind && !isTapKey(x.file)), ref = '@' + ensureRowId(S);
      delete lastBindings[chKey(o)];
      const same = lastOverlays.filter(x => x.file === ref), d = same.length ? Math.max(...same.map(x => x.dup || 1)) + 1 : 0;
      lastBindings[ref + (d ? '#' + d : '')] = {{ shaders: prepItems([{{ file: G }}]), fx: {{}} }}; renameRowKey(o, ref); return stackOf(chKey(o)).length""")
    assert r == 0, 'o no vazio religado herdou o efeito apagado'
    c.js("sendOverlays(true); sendBindings(true); return 1")
    time.sleep(0.5)
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_cabo_no_knob_mais_perto(c):
    """/v6 (2026-12-17, bug: "fui ligar um pulsar em um knob e ligou em dois"): soltar o cabo do alterador PERTO de um knob liga NELE (antes: no
    knob principal do modulo, calado, e a 2a tentativa somava outro); na tela do modulo, longe de todos = o principal"""
    L = "G6.scene.nodes.find(n => n.an && /Lente/.test(n.an.file))"
    c.js("const S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), ov = looseNode([S.xy[0], S.xy[1] + 900], prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }]), "
         "'@' + ensureRowId(S)); window.CP = [ov.xy[0] + 80, ov.xy[1] + 330]; return 1")
    time.sleep(0.8)
    c.js(f"const n = {L}; G6.frameBox(n.x - 60, n.y - 60, n.x + n.w + 60, n.y + n.h + 320); return 1")
    time.sleep(1.0)
    def liga(alvo, dx, dy, clique):
        c.js("ctlStore().length = 0; for (const b of Object.values(lastBindings)) for (const s of b.shaders || []) delete s.mod; newCtl(ctlItems()[0].spec, window.CP); G6.dirty(); return 1")
        time.sleep(0.6)
        a = scr(c, "(q => [q.x + q.out[0], q.y + q.out[1]])(G6.scene.ctls[0])")
        b = scr(c, f"(n => (k => [n.x + k.x + {dx}, n.y + k.y + {dy}])(n.knobs.find(k => k.n === '{alvo}')))({L})") if alvo else scr(c, f"(n => [n.x + n.L.scr.x + 30, n.y + n.L.scr.y + 30])({L})")
        if clique:
            c.click(*a)
            time.sleep(0.2)
            c.click(*b)
        else:
            c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), b])
        time.sleep(0.5)
        return c.js(f"return Object.keys(stackOf({L}.key)[0].mod || {{}})")
    for alvo in ('olho', 'distancia', 'onde'):
        for dx, dy in ((0, 0), (30, 0), (-32, 0), (0, 32), (0, -30)):
            for clique in (False, True):
                r = liga(alvo, dx, dy, clique)
                assert r == [alvo], f'cabo solto a ({dx},{dy}) do {alvo} ({"cliques" if clique else "arrasto"}) ligou em {r}'
    assert liga(None, 0, 0, False) == [c.js(f"return mainKnob({L}.an)")], 'na tela do modulo = o principal'


@v6
def t6_shift_so_onde_parou(c):
    """/v6 (2026-12-17, bug: "às vezes ao ligar um gatilho num knob ele liga em vários ao mesmo tempo"): arrastar o cabo com Shift ligava todo
    knob do caminho; agora so' entra o knob em que o cabo PAROU (300 ms) e o do fim"""
    L = "G6.scene.nodes.find(n => n.an && /Lente/.test(n.an.file))"
    c.js("const S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), ov = looseNode([S.xy[0], S.xy[1] + 900], prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }]), "
         "'@' + ensureRowId(S)); newCtl({ kind: 'preset', name: 'gatilho' }, [ov.xy[0] + 80, ov.xy[1] + 330]); return 1")
    time.sleep(0.8)
    c.js(f"const n = {L}; G6.frameBox(n.x - 60, n.y - 60, n.x + n.w + 60, n.y + n.h + 320); return 1")
    time.sleep(1.0)
    ks = c.js(f"const n = {L}; return n.knobs.map(k => [k.n, ...G6.scr(n.x + k.x, n.y + k.y)])")
    assert len(ks) >= 4, ks
    for para, quer in ((None, {ks[-1][0]}), (1, {ks[1][0], ks[-1][0]})):
        c.js("for (const b of Object.values(lastBindings)) for (const s of b.shaders || []) if (s.file !== 'ctl') delete s.mod; G6.dirty(); return 1")
        time.sleep(0.4)
        a = scr(c, "(q => [q.x + q.out[0], q.y + q.out[1]])(G6.scene.ctls[G6.scene.ctls.length - 1])")
        c.mods = 8
        try:
            c.mouse('mouseMoved', *a)
            c.mouse('mousePressed', *a, 'left', 1, 1)
            for i, k in enumerate(ks):
                c.mouse('mouseMoved', k[1], k[2], 'left', 0, 1)
                time.sleep(0.45 if i == para else 0.02)
            c.mouse('mouseReleased', *ks[-1][1:], 'left', 1, 0)
        finally:
            c.mods = 0
        time.sleep(0.5)
        r = set(c.js(f"return Object.keys(stackOf({L}.key)[0].mod || {{}})"))
        assert r == quer, f'Shift + arrasto, parando em {para}: ligou em {r}, devia {quer}'


@v6
def t6_video_marca_inverter(c):
    """/v6 (2026-12-08, pedido: "o botao da play no video em uma parte da duracao escolhida — algo pra arrastar e escolher a parte, como a
    barra de progresso de um player; o botao reinicia a partir do momento que foi setado · ao lado um botao de inverter o sentido, toggle ·
    pode remover o botao de velocidade"): a fonte de VIDEO tem a BARRA (arrastar = a marca, OVERLAYS[].ini; Ctrl+clique = do comeco), o ▶
    (POST /vid -> state['vgo']) e o ◀ (OVERLAYS[].rev, toggle); sem o knob de velocidade; camera/tela nao tem; MIDI learn nos tres;
    (12-08) video com 🔊 tambem inverte"""
    vf = c.js("const m = lastMedia.find(m => m.kind === 'video'); return m ? m.file : null")
    assert vf, 'o teste precisa de um video na galeria (media/)'
    c.js("const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox(" + json.dumps(vf) + ", [40, n + 120]); return 1")
    time.sleep(0.8)
    key = c.js("return chKey(lastOverlays[lastOverlays.length - 1])")
    K = json.dumps(key)
    r = c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); return n ? [n.kind, n.ctrls.map(q => q.kind).filter(k => /^v/.test(k)).sort()] : null")
    assert r == ['src', ['vbar', 'vgo', 'vpau', 'vrev']], f'a fonte de video devia ter a barra, o ▶, o ⏸ e o ◀ (e nao a velocidade): {r}'
    assert c.js("return G6.scene.nodes.filter(n => n.kind === 'src' && /^(webcam|screen):/.test(rowOf(n.key).file)).every(n => !n.ctrls.some(q => /^v/.test(q.kind)))"), 'camera/tela nao tem barra'
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); G6.frameBox(n.x - 40, n.y - 40, n.x + n.w + 40, n.y + n.h + 40); return 1")
    time.sleep(1.0)
    at = lambda kind, u=0.5: c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), v = n.ctrls.find(q => q.kind === '{kind}'); "
                                  f"return G6.scr(n.x + (v.x0 != null ? v.x0 + (v.x1 - v.x0) * {u} : v.x), n.y + v.y)")
    for kd in ('vbar', 'vgo', 'vpau', 'vrev'):
        q = at(kd)
        assert c.js(f"const k = G6.pick({{ clientX: {q[0]}, clientY: {q[1]} }}); return k && k.kind === 'ctrl' && k.c.kind === '{kd}'"), f'{kd} nao e\' o que esta\' embaixo do ponteiro'
    a, b = at('vbar', 0.25), at('vbar', 0.75)
    c.drag([a, ((a[0] + b[0]) / 2, a[1]), b])
    time.sleep(0.8)
    ini = c.js(f"return rowOf({K}).ini ?? null")
    assert ini and abs(ini - 0.75) < 0.04, f'arrastar na barra devia levar a marca pra onde soltou: {ini}'
    import dash_server as _ds
    oid = c.js(f"return rowOf({K}).id")
    srv = [o.get('ini') for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    assert srv == [ini], f'a marca devia chegar no servidor: {srv} != {ini}'
    n0 = (_ds._state.get('vgo') or {}).get(vf, 0)
    c.click(*at('vgo'))
    time.sleep(0.6)
    assert (_ds._state.get('vgo') or {}).get(vf, 0) == n0 + 1, 'o ▶ devia pedir pro motor recomecar na marca (/vid)'
    c.click(*at('vrev'))
    time.sleep(0.6)
    srv = [o.get('rev') for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    assert c.js(f"return rowOf({K}).rev ?? null") == 1 and srv == [1], f'o ◀ liga o inverter (e vai pro servidor): {srv}'
    c.click(*at('vrev'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).rev ?? null") is None, 'o ◀ de novo desliga'
    c.send('Input.dispatchMouseEvent', type='mousePressed', x=a[0], y=a[1], button='left', clickCount=1, modifiers=2)
    c.send('Input.dispatchMouseEvent', type='mouseReleased', x=a[0], y=a[1], button='left', clickCount=1, modifiers=2)
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).ini ?? null") is None, 'Ctrl+clique na barra = a marca volta pro comeco'
    r = c.js(f"const id = rowOf({K}).id; CTRL['vini:' + id].set(0.5); CTRL['vini:' + id].commit(); CTRL['vrev:' + id].fire(); "
             f"return [rowOf({K}).ini, rowOf({K}).rev, CTRL['vrev:' + id].get(), CTRL['vgo:' + id].kind]")
    assert r == [0.5, 1, 1, 'trig'], f'MIDI learn: um knob move a marca, um botao liga o inverter (LED = ligado), o ▶ e\' botao: {r}'
    r = c.js(f"const o = rowOf({K}); o.audio = 1; delete o.rev; vidRev({K}); const v = [o.rev ?? null, vidLock({K})]; delete o.audio; delete o.rev; return v")
    assert r == [1, ''], f'(12-08) o video com 🔊 tambem inverte (o motor inverte o som junto): {r}'
    c.js(f"removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


@v6
def t6_video_pausa_evento(c):
    """/v6 (2026-12-08, handoff item 3: "EVENTO ligado no ▶ do video (a cada kick recomeca na marca); pausa; marca/inverter no video com
    🔊"): o ⏸ e' toggle (OVERLAYS[].pausa, vai pro servidor; MIDI learn com LED); o ▶ a' mao tira a pausa e toca da marca; o cabo de
    EVENTO do relogio no ▶ = acao.tocar (vai pro servidor; o motor soma um /vid a cada evento); o video com 🔊 tem a barra, o ⏸ e o ◀"""
    vf = c.js("const m = lastMedia.find(m => m.kind === 'video' && !m.bounce); return m ? m.file : null")
    assert vf, 'o teste precisa de um video na galeria (media/)'
    c.js("warpOK = false; const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox(" + json.dumps(vf) + ", [40, n + 120]); return 1")
    time.sleep(0.8)
    key = c.js("return chKey(lastOverlays[lastOverlays.length - 1])")
    K = json.dumps(key)
    oid = c.js(f"return rowOf({K}).id")
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); newEvm([n.x + n.w + 260, n.y]); return 1")   # o RELOGIO do lado
    time.sleep(0.6)
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), e = G6.scene.evms[0]; G6.frameBox(n.x - 40, n.y - 60, Math.max(n.x + n.w, e.x + e.w) + 40, Math.max(n.y + n.h, e.y + e.h) + 40); return 1")
    time.sleep(1.0)
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    at = lambda kind: c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), v = n.ctrls.find(q => q.kind === '{kind}'); return G6.scr(n.x + v.x, n.y + v.y)")
    import dash_server as _ds
    srv = lambda f: [o.get(f) for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    c.click(*at('vpau'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).pausa ?? null") == 1 and srv('pausa') == [1], f"o ⏸ pausa (e vai pro servidor): {srv('pausa')}"
    assert c.js(f"return CTRL['vpau:' + {json.dumps(oid)}].get()") == 1, 'MIDI learn no ⏸: o LED acende pausado'
    n0 = (_ds._state.get('vgo') or {}).get(vf, 0)
    c.click(*at('vgo'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).pausa ?? null") is None and srv('pausa') == [None], 'o ▶ a mao tira a pausa'
    assert (_ds._state.get('vgo') or {}).get(vf, 0) == n0 + 1, 'e toca da marca (/vid)'
    c.click(*scr(c, "G6.evJack(0)"))   # kick -> o ▶
    time.sleep(0.3)
    c.click(*_evt(c, f"t.t === 'vgo' && t.key === {K}"))
    time.sleep(0.6)
    assert c.js(f"return (rowOf({K}).acao || {{}}).tocar ?? null") == 'kick' and srv('acao') == [{'tocar': 'kick'}], \
        f"o cabo do kick no ▶ = acao.tocar (no servidor tambem): {srv('acao')}"
    r = c.js(f"const o = rowOf({K}); o.audio = 1; cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    r = c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); return [n.ctrls.map(q => q.kind).filter(k => /^v/.test(k)).sort(), vidLock({K})]")
    assert r == [['vbar', 'vgo', 'vpau', 'vrev'], ''], f'o video com 🔊 tem a barra, o ▶, o ⏸ e o ◀ (sem trava): {r}'
    c.js(f"const o = rowOf({K}); delete o.audio; removeRow({K}); sendOverlays(true); binding(EV_KEY, true).shaders.pop(); mesa('b'); return 1")
    time.sleep(0.5)


@v6
def t6_video_inverter_falha(c):
    """/v6 (2026-12-09, pedido: "o botao de reverse nao funciona" — o motor recusava video > 120 s com um print so' no console e o ◀
    ficava aceso sem fazer nada): o motor manda o MOTIVO no vpos[5] -> o dash AVISA ("nao deu pra inverter: ...") e APAGA o ◀ (no
    servidor tambem: apertar de novo tenta de novo); preparando, a barra mostra o % pronto"""
    vf = c.js("const m = lastMedia.find(m => m.kind === 'video' && !m.bounce); return m ? m.file : null")
    assert vf, 'o teste precisa de um video na galeria (media/)'
    c.js("warpOK = false; const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox(" + json.dumps(vf) + ", [40, n + 120]); return 1")
    time.sleep(0.8)
    key = c.js("return chKey(lastOverlays[lastOverlays.length - 1])")
    K = json.dumps(key)
    oid = c.js(f"return rowOf({K}).id")
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); G6.frameBox(n.x - 40, n.y - 60, n.x + n.w + 40, n.y + n.h + 40); return 1")
    time.sleep(1.0)
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    at = lambda kind: c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), v = n.ctrls.find(q => q.kind === '{kind}'); return G6.scr(n.x + v.x, n.y + v.y)")
    import dash_server as _ds
    srv = lambda f: [o.get(f) for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    c.click(*at('vrev'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).rev ?? null") == 1 and srv('rev') == [1], f"o ◀ liga (e vai pro servidor): {srv('rev')}"
    _ds._state['vpos'] = {vf: [30.0, 1636.5, 0, 37, 0, '']}   # o motor preparando (37% pronto)
    time.sleep(1.0)
    r = c.js(f"const P = vidPos(rowOf({K}).file); return P && P[3]")
    assert r == 37, f'preparando: o dash recebe o % pronto: {r}'
    _ds._state['vpos'] = {vf: [30.0, 1636.5, 0, 0, 0, 'pouco disco (0.2 GB livres; precisa ~1.1 GB)']}
    time.sleep(1.2)
    t = c.js("return document.getElementById('toast').textContent")
    assert 'não deu pra inverter' in t and 'pouco disco' in t, f'a falha chega com o motivo: {t!r}'
    assert c.js(f"return rowOf({K}).rev ?? null") is None and srv('rev') == [None], f"o ◀ apaga (no servidor tambem): {srv('rev')}"
    assert c.js(f"return CTRL['vrev:' + {json.dumps(oid)}].get()") == 0, 'MIDI learn no ◀: o LED apaga'
    _ds._state['vpos'] = {}
    c.js(f"removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


@v6
def t6_video_lugar_atual(c):
    """/v6 (2026-12-09, pedido: "integrar o MIDI com o ponto de partida e com o lugar atual do video; o controle do ponto atual deve ser
    manipulavel tambem, arrastando"; decisoes: segue TOCANDO dali, pegar a AGULHA = o lugar, o resto da barra = a marca, knob absoluto):
    arrastar a agulha manda /vid {t} (o lugar, nao a marca); clicar longe dela move a MARCA (nao o lugar); o knob MIDI vpos: manda o
    lugar; no MIDI learn, clicar na agulha arma vpos:, no resto da barra vini:"""
    vf = c.js("const m = lastMedia.find(m => m.kind === 'video' && !m.bounce); return m ? m.file : null")
    assert vf, 'o teste precisa de um video na galeria (media/)'
    c.js("warpOK = false; const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox(" + json.dumps(vf) + ", [40, n + 120]); return 1")
    time.sleep(0.8)
    key = c.js("return chKey(lastOverlays[lastOverlays.length - 1])")
    K = json.dumps(key)
    oid = c.js(f"return rowOf({K}).id")
    c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}); G6.frameBox(n.x - 40, n.y - 60, n.x + n.w + 40, n.y + n.h + 40); return 1")
    time.sleep(1.0)
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    import dash_server as _ds
    _ds._state['vpos'] = {vf: [25.0, 100.0, 0, 0, 1, '']}   # o motor: parado (pausado) em 25% — a agulha fica quieta pro teste
    _ds._state.pop('vseek', None)
    time.sleep(1.0)
    bar = lambda u: c.js(f"const n = G6.scene.nodes.find(n => n.key === {K}), v = n.ctrls.find(q => q.kind === 'vbar'); "
                         f"return G6.scr(n.x + v.x0 + (v.x1 - v.x0) * {u}, n.y + v.y)")
    ini0 = c.js(f"return rowOf({K}).ini ?? 0")
    x0, y0 = bar(0.25)
    x1, y1 = bar(0.75)
    c.drag([(x0 + 2, y0), (x1, y1)])   # pega a agulha (2 px ao lado: o tremido do touchpad) e arrasta
    time.sleep(0.5)
    sk = (_ds._state.get('vseek') or {}).get(vf)
    assert sk and abs(sk[1] - 0.75) < 0.02, f'arrastar a AGULHA manda o lugar atual (/vid t): {sk}'
    assert c.js(f"return rowOf({K}).ini ?? 0") == ini0, 'e nao mexe na marca'
    n1 = sk[0]
    c.click(*bar(0.5))   # longe da agulha: a MARCA
    time.sleep(0.5)
    assert abs((c.js(f"return rowOf({K}).ini ?? 0")) - 0.5) < 0.02, 'clicar longe da agulha move a MARCA'
    assert (_ds._state.get('vseek') or {}).get(vf, [0])[0] == n1, 'e nao o lugar atual'
    c.js(f"CTRL['vpos:' + {json.dumps(oid)}].set(0.3); return 1")
    time.sleep(0.5)
    sk = (_ds._state.get('vseek') or {}).get(vf)
    assert sk and abs(sk[1] - 0.3) < 0.01, f'o knob MIDI vpos: manda o lugar atual: {sk}'
    c.js("setLearn(true); return 1")
    time.sleep(0.6)   # (a agulha volta pro que o motor diz: 25%)
    c.click(*bar(0.25))
    a1 = c.js("return MIDI.armed")
    c.click(*bar(0.6))
    a2 = c.js("return MIDI.armed")
    c.js("MIDI.armed = null; setLearn(false); return 1")
    assert a1 == 'vpos:' + oid and a2 == 'vini:' + oid, f'MIDI learn: a agulha arma o lugar, o resto da barra a marca: {a1}, {a2}'
    _ds._state['vpos'] = {}
    _ds._state.pop('vseek', None)
    c.js(f"removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


@v6
def t6_midi_mesmo_botao(c):
    """/v6 (2026-12-08, pedido: "ser possivel selecionar o mesmo botao do midi para mais de um elemento"): aprender uma tecla que ja' tem
    alvo SOMA (nao troca); a tecla dispara todos; cada alvo segue com UMA tecla (aprender outra tira dela); cena + global somam; tirar
    um alvo (o menu do controle) deixa os outros"""
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    K = json.dumps(kid)
    c.js("""MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'Teclado de teste' }]]), outputs: new Map(), onstatechange: null };
      MIDI.map = {}; MIDI.scenes = {}; window._f = { a: 0, b: 0 }; window._v = {};
      CTRL['t:a'] = { kind: 'trig', fire: () => { window._f.a++; }, label: 'teste A' }; CTRL['t:b'] = { kind: 'trig', fire: () => { window._f.b++; }, label: 'teste B' };
      CTRL['t:c'] = { kind: 'cont', get: () => window._v.c ?? 0.5, set: v => { window._v.c = v; }, label: 'teste C' };
      setLearn(true); midiArm('t:a'); midiMsg({ data: [0x90, 5, 127] }); midiArm('t:b'); midiMsg({ data: [0x90, 5, 127] }); return 1""")
    time.sleep(0.3)
    assert c.js("return midiMapAll()['note/1/5']") == ['t:a', 't:b'], f'a 2a vez a tecla SOMA: {c.js("return midiMapAll()")}'
    c.js(f"midiArm({K}); midiMsg({{ data: [0xB0, 21, 64] }}); return 1"); time.sleep(0.3)
    c.js("midiArm('t:c'); midiMsg({ data: [0xB0, 21, 64] }); return 1"); time.sleep(0.3)
    r = c.js("return [(MIDI.scenes[activeScene] || {})['cc/1/21'] || null, MIDI.map['cc/1/21'] || null, midiMapAll()['cc/1/21']]")
    assert r == [kid, 't:c', [kid, 't:c']], f'o knob da CENA e o alvo GLOBAL no mesmo knob fisico (as camadas somam): {r}'
    c.js("setLearn(false); midiMsg({ data: [0x90, 5, 127] }); midiMsg({ data: [0x80, 5, 0] }); return 1"); time.sleep(0.2)
    assert c.js("return window._f") == {'a': 1, 'b': 1}, f'um aperto dispara os dois: {c.js("return window._f")}'
    v0 = c.js(f"window._v.c = CTRL[{K}].get(); return CTRL[{K}].get()")   # (o soft takeover: os dois partem do mesmo valor)
    c.js(f"midiMsg({{ data: [0xB0, 21, Math.round(CTRL[{K}].get() * 127)] }}); midiMsg({{ data: [0xB0, 21, Math.min(127, Math.round(CTRL[{K}].get() * 127) + 6)] }}); return 1")
    time.sleep(0.5)
    r = c.js(f"return [CTRL[{K}].get(), window._v.c ?? null]")
    assert r[0] > v0 + 0.02 and r[1] > v0 + 0.02, f'o knob fisico move os dois alvos: {r} (antes {v0})'
    c.js("setLearn(true); midiArm('t:a'); midiMsg({ data: [0x90, 6, 127] }); setLearn(false); return 1"); time.sleep(0.3)
    r = c.js("return [MIDI.map['note/1/5'], MIDI.map['note/1/6'], midiKeyOf('t:a')]")
    assert r == ['t:b', 't:a', 'note/1/6'], f'cada alvo tem UMA tecla: aprender outra tira ele da velha (a velha fica com o resto): {r}'
    it = c.js("return ctrlMenuItems(null, 't:b').map(x => x[0])")
    assert 'tirar o MIDI' in it, f'o menu do controle mapeado tem "tirar o MIDI": {it}'
    c.js("ctrlMenuItems(null, 't:c').find(x => x[0] === 'tirar o MIDI')[2](); return 1"); time.sleep(0.2)
    r = c.js("return midiMapAll()['cc/1/21']")
    assert r == [kid], f'tirar UM alvo deixa o outro no mesmo knob: {r}'
    c.js("MIDI.map = {}; MIDI.scenes = {}; delete CTRL['t:a']; delete CTRL['t:b']; delete CTRL['t:c']; saveMidi(); return 1")


@v6
def t6_bank_escolhe_cena(c):
    """/v6 (2026-12-06, pedidos: "apenas bank left e right muda a cena e send all envia cena selecionada" · "que nao tenha proxima cena ate
    usar o bank, quando uma proxima e' selecionada o send all fica piscando" · "ao voltar pra cena atual pelo bank some o que esta' de
    proxima e o send all para de piscar"): BANK ◀ ▶ = a PROXIMA anda na lista; cair na NO AR = sem PROXIMA; SEND ALL = GO leva e fica
    SEM proxima; o SEND ALL (no desenho do MIDI Mix) pisca so' enquanto ha' PROXIMA; o mapa velho (BANK = pagina) migra uma vez"""
    a0 = c.js("return activeScene")
    for nm in ('bk-a', 'bk-b', 'bk-c'):
        if not c.js(f"return lastScenes.some(s => s.name === {json.dumps(nm)})"):
            c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1")
            time.sleep(0.8)
    for i, nm in enumerate(('bk-a', 'bk-b', 'bk-c')):
        c.js(f"scenePost('/scene-move', {{ name: {json.dumps(nm)}, to: {i} }}); return 1"); time.sleep(0.4)
    c.js("goScene('bk-a'); return 1"); time.sleep(1.0)
    c.js("cueScene(''); MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null };"
         "MIDI.map = { 'note/1/25': 'page:prev', 'note/1/26': 'page:next', 'sendall/0/0': 'cue:go' }; MIDI.scenes = {}; LS.set('v6midiBankCena', false); bankCena(); return 1")
    assert c.js("return [midiMap()['note/1/25'], midiMap()['note/1/26']]") == ['cue:prev', 'cue:next'], 'o BANK (mesmo com o mapa velho de pagina) escolhe a PROXIMA (fixo)'
    time.sleep(0.4)
    assert c.js("return lastCue") == '', 'sem PROXIMA ate usar o BANK'
    c.js("openDrawer('eq', 'controle'); return 1"); time.sleep(0.8)
    blink = lambda: c.js("""return new Promise(ok => { const el = MXD.cells['sendall/0/0'], v = new Set(); const t = setInterval(() => v.add(el.classList.contains('lit')), 30);
      setTimeout(() => { clearInterval(t); ok([...v].sort()); }, 700); })""")
    assert blink() == [True], 'sem PROXIMA: o SEND ALL (mapeado) fica aceso, sem piscar'
    seq = []
    for note in (26, 26, 25, 25):
        c.js(f"midiMsg({{ data: [0x90, {note}, 127] }}); midiMsg({{ data: [0x80, {note}, 0] }}); return 1"); time.sleep(0.5)
        seq.append(c.js("return lastCue"))
    assert seq == ['bk-b', 'bk-c', 'bk-b', ''], f'BANK ▶ ▶ ◀ ◀ = a PROXIMA anda; voltar na NO AR (bk-a) tira a PROXIMA: {seq}'
    assert c.js("return activeScene") == 'bk-a', 'BANK so\' escolhe: nada vai pro ar'
    c.js("midiMsg({ data: [0x90, 26, 127] }); midiMsg({ data: [0x80, 26, 0] }); return 1"); time.sleep(0.5)
    assert blink() == [False, True], 'com PROXIMA: o SEND ALL pisca'
    c.js("midiRun('sendall/0/0', 1, true); return 1"); time.sleep(1.2)
    assert c.js("return [activeScene, lastCue]") == ['bk-b', ''], 'SEND ALL leva a PROXIMA pro ar e fica sem PROXIMA'
    assert blink() == [True], 'levou: o SEND ALL para de piscar'
    c.js("MIDI.map = {}; MIDI.scenes = {}; saveMidi(); return 1"); time.sleep(0.3)   # (12-06) FIXOS: apagar todos nao tira BANK/SEND ALL
    assert c.js("return [midiMap()['note/1/25'], midiMap()['note/1/26'], midiMap()['sendall/0/0']]") == ['cue:prev', 'cue:next', 'cue:go'], 'BANK e SEND ALL sao fixos (nao se apagam)'
    c.js(f"openDrawer(''); MIDI.map = {{}}; MIDI.access = null; saveMidi(); goScene({json.dumps(a0)}); return 1"); time.sleep(1.0)


@v6
def t6_leds_mapeado_e_learn(c):
    """/v6 (2026-12-06, pedidos: "o botao do midi ficar ligado quando tem algo mapeado, se nao tiver fica desligado" · "os botoes
    selecionaveis brilhem num ritmo diferente quando abrir o mapeamento"): no MIDI Mix, mapeado = aceso (a chave desligada tambem),
    sem mapa = apagado; MIDI learn aberto = os LIVRES piscam (suave), os mapeados ficam acesos, os FIXOS (BANK, SEND ALL) nada"""
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };"
         "MIDI.scenes = {}; LS.set('v6recCenas', false); MIDI.map = { 'note/1/1': 'pad:1', 'note/1/4': 'cue:go' }; saveMidi(); midiLeds(true); return 1")
    time.sleep(0.5)
    last = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return o")
    assert last.get('1') == 127 and last.get('4') == 127, f'mapeado = aceso (o pad parado tambem): {last}'
    assert last.get('7') == 0 and last.get('3') == 0, f'sem mapa = apagado (mandado explicito): {last}'
    assert c.js("return LED_PADRAO.learn === 'suave' && LED_ESTADOS.some(e => e[0] === 'learn')"), 'o jeito do learn e configuravel (padrao: suave)'
    c.js("window._sent = []; setLearn(true); return 1"); time.sleep(4.5)
    seen = c.js("const o = {}; for (const m of window._sent) (o[m[2]] = o[m[2]] || []).push(m[3]); return o")
    c.js("setLearn(false); return 1"); time.sleep(0.3)
    for n in ('7', '10'):
        v = seen.get(n, [])
        assert 127 in v and 0 in v, f'learn aberto: o MUTE {n} (livre) devia piscar: {seen}'
    v = seen.get('3', [])   # (12-06, 3a) REC ARM no learn = o FADER da coluna: livre (aqui) = pisca, como o MUTE livre
    assert 127 in v and 0 in v, f'learn aberto: o REC ARM 1 (fader 1 livre) devia piscar: {seen}'
    assert 0 not in seen.get('1', []) and 0 not in seen.get('4', []), f'learn aberto: o MAPEADO fica aceso sem piscar: {seen}'
    assert all(127 not in seen.get(n, []) for n in ('25', '26')), f'BANK (fixo) nao pisca: {seen}'
    c.js("window._sent = []; midiLeds(true); return 1"); time.sleep(0.3)
    last = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return o")
    assert last.get('7') == 0 and last.get('1') == 127, f'learn fechado: volta ao normal: {last}'
    c.js("window._sent = []; midiAllOff(); return 1"); time.sleep(0.3)   # (12-06: "ao fechar o prisma as luzes do midi desliguem")
    last = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return o")
    assert last.get('1') == 0 and last.get('4') == 0 and all(v == 0 for v in last.values()) and len(last) >= 16, f'fechar: toda luz apagada: {last}'
    c.js("LED.test = 0; return 1")
    c.js("MIDI.map = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_frequencia_do_tempo(c):
    """/v6 (2026-12-06, pedido: "no envelope de tempo quero fazer algo mais tipo lfo, podendo controlar a frequencia por knob"): os
    alteradores de RELOGIO (envelope de batida/compasso, LFOs) tem o knob FREQUENCIA; arrastar pra cima = mais rapido (paradas = divisoes
    do compasso); no envelope poe env.r (repete sozinho, como LFO) em TODA ligacao; 2 cliques = volta pro evento; o de kick nao tem; MIDI frq:"""
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    c.js(f"newCtl({{kind: 'ev', src: 'batida'}}, {json.dumps(xy)}); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    C = json.dumps(cid)
    k, kn = c.js(f"const n = {NK('Matiz')}; return [n.key, knobsOf(n.an.file)[0]]")
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {C}); return 1")
    time.sleep(0.6)
    assert c.js(f"const c = G6.scene.ctls.find(c => c.id === {C}); return c && c.L.ek ? c.L.ek.map(e => e.t) : null") == ['frq', 'h'], 'o envelope de batida devia ter FREQUENCIA e SEGURA'
    c.js(f"const c = G6.scene.ctls.find(c => c.id === {C}); G6.frameBox(c.x - 40, c.y - 40, c.x + c.w + 40, c.y + c.h + 40); return 1")
    time.sleep(1.0)
    q = c.js(f"const c = G6.scene.ctls.find(c => c.id === {C}), e = c.L.ek.find(e => e.t === 'frq'); return G6.scr(c.x + e.k[0], c.y + e.k[1])")
    c.drag([q, (q[0], q[1] - 30), (q[0], q[1] - 50)])
    time.sleep(0.6)
    r = c.js(f"return [ctlStore().find(x => x.id === {C}).mod.sinal.env.r, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].env.r]")
    assert r[0] is not None and r[0] < 1 and r[0] == r[1], f'arrastar pra CIMA = mais rapido (menos batidas por ciclo), em toda ligacao: {r}'
    lv = c.js(f"const m = ctlStore().find(x => x.id === {C}).mod.sinal, r = m.env.r, s = []; for (let i = 0; i < 8; i++) s.push(envCiclo(m.env, 'batida', 10 + i * r / 4)); return s")
    assert lv[0] == 1 and lv[4] == 1 and min(lv) < 0.2, f'o envelope repete sozinho a cada r batidas (soco no inicio de cada ciclo): {lv}'
    c.click(*q); time.sleep(0.12); c.click(*q)
    time.sleep(0.6)
    assert c.js(f"return ctlStore().find(x => x.id === {C}).mod.sinal.env.r ?? null") is None, '2 cliques = volta a seguir o evento (sem env.r)'
    c.js(f"newCtl({{kind: 'preset', name: 'respira'}}, [{xy[0] + 300}, {xy[1]}]); return 1")
    time.sleep(0.6)
    lid = c.js("return ctlStore()[ctlStore().length - 1].id")
    r = c.js(f"const id = {json.dumps(lid)}, C_ = CTRL['frq:' + id]; if (!C_) return null; C_.set(1); C_.commit(); return ctlStore().find(x => x.id === id).mod.sinal.lfo.r")
    assert r == 0.125, f'LFO: MIDI no maximo = 1/8 de batida por ciclo: {r}'
    c.js(f"newCtl({{kind: 'ev', src: 'kick'}}, [{xy[0] + 600}, {xy[1]}]); return 1")
    time.sleep(0.6)
    assert c.js("const id = ctlStore()[ctlStore().length - 1].id, c = G6.scene.ctls.find(c => c.id === id); return c && c.L.ek ? c.L.ek.map(e => e.t) : null") == ['h'], 'o envelope de KICK (som) tem SEGURA e nao tem frequencia'
    # SEGURA: arrastar pra cima = mais tempo no topo (env.h); a conta (envJs h) = a do motor (dash_data.env)
    kid = c.js("return ctlStore()[ctlStore().length - 1].id")
    c.js(f"const c = G6.scene.ctls.find(c => c.id === {json.dumps(kid)}); G6.frameBox(c.x - 40, c.y - 40, c.x + c.w + 40, c.y + c.h + 40); return 1")
    time.sleep(1.0)
    q = c.js(f"const c = G6.scene.ctls.find(c => c.id === {json.dumps(kid)}), e = c.L.ek.find(e => e.t === 'h'); return G6.scr(c.x + e.k[0], c.y + e.k[1])")
    c.drag([q, (q[0], q[1] - 40), (q[0], q[1] - 90)])
    time.sleep(0.6)
    h = c.js(f"return ctlStore().find(x => x.id === {json.dumps(kid)}).mod.sinal.env.h ?? null")
    assert h and h >= 0.25, f'SEGURA: arrastar pra cima devia segurar no topo: {h}'
    r = c.js(f"return [envJs(0, 0.5, {h} * 0.9, {h}), envJs(0, 0.5, {h} + 0.25, {h})]")
    assert r[0] == 1 and 0 < r[1] < 1, f'SEGURA: fica no topo h batidas e depois cai: {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_adsr_no_fio(c):
    """/v6 (2026-12-06, pedido: "faça o módulo ADSR no fio"): o BOTÃO virou gate puro (1 knob: quanto) e a forma mora no alterador ADSR,
    que entra NO FIO: arrastar o ∿ de um alterador até a ENTRADA do ADSR liga (ent); a saída dele vai no knob; o sinal da entrada passando
    de ½ abre o gate (adsrStepJs = dash_data.adsr_step); os 4 knobs valem em toda ligação; puxar a entrada e soltar no vazio tira; o
    botão antigo com forma migra pra um ADSR no fio (o "quanto" vai pra faixa)"""
    import dash_data as D
    assert any(i['name'] == 'ADSR' and i['g'] == 'mao' for i in c.js("return ctlItems().map(i => ({ name: i.name, g: i.g }))")), 'sem o ADSR na família Mão'
    assert c.js("return BK.join()") == 'q', 'o botão gate ficou só com o QUANTO'
    seq = [(0.0, 0.0), (0.05, 0.55), (0.1, 0.7), (0.5, 0.7), (3.0, 0.45), (3.5, 0.2), (4.2, 0.2)]
    st, p = {}, {'a': 0.0, 'd': 0.5, 's': 0.4, 'r': 0.5}
    py = [round(D.adsr_step(p, st, t, x), 6) for t, x in seq]
    js = c.js(f"const st = {{}}, p = {json.dumps(p)}; return {json.dumps(seq)}.map(([t, x]) => Math.round(adsrStepJs(p, st, t, x) * 1e6) / 1e6)")
    assert js == py, f'adsrStepJs != dash_data.adsr_step: {js} {py}'
    for bt in ({'g': 0}, {'g': 0, 'a': 0.0, 'd': 0.0, 's': 0.4, 'r': 0.0}, {'g': 0, 'a': 0.2, 'd': 0.3, 's': 0.5, 'r': 0.4}):   # DISPARAR: o pulso daqui = o do motor
        st, sq = {}, [(i / 60, int(i >= 3)) for i in range(90)]
        py = [round(D.btn_step(bt, st, t, False, n), 6) for t, n in sq]
        js = c.js(f"const st = {{}}, b = Object.assign({{}}, BTN_PADRAO, {json.dumps(bt)}); return {json.dumps(sq)}.map(([t, n]) => Math.round(btnStepJs(b, st, t, false, n) * 1e6) / 1e6)")
        assert max(py) >= 0.4 and max(abs(a - b) for a, b in zip(js, py)) < 2e-6, f'btnStepJs != dash_data.btn_step no disparar: {bt} {js} {py}'
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    c.js(f"newCtl({{kind: 'btn'}}, {json.dumps(xy)}); newCtl({{kind: 'adsr'}}, [{xy[0] + 320}, {xy[1]}]); return 1")
    time.sleep(0.8)
    bid, aid = c.js("const L = ctlStore(); return [L[L.length - 2].id, L[L.length - 1].id]")
    B, A = json.dumps(bid), json.dumps(aid)
    c.js(f"btnSet({B}, b => {{ Object.assign(b, {{ a: 0, d: 0, s: 1, r: 0 }}); delete b.adsr; }}, true); return 1"); time.sleep(0.4)   # o GATE de antes
    assert c.js(f"const c = G6.scene.ctls.find(c => c.id === {B}); return c.L.btn.k.length") == 1, '1 knob no botão gate'
    c.js(f"const a = G6.scene.ctls.find(c => c.id === {A}), b = G6.scene.ctls.find(c => c.id === {B}); G6.frameBox(b.x - 40, b.y - 40, a.x + a.w + 40, a.y + a.h + 40); return 1")
    time.sleep(1.0)
    o = c.js(f"const c = G6.scene.ctls.find(c => c.id === {B}); return G6.scr(c.x + c.out[0], c.y + c.out[1])")
    g = c.js(f"const c = G6.scene.ctls.find(c => c.id === {A}); return G6.scr(c.x + c.L.gin[0], c.y + c.L.gin[1])")
    assert c.js(f"const k = G6.pick({{ clientX: {g[0]}, clientY: {g[1]} }}); return k && k.kind") == 'agin', 'a entrada do ADSR não está sob o ponteiro'
    c.drag([o, ((o[0] + g[0]) / 2, (o[1] + g[1]) / 2 + 30), g])
    time.sleep(0.6)
    assert c.js(f"return ctlStore().find(x => x.id === {A}).mod.sinal.ent") == bid, 'arrastar o ∿ do botão até a entrada não ligou o ADSR'
    assert c.js(f"return (G6.scene.ents || []).some(e => e.a.id === {B} && e.b.id === {A})"), 'o cabo da entrada não aparece'
    k, kn = c.js(f"const n = {NK('Matiz')}; return [n.key, knobsOf(n.an.file)[0]]")
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {A}); return 1")
    time.sleep(0.6)
    m = c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}]")
    assert m['modo'] == 'adsr' and m['ent'] == bid and m['id'] == aid, f'o knob devia seguir o ADSR (com a entrada): {m}'
    lv = lambda: c.js(f"return modLevel(ctlStore().find(x => x.id === {A}).mod.sinal, lastAudio)")
    c.js(f"btnPress({B}, true); return 1"); time.sleep(0.6)
    v1 = lv()
    c.js(f"btnPress({B}, false); return 1"); time.sleep(1.5)
    v2 = lv()
    assert v1 > 0.5 and v2 < 0.1, f'segurando o botão o ADSR sobe e assenta; soltando cai: {v1} {v2}'
    q = c.js(f"const c = G6.scene.ctls.find(c => c.id === {A}); return G6.scr(c.x + c.L.adsr.k[3][0], c.y + c.L.adsr.k[3][1])")
    c.drag([q, (q[0], q[1] + 40), (q[0], q[1] + 60)])
    time.sleep(0.6)
    r = c.js(f"return [ctlStore().find(x => x.id === {A}).mod.sinal.adsr.r, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].adsr.r]")
    assert r[0] < 0.3 and r[0] == r[1], f'o knob CAI (pra baixo = menos) devia valer na ligação também: {r}'
    g = c.js(f"const c = G6.scene.ctls.find(c => c.id === {A}); return G6.scr(c.x + c.L.gin[0], c.y + c.L.gin[1])")
    c.drag([g, (g[0] - 60, g[1] + 120), (g[0] - 120, g[1] + 260)])
    time.sleep(0.6)
    assert c.js(f"return ctlStore().find(x => x.id === {A}).mod.sinal.ent || null") is None, 'puxar a entrada e soltar no vazio devia tirar'
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].ent || null") is None, 'a ligação do knob segue o ADSR (sem entrada)'
    # BOTAO ANTIGO COM FORMA (12-20): vira o BOTAO ADSR no lugar — só ganha a marca; a forma, o "quanto", a faixa e o id ficam (nada novo no canvas)
    c.js(f"removeCtl(ctlStore().findIndex(x => x.id === {A})); return 1"); time.sleep(0.4)
    n0 = c.js("return ctlStore().length")
    c.js(f"""linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {B}); const mm = stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}]; mm.lo = 0.2; mm.hi = 0.8;
      const b = ctlStore().find(x => x.id === {B}); b.mod.sinal.btn = {{ g: 1, a: 0.3, d: 0.3, s: 0.5, r: 0.4, q: 0.5 }}; shareMv(b.mod.sinal); graphFix(); sendBindings(true); return 1""")
    time.sleep(0.8)
    r = c.js(f"""const b = ctlStore().find(x => x.id === {B}), mm = stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}];
      return [b.mod.sinal.btn, mm.btn, mm.modo, mm.id, mm.hi, ctlStore().length, G6.scene.ctls.find(c => c.id === {B}).L.btn.k.length]""")
    assert r[0] == {'g': 1, 'a': 0.3, 'd': 0.3, 's': 0.5, 'r': 0.4, 'q': 0.5, 'adsr': 1} and r[1] == r[0], f'o botão com forma vira o BOTÃO ADSR (só a marca, na ligação também): {r[:2]}'
    assert r[2] == 'botao' and r[3] == bid and abs(r[4] - 0.8) < 1e-6 and r[5] == n0 and r[6] == 5, f'nada muda de lugar: a faixa, o id, nenhum módulo novo; 5 knobs: {r[2:]}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_botao_adsr(c):
    """/v6 (2026-12-20, pedido: "UM módulo: o botão (tela, MIDI, teclado) abre o gate e o próprio módulo tem os knobs A, D, S e R. Segurar =
    sustenta; soltar = release. A saída vai direto num knob"): o "botão" da roda nasce com a forma (5 knobs: quanto, sobe, assenta, nível,
    cai); apertar pelo ponteiro, segurar e soltar = o valor do knob ligado segue a curva; DISPARAR = a forma inteira de um toque; MIDI (nota
    e nota off; os knobs no learn); B segurado com ele escolhido; btnStepJs = dash_data.btn_step com a forma"""
    import dash_data as D
    for bt in ({'g': 1, 'q': 1, 'a': 0.15, 'd': 0.3, 's': 0.7, 'r': 0.4}, {'g': 0, 'q': 0.8, 'a': 0.2, 'd': 0.3, 's': 0.5, 'r': 0.4}):
        st, sq = {}, [(i / 60, int(30 <= i < 90), int(i >= 30)) for i in range(150)]
        py = [round(D.btn_step(dict(bt, adsr=1), st, t, bool(on), n), 6) for t, on, n in sq]
        js = c.js(f"const st = {{}}, b = Object.assign({{}}, BTN_PADRAO, {json.dumps(bt)}, {{ adsr: 1 }}); "
                  f"return {json.dumps(sq)}.map(([t, on, n]) => Math.round(btnStepJs(b, st, t, !!on, n) * 1e6) / 1e6)")
        assert max(py) > 0.5 and max(abs(a - b) for a, b in zip(js, py)) < 2e-6, f'btnStepJs != dash_data.btn_step com a forma: {bt}'
    assert c.js("return ctlItems().filter(i => i.g === 'mao').map(i => i.name).filter(n => /botão|ADSR/.test(n))") == ['botão', 'ADSR'], 'na roda: o botão (com a forma) e o ADSR no fio'
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    c.js(f"newCtl(ctlItems().find(i => i.name === 'botão').spec, {json.dumps(xy)}); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    I = json.dumps(cid)
    assert c.js(f"return ctlStore().find(x => x.id === {I}).mod.sinal.btn") == {'g': 1, 'a': 0.15, 'd': 0.3, 's': 0.7, 'r': 0.4, 'q': 1, 'adsr': 1}, 'o botão nasce com a forma'
    assert c.js(f"const c = G6.scene.ctls.find(c => c.id === {I}); return [c.L.btn.k.length, envkOf(c).N]") == [5, ['quanto', 'sobe', 'assenta', 'nível', 'cai']], '5 knobs no botão'
    k, kn = c.js(f"const n = {NK('Matiz')}; return [n.key, knobsOf(n.an.file)[0]]")
    K, KN = json.dumps(k), json.dumps(kn)
    c.js(f"linkMv({K}, 0, {KN}, {I}); return 1")
    time.sleep(0.6)
    m = c.js(f"return stackOf({K})[0].mod[{KN}]")
    assert m['modo'] == 'botao' and m['id'] == cid and m['btn'].get('adsr') == 1, f'a saída vai direto no knob, com a forma: {m}'
    c.js(f"btnSet({I}, b => Object.assign(b, {{ a: 0.4, d: 0.5, s: 0.5, r: 0.5 }}), true); return 1")   # A 0,65 s · D 1 s · S 50% · R 1 s
    time.sleep(0.5)
    c.js(f"const c = G6.scene.ctls.find(c => c.id === {I}); G6.frameBox(c.x - 40, c.y - 40, c.x + c.w + 40, c.y + c.h + 40); return 1")
    time.sleep(1.0)
    rec = lambda: c.js(f"window.__rec = []; clearInterval(window.__ri); const m = () => stackOf({K})[0].mod[{KN}]; "
                       f"window.__ri = setInterval(() => __rec.push([performance.now() / 1000, btnHeld({I}).on, modLevel(m(), lastAudio)]), 16); return 1")
    def curva():
        R = c.js("clearInterval(window.__ri); return window.__rec")
        t0 = next(t for t, on, v in R if on or v > 0.005)   # (no DISPARAR o clique solta antes de uma amostra: vale o 1o valor que sobe)
        tr = next((t for t, on, _ in R if t > t0 and not on), None)
        return R, t0, tr, lambda a, b, base=None: [v for t, _, v in R if (base or t0) + a <= t <= (base or t0) + b]
    b = c.js(f"const c = G6.scene.ctls.find(c => c.id === {I}); return G6.scr(c.x + c.L.btn.b[0] + 40, c.y + c.L.btn.b[1] + 20)")
    rec()
    time.sleep(0.2)
    c.mouse('mousePressed', b[0], b[1], 'left', 1, 1)
    time.sleep(2.6)
    c.mouse('mouseReleased', b[0], b[1], 'left', 1, 0)
    time.sleep(1.6)
    R, t0, tr, w = curva()
    sobe, topo, nivel = w(0.0, 0.3), max(w(0.5, 0.9) or [0]), w(1.9, 2.4)
    assert sobe and max(sobe) < 0.6 and sobe == sorted(sobe), f'apertou: sobe aos poucos (A = 0,65 s): {sobe[:6]}'
    assert topo > 0.93, f'chega ao topo: {topo}'
    assert nivel and all(abs(v - 0.5) < 0.03 for v in nivel), f'segurando: assenta e fica no nível: {nivel[:6]}'
    assert tr, 'soltar o ponteiro solta o botão'
    cai, zero = w(0.3, 0.6, tr), w(1.25, 1.5, tr)
    assert cai and all(0.05 < v < 0.45 for v in cai) and zero and max(zero) < 0.02, f'soltou: cai do nível até zero (R = 1 s): {cai[:4]} {zero[:3]}'
    q = c.js(f"const c = G6.scene.ctls.find(c => c.id === {I}); return G6.scr(c.x + c.L.btn.k[3][0], c.y + c.L.btn.k[3][1])")
    c.drag([q, (q[0], q[1] + 30), (q[0], q[1] + 50)])
    time.sleep(0.6)
    r = c.js(f"return [ctlStore().find(x => x.id === {I}).mod.sinal.btn.s, stackOf({K})[0].mod[{KN}].btn.s]")
    assert r[0] < 0.45 and r[0] == r[1], f'o knob NÍVEL (arrastar pra baixo = menos) vale na ligação também: {r}'
    mb = c.js(f"const c = G6.scene.ctls.find(c => c.id === {I}); return G6.scr(c.x + c.L.btn.m[1][0] + 20, c.y + c.L.btn.m[1][1] + 8)")
    c.click(*mb)
    time.sleep(0.5)
    assert c.js(f"return stackOf({K})[0].mod[{KN}].btn.g") == 0, 'a tecla DISPARAR'
    rec()
    time.sleep(0.2)
    c.click(*b)
    time.sleep(3.0)
    R, t0, tr, w = curva()
    assert max(w(0.4, 1.0) or [0]) > 0.93 and max(w(2.6, 2.9) or [1]) < 0.02, 'disparar: um toque = sobe ao topo e volta a zero sozinho'
    c.js(f"btnSet({I}, b => {{ b.g = 1; }}, true); return 1")
    r = c.js(f"const id = {I}, s = []; MIDI.map = {{ 'note/1/40': 'btn:' + id }}; midiRun('note/1/40', 0, true); s.push(btnHeld(id).on);"
             "midiRun('note/1/40', 0, false); s.push(btnHeld(id).on); MIDI.map = {}; return s")
    assert r == [True, False], f'MIDI: nota = aperta, nota off = solta: {r}'
    assert all(c.js(f"return ['q', 'a', 'd', 's', 'r'].map(k => !!CTRL[`bk:${{{I}}}:${{k}}`])")), 'os 5 knobs no MIDI learn'
    c.js(f"setSel(CTL_KEY, ctlStore().findIndex(x => x.id === {I}), true); document.activeElement && document.activeElement.blur(); return 1")
    time.sleep(0.3)
    c.send('Input.dispatchKeyEvent', type='keyDown', key='b', code='KeyB', windowsVirtualKeyCode=66)
    time.sleep(0.3)
    on = c.js(f"return btnHeld({I}).on")
    c.send('Input.dispatchKeyEvent', type='keyUp', key='b', code='KeyB', windowsVirtualKeyCode=66)
    time.sleep(0.3)
    assert on and not c.js(f"return btnHeld({I}).on"), 'com o botão escolhido, B apertado = o botão apertado; soltar = solta'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


MIX_FALSO = """window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),
      outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([...m]) }]]), onstatechange: null };
      MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; MIDI.ult = ''; MIDI.quieto = 0; LED.sent = {}; LEDCFG.intro = 0; saveMidi(); return 1"""
MIX_TIRA = "setLearn(false); MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; MIDI.ult = ''; LEDCFG.intro = 1; saveMidi(); return 1"
BARRA = "(document.getElementById('midi-bar') || {}).textContent || ''"


def tecla(c, k, code, vk, mods=0):
    for t in ('keyDown', 'keyUp'):
        c.send('Input.dispatchKeyEvent', type=t, key=k, code=code, windowsVirtualKeyCode=vk, modifiers=mods)
    time.sleep(0.25)


def cenas_do_pre(c, *nomes):
    """as cenas do teste do PRE (todas com a mesa da fixture); a 1a fica no ar, sem PROXIMA"""
    for nm in nomes:
        c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1"); time.sleep(0.6)
    c.js(f"goScene({json.dumps(nomes[0])}); return 1"); time.sleep(0.9)
    c.js("cueScene(''); return 1"); time.sleep(0.4)


def tira_cenas(c, volta, *nomes):
    c.js(f"preLiga(false); goScene({json.dumps(volta)}); return 1"); time.sleep(0.9)
    for nm in nomes:
        c.js(f"scenePost('/scene-del', {{ name: {json.dumps(nm)} }}).catch(() => 0); return 1"); time.sleep(0.3)


PRE_ESTADO = "return [PRE.cena, activeScene, noAr, document.body.classList.contains('pre')]"


@v6
def t6_pre_edita_a_proxima(c):
    """/v6 (2026-12-21, pedido: "pré-seleção: o painel mostra e edita a PRÓXIMA; o telão segue na atual; confiança visual"): P (ou o botão PRÉ) troca a mesa
    na mão pela da PRÓXIMA; mexer num knob, num fader e num fio grava NELA e a do ar fica idêntica; moldura, faixa e monitor dizem o que
    está no ar; o GO leva ela já editada e o PRÉ desliga; sair volta a do ar como estava"""
    import dash_server as DS
    a0 = c.js("return activeScene")
    cenas_do_pre(c, 'pr-a', 'pr-b')
    ar = lambda: json.dumps([DS._state['overlays'], DS._state['bindings']], sort_keys=True)
    hue = lambda b: next(x for k, v in b.items() if k != '~ctl' for x in v.get('shaders') or () if 'Matiz' in x['file'])['fx']
    kn, kid = CT(NK('Matiz'), 'knob'), None
    try:
        m0 = ar()
        c.js("cueScene('pr-b'); return 1"); time.sleep(0.4)
        tecla(c, 'p', 'KeyP', 80); time.sleep(0.5)
        assert c.js(PRE_ESTADO) == ['pr-b', 'pr-b', 'pr-a', True], f'P: a mesa na mão é a da PRÓXIMA: {c.js(PRE_ESTADO)}'
        r = c.js("""const q = s => document.querySelector(s), R = q('#pre-bar').getBoundingClientRect(), m = q('#pre-ar').getBoundingClientRect(), B = getComputedStyle(document.body, '::after');
          return [q('#pre-bar').textContent, R.left, innerWidth - R.right, q('#pgm-tag').textContent, m.width > 60, q('#pre-ar .tag').textContent, q('#cn-name').textContent,
            B.borderTopWidth, B.borderTopColor, q('#pre-btn').classList.contains('on')]""")
        assert 'editando a PRÓXIMA: pr-b' in r[0] and 'o telão segue em pr-a' in r[0] and r[1:3] == [0, 0], f'a faixa, de lado a lado: {r}'
        assert r[3:7] == ['PRÓXIMA · pr-b', True, 'NO AR', 'pr-a'], f'o monitor é o da PRÓXIMA, com a miniatura do NO AR: {r}'
        assert c.js("setPvw({ st: 'off' }); return !document.getElementById('pvw').hidden"), 'no PRÉ o monitor fica à vista mesmo recolhido antes'
        c.js("setPvw({ st: 'win' }); return 1")
        assert r[7] == '4px' and r[8] == 'rgb(177, 140, 255)' and r[9], f'a moldura no painel inteiro, na cor do PRÉ: {r}'
        # knob, fader e apagar um modulo: na PROXIMA
        kid = c.js(f"return {kn}.id"); v0 = c.js(f"return CTRL[{json.dumps(kid)}].get()")
        x, y = scr(c, CTXY(NK('Matiz'), 'knob')); c.drag([(x, y), (x, y - 25), (x, y - 50)]); time.sleep(0.7)
        v1 = c.js(f"return CTRL[{json.dumps(kid)}].get()")
        assert abs(v1 - v0) > 0.1, f'o knob gira no PRÉ: {v0} -> {v1}'
        f = DS._foto_fora('pr-b')
        assert ar() == m0, 'a mesa NO AR não pode mudar com o knob da PRÓXIMA'
        assert any(abs(v - v1) < 0.01 for v in hue(f['bindings']).values()), f'o knob foi pra PRÓXIMA: {hue(f["bindings"])} x {v1}'
        n0 = c.js("return lastOverlays.length")
        c.js("const n = G6.scene.nodes.reduce((a, n) => Math.max(a, n.y + n.h), 0); newBox(lastOverlays.find(o => o.file).file, [40, n + 120]); return 1"); time.sleep(0.8)
        assert c.js("return lastOverlays.length") == n0 + 1 and len(DS._foto_fora('pr-b')['sources']) == n0 + 1 and ar() == m0, 'módulo novo no PRÉ: só na PRÓXIMA'
        c.js("undo(); return 1"); time.sleep(0.6)
        assert c.js("return lastOverlays.length") == n0 and ar() == m0, 'Ctrl+Z no PRÉ desfaz na PRÓXIMA'
        c.js("window._t = ''; const T = toast; window.toast_ = T; post('/macros', { v: [1, 0, 0, 0], save: true }).catch(e => { window._t = String(e); }); return 1"); time.sleep(0.4)
        assert 'saia do PRÉ' in c.js("return window._t") and c.js("return Object.keys(salvaFalta).length") == 0, 'o que vale pra todas as cenas é recusado no PRÉ (sem o "tentando de novo")'
        # sair: a do ar volta como estava; entrar de novo: a PROXIMA como foi deixada
        q = center(c, '#pre-bar .pb-sai'); c.click(*q); time.sleep(0.7)
        assert c.js(PRE_ESTADO) == ['', 'pr-a', 'pr-a', False] and not c.js("return !!document.getElementById('pre-bar')"), f'SAIR: {c.js(PRE_ESTADO)}'
        assert abs(c.js(f"return CTRL[{json.dumps(kid)}].get()") - v0) < 1e-6 and ar() == m0, 'a do ar voltou como estava'
        c.click(*center(c, '#pre-btn')); time.sleep(0.7)
        assert c.js("return PRE.cena") == 'pr-b' and abs(c.js(f"return CTRL[{json.dumps(kid)}].get()") - v1) < 0.01, 'a PRÓXIMA ficou como foi deixada'
        # no meio de um arrasto a mesa NAO troca (senao o arrasto gravava uma cena na outra)
        c.js("boxDrag = { on: true }; preLiga(false); return 1"); time.sleep(0.6)
        assert c.js("return [PRE.cena, PRE.quer]") == ['pr-b', False], 'com um arrasto na mão a troca espera'
        c.js("boxDrag = null; return 1"); time.sleep(1.3)
        assert c.js("return PRE.cena") == '', 'soltou: troca'
        c.js("preLiga(true); return 1"); time.sleep(0.7)
        # GO: ela entra ja' editada, e o PRE desliga
        tecla(c, ' ', 'Space', 32); time.sleep(1.2)
        assert c.js(PRE_ESTADO) == ['', 'pr-b', 'pr-b', False], f'GO: a PRÓXIMA no ar e o PRÉ desligado: {c.js(PRE_ESTADO)}'
        assert any(abs(v - v1) < 0.01 for v in hue(DS._state['bindings']).values()), 'entrou com o valor editado'
        assert c.js("return prevScene") == 'pr-a', 'a cena de antes é a que estava NO AR'
        c.js("goScene('pr-a'); return 1"); time.sleep(1.0)
        assert ar() == m0, 'a que saiu volta igual'
    finally:
        c.js("boxDrag = null; return 1"); tira_cenas(c, a0, 'pr-a', 'pr-b')


@v6
def t6_pre_midi_so_na_proxima(c):
    """/v6 (2026-12-21, pedido: "o MUTE da extrema direita liga e desliga; o MIDI mexe SÓ na próxima; a pegada recomeça ao entrar e ao sair, pra nenhum
    fader pular a cena no ar; LED do MUTE aceso"): MUTE 8 fixo; sem PRÓXIMA marca a seguinte; fader da cena só pega quando passa pelo valor;
    MASTER e botão de cena não chegam no telão; BLACKOUT chega; BANK pula a que está no ar; cena com a letra P: tocar = PRÉ"""
    import dash_server as DS
    a0 = c.js("return activeScene")
    cenas_do_pre(c, 'pm-a', 'pm-b', 'pm-c')
    c.js(MIX_FALSO)
    K = json.dumps(c.js(f"return {CT(NK('Matiz'), 'knob')}.id"))
    val = lambda: c.js(f"return CTRL[{K}].get()")
    msg = lambda *b: (c.js(f"midiMsg({{ data: {json.dumps(list(b))} }}); return 1"), time.sleep(0.12))
    mute8 = lambda: (msg(0x90, 22, 127), msg(0x80, 22, 0), time.sleep(0.6))
    luz = lambda: c.js("const m = window._sent.filter(m => m[1] === 22); return m.length ? m[m.length - 1][2] : null")
    ar = lambda: json.dumps([DS._state['overlays'], DS._state['bindings']], sort_keys=True)
    try:
        c.js(f"""MIDI.takeover = true; MIDI.map = {{ 'cc/1/62': 'master', 'note/1/1': 'scene:pm-c', 'note/1/4': 'blackout', 'note/1/22': 'tap' }};
          MIDI.scenes = {{ 'pm-a': {{ 'cc/1/19': {K} }}, 'pm-b': {{ 'cc/1/19': {K} }} }}; LS.set('v6midiPre', false); mixPreAviso(); saveMidi(); return 1""")
        assert 'TAP' in c.js("return document.getElementById('toast').textContent").upper(), 'o que estava no MUTE 8 avisa uma vez que ficou sem botão'
        c.js(f"CTRL[{K}].set(0.5); CTRL[{K}].commit(); return 1"); time.sleep(0.9)
        m0, mst = ar(), c.js("return masterVal()")
        ordem = [s['name'] for s in DS._read_scenes()]; seg = ordem[(ordem.index('pm-a') + 1) % len(ordem)]
        assert luz() == 0, 'fora do PRÉ o MUTE 8 fica apagado'
        mute8()
        assert c.js("return PRE.cena") == seg == 'pm-b' and luz() == 127, f'MUTE 8 sem PRÓXIMA: marca a seguinte e entra, luz acesa: {c.js("return PRE.cena")}, {luz()}'
        # pegada: o fader fisico esta' longe do valor da PROXIMA
        v0 = val(); longe = 0 if v0 > 0.5 else 127
        msg(0xB0, 19, longe); assert abs(val() - v0) < 1e-6, f'entrou no PRÉ: o fader longe não pula: {v0} -> {val()}'
        msg(0xB0, 19, round(v0 * 127)); msg(0xB0, 19, 90); time.sleep(0.6)
        assert abs(val() - 90 / 127) < 0.02 and ar() == m0, f'passou pelo valor: pega, só na PRÓXIMA: {val()}'
        # o que mexeria no telao
        msg(0xB0, 62, 10); msg(0xB0, 62, 100); time.sleep(0.4)
        assert c.js("return masterVal()") == mst and 'PRÉ' in c.js("return document.getElementById('toast').textContent"), 'o fader do MASTER não chega no telão no PRÉ, e diz por quê'
        msg(0x90, 4, 127); msg(0x80, 4, 0); time.sleep(0.4)
        assert c.js("return masterVal()") <= 0.001, 'BLACKOUT vale sempre (segurança)'
        msg(0x90, 4, 127); msg(0x80, 4, 0); time.sleep(0.4)
        msg(0x90, 1, 127); msg(0x80, 1, 0); time.sleep(0.8)
        assert c.js("return [PRE.cena, noAr]") == ['pm-c', 'pm-a'], f'botão de cena no PRÉ = vira a PRÓXIMA, não corta: {c.js("return [PRE.cena, noAr]")}'
        vis = []
        for _ in range(len(ordem)):
            msg(0x90, 26, 127); msg(0x80, 26, 0); time.sleep(0.6); vis.append(c.js("return PRE.cena"))
        assert 'pm-a' not in vis and '' not in vis and 'pm-b' in vis, f'BANK no PRÉ dá a volta pulando a que está no ar: {vis}'
        c.js("cueScene('pm-b'); return 1"); time.sleep(0.7)
        assert abs(val() - 90 / 127) < 0.02, 'a PRÓXIMA voltou como ficou'
        # learn: o MUTE 8 e' fixo
        c.js("setLearn(true); learnArm('tap'); return 1"); msg(0x90, 22, 127); msg(0x80, 22, 0)
        assert c.js("return [MIDI.armed, !!PRE.cena]") == ['tap', True] and 'fixos' in c.js('return ' + BARRA), 'no learn o MUTE 8 é recusado'
        c.js("setLearn(false); return 1")
        # sair: solto de novo, a do ar igual
        mute8()
        assert c.js("return PRE.cena") == '' and luz() == 0, 'MUTE 8 de novo: sai e apaga'
        msg(0xB0, 19, 110); time.sleep(0.4)
        assert abs(val() - 0.5) < 1e-6 and ar() == m0, f'saiu do PRÉ: o fader não pula a cena no ar: {val()}'
        # cena com a letra P: tocar = PRE, segurar = a cena
        c.js("scenePost('/scene-key', { name: 'pm-c', key: 'p' }); return 1"); time.sleep(0.5)
        tecla(c, 'p', 'KeyP', 80); time.sleep(0.6)
        assert c.js("return [!!PRE.cena, noAr]") == [True, 'pm-a'], 'cena com a letra P: tocar P liga o PRÉ e não corta'
    finally:
        c.js(MIX_TIRA); tira_cenas(c, a0, 'pm-a', 'pm-b', 'pm-c')


@v6
def t6_learn_sessao(c):
    """/v6 (2026-12-21, pedido: "associar várias coisas seguidas e sair quando quiser: faixa fixa MAPEANDO MIDI com botão de sair grande, e um botão do
    controlador que liga e desliga"): Shift+M ou o SOLO (ao soltar) abrem; três controles seguidos sem reabrir; cada alvo mostra a tecla que já
    tem (canvas e HTML); o botão da faixa, o SOLO e o Esc saem; SOLO + outro botão não é toque; quem já usava o SOLO fica com o mapa dele"""
    c.js(MIX_FALSO)
    msg = lambda *b: c.js(f"midiMsg({{ data: {json.dumps(list(b))} }}); return 1")
    try:
        tecla(c, 'M', 'KeyM', 77, 8)
        assert c.js("return [MIDI.learn, MIDI.um]") == [True, False] and 'MAPEANDO MIDI' in c.js('return ' + BARRA), 'Shift+M abre a sessão com a faixa'
        r = c.js("const b = document.getElementById('midi-bar').getBoundingClientRect(), s = document.querySelector('#midi-bar .mb-sai').getBoundingClientRect(), t = document.getElementById('top').getBoundingClientRect(); return [b.left, innerWidth - b.right, b.top - t.bottom, s.width, s.height]")
        assert r[0] == 0 and r[1] <= 1 and abs(r[2]) <= 2 and r[3] >= 90 and r[4] >= 40, f'faixa de lado a lado, colada na barra, e o SAIR grande: {r}'
        kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
        c.click(*scr(c, CTXY(NK('Matiz'), 'knob'))); time.sleep(0.2)
        msg(0xB0, 19, 64); time.sleep(0.25)
        c.click(*center(c, '[data-midi="master"]')); time.sleep(0.2)
        assert c.js("return MIDI.armed") == 'master', 'a sessão segue: o 2º alvo é só clicar'
        msg(0xB0, 23, 64); time.sleep(0.25)
        c.js("learnArm('blackout'); return 1"); msg(0x90, 1, 127); time.sleep(0.2)
        r = c.js(f"return [MIDI.learn, midiKeyOf({json.dumps(kid)}), midiKeyOf('master'), midiKeyOf('blackout')]")
        assert r == [True, 'cc/1/19', 'cc/1/23', 'note/1/1'], f'três seguidos, o learn aberto: {r}'
        s = c.js("return [...document.querySelectorAll('.midi-selo')].map(x => x.textContent)")
        assert 'fader 2' in s and 'MUTE 1' in s, f'cada alvo em HTML mostra a tecla que já tem: {s}'
        c.js("learnArm('master'); return 1")
        assert 'hoje: fader 2' in c.js('return ' + BARRA), 'o alvo armado diz a tecla que já tem'
        q = center(c, '#midi-bar .mb-sai'); c.click(*q); time.sleep(0.2)
        assert c.js("return [MIDI.learn, !!document.getElementById('midi-bar'), document.querySelectorAll('.midi-selo').length]") == [False, False, 0], 'SAIR fecha tudo'
        # SOLO: abre e fecha, ao soltar; aceso = mapeando
        msg(0x90, 27, 127); assert c.js("return MIDI.learn") is False, 'o SOLO age ao SOLTAR'
        msg(0x80, 27, 0); time.sleep(0.2)
        assert c.js("return MIDI.learn") is True and c.js("return window._sent.some(m => m[1] === 27 && m[2] === 127)"), 'SOLO abre o learn e acende'
        assert 'SOLO' in c.js('return ' + BARRA), 'a faixa diz que o SOLO sai'
        c.js("learnArm('fxamt'); return 1"); msg(0x90, 27, 127); msg(0x80, 27, 0); time.sleep(0.2)
        r = c.js("return [MIDI.learn, midiKeyOf('fxamt') || null, window._sent.filter(m => m[1] === 27).pop()[2]]")
        assert r == [False, None, 0], f'SOLO com um alvo armado sai (não vira o alvo) e apaga: {r}'
        msg(0x90, 27, 127); msg(0x90, 2, 127); msg(0x80, 2, 0); msg(0x80, 27, 0)
        assert c.js("return MIDI.learn") is False, 'SOLO segurado + MUTE = o MUTE com SOLO, não o learn'
        c.js("MIDI.map['note/1/27'] = 'tap'; saveMidi(); return 1"); msg(0x90, 27, 127); msg(0x80, 27, 0)
        assert c.js("return [MIDI.learn, midiMapAll()['note/1/27']]") == [False, ['tap']], 'quem já usava o SOLO fica com o mapa dele'
        tecla(c, 'M', 'KeyM', 77, 8); tecla(c, 'Escape', 'Escape', 27)
        assert c.js("return [MIDI.learn, !!document.getElementById('esc-ring')]") == [False, False], 'o Esc sai'
    finally:
        c.js(MIX_TIRA)


@v6
def t6_learn_um_tiro(c):
    """/v6 (2026-12-21, pedido: "com um controle selecionado, uma tecla arma o learn só pra ele; mexeu no controlador, a atribuição é feita e o learn
    sai sozinho, com o toast fader 3 → força do Neon"): M sobre o knob; M de novo desiste; sem mouse em cima = o último em que mexeu; o toast não é
    coberto pelo "passe por"; parado no knob, a etiqueta M = MIDI; cena com a letra M: tocar = learn, segurar = a cena"""
    c.js(MIX_FALSO)
    msg = lambda *b: c.js(f"midiMsg({{ data: {json.dumps(list(b))} }}); return 1")
    try:
        kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id"); K = json.dumps(kid)
        xy, free = scr(c, CTXY(NK('Matiz'), 'knob')), c.js("return " + FREE)
        c.mouse('mouseMoved', *free); time.sleep(0.2)
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return MIDI.learn") is False and 'toque M' in c.js("return document.getElementById('toast').textContent"), 'nada embaixo do mouse: diz o que fazer'
        c.mouse('mouseMoved', *xy); time.sleep(0.2)
        assert c.js("return G6.midiSob()") == kid, 'o controle embaixo do mouse'
        tecla(c, 'm', 'KeyM', 77)
        r = c.js("return [MIDI.learn, MIDI.um, MIDI.armed]")
        assert r == [True, True, kid] and 'SÓ ESTE' in c.js('return ' + BARRA), f'M arma só esse: {r}'
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return MIDI.learn") is False, 'M de novo desiste'
        tecla(c, 'm', 'KeyM', 77)
        msg(0xB0, 27, 5); time.sleep(0.2); msg(0xB0, 27, 9); time.sleep(0.05)   # (o fader segue andando na mao)
        r = c.js(f"return [MIDI.learn, midiKeyOf({K}), document.getElementById('toast').textContent, alvoNome({K})]")
        assert r[:2] == [False, 'cc/1/27'] and r[2] == 'fader 3 → ' + r[3] and ' do Matiz' in r[3], f'atribuiu e saiu sozinho, com o aviso: {r}'
        # sem nada embaixo: o ultimo em que mexeu; o Esc sai
        c.drag([xy, (xy[0], xy[1] - 12)]); c.mouse('mouseMoved', *free); time.sleep(0.2)
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return [MIDI.um, MIDI.armed]") == [True, kid], 'fora de tudo: o último em que mexeu'
        tecla(c, 'Escape', 'Escape', 27)
        assert c.js("return MIDI.learn") is False, 'o Esc sai'
        tecla(c, 'm', 'KeyM', 77); c.click(*free); time.sleep(0.2)
        assert c.js("return MIDI.learn") is False, 'clicar fora desiste'
        # HTML
        c.mouse('mouseMoved', *center(c, '[data-midi="master"]')); time.sleep(0.2)
        assert 'M = MIDI' in c.js("""return document.querySelector('[data-midi="master"]').title"""), 'a dica do controle diz a tecla'
        tecla(c, 'm', 'KeyM', 77); assert c.js("return MIDI.armed") == 'master', 'vale nos controles em HTML'
        tecla(c, 'm', 'KeyM', 77)
        # cena com a letra M: tocar = learn
        c.mouse('mouseMoved', *xy); time.sleep(0.2)
        c.js("window._ls = lastScenes; lastScenes = [{ name: 'zz-m', key: 'm' }]; return 1")
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("lastScenes = window._ls; return MIDI.armed") == kid, 'uma cena no M não tira o atalho (segurar = a cena)'
        # numa sessao aberta, M so' escolhe o alvo
        c.js("setLearn(true); return 1"); tecla(c, 'm', 'KeyM', 77); msg(0xB0, 31, 64); time.sleep(0.25)
        assert c.js(f"return [MIDI.learn, midiKeyOf({K})]") == [True, 'cc/1/31'], 'na sessão o M escolhe o alvo e ela segue aberta'
    finally:
        c.js(MIX_TIRA)


@v6
def t6_rec_arm_quem_manda(c):
    """/v6 (2026-12-06, pedido: "o rec arm ser uma especie de mute no fader correspondente… ao clicar no rec arm o fader para de mandar e o
    envelope manda; a luz vermelha ligada"): MIDI Mix, REC ARM fora do modo cenas: REC ARM n alterna o alterador ligado no alvo do fader n —
    aceso = o alterador manda (o fader e' ignorado); apagado = pausa (o fader manda); a pausa e' da LIGACAO (nao viaja pro mesmo id)"""
    k, kn = c.js(f"const n = {NK('Matiz')}; return [n.key, knobsOf(n.an.file)[0]]")
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    c.js(f"newCtl({{kind: 'preset', name: 'respira'}}, {json.dumps(xy)}); return 1"); time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {json.dumps(cid)}); return 1"); time.sleep(0.6)
    bid = c.js(f"const s = stackOf({json.dumps(k)})[0]; return `bar:${{{json.dumps(k)}}}:${{s.id || 0}}:{kn}`")
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };"
         f"LS.set('v6recCenas', false); MIDI.map = {{ 'note/1/3': 'cue:go' }}; MIDI.scenes = {{ [activeScene]: {{ 'cc/1/19': {json.dumps(bid)} }} }}; saveMidi(); midiLeds(true); return 1")
    time.sleep(0.4)
    assert c.js("return midiMap()['note/1/3']") == 'recmod:1', 'REC ARM 1 = quem manda no fader 1 (camada FIXA: vence ate um learn velho nele)'
    last = lambda: c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return o")
    blink = lambda n: c.js(f"window._sent = []; return new Promise(ok => setTimeout(() => ok([...new Set(window._sent.filter(m => m[2] === {n}).map(m => m[3]))].sort()), 2300))")
    assert blink(3) == [0, 127], 'o alterador manda: REC ARM 1 PISCA'
    v0 = c.js(f"return CTRL[{json.dumps(bid)}].get()")
    c.js("midiMsg({ data: [0xB0, 19, 5] }); return 1"); time.sleep(0.8)
    assert abs(c.js(f"return CTRL[{json.dumps(bid)}].get()") - v0) < 1e-6, 'o alterador manda: o fader nao mexe no valor'
    # (12-06: "quando o fader esta' mutado quero que ele passe a controlar o limite maximo de variacao do envelope")
    assert abs(c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].hi") - 5 / 127) < 0.002, 'o alterador manda: o fader ajusta o TETO (hi) da ligacao'
    # (12-06: "o arm rec piscar junto com o oscilador; envelope que demora pisca rapidinho as vezes"): a luz segue o sinal do motor
    r = c.js("""const m = { id: 'tz' }, k = 'note/1/99', out = []; delete LED.rb[k];
      mvLive.tz = 0.9; out.push(recBlink(k, m, 1000)); mvLive.tz = 0.5; out.push(recBlink(k, m, 1100)); mvLive.tz = 0.2; out.push(recBlink(k, m, 1200));
      mvLive.tz = 0.9; out.push(recBlink(k, m, 1300)); out.push(recBlink(k, m, 1300 + REC_VIVO + 300));
      mvLive.tz = 0.1; out.push(recBlink(k, m, 9000), recBlink(k, m, 9000 + REC_VIVO + 40), recBlink(k, m, 9000 + REC_VIVO + 300));
      delete mvLive.tz; delete LED.rb[k]; return out""")
    assert r == [True, True, False, True, True, False, True, False], f'REC ARM = o sinal (com folga); ALTO parado = aceso; APAGADO ha REC_VIVO = piscada curta: {r}'
    # (12-06: "segurar o rec arm pra trocar o fader entre o maximo e o minimo; segura um pouco e solta")
    c.js("midiMsg({ data: [0x90, 3, 127] }); return 1"); time.sleep(0.7)
    c.js("midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.3)
    assert c.js(f"return [faderLim(0), stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].pausa ?? null]") == ['lo', None], 'segurar e soltar: o fader vai pro MINIMO (sem trocar quem manda)'
    # (12-06, 3a: "soft takeover ao trocar") trocou o limite: o fader so' pega o MINIMO quando passa pelo valor dele
    M = f"stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}]"
    lo0 = c.js(f"const m = {M}; return m.lo ?? CTRL[{json.dumps(bid)}].get()")
    far = 127 if lo0 < 0.5 else 0
    c.js(f"MIDI.takeover = true; midiMsg({{ data: [0xB0, 19, {far}] }}); return 1"); time.sleep(0.5)
    assert abs(c.js(f"const m = {M}; return m.lo ?? CTRL[{json.dumps(bid)}].get()") - lo0) < 1e-6, 'trocou pro MINIMO: o fader longe NAO salta o valor (takeover)'
    c.js(f"midiMsg({{ data: [0xB0, 19, {round(lo0 * 127)}] }}); return 1"); time.sleep(0.3)
    assert c.js("return !MIDI.pega['cc/1/19']"), 'passou pelo valor: pegou'
    c.js("midiMsg({ data: [0xB0, 19, 20] }); return 1"); time.sleep(0.8)
    r = c.js(f"const m = stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}]; return [m.lo, m.hi]")
    assert abs(r[0] - 20 / 127) < 0.002 and abs(r[1] - 5 / 127) < 0.002, f'no MINIMO: o fader mexe no lo (o hi fica): {r}'
    c.js("midiMsg({ data: [0x90, 3, 127] }); return 1"); time.sleep(0.7)
    c.js("midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.3)
    assert c.js("return faderLim(0)") == 'hi', 'segurar de novo: volta pro MAXIMO'
    c.js("midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.8)
    r = c.js(f"return [stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].pausa ?? null, ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal.pausa ?? null]")
    assert r == [1, None], f'REC ARM: pausa SO NESTA ligacao (o alterador mesmo nao): {r}'
    assert last().get('3') == 127 and blink(3) in ([], [127]), 'o fader manda (sincronizado): REC ARM 1 ACESO fixo'
    c.js("MIDI.takeover = false; midiMsg({ data: [0xB0, 19, 100] }); return 1"); time.sleep(0.6)
    assert abs(c.js(f"return CTRL[{json.dumps(bid)}].get()") - 100 / 127) < 0.02, 'pausado: o fader manda no knob'
    time.sleep(0.4)
    r = c.js(f"const n = G6.scene.nodes.find(n => n.key === {json.dumps(k)}), q = n && n.ctrls.find(q => q.kind === 'knob' && q.kn && q.kn.n === {json.dumps(kn)}); return q ? [!!q.md, q.get()] : null")
    assert r and not r[0] and abs(r[1] - 100 / 127) < 0.02, f'pausado: o knob da TELA fica livre e mostra o valor do fader (12-06: "a animacao nao muda"): {r}'
    c.js("midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.8)
    c.js("midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.5)   # (12-06: o toque vale no SOLTAR)
    c.js("window._sent = []; midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.15)
    r = c.js("return window._sent.filter(m => m[2] === 3).map(m => m[3])")
    assert r and r[-1] == 0, f'(12-06) tocou pro alterador mandar: o pisca comeca NA HORA (ja apagando): {r}'
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].pausa ?? null") is None and blink(3) == [0, 127], 'de novo: o alterador volta a mandar (pisca)'
    # (12-06, pedido: "troquei a cena e o arm rec… nao parece ligado no fader · que seja sempre o mutador, podendo vincular um fader clicando no arm rec")
    r = c.js("setLearn(true); midiArm('cue:go'); midiMsg({ data: [0x90, 3, 127] }); const r = [midiMap()['note/1/3'], MIDI.miss, MIDI.armed]; setLearn(false); return r")
    assert r[0] == 'recmod:1' and 'mutador do fader 1' in r[1] and r[2] == 'cue:go', f'o learn recusa REC ARM: {r}'
    a0 = c.js("return activeScene")
    c.js("scenePost('/scene-new', { name: 'rq-b' }); return 1"); time.sleep(0.8)
    c.js("goScene('rq-b'); return 1"); time.sleep(1.2)
    r = c.js("return [activeScene, midiMap()['note/1/3'], midiMap()['cc/1/19'] || null, recModOf(0)]")
    assert r[:3] == ['rq-b', 'recmod:1', None] and r[3] is None, f'na outra cena o fader 1 nao tem alvo (o mapa e por cena): {r}'
    time.sleep(0.2)
    assert last().get('3') == 0, 'fader sem alvo: REC ARM apagado'
    c.js("midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.3)
    r = c.js("return [MIDI.learn, MIDI.pickFor, document.getElementById('midi-bar').textContent]")
    assert r[0] and r[1] == 'cc/1/19' and 'fader 1' in r[2] and 'Esc' in r[2], f'REC ARM sem alvo = escolha o alvo do fader na tela: {r}'
    c.key('Escape'); time.sleep(0.3)
    assert c.js("return [MIDI.learn, MIDI.pickFor]") == [False, ''], 'Esc cancela o "escolha o alvo"'
    c.js(f"goScene({json.dumps(a0)}); return 1"); time.sleep(1.2)
    assert c.js("return !!recModOf(0)"), 'de volta: o mutador segue o mapa DAQUELA cena'
    c.js("delete MIDI.scenes[activeScene]['cc/1/19']; saveMidi(); return 1"); time.sleep(0.2)
    c.js("midiMsg({ data: [0x90, 3, 127] }); midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.3)
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    c.click(*scr(c, CTXY(NK('Matiz'), 'knob'))); time.sleep(0.4)
    r = c.js("return [(MIDI.scenes[activeScene] || {})['cc/1/19'] || null, MIDI.learn, MIDI.pickFor]")
    assert r == [kid, False, ''], f'clicar num knob da tela vincula o fader 1 a ele (camada da cena) e fecha: {r} ({kid})'
    c.js("scenePost('/scene-del', { name: 'rq-b' }).catch(() => 0); return 1"); time.sleep(0.4)
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    c.js("MIDI.map = {}; MIDI.scenes = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_rec_arm_learn(c):
    """/v6 (2026-12-06, 3a, pedidos no aparelho): fader com alvo = REC ARM ACESO mesmo sem alterador; segurar o REC ARM = pisca RAPIDO
    depois do REC_SEGURA (ja' trocou); no learn: REC ARM de fader ligado = aceso fixo, livre = pisca; alvo BOTAO = todos acesos;
    REC ARM com alvo continuo escolhido = liga o fader nele; clicar no VAZIO desfaz a escolha; o alvo sob o mouse acende"""
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };"
         f"LS.set('v6recCenas', false); MIDI.map = {{}}; MIDI.scenes = {{ [activeScene]: {{ 'cc/1/19': {json.dumps(kid)} }} }}; saveMidi(); midiLeds(true); return 1")
    time.sleep(0.4)
    leds = lambda n, ms=1500: c.js(f"window._sent = []; midiLeds(true); return new Promise(ok => setTimeout(() => ok([...new Set(window._sent.filter(m => m[2] === {n}).map(m => m[3]))].sort()), {ms}))")
    assert c.js("return recModOf(0)") is None and leds(3) == [127], 'fader 1 com alvo e SEM alterador: REC ARM 1 ACESO'
    assert leds(6) == [0], 'fader 2 sem alvo: REC ARM 2 apagado'
    c.js("midiMsg({ data: [0x90, 3, 127] }); return 1")
    r = leds(3, 450 + 400)
    assert r == [0, 127], f'segurando o REC ARM: pisca RAPIDO depois do REC_SEGURA (ja trocou, pode soltar): {r}'
    c.js("midiMsg({ data: [0x80, 3, 0] }); return 1"); time.sleep(0.2)
    assert leds(3) == [127], 'soltou: volta ao normal (aceso)'
    c.js("MIDI.lim = {}; return 1")
    # learn
    c.js("setLearn(true); return 1"); time.sleep(0.2)
    assert leds(3, 2300) == [127] and leds(6, 2300) == [0, 127], 'learn: REC ARM do fader ligado = aceso fixo; do livre = PISCA'
    c.js("midiArm('cue:go'); return 1")
    assert leds(6, 2300) == [127], 'alvo escolhido e BOTAO (nao serve pra fader): REC ARM acesos sem piscar'
    c.js(f"midiArm({json.dumps(kid)}); midiMsg({{ data: [0x90, 6, 127] }}); midiMsg({{ data: [0x80, 6, 0] }}); return 1"); time.sleep(0.2)
    r = c.js("return [(MIDI.scenes[activeScene] || {})['cc/1/23'] || MIDI.map['cc/1/23'] || null, MIDI.armed, MIDI.learn]")
    assert r == [kid, '', True], f'alvo KNOB escolhido + REC ARM 2 = o fader 2 passa a mexer nele: {r}'
    c.js(f"midiArm({json.dumps(kid)}); return 1"); time.sleep(0.1)
    free = c.js("return " + FREE)
    c.click(*free); time.sleep(0.3)
    assert c.js("return [MIDI.armed, MIDI.learn]") == ['', True], 'clicar no VAZIO do canvas desfaz a escolha (o learn segue aberto)'
    c.js("midiMsg({ data: [0x90, 9, 127] }); midiMsg({ data: [0x80, 9, 0] }); return 1"); time.sleep(0.2)
    assert c.js("return MIDI.pickFor") == 'cc/1/27', 'REC ARM 3 (fader livre) no learn = escolher o alvo do fader 3'
    c.click(*free); time.sleep(0.3)
    assert c.js("return [MIDI.pickFor, MIDI.learn]") == ['', True], 'clicar no VAZIO cancela o "escolha o alvo" do REC ARM; a SESSAO segue (12-21)'
    xy = scr(c, CTXY(NK('Matiz'), 'knob'))
    c.mouse('mouseMoved', *xy); time.sleep(0.3)
    assert c.js("return learnHov") == kid, 'learn: o alvo sob o mouse acende (learnHov)'
    c.js("setLearn(false); MIDI.map = {}; MIDI.scenes = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_frequencia_em_hz(c):
    """/v6 (2026-12-17, pedido: "não é possível fazer as coisas baseada em frequência mesmo?"): a tecla bat|Hz ao lado do knob FREQUENCIA
    troca o relogio sem mudar a velocidade; o knob passa a andar em Hz; voltar tira o hz; o servidor guarda"""
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 40]")
    for spec, f in (("{kind: 'preset', name: 'gatilho'}", 'lfo'), ("{kind: 'ev', src: 'batida'}", 'env')):
        c.js(f"newCtl({spec}, {json.dumps(xy)}); return 1"); time.sleep(0.6)
        I = json.dumps(c.js("return ctlStore()[ctlStore().length - 1].id")); xy[0] += 320
        S = f"ctlStore().find(x => x.id === {I}).mod.sinal.{f}"
        CC = f"const c = G6.scene.ctls.find(c => c.id === {I}), e = c.L.ek.find(e => e.t === 'frq');"
        c.js(CC + " G6.frameBox(c.x - 40, c.y - 40, c.x + c.w + 40, c.y + c.h + 40); return 1"); time.sleep(1.0)
        U = lambda j: c.js(CC + f" const u = e.u[{j}]; return G6.scr(c.x + u[0] + u[2] / 2, c.y + u[1] + u[3] / 2)")
        bps = c.js("return (lastBpm || 120) / 60")
        c.click(*U(1)); time.sleep(0.6)
        hz = c.js(f"return {S}.hz")
        assert hz and abs(hz / bps - 1) < 0.1, f'{f}: em Hz devia manter a velocidade (1 ciclo por batida = {bps}): {hz}'
        q = c.js(CC + " return G6.scr(c.x + e.k[0], c.y + e.k[1])")
        c.drag([q, (q[0], q[1] - 30), (q[0], q[1] - 60)]); time.sleep(0.6)
        h2 = c.js(f"return {S}.hz")
        assert h2 > hz and h2 in c.js("return HZ_L"), f'{f}: arrastar pra cima = mais Hz, numa parada redonda: {hz} -> {h2}'
        c.js(f"CTRL['frq:' + {I}].set(0); CTRL['frq:' + {I}].commit(); return 1"); time.sleep(0.4)
        assert c.js(f"return {S}.hz") == 0.05, f'{f}: MIDI no minimo = 0,05 Hz'
        c.click(*U(0)); time.sleep(0.6)
        r = c.js(f"return [{S}.hz ?? null, {S}.r]")
        assert r == [None, 32], f'{f}: voltar pra batidas = a parada mais perto, sem hz: {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    assert not errors(c), errors(c)


@v6
def t6_lfo_rapido_formula(c):
    """/v6 (2026-12-06, 3a: print "LFO seno · 0.125 batidas" serrilhado): o SSE manda o sinal a 30 Hz — LFO puro acima de LFO_FORMULA_HZ
    desenha pela formula; acima de LFO_LED_HZ o REC ARM pisca rapido (nao amostra o sinal)"""
    r = c.js("""const m = { b: ['lfo'], lfo: { f: 'sin', r: 0.125 }, id: 'tz9' }, bpm0 = lastBpm; lastBpm = 120;
      const out = [lfoPuro(m) === m.lfo, lfoHz(m.lfo), !!lfoPuro({ b: ['lfo', 'kick'] }), !!lfoPuro({ b: ['lfo'], q: 'energia' }), !!lfoPuro({ modo: 'disparo', b: ['lfo'] })];
      const seen = new Set(); for (let t = 0; t < 1000; t += 20) seen.add(recBlink('note/1/98', m, t)); out.push([...seen].sort());
      lastBpm = bpm0; return out""")
    assert r == [True, 16, False, False, False, [False, True]], f'LFO puro: formula (16 Hz a 120 BPM em 1/8 de batida); REC ARM pisca: {r}'
    xy = c.js(f"const n = {NK('Matiz')}; return [n.x, n.y + n.h + 60]")
    c.js(f"newCtl({{kind: 'preset', name: 'respira'}}, {json.dumps(xy)}); return 1"); time.sleep(0.6)
    c.js("const s = ctlStore()[ctlStore().length - 1]; s.mod.sinal = { b: ['lfo'], lfo: { f: 'sin', r: 0.125 }, id: s.mod.sinal.id }; lastBpm = 120; G6.dirty(); return 1")
    time.sleep(0.5)
    assert not errors(c), f'desenhar o LFO pela formula deu erro: {errors(c)}'


@v6
def t6_midi_some_com_o_modulo(c):
    """/v6 (2026-12-06, pedido: "quando um modulo vinculado e' deletado deve ser deletado o atalho do midi junto; se o atalho ja' foi
    reatribuido e a pessoa da' ctrl z o atalho permanece na nova atribuicao"): apagar o modulo tira o mapa; Ctrl+Z traz de volta;
    reatribuido antes do Ctrl+Z = fica o novo"""
    k, kid = c.js(f"const n = {NK('Matiz')}; return [n.key, {CT(NK('Matiz'), 'knob')}.id]")
    K = json.dumps(k)
    c.js(f"MIDI.map = {{}}; MIDI.scenes = {{ [activeScene]: {{ 'cc/1/16': {json.dumps(kid)} }} }}; MIDI.gone = []; saveMidi(); return 1")
    c.js(f"delModule({{ key: {K}, j: -1 }}); return 1"); time.sleep(0.8)
    r = c.js(f"return [rowOf(mkBase({K})) ? 1 : 0, (MIDI.scenes[activeScene] || {{}})['cc/1/16'] || null]")
    assert r == [0, None], f'apagar o modulo devia tirar o atalho MIDI dele: {r}'
    c.js("undo(); return 1"); time.sleep(0.8)
    r = c.js(f"return [rowOf(mkBase({K})) ? 1 : 0, (MIDI.scenes[activeScene] || {{}})['cc/1/16'] || null]")
    assert r == [1, kid], f'Ctrl+Z: o modulo e o atalho voltam: {r}'
    c.js(f"delModule({{ key: {K}, j: -1 }}); return 1"); time.sleep(0.8)
    c.js("MIDI.map['cc/1/16'] = 'master'; saveMidi(); return 1")
    c.js("undo(); return 1"); time.sleep(0.8)
    r = c.js(f"return [rowOf(mkBase({K})) ? 1 : 0, (MIDI.scenes[activeScene] || {{}})['cc/1/16'] || null, midiMap()['cc/1/16'], MIDI.gone.length]")
    assert r == [1, None, 'master', 0], f'reatribuido antes do Ctrl+Z: o atalho fica no novo (e o velho e esquecido): {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    c.js("MIDI.map = {}; MIDI.scenes = {}; saveMidi(); return 1")


@v6
def t6_midi_segue_o_modulo(c):
    """/v6 (2026-12-18, bug: "ao conectar um novo modulo os knobs do midi desconectaram"): o atalho guarda a chave do modulo (= o que ele LE);
    um modulo novo no meio do fio muda essa chave e a poda tomava por apagado. O atalho segue o modulo: no meio do fio, trocando a entrada,
    no fader da mistura, e no Ctrl+Z/refazer"""
    at = "lastShaderList.find(f => /atomos/.test(f) && fxName(f) === 'Matiz')"
    mapa = lambda: c.js("return MIDI.scenes[activeScene] || {}")
    c.js(f"""const f = {at}, fonte = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), ev = {{ clientX: 500, clientY: 400 }};
      const a = looseNode([900, 900], prepItems([{{ file: f }}]), '@' + ensureRowId(fonte)), sid = stackOf(chKey(a))[0].id;
      const m = {{ kind: 'mix', id: 'mteste', n: nextNo(), xy: [1500, 900], layers: [{{ from: '@' + fonte.id, opacity: 1 }}, {{ from: '@' + a.id, opacity: 0.5 }}] }};
      lastOverlays.push(m); mesa('ob');
      window._t = {{ a: a.id, sid, f, ev }};
      MIDI.map = {{}}; MIDI.gone = []; MIDI.scenes = {{ [activeScene]: {{ 'cc/1/16': `bar:${{chKey(a)}}:${{sid}}:giro`, 'cc/1/19': `lay:+mteste:@${{a.id}}` }} }}; saveMidi(); return 1""")
    time.sleep(0.6)
    try:
        m0 = mapa()
        certo = lambda: c.js("""const a = lastOverlays.find(o => o.id === window._t.a), m = lastOverlays.find(o => o.id === 'mteste');
          return { 'cc/1/16': `bar:${chKey(a)}:${window._t.sid}:giro`, 'cc/1/19': `lay:+mteste:${m.layers[1].from}` }""")
        assert m0 == certo(), f'preparo: {m0}'
        c.js("""const a = lastOverlays.find(o => o.id === window._t.a);
          insertOnWire({ key: chKey(a), port: 'a', ref: a.file }, prepItems([{ file: window._t.f }]), window._t.ev); return 1"""); time.sleep(0.6)
        m1 = mapa()
        assert m1 == certo() and m1['cc/1/16'] != m0['cc/1/16'], f'modulo novo ANTES dele: o knob tinha que seguir: {m0} -> {m1}'
        c.js("""const m = lastOverlays.find(o => o.id === 'mteste');
          insertOnWire({ key: '+mteste', port: 'L', idx: 1, ref: m.layers[1].from }, prepItems([{ file: window._t.f }]), window._t.ev); return 1"""); time.sleep(0.6)
        m2 = mapa()
        assert m2 == certo() and m2['cc/1/19'] != m1['cc/1/19'], f'modulo novo antes da MISTURA: o fader tinha que seguir: {m1} -> {m2}'
        assert c.js("return Object.values(MIDI.scenes[activeScene]).every(id => !!CTRL[id])"), 'o controle do atalho tem que estar vivo na tela'
        for passo, quer in (('undo', m1), ('undo', m0), ('redo', m1), ('redo', m2)):
            c.js(f"{passo}(); return 1"); time.sleep(0.6)
            assert mapa() == quer == certo(), f'{passo}: {mapa()} (era {quer})'
        c.js("const a = lastOverlays.find(o => o.id === window._t.a); unplug({ key: chKey(a), port: 'a' }, true); mesa('ob'); return 1"); time.sleep(0.6)
        assert mapa() == certo(), f'tirar o cabo de entrada: {mapa()}'
        assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    finally:
        c.js("MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; saveMidi(); return 1")


@v6
def t6_midi_marca_sempre(c):
    """/v6 (2026-12-18, pedido: "queria uma forma de identificar quais os elementos estao linkados no midi"): de perto e SEM o learn, o
    controle ligado tem o contorno e o selo da peca (antes so' no learn ou de longe); sem mapa, nada"""
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    K = json.dumps(kid)
    azul = f"""const q = G6.midiAlvos()[{K}], cv = document.getElementById('gcv'), d = cv.width / cv.getBoundingClientRect().width, z = G6.cam.z;
      const X = Math.round((q.x0 - 10 - G6.cam.x) * z * d), Y = Math.round((q.y0 - 24 - G6.cam.y) * z * d), w = Math.round((q.x1 - q.x0 + 20) * z * d), h = Math.round((q.y1 - q.y0 + 40) * z * d);
      const p = cv.getContext('2d').getImageData(X, Y, w, h).data; let n = 0; for (let i = 0; i < p.length; i += 4) if (Math.abs(p[i] - 94) < 14 && Math.abs(p[i + 1] - 176) < 14 && p[i + 2] > 235) n++; return n"""
    c.js(f"""MIDI.err = ''; MIDI.access = {{ inputs: new Map([['i', {{ name: 'MIDI Mix MIDI 1' }}]]), outputs: new Map(), onstatechange: null }}; LEDCFG.intro = 0;
      MIDI.map = {{}}; MIDI.scenes = {{}}; MIDI.gone = []; saveMidi(); setLearn(false);
      const n = {NK('Matiz')}, r = document.getElementById('gcv').getBoundingClientRect(); G6.zoom(1); G6.cam.x = n.x + n.w / 2 - r.width / 2; G6.cam.y = n.y + n.h / 2 - r.height / 2; G6.dirty(); return 1""")
    time.sleep(0.8)
    try:
        a = c.js(azul)
        c.js(f"MIDI.scenes = {{ [activeScene]: {{ 'cc/1/16': {K} }} }}; saveMidi(); return 1"); time.sleep(0.5)
        b = c.js(azul)
        foto = os.environ.get('MIDI_FOTO')
        if foto:
            c.js("const ids = Object.keys(G6.midiAlvos()), k = ids.filter(i => /^(bar|lay|row):/.test(i)); MIDI.scenes[activeScene] = Object.fromEntries(k.slice(0, 12).map((id, i) => ['cc/1/' + (16 + i), id])); saveMidi(); return 1")
            time.sleep(0.5)
            open(foto, 'wb').write(__import__('base64').b64decode(c.send('Page.captureScreenshot', format='png')['data']))
        assert c.js("return MIDI.learn") is False and b > a + 60, f'a marca no knob ligado, sem learn: {a} -> {b} pontos azuis'
    finally:
        c.js("MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; LEDCFG.intro = 1; saveMidi(); return 1")


@v6
def t6_midi_pega_na_troca_de_cena(c):
    """(2026-12-18, pedido: "quando trocar de cena quero soft switch tambem para ativar o knob ou fader do midi") trocou a cena: o fader so'
    anda quando passa pelo valor da cena nova. O caso que pulava: mexer o fader na OUTRA cena e voltar pra uma que ficou como o fader a
    deixou; e o teto (alterador manda). Fisico ja' no valor = segue direto; sem a mesa nova = nao mexe; chave desligada = salta"""
    import dash_server as DS
    kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id")
    K = json.dumps(kid)
    cur = c.js("return activeScene")
    other = next((s['name'] for s in DS._read_scenes() if s.get('name') != cur), None)
    if not other:
        c.js("scenePost('/scene-new', { name: 'pega' }); return 1"); time.sleep(0.8)
        other, cur = cur, 'pega'
        kid = c.js(f"return {CT(NK('Matiz'), 'knob')}.id"); K = json.dumps(kid)
    val = lambda: c.js(f"return CTRL[{K}].get()")
    cc = lambda *v: (c.js(f"for (const v of {list(v)}) midiMsg({{ data: [0xB0, 21, v] }}); return 1"), time.sleep(0.5))
    vai = lambda nm: (DS.apply_scene(nm), time.sleep(1.4))
    c.js(f"""window._v = 0.5; CTRL['t:c'] = {{ kind: 'cont', get: () => window._v, set: v => {{ window._v = v; }}, label: 'teste C' }};
      MIDI.takeover = true; MIDI.pick = {{}}; MIDI.map = {{}}; MIDI.scenes = {{ {json.dumps(cur)}: {{ 'cc/1/21': {K} }}, {json.dumps(other)}: {{ 'cc/1/21': 't:c' }} }}; saveMidi(); return 1""")
    try:
        a = round(val() * 127)
        cc(a, 38); v0 = val()
        assert abs(v0 - 38 / 127) < 0.03, f'antes da troca o fader manda: {v0}'
        vai(other)
        cc(50, 64, 110)
        assert abs(c.js("return window._v") - 110 / 127) < 0.01, 'na outra cena: passou pelo valor, pegou'
        vai(cur)
        assert abs(val() - v0) < 0.01, f'a cena voltou como ficou: {val()} x {v0}'
        cc(112, 100, 80)
        assert abs(val() - v0) < 0.01, f'o fader longe NAO pode pular o valor da cena: {val()} x {v0}'
        cc(20, 24)
        assert abs(val() - 24 / 127) < 0.03, f'passou pelo valor: pegou e segue: {val()}'
        # fisico ja' no valor da cena: segue direto, mesmo com um pulo rapido
        c.js("pegaCena(); MIDI.espera = false; return 1"); cc(60)
        assert abs(val() - 60 / 127) < 0.03, f'o fisico ja estava no valor: {val()}'
        # a mesa da cena nova ainda nao chegou: o fader nao mexe na velha
        c.js("pegaCena(); revHold.ov = true; return 1")
        v1 = val(); r = c.js(f"midiMsg({{ data: [0xB0, 21, 70] }}); return CTRL[{K}].get()")
        assert abs(r - v1) < 1e-6, f'sem a mesa nova o fader nao mexe: {r} x {v1}'
        time.sleep(1.4)
        assert c.js("return MIDI.espera") is False, 'a mesa chegou: o fader volta a valer'
        # dois alvos no mesmo fader: cada um pega no SEU valor
        r = c.js("""MIDI.vivo['cc/1/9'] = 0; pegaCena(); MIDI.espera = false;
          return [pegouCena('cc/1/9', 'x', 0.3, 0.4, 'x'), pegouCena('cc/1/9', 'y', 0.7, 0.4, 'y'), pegouCena('cc/1/9', 'y', 0.7, 0.8, 'y')]""")
        assert r == [True, False, True], f'cada alvo pega sozinho: {r}'
        c.js("MIDI.vivo['cc/1/21'] = 1; pegaCena(); MIDI.espera = false; MIDI.takeover = false; return 1"); cc(120)
        assert abs(val() - 120 / 127) < 0.03, 'chave desligada: salta, como antes'
    finally:
        c.js("MIDI.takeover = true; MIDI.base = null; MIDI.pick = {}; MIDI.map = {}; MIDI.scenes = {}; delete CTRL['t:c']; saveMidi(); return 1")
        if c.js("return activeScene") != cur:
            vai(cur)


@v6
def t6_midi_botao_da_cena(c):
    """/v6 (2026-12-17, pedido: "limpei uma cena e removi uma conexao de um botao midi mas seguiu aceso"): o modulo BOTAO no MIDI e' DA CENA
    (ia pro global): apagar o modulo apaga a luz, Ctrl+Z volta; um mapa global velho de modulo que nao esta' nesta cena nao acende nem
    manda. E a MARCA: uma caixa por controle (a escolha de varias teclas = uma so'), com o modulo BOTAO"""
    c.js("""window._sent = []; LEDCFG.intro = 0; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),
      outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([...m]) }]]), onstatechange: null };
      MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; LED.sent = {}; LED.intro = null; newCtl({ kind: 'btn' }, [900, 600]); return 1""")
    time.sleep(0.6)
    try:
        bid = c.js("return 'btn:' + ctlStore()[ctlStore().length - 1].id")
        B = json.dumps(bid)
        luz = "const m = window._sent.filter(m => m[1] === 1); return m.length ? m[m.length - 1][2] : null"
        c.js(f"setLearn(true); midiArm({B}); midiMsg({{ data: [0x90, 1, 127] }}); setLearn(false); return 1"); time.sleep(0.4)
        r = c.js("return [(MIDI.scenes[activeScene] || {})['note/1/1'] || null, MIDI.map['note/1/1'] || null]")
        assert r == [bid, None], f'o botao aprende na camada da CENA: {r}'
        assert c.js(luz) == 127, 'mapeado = aceso'
        c.js("delModule({ ctl: ctlStore().length - 1 }); return 1"); time.sleep(0.6)
        assert c.js("return midiMap()['note/1/1'] || null") is None and c.js(luz) == 0, f'apagou o modulo: a luz tinha que apagar ({c.js(luz)})'
        c.js("undo(); return 1"); time.sleep(0.6)
        assert c.js("return midiMap()['note/1/1'] || null") == bid and c.js(luz) == 127, 'Ctrl+Z: o botao e a luz voltam'
        # o mapa GLOBAL de antes: vale enquanto o modulo esta' na cena; sem ele, nem luz nem tecla (e o mapa nao some: e' de outra cena)
        c.js(f"MIDI.scenes = {{}}; MIDI.map = {{ 'note/1/1': {B}, 'note/1/4': 'btn:naoexiste' }}; saveMidi(); return 1"); time.sleep(0.3)
        r = c.js("return [midiMap()['note/1/1'] || null, midiMap()['note/1/4'] || null, MIDI.map['note/1/4'], (window._sent.filter(m => m[1] === 4).pop() || [])[2]]")
        assert r == [bid, None, 'btn:naoexiste', 0], f'global velho: so\' vale com o modulo na cena: {r}'
        r = c.js("""const A = G6.midiAlvos(), n = G6.scene.nodes.find(n => (n.ctrls || []).filter(x => x.kind === 'btn').length > 1), o = n && n.ctrls.find(x => x.kind === 'btn');
          return [!!A[%s], !o || (A[o.lid].x1 - A[o.lid].x0 > o.bw + 10)]""" % B)
        assert r == [True, True], f'a marca: o BOTAO tem, e a escolha de varias teclas e\' uma caixa so\': {r}'
    finally:
        c.js("setLearn(false); MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; LEDCFG.intro = 1; saveMidi(); return 1")


@v6
def t6_luzes_fim_tudo(c):
    """/v6 (2026-12-08, pedido: "ao fechar o prisma nao esta' desligando todos os botoes do midi"): a despedida registrada no servidor
    (/luzes-fim, tocada pelo plat.midi_despedida ao fechar) leva TAMBEM o BANK ◀ ▶ e o SOLO, apagados desde o 1o quadro e no fim; e e'
    registrada mesmo com a animacao desligada (um quadro: tudo apagado)"""
    c.js("window._lf = []; window._fetch0 = window.fetch; window.fetch = (u, o) => { if (u === '/luzes-fim'){ window._lf.push(JSON.parse(o.body));"
         " return Promise.resolve(new Response(JSON.stringify({ ok: true }))); } return window._fetch0(u, o); };"
         "MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: () => {} }]]), onstatechange: null };"
         "MIDI.map = { 'note/1/1': 'pad:1' }; saveMidi(); LED.seed = 77; LEDCFG.intro = 1; luzesFimRegistra(); return 1")
    try:
        for intro in (1, 0):
            c.js(f"window._lf = []; LEDCFG.intro = {intro}; luzesFimRegistra(); return 1")
            time.sleep(0.2)
            r = c.js("""const intro = LEDCFG.intro, b = window._lf[window._lf.length - 1] || {}, ns = b.notas || [], qs = b.quadros || [];
              const ix = [25, 26, 27].map(n => ns.indexOf(n)), last = qs[qs.length - 1] || [[]];   // (o apaga-tudo final e' do plat._despedida_sh)
              return [ns.length, ix.every(i => i >= 0), qs.every(q => q[0].length === ns.length && ix.every(i => q[0][i] === false)),
                      intro || last[0].every(v => v === false), qs.length]""")
            assert r[:4] == [19, True, True, True], f'despedida (intro={intro}): 16 MUTE/REC ARM + BANK/SOLO, BANK/SOLO sempre apagados, termina tudo apagado: {r}'
            assert (r[4] > 1) == bool(intro), f'com animacao = os quadros; sem = um quadro so: {r}'
        c.js("window._sent = []; MIDI.access.outputs.get('o').send = m => window._sent.push(m); LED.sent = { 'note/1/25': true, 'note/1/26': true };"
             "midiAllOff(); return 1")
        last = c.js("const o = {}; for (const m of window._sent) o[m[1]] = m[2]; return o")
        assert last.get('25') == 0 and last.get('26') == 0 and last.get('27') == 0, f'midiAllOff apaga o BANK/SOLO tambem: {last}'
    finally:
        c.js("window.fetch = window._fetch0; MIDI.access = null; luzesFimRegistra(); LED.test = 0; LEDCFG.intro = 1; MIDI.map = {}; saveMidi(); return 1")


@v6
def t6_leds_intro(c):
    """/v6 (2026-12-06, pedido: "padroes interessantes quase infinitos com MUTE e REC ARM, BANK desligado, no maximo 1,5–2 s, depois as
    luzes ficam de acordo com o PRISMA"): ledIntro(semente) so' acende MUTE/REC ARM, BANK/SOLO apagados, termina em <= 2 s com o estado
    normal; sementes diferentes = padroes diferentes; mexer no controlador interrompe; desligado na config ou no learn = nao toca"""
    c.js("window._sent = []; MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]),"
         "outputs: new Map([['o', { name: 'MIDI Mix MIDI 1', send: m => window._sent.push([performance.now(), ...m]) }]]), onstatechange: null };"
         "MIDI.scenes = {}; LS.set('v6recCenas', false); MIDI.map = { 'note/1/1': 'pad:1' }; saveMidi(); midiLeds(true); LEDCFG.intro = 1; return 1")
    time.sleep(0.3)
    assert c.js("return LED_PADRAO.intro") == 1, 'a animacao vem ligada por padrao'
    # (12-06: "sempre bonitas… balanco matematico… ideia de conclusao") poucas variacoes, todas ESPELHADAS no meio, terminando com as 16 acesas
    r = c.js("""const n = new Set(); let esp = true, fim = true, comeco = true;
      for (let i = 0; i < 40; i++){ const f = introFrames(i * 7919, 21); n.add(f.nome);
        for (const q of f.fr) for (let j = 0; j < 16; j++) if (q[j] !== q[2 * (7 - (j >> 1)) + (j & 1)]) esp = false;
        if (!f.fr[f.fr.length - 1].every(Boolean)) fim = false; if (f.fr[0].every(Boolean)) comeco = false; }
      return [n.size, esp, fim, comeco]""")
    assert r == [8, True, True, True], f'8 variacoes, espelhadas, terminando todas acesas: {r}'
    assert c.js("window._sent = []; window._t0 = performance.now(); return ledIntro(4242)"), 'ledIntro devia tocar'
    time.sleep(0.5)
    assert c.js("midiLeds(true); return !!LED.intro"), 'durante a animacao o laco dos LEDs nao manda'
    time.sleep(5.0)
    for _ in range(40):   # espera ACABAR (maquina carregada: os 30 timers esticam; o tempo certo e' o LED_TOTAL_MS, conferido abaixo)
        if not c.js("return !!LED.intro"):
            break
        time.sleep(0.1)
    time.sleep(0.2)
    r = c.js("""const ok = new Set([...MIX_LEDS.map(k => +k.split('/')[2]), 25, 26, 27]);
      return [window._sent.filter(m => !ok.has(m[2])).length, window._sent.filter(m => [25, 26, 27].includes(m[2]) && m[3] && m[0] < Math.max(...window._sent.map(m => m[0])) - 5).length,   // (o fim = o estado do PRISMA, que pode acender o BANK)
       
        window._sent.filter(m => m[3] === 127).length, !!LED.intro, Math.max(...window._sent.map(m => m[0])) - window._t0]""")
    assert r[0] == 0 and r[1] == 0, f'so MUTE/REC ARM acendem; BANK/SOLO apagados: {r}'
    assert r[2] > 3, f'a animacao acendeu luzes: {r}'
    assert not r[3] and r[4] <= 8000 and c.js("return LED_TOTAL_MS") == 5600, f'(12-06: "pode demorar bem mais") termina em ~5,6 s: {r}'
    # (12-06: "ao ligar acende tudo, pisca duas vezes e na terceira acende so' o que esta' configurado")
    seq = c.js("""const f = n => window._sent.filter(m => m[2] === n).map(m => m[3]).filter((v, i, a) => i === 0 || v !== a[i - 1]);
      return [f(1).slice(-5), f(7).slice(-4)]""")
    assert seq == [[127, 0, 127, 0, 127], [127, 0, 127, 0]], f'no fim: todas acesas, pisca 2x, na 3a so o configurado (MUTE 1): {seq}'
    last = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return o")
    assert last.get('1') == 127 and last.get('7') == 0, f'no fim: o estado do PRISMA (MUTE 1 mapeado aceso, o resto apagado): {last}'
    c.js("ledIntro(99); return 1"); time.sleep(0.3)
    c.js("window._sent = []; midiMsg({ data: [0xB0, 16, 10] }); return 1"); time.sleep(0.2)
    r = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return [!!LED.intro, o['1'], o['7']]")
    assert r == [False, 127, 0], f'mexer no controlador interrompe e mostra o estado na hora: {r}'
    assert c.js("LEDCFG.intro = 0; const r = ledIntro(5); LEDCFG.intro = 1; return r") is False, 'desligado na config: nao toca'
    assert c.js("setLearn(true); const r = ledIntro(5); setLearn(false); return r") is False, 'nao toca com o MIDI learn aberto'
    # (12-06: "a animacao ao desligar o prisma tambem · a saida sempre o contrario da entrada") o Esc segurado chama ledOutro (aqui direto:
    # sem o native o SSE manda output.esc = 0 e o outEscShow cancelaria): a de ligar AO CONTRARIO, termina APAGADA e travada
    assert c.js("return LED.seed") == 99, 'a de ligar guarda a variacao (a de fechar toca a mesma)'
    c.js("window._sent = []; window._t0 = performance.now(); ledOutro(); return 1")
    assert c.js("return LED.intro && LED.intro.fim") == 'apaga', 'ledOutro devia comecar a animacao de fechar'
    q = c.js("""const a = ledSeq(99, 'acende'), b = ledSeq(99, 'apaga'), n = a.length - LED_FIM.length, J = JSON.stringify;
      return [J(a.slice(0, n).reverse()) === J(b), b.reduce((x, y) => x + y[1], 0)]""")
    assert q[0] and 2900 <= q[1] <= 3000, f'(12-06: "sem as piscadas finais pra fechar") fechar = SO os quadros de ligar de tras pra frente: {q}'
    time.sleep(3.0)
    for _ in range(40):   # (idem: espera acabar)
        if not c.js("return !!LED.intro"):
            break
        time.sleep(0.1)
    r = c.js("""const o = {}; for (const m of window._sent) o[m[2]] = m[3]; midiLeds(true);
      return [window._sent.some(m => m[3] === 127), MIX_LEDS.every(k => o[+k.split('/')[2]] === 0), !!LED.intro, LED.test]""")
    assert r == [True, True, False, 1], f'fechar: animacao, depois tudo apagado e travado (o laco nao reacende): {r}'
    c.js("window._sent = []; ledOutroCancel(); return 1"); time.sleep(0.2)
    r = c.js("const o = {}; for (const m of window._sent) o[m[2]] = m[3]; return [LED.test, o['1']]")
    assert r == [0, 127], f'soltou o Esc antes de fechar: as luzes voltam ao estado: {r}'
    c.js("MIDI.map = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_sem_saida_mais_saida(c):
    """/v6 (2026-12-05, pedido: "depois de deletar a saida nao consegui adicionar de novo"): sem saida, o aviso "nada vai pro ar · + saída"
    aparece no canvas; o clique cria UMA saida ja' lendo a ponta da corrente; a roda abre com a saida no topo"""
    c.js("for (const o of [...outRows()]) healRemove(o); sendOverlays(true); setSel('', -1, true); return 1")
    time.sleep(0.8)
    assert c.js("return outRows().length") == 0, 'as saidas nao sairam'
    assert c.js("return !document.getElementById('no-out').hidden"), 'sem saida e sem o aviso "+ saída"'
    e = c.js(f"return {FREE}")
    c.mouse('mouseMoved', *e)
    c.key('Enter')
    time.sleep(0.4)
    r = c.js("const g = document.querySelector('.wheel .pgt'), a = document.querySelector('.wheel .wh-s.alert'); return [g && g.textContent, a && a.textContent]")
    assert r[0] and 'sem saída' in r[0] and r[1], f'a roda sem saida nao pos a saida no topo: {r}'
    c.key('Escape')
    c.js("closeWheel(); return 1")
    c.click(*center(c, '#no-out'))
    time.sleep(0.8)
    r = c.js("const o = outRows(); return [o.length, o[0] ? (o[0].layers || []).map(L => nodeKeyOfRef(L.from)).filter(Boolean).length : -1, document.getElementById('no-out').hidden]")
    assert r[0] == 1 and r[1] == 1, f'"+ saída" nao criou uma saida lendo a ponta: {r}'
    time.sleep(0.5)
    assert c.js("return document.getElementById('no-out').hidden"), 'o aviso ficou depois de criar a saida'


@v6
def t6_copiar_saida(c):
    """/v6 (2026-12-05, pedido: "na edicao do telao quero poder copiar saidas"): copiar = outra saida com a MESMA imagem (o mesmo fio);
    o botao ⧉ esta' na lista "Saídas no palco" e no menu da saida"""
    k = c.js("return chKey(outRows()[0])")
    n0, src = c.js(f"return [outRows().length, rowOf({json.dumps(k)}).layers.map(L => L.from)]")
    c.js(f"copyOut({json.dumps(k)}); return 1")
    time.sleep(0.5)
    r = c.js("const o = outRows(); return [o.length, o[o.length - 1].layers.map(L => L.from), o[o.length - 1].id !== o[0].id]")
    assert r[0] == n0 + 1 and r[1] == src and r[2], f'copiar saida: {r} (antes {n0}, {src})'
    its = c.js(f"return nodeMenuItems({json.dumps(k)}, -1).map(i => i[0])")
    assert 'copiar saída' in its, f'o menu da saida nao tem "copiar saída": {its}'
    c.js("abreDobra('telao', 'telas'); setStgView('fontes'); return 1")
    time.sleep(0.6)
    assert c.js("return [...document.querySelectorAll('#objlist .orow button')].some(b => b.textContent === '⧉')"), 'a lista das saidas no palco sem o ⧉ (copiar)'
    c.js("setStgView('palco'); openDrawer(''); return 1")


@v6
def t6_efeito_antigo_sai(c):
    """/v6 (2026-12-05, pedido: "o que e' antigo de efeito pode remover"): a pilha lembrada de uma fonte com efeitos de antes dos atomos
    (image.frag, presets/default) nao vira no' solto ao abrir: o efeito antigo sai; o no' que era so' efeito antigo some e a corrente fecha"""
    r = c.js("""const s = """ + SRC + """, k = s.key, b = binding(k, true); b.shaders.push({ file: 'image.frag', opacity: 1, fx: { wave: 1 } });
      const ov = { file: '@' + ensureRowId(rowOf(k)), opacity: 1, id: 'cvelho1', xy: [0, 0], n: 99 }, same = lastOverlays.filter(o => o.file === ov.file); if (same.length) ov.dup = Math.max(...same.map(o => o.dup || 1)) + 1; lastOverlays.push(ov);
      lastBindings[chKey(ov)] = { shaders: [{ file: 'presets/default/Aura.frag', opacity: 1, fx: {} }], fx: {} };
      lastBindings['default/lembrada.mp4'] = { shaders: [{ file: 'presets/default/Pulso.frag', opacity: 1 }], fx: {} };
      const n0 = lastOverlays.length; graphFix();
      return [n0 - lastOverlays.length, stackOf(k).length, (lastBindings['default/lembrada.mp4'].shaders || []).length, !!rowById('cvelho1')]""")
    assert r == [1, 0, 0, False], f'efeito antigo nao saiu (nos a menos, pilha da fonte, pilha lembrada, no velho ainda la): {r}'


@v6
def t6_leds_configuraveis(c):
    """/v6 (2026-12-05, pedido: "podemos controlar o que significa a piscada dos botoes / velocidade da piscada?"): cada estado escolhe o
    jeito do LED e as duas velocidades valem no pisca; REC ARM = cenas so' com a opcao ligada (livre por padrao)"""
    r = c.js("""const old = JSON.stringify(LEDCFG); LEDCFG.rapido = 200; LEDCFG.lento = 2000;
      const v = [ledPat('rapido', 50), ledPat('rapido', 150), ledPat('lento', 900), ledPat('lento', 1100), ledPat('aceso', 0), ledPat('apagado', 0)];
      Object.assign(LEDCFG, JSON.parse(old)); return [v, LED_ESTADOS.map(e => e[0]), Object.keys(recAuto()).length, LS.get('v6recCenas', false)]""")
    assert r[0] == [True, False, True, False, True, False], f'as velocidades do pisca nao valem: {r[0]}'
    assert {'air', 'cue', 'has', 'on', 'off', 'map'} <= set(r[1]), f'estados de LED: {r[1]}'
    assert r[2] == 0 and not r[3], f'REC ARM automatico ligado por padrao: {r}'


def _wheel_pick(c, x, y, typed):
    """abre a roda em (x, y) pelo Enter (o mouse la'), digita e clica no 1o item da lista"""
    c.mouse('mouseMoved', x, y)
    time.sleep(0.1)
    c.key('Enter')
    time.sleep(0.3)
    mid = c.js("const m = document.querySelector('.wheel .wh-mid'); return m ? m.textContent : null")
    c.send('Input.insertText', text=typed)   # (revisao geral B1-A) a lista ja' abre com o cursor no campo
    time.sleep(0.4)
    b = c.js("const b = document.querySelector('.wh-list .nm-it'); if (!b) return null; const r = b.getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]")
    assert b, 'a lista da roda nao mostrou nada pra ' + typed
    c.click(*b)
    time.sleep(0.6)
    return mid


@v6
def t6_ir_ate(c):
    """/v6 (revisao geral C1): Ctrl+F abre o IR ATE'; digitar o nome + Enter escolhe o modulo e a vista VOA ate' ele (de longe ate' perto)"""
    c.js("G6.zoomTo(0.25); return 1")
    time.sleep(0.6)
    c.key('f', 2)
    time.sleep(0.3)
    assert c.js("return !!document.querySelector('.cfind')"), 'Ctrl+F nao abriu o ir ate'
    c.send('Input.insertText', text='matiz')
    time.sleep(0.2)
    assert c.js("return document.querySelectorAll('.cfind .nm-it').length") >= 1, 'a busca nao achou o Matiz'
    c.key('Enter')
    time.sleep(1.0)
    r = c.js("""const n = G6.scene.by[mkBase(sel.key)], R = document.getElementById('gcv').getBoundingClientRect(), [sx, sy] = G6.scr(n.x + n.w / 2, n.y + n.h / 2);
      return [visName(mkBase(sel.key)), Math.round(sx - (R.left + R.width / 2)), Math.round(sy - (R.top + R.height / 2)), G6.cam.z, !!document.querySelector('.cfind')]""")
    assert r[0] == 'Matiz' and abs(r[1]) < 40 and abs(r[2]) < 40 and r[3] > 0.5 and not r[4], f'nao voou ate o Matiz: {r}'
    c.js("selectNone(); G6.fit(true); return 1")


@v6
def t6_roda_depois_do_escolhido(c):
    """/v6 (revisao geral C2): com um modulo escolhido, o atomo da roda ENTRA DEPOIS dele (no fio que sai dele, se for um so'); antes nascia solto"""
    k = c.js("const n = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)); setSel(n.key, 0, true); return n.key")
    nw = c.js(f"return G6.outWires(mkBase({json.dumps(k)})).length")
    e = c.js(f"return {FREE}")
    mid = _wheel_pick(c, *e, 'desfocar')
    r = c.js(f"""const o = rowOf(mkBase(sel.key)); return [visName(mkBase(sel.key)), o.file, '@' + rowOf(mkBase({json.dumps(k)})).id,
      G6.outWires(mkBase({json.dumps(k)})).length, G6.outWires(mkBase(sel.key)).length]""")
    assert r[0] != 'Matiz' and r[1] == r[2], f'o novo nao le o escolhido: {r}'
    if nw == 1:
        assert r[3] == 1 and r[4] == 1, f'com um fio saindo, o novo devia entrar NO fio (quem lia o Matiz le o novo): {r}'
    c.js("undo(); selectNone(); return 1")
    time.sleep(0.4)


@v6
def t6_alvo_24px(c):
    """/v6 (revisao geral C6): na abertura (~60%) a area de pegar um JACK tem >= 24 px na tela (WCAG 2.5.8; antes ~18 px a 68%)"""
    c.js("G6.zoomTo(0.58); return 1")
    time.sleep(0.6)
    r = c.js("""const n = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)), o = G6.outAt(n), [sx, sy] = G6.scr(o[0], o[1]);
      const hit = dx => { const p = G6.pick({ clientX: sx + dx, clientY: sy }); return !!(p && p.kind === 'out'); }; return [hit(11), hit(-11), hit(0)]""")
    c.js("G6.fit(true); return 1")
    assert all(r), f'o jack OUT nao pega a 11 px do centro (alvo < 24 px): {r}'


@v6
def t6_enquadrar_e_nome_longe(c):
    """/v6 (revisao geral C7, C8): G enquadra o ESCOLHIDO (de novo = volta); de longe (< 42%) o nome do modulo continua escrito (plaqueta fixa)"""
    c.js("G6.fit(true); const n = G6.scene.nodes.find(n => n.an && /Contornar/.test(n.an.file)); setSel(n.key, 0, true); return 1")
    z0 = c.js("return G6.cam.z")
    c.key('g')
    time.sleep(0.9)
    z1 = c.js("return G6.cam.z")
    assert z1 > z0 * 1.2, f'G nao enquadrou o escolhido: {z0} -> {z1}'
    c.key('g')
    time.sleep(0.9)
    assert abs(c.js("return G6.cam.z") - z0) < 0.02, 'G de novo nao voltou pra vista de antes'
    c.js("selectNone(); G6.zoomTo(0.25); return 1")
    time.sleep(0.8)
    # a plaqueta: um pixel CLARO no topo do modulo (texto branco sobre fundo escuro)
    r = c.js("""const n = G6.scene.nodes.find(n => n.an && /Contornar/.test(n.an.file)), [sx, sy] = G6.scr(n.x + n.w / 2, n.y), cv = document.getElementById('gcv'),
      R = cv.getBoundingClientRect(), d = devicePixelRatio, px = cv.getContext('2d').getImageData(Math.round((sx - R.left - 30) * d), Math.round((sy - R.top + 4) * d), Math.round(60 * d), Math.round(14 * d)).data;
      let hi = 0; for (let i = 0; i < px.length; i += 4) if (px[i] > 220 && px[i + 1] > 220 && px[i + 2] > 220) hi++; return hi""")
    c.js("G6.fit(true); return 1")
    assert r > 8, f'de longe o nome do modulo sumiu (pixels de texto: {r})'


@v6
def t6_menu_direito(c):
    """/v6 (revisao geral C9, C10): DIREITO num fio = ir a' origem / ao destino / tirar; DIREITO num knob = aprender MIDI ali mesmo"""
    p = wire_pt(c, "w.b.an && /Matiz/.test(w.b.an.file)")
    assert p, 'sem um ponto exposto do fio que chega no Matiz'
    c.click(*p, button='right')
    time.sleep(0.3)
    its = c.js("return [...document.querySelectorAll('.ctxm .nm-it b')].map(b => b.textContent)")
    assert its == ['ir à origem', 'ir ao destino', 'tirar o fio'], f'o menu do fio veio errado: {its}'
    c.js("[...document.querySelectorAll('.ctxm .nm-it')][1].click(); return 1")
    time.sleep(0.9)
    r = c.js("""const n = G6.scene.nodes.find(n => n.an && /Matiz/.test(n.an.file)), R = document.getElementById('gcv').getBoundingClientRect(), [sx, sy] = G6.scr(n.x + n.w / 2, n.y + n.h / 2);
      return [Math.round(sx - (R.left + R.width / 2)), Math.round(sy - (R.top + R.height / 2))]""")
    assert abs(r[0]) < 40 and abs(r[1]) < 40, f'"ir ao destino" nao levou a vista ate o Matiz: {r}'
    c.js("G6.fit(true); return 1")
    time.sleep(0.4)
    k = scr(c, "(() => { const n = " + NK('Contornar') + ", kn = n.ctrls.find(q => q.kind === 'knob' || q.kind === 'rot'); return [n.x + kn.x, n.y + kn.y]; })()")
    c.click(*k, button='right')
    time.sleep(0.3)
    its = c.js("return [...document.querySelectorAll('.ctxm .nm-it b')].map(b => b.textContent)")
    assert its and 'aprender MIDI' in its, f'o menu do knob nao oferece aprender MIDI: {its}'
    c.js(f"[...document.querySelectorAll('.ctxm .nm-it')][{its.index('aprender MIDI')}].click(); return 1")
    time.sleep(0.2)
    r = c.js("return [MIDI.learn, MIDI.armed]")
    c.js("setLearn(false); return 1")
    assert r[0] and r[1], f'aprender MIDI nao armou o knob: {r}'


@v6
def t6_cenas_lista(c):
    """/v6 (revisao de design, fase 2, 2026-12-04, pedido: "cenas e bancos confuso de visualizar"; 2026-12-05: os bancos sairam): UMA
    lista; CENAS numeradas pela POSICAO com o LED do aparelho (data-st = vazio/tem/no ar/PROXIMA); CLIQUE = PROXIMA (nunca no ar) e a
    PROXIMA ganha o GO na propria linha; DIREITO = o menu da cena (sem "tirar do banco"); TRANSICAO recolhida embaixo; sem fichas de
    banco nem "todas as cenas"; a barra de cima mostra a CENA inteira (1366 px)"""
    a0 = c.js("return activeScene")
    NOMES = ('cb-a', 'cb-b', 'cb-c')
    for nm in NOMES:
        if not c.js(f"return lastScenes.some(s => s.name === {json.dumps(nm)})"):
            c.js(f"scenePost('/scene-new', {{ name: {json.dumps(nm)} }}); return 1")
            time.sleep(0.8)
    for i, nm in enumerate(NOMES):
        c.js(f"scenePost('/scene-move', {{ name: {json.dumps(nm)}, to: {i} }}); return 1"); time.sleep(0.4)
    c.js("goScene('cb-a'); cueScene(''); return 1"); time.sleep(1.0)
    try:
        # a barra de cima: a cena INTEIRA, sem o nome do banco
        r = c.js("""const n = document.getElementById('cn-name'), b = document.getElementById('blk').getBoundingClientRect();
          return [!!document.getElementById('set-name'), n.textContent, n.scrollWidth <= n.clientWidth + 1, Math.round(b.right) <= innerWidth, innerWidth]""")
        assert r[:4] == [False, 'cb-a', True, True], f'a barra devia mostrar a cena inteira sem empurrar o BLACKOUT: {r}'
        c.click(*center(c, '#cn-btn')); time.sleep(0.4)
        r = c.js("""return [!!document.getElementById('bank-tabs'), !!document.getElementById('sc-lib'),
          [...document.querySelectorAll('#scenes .pad')].slice(0, 3).map(p => [p.dataset.sc, p.dataset.st, p.querySelector('.slot b').textContent, !!p.querySelector('.go')])]""")
        assert r[:2] == [False, False], f'sem fichas de banco e sem "todas as cenas": {r}'
        assert r[2] == [['cb-a', 'air', '1', False], ['cb-b', 'has', '2', False], ['cb-c', 'has', '3', False]], f'cenas numeradas pela posicao com o estado do LED: {r[2]}'
        # CLIQUE = PROXIMA (nunca no ar); a PROXIMA tem o GO na linha
        c.click(*center(c, '.pad[data-sc="cb-b"]')); time.sleep(0.8)
        r = c.js("const p = document.querySelector('.pad[data-sc=\"cb-b\"]'), g = p.querySelector('.go'); return [activeScene, lastCue, p.dataset.st, g ? Math.round(g.getBoundingClientRect().height) : 0, document.getElementById('cue-name').textContent]")
        assert r == ['cb-a', 'cb-b', 'cue', r[3], 'cb-b'] and r[3] >= 22, f'clique devia marcar a PROXIMA (com GO na linha), sem por no ar: {r}'
        c.click(*center(c, '.pad[data-sc="cb-b"] .go')); time.sleep(1.0)
        r = c.js("return [activeScene, lastCue]")
        assert r == ['cb-b', ''], f'o GO da linha devia levar a PROXIMA pro ar e ficar SEM proxima (12-06: so o BANK / um clique marca): {r}'
        c.js("cueScene(''); return 1"); time.sleep(0.4)
        # DIREITO = o menu da cena (o que era a engrenagem) — cada verbo tem uma linha do que faz
        c.js("const p = document.querySelector('.pad[data-sc=\"cb-a\"]'), r = p.getBoundingClientRect(); p.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, clientX: r.left + 50, clientY: r.top + 10 })); return 1")
        time.sleep(0.3)
        its = c.js("return [...document.querySelectorAll('.ctxm .nm-it')].map(b => [b.querySelector('b').textContent.replace(/[ ▸…]+$/, ''), !!b.querySelector('small').textContent])")
        names = [x[0] for x in its]
        assert any(n.endswith('PRÓXIMA') for n in names), f'o menu da cena devia marcar/desmarcar a PROXIMA: {names}'
        for want in ('pôr no ar agora', 'renomear', 'tecla', 'transição de entrada', 'apagar cena'):
            assert want in names, f'o menu da cena devia ter "{want}": {names}'
        assert 'tirar do banco' not in names, f'"tirar do banco" saiu com os bancos: {names}'
        assert all(x[1] for x in its), f'todo item do menu tem a linha do que faz: {its}'
        c.js(f"[...document.querySelectorAll('.ctxm .nm-it')][{names.index('tecla')}].click(); return 1"); time.sleep(0.2)
        c.send('Input.insertText', text='k'); c.key('Enter'); time.sleep(0.7)
        assert c.js("return (lastScenes.find(s => s.name === 'cb-a') || {}).key") == 'k', 'tecla pelo menu da cena nao gravou'
        # TRANSICAO (etapa 7): a de sempre + as FAMILIAS; cada familia abre so' as dela, e escolher grava na cena
        c.js("const sc = lastScenes.find(s => s.name === 'cb-a'); ctxMenu({ clientX: 300, clientY: 200 }, sceneMenuItems(sc), { t: 'cb-a' }); return 1")
        item = lambda t: c.js(f"const b = [...document.querySelectorAll('.ctxm .nm-it')].find(b => b.querySelector('b').textContent.startsWith({json.dumps(t)})); if (!b) return 0; b.click(); return 1")
        lista = lambda: c.js("return [...document.querySelectorAll('.ctxm .nm-it:not(.ctx-back) b')].map(b => b.textContent)")
        assert item('transição de entrada'), 'sem o item da transicao'
        fam = lista()
        assert fam[0].startswith('padrão (') and [x.split('  ')[0] for x in fam[1:5]] == ['Simples', 'Cortina', 'Movimento', 'Desmanchar'] and len(fam) <= 6, f'as familias, nao a lista inteira: {fam}'
        assert item('Cortina'), 'a familia abre'
        assert lista() == ['íris', 'pano', 'persiana', 'pontos', 'relógio', 'scanner', 'wipe'], f'so\' as da familia, com acento: {lista()}'
        assert item('relógio'); time.sleep(0.7)
        assert c.js("return (lastScenes.find(s => s.name === 'cb-a') || {}).transition") == 'relogio.glsl', 'a transicao escolhida no menu nao gravou'
        # TRANSICAO recolhida com o resumo
        assert ' · ' in c.js("return document.getElementById('tr-sum').textContent"), 'a transicao recolhida devia resumir grade · dura · entra com'
    finally:
        c.js("document.body.classList.remove('cn-open'); cueScene(''); return 1"); time.sleep(0.5)
        c.js(f"goScene({json.dumps(a0)}); return 1"); time.sleep(1.0)
        for nm in NOMES:
            c.js(f"scenePost('/scene-del', {{ name: {json.dumps(nm)} }}).catch(() => 0); return 1"); time.sleep(0.4)


@v6
def t6_lista_unica(c):
    """/v6 (revisao geral B1-A, B3, B5): a roda abre JA' com a lista "procurar em tudo" e o cursor no campo; a ★ fixa o item no topo
    (favoritos) e o usado entra em recentes; sem o Fundo (= Assunto invertido, oculto) e sem alterador de nome repetido"""
    c.js("libFav = []; libRec = []; LS.set('v6fav', []); LS.set('v6rec', []); return 1")
    e = c.js(f"return {FREE}")
    c.mouse('mouseMoved', *e)
    c.key('Enter')
    time.sleep(0.4)
    r = c.js("const q = document.querySelector('.wh-list input'); return [!!q, document.activeElement === q]")
    assert r == [True, True], f'a roda nao abriu com a busca em foco: {r}'
    c.js("const st = [...document.querySelectorAll('.wh-list .nm-it')].find(b => b.querySelector('.nm-t').textContent === 'Matiz').querySelector('.star'); st.click(); return 1")
    time.sleep(0.2)
    top = c.js("const g = document.querySelector('.wh-list .pgt'), b = document.querySelector('.wh-list .nm-it .nm-t'); return [g && g.textContent, b && b.textContent]")
    assert top == ['★ favoritos', 'Matiz'], f'a estrela nao pos o Matiz no topo: {top}'
    c.key('Escape')
    c.js("closeWheel(); return 1")
    names = c.js("return wheelSectors().flatMap(s => s.items().map(i => i.t))")
    assert 'Fundo' not in names and 'Assunto' in names, 'o Fundo (oculto) ainda aparece pra montar'
    ct = c.js("return ctlItems().map(c => c.name)")
    assert len(ct) == len(set(ct)), f'alterador com nome repetido: {sorted(ct)}'
    c.js("libFav = []; LS.set('v6fav', []); return 1")


@v6
def t6_entrada_simples(c):
    """/v6 (revisao geral A1-A5; 2026-12-17, desenho do Equipamento): o SOM abre com volume, kick, grave, medio e agudo + auto-ganho; o medidor
    cheio = o que o ALTERADOR recebe (depois do limiar), o claro = o que entra; as 8 faixas e o kick ficam DOBRADOS, com o valor na linha, e
    aparece UMA faixa por vez; sobreposicao e "faixas ativas" sairam da tela sem mudar o gravado"""
    import dash_server
    c.js("openDrawer('eq', 'som'); return 1")
    time.sleep(0.6)
    r = c.js("""const ve = s => document.querySelector(s).checkVisibility(); return [!document.querySelector('#eq-imagem, #channels, #knobgroups, #tp-bpm2, #ovl-cb'), document.querySelectorAll('#aud-simple .asc').length,
      document.querySelectorAll('#aud-ag button').length, !ve('#cols'), [...document.querySelectorAll('#aud-simple .asc .cn')].map(e => e.textContent), document.querySelector('#fx-res').textContent]""")
    assert r[:4] == [True, 5, 3, True] and r[5] == 'tudo ligado' and r[4] == ['volume', 'kick', 'grave', 'médio', 'agudo'], f'a entrada simples veio errada: {r}'
    c.js("""bandGate['Sub-bass'] = {m: 'ativa', th: 0.7}; renderSimple({bands: [{name: 'amp', raw_level: 0.5, final: 0.5}, {name: 'Sub-bass', raw_level: 0.8, final: 0.6},
      {name: 'Low-mid', raw_level: 0.1, final: 0.1}], kick: {decay: 0.3, final: 0.9}}); return 1""")
    r = c.js("return [ASC.grave.iIn.tgt, ASC.grave.iOut.tgt, ASC.kick.iOut.tgt, ASC.grave.th.hidden]")
    assert abs(r[0] - 0.8) < 1e-6 and abs(r[1] - 0.1) < 1e-6 and abs(r[2] - 0.9) < 1e-6 and r[3] is False, f'o medidor nao mostra o que entra x o que o alterador recebe: {r}'
    time.sleep(0.3)
    r = c.js("const b = document.querySelectorAll('#aud-simple .asc .dm i.in')[2]; b.style.transform = 'none'; const q = b.getBoundingClientRect(); return [q.width, q.height]")
    assert r[0] > 8 and r[1] > 80, f'a barra do medidor tem que ter altura (ja\' ficou sem, e ninguem via): {r}'
    c.js("delete bandGate['Sub-bass']; return 1")
    c.click(*center(c, '#eq-audio .eq-dob[data-d="faixas"] > summary'))
    time.sleep(0.4)
    VIS = "[...document.querySelectorAll('#cols .col')].filter(e => e.checkVisibility()).map(e => e.dataset.fx)"
    r = c.js(f"return [[...document.querySelectorAll('#fx-fichas button')].map(e => e.textContent), {VIS}]")
    assert len(r[0]) == 9 and 'sub' in r[0] and 'Sub-bass' not in r[0] and 'volume' in r[0] and len(r[1]) == 1, f'as fichas em portugues e uma faixa por vez: {r}'
    c.click(*center(c, '#fx-fichas [data-fx="Air"]'))
    time.sleep(0.3)
    r = c.js(f"return [{VIS}, [...document.querySelectorAll('#cols .col.sel .knob')].length, [...document.querySelectorAll('#cols .col.sel input')].map(i => +i.value)]")
    assert r[0] == ['Air'] and r[1] == 4 and r[2][1] == 20000, f'a ficha escolhe a faixa (limiar, solta, ataque, memoria e os Hz): {r}'
    T0 = dash_server._tuning
    T0.HZ_OVERLAP = 1   # gravado por uma versao de antes: mexer numa borda nao pode apagar
    try:
        time.sleep(0.5)
        c.click(*center(c, '#cols .col.sel .mute'))
        c.js("const i = document.querySelector('#cols .col.sel input'); i.dispatchEvent(new Event('focus')); i.value = 11300; i.dispatchEvent(new Event('change')); return 1")
        time.sleep(0.5)
        r = [T0.HZ_OVERLAP, T0.BANDS_ENABLED, T0.FREQ_BAND_HZ[7][0], T0.BANDS_OFF, c.js("return document.querySelector('#fx-res').textContent")]
        assert r == [1, 1, 11300, ['Air'], 'ar desligada'], f'a faixa muda e o resto fica como estava: {r}'
        c.click(*center(c, '#cols .col.sel .mute'))
        time.sleep(0.3)
    finally:
        T0.HZ_OVERLAP = 0
    c.js("openDrawer(''); return 1")
    time.sleep(0.3)


@v6
def t6_telao(c):
    """/v6 (revisao geral P1-P5; 2026-12-17, desenho do Equipamento: Saida + Telao numa pagina) "Varios paineis" dobrado com os passos 1 palco / 2 no
    sinal / 3 saidas; setas movem o painel escolhido 1 px no sinal (Shift = 10); pixel map ligado = ha' painel no sinal (um mapa gravado desligado
    fica como esta'); UM padrao de teste (por painel ou geral); a COR vale pra imagem inteira ou pra um painel, com desfazer"""
    c.js("lastScreens = []; sendScreens(true); openDrawer('eq', 'telao'); return 1")
    time.sleep(0.6)
    r = c.js("""return [document.getElementById('eq-telao').offsetParent !== null, document.getElementById('eq-audio').offsetParent === null,
      [...document.querySelectorAll('#stg-view button')].map(b => b.textContent), document.getElementById('telas-dob').open, document.getElementById('telas-res').textContent]""")
    assert r[0] and r[1] and r[2] == ['1 · palco', '2 · no sinal', '3 · saídas'] and r[3:] == [False, '1 imagem inteira'], f'a pagina Telao veio errada: {r}'
    c.click(*center(c, '#telas-dob > summary'))
    time.sleep(0.4)
    assert c.js("return document.getElementById('stg').clientWidth > 300"), 'o palco nao apareceu ao desdobrar'
    c.js("""lastScreens = [{name: 'esq', x: 0, y: 0, w: 2, h: 1, pw: 400, ph: 200, ox: 10, oy: 20}, {name: 'dir', x: 2.2, y: 0, w: 2, h: 1, pw: 400, ph: 200, ox: 410, oy: 20}];
      lastPM = {on: 1, w: 820, h: 240}; pmTouched = scrTouched = now(); sendScreens(false); scrSel = 0; setStgView('raster'); return 1""")
    time.sleep(0.3)
    c.send('Input.dispatchKeyEvent', type='keyDown', key='ArrowRight', code='ArrowRight', windowsVirtualKeyCode=39)
    c.send('Input.dispatchKeyEvent', type='keyUp', key='ArrowRight', code='ArrowRight', windowsVirtualKeyCode=39)
    c.send('Input.dispatchKeyEvent', type='keyDown', key='ArrowDown', code='ArrowDown', windowsVirtualKeyCode=40, modifiers=8)
    c.send('Input.dispatchKeyEvent', type='keyUp', key='ArrowDown', code='ArrowDown', windowsVirtualKeyCode=40, modifiers=8)
    time.sleep(0.2)
    r = c.js("return [lastScreens[0].ox, lastScreens[0].oy]")
    assert r == [11, 30], f'as setas nao moveram o bloco 1 px (Shift = 10): {r}'
    r = c.js("return [document.getElementById('telas-res').textContent, [...document.querySelectorAll('#cor-alvo option')].map(o => o.textContent)]")
    assert r[0].startswith('2 painéis') and r[1] == ['a imagem inteira', 'só esq', 'só dir'], f'a linha diz quantos paineis: {r}'
    # a cor de UM painel nao mexe na da imagem inteira; zerar vira desfazer
    r = c.js("""const s = document.getElementById('cor-alvo'); s.value = 1; s.onchange({ target: s }); CTRL['sgr:contraste'].set(0.8); CTRL['sgr:contraste'].commit();
      const a = [lastScreens[1].grade, lastGrade.fx.contraste ?? null, document.getElementById('cor-zera').textContent]; document.getElementById('cor-zera').click();
      const b = [lastScreens[1].grade || null, document.getElementById('cor-zera').textContent]; document.getElementById('cor-zera').click(); const d = lastScreens[1].grade;
      s.value = -1; s.onchange({ target: s }); return [a, b, d, !!gradeEls.contraste]""")
    assert r[0] == [{'contraste': 0.8}, None, 'zerar'] and r[1] == [None, 'desfazer'] and r[2] == {'contraste': 0.8} and r[3], f'a cor do painel: {r}'
    # um teste so': com paineis no sinal = por painel; tirar os dois do sinal desliga o mapa; sem paineis = o geral; sai do ar ao deixar a pagina
    r = c.js("tlTest(true); const a = tlOn; tlTest(false); lastScreens.forEach(t => { delete t.ox; delete t.oy; }); pmAuto(); const b = lastPM.on; tlTest(true); return [a, b, tlOn, lastGrade.test]")
    assert r == ['painel', 0, 'geral', 1], f'um padrao de teste: {r}'
    c.js("setEqTab('teclas'); return 1")
    time.sleep(2.4)
    assert c.js("return [tlOn, lastGrade.test]") == ['', 0], 'deixou a pagina: o teste sai do ar'
    r = c.js("""setEqTab('telao'); lastScreens[0].ox = 10; lastScreens[0].oy = 30; lastPM.on = 0; renderPmap(); return [document.getElementById('pm-warn').innerText, lastPM.on]""")
    assert 'não estão valendo' in r[0] and 'ligar' in r[0] and r[1] == 0, f'mapa gravado desligado: avisa e nao liga sozinho: {r}'
    r = c.js("const cv = mapPng(); return [cv.width, cv.height]")
    assert r[0] == 1600 and r[1] > 300, f'o PNG do mapa nao saiu: {r}'
    c.js("scrSel = -1; openDrawer(''); return 1")
    time.sleep(0.3)


@v6
def t6_js_python_concordam(c):
    """(revisao geral F4) o que o PAINEL (JS) e o MOTOR (Python) precisam concordar: ids estaveis, migracao de cena antiga, eixos da tela
    girada, nomes de faixa/evento/forma de LFO/presets/modos de mistura — antes ~20 pares copiados a mao sem teste"""
    import dash_data as D, dash_server as DS
    keys = ['webcam:/dev/video0', 'default/a.mp4#2', 'presets/atomos/Matiz.frag', 'ção']
    assert c.js(f"return {json.dumps(keys)}.map(stableId)") == [D.stable_id(k) for k in keys], 'stableId != dash_data.stable_id'
    old = [{'file': 'webcam:/dev/video0', 'opacity': 0.5}, {'file': 'default/a.mp4', 'off': 1}, {'file': 'default/b.png', 'blend': 'soma'}]
    js = c.js(f"const o0 = lastOverlays; lastOverlays = {json.dumps(old)}; migrateGraph(); const r = JSON.parse(JSON.stringify(lastOverlays)); lastOverlays = o0; return r")
    py = D.migrate_graph(json.loads(json.dumps(old)))
    strip = lambda L: [{k: v for k, v in o.items() if k not in ('xy', 'n', 'nome')} for o in L]
    assert strip(js) == strip(py), f'migrateGraph != migrate_graph:\n JS {js}\n PY {py}'
    t = {'x': 1, 'y': 0.5, 'w': 2, 'h': 1, 'rot': 30}
    ax = c.js(f"const a = shapeAxes({json.dumps(t)}); return [a.o || a[0], a.ex || a[1], a.ey || a[2]]")
    py = D.screen_axes(t)
    flat = lambda v: [round(float(x), 6) for p in v for x in (p if isinstance(p, (list, tuple)) else [p['x'] if isinstance(p, dict) else p])]
    jsf = [round(float(x), 6) for p in ax for x in (p if isinstance(p, list) else [p[k] for k in ('x', 'y')] if isinstance(p, dict) else [p])]
    assert jsf == flat(py), f'shapeAxes != screen_axes: {ax} x {py}'
    r = c.js("return [BAND_NAMES, SOUND_EV, LFO_SHAPES.map(x => x[0]), Object.keys(PRESET_TXT), LAYER_BLENDS.map(x => x[0]), GRP_BANDS]")
    assert r[0] == list(D.BAND_NAMES), f'faixas: {r[0]}'
    assert r[1] == list(D.SOUND_EVENTS), f'eventos do som: {r[1]}'
    assert r[2] == list(D.LFO_SHAPES), f'formas de LFO: {r[2]}'
    ps = [k / 7 + 0.01 for k in range(-20, 600)]   # a conta de cada forma, igual nos dois lados (GATILHO ao acaso incluido)
    for f in D.LFO_SHAPES:
        js = c.js(f"return {json.dumps(ps)}.map(b => lfoNow({{ f: '{f}', r: 2 }}, b))")
        assert max(abs(x - D.lfo({'f': f, 'r': 2}, b)) for x, b in zip(js, ps)) < 1e-6, f'lfoNow != dash_data.lfo: {f}'
        js = c.js(f"return {json.dumps(ps)}.map(b => lfoNow({{ f: '{f}', r: 2, hz: 0.7 }}, b))")
        assert max(abs(x - D.lfo({'f': f, 'r': 2, 'hz': 0.7}, b)) for x, b in zip(js, ps)) < 1e-6, f'em Hz, lfoNow != dash_data.lfo: {f}'
    assert set(D.MOV_PRESETS) <= set(r[3]), f'preset sem texto no painel: {set(D.MOV_PRESETS) - set(r[3])}'
    assert r[4] == list(DS.LAYER_BLENDS), f'modos de mistura: {r[4]}'
    uni = dict(zip(D.BAND_NAMES, ('subbass', 'lowmid', 'midrange', 'highmid', 'presence', 'treble_hi', 'brilho', 'air')))
    assert {g: [uni[b] for b in bs] for g, bs in r[5].items()} == {g: list(v) for g, v in D.SOUND_GROUPS.items()}, f'grupos grave/medio/agudo: {r[5]}'
    # (fase 3) INVARIANTES: os mesmos casos, a mesma resposta (dash_data._INV_CASES)
    for st, want in D._INV_CASES:
        js = c.js(f"return invariants({json.dumps(st)})")
        assert [tuple(x) for x in js] == D.invariants(st) == want, f'invariants (JS) != dash_data.invariants:\n JS {js}\n PY {D.invariants(st)}'


@v6
def t6_canvas_vazio(c):
    """/v6 (revisao geral R1): canvas VAZIO diz por onde comecar (antes: preto, sem dica; a 1a abertura do app vinha com a webcam e um video
    que nao existiam); a gaveta do Equipamento deixa o canvas a' vista (<= 640 px)"""
    c.js("lastOverlays = []; for (const k of Object.keys(lastBindings)) delete lastBindings[k]; sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); G6.dirty(); return 1")
    time.sleep(1.2)
    r = c.js("""const cv = document.getElementById('gcv'), d = devicePixelRatio, R = cv.getBoundingClientRect(), px = cv.getContext('2d').getImageData(Math.round(R.width / 2 * d - 150 * d), Math.round(R.height / 2 * d - 26 * d), Math.round(300 * d), Math.round(20 * d)).data;
      let hi = 0; for (let i = 0; i < px.length; i += 4) if (px[i] > 200 && px[i + 1] > 200 && px[i + 2] > 200) hi++; return [G6.scene.nodes.filter(n => n.an || (n.L && n.L.kind === 'src')).length, hi]""")
    assert r[0] == 0 and r[1] > 40, f'o canvas vazio nao mostrou a dica: {r}'
    c.js("openDrawer('eq', 'entrada'); return 1")
    time.sleep(0.4)
    w = c.js("return Math.round(document.getElementById('eq').getBoundingClientRect().width)")
    c.js("openDrawer(''); return 1")
    assert w <= 640, f'a gaveta do Equipamento cobre o canvas: {w} px'


@v6
def t6_hud_motor(c):
    """/v6 (revisao geral R5): o HUD do canvas mostra o MOTOR (fps de verdade da saida e os ms de trabalho por quadro), nao so' o painel"""
    c.js("renderTop({output: {fps: 41.5, fps_target: 60, ms: 21.3}}); return 1")
    r = c.js("return motorHud && [motorHud.fps, motorHud.tgt, motorHud.ms]")
    assert r == [41.5, 60, 21.3], f'o HUD nao recebeu o motor: {r}'


LIDOS = "JSON.stringify(Object.fromEntries(lastOverlays.map(o => [o.id, inputsOf(o).map(w => [w.port, w.i ?? null, w.ref])])))"
NA_TELA = "Object.fromEntries(G6.scene.nodes.map(n => [(rowOf(n.key) || {}).id, G6.scr(n.x, n.y).map(Math.round)]))"
DESVIO = """(() => { const O = [...G6.scene.nodes, ...G6.scene.ctls, ...G6.scene.evms, ...G6.scene.maos], R = document.getElementById('gcv').getBoundingClientRect();
  const a = G6.scr(Math.min(...O.map(o => o.x)), Math.min(...O.map(o => o.y))), b = G6.scr(Math.max(...O.map(o => o.x + o.w)), Math.max(...O.map(o => o.y + o.h)));
  return [(a[0] + b[0]) / 2 - (R.left + R.right) / 2, (a[1] + b[1]) / 2 - (R.top + R.bottom) / 2, Math.min(a[0] - R.left, a[1] - R.top, R.right - b[0], R.bottom - b[1])]; })()"""   # quanto o patch esta' fora do centro (px) e a folga ate' a beirada


@v6
def t6_vista_padrao_e_o_h(c):
    """/v6 (2026-12-18, pedido: "os quadros nunca aparecem centralizados (...) que o centro fosse por padrão o resultado da tecla H"): abrir, trocar de
    cena e mudar a janela = a vista do H; o que nasce fora dela recentra; mexer na vista com a mao solta"""
    def no_centro(quando):
        for _ in range(25):
            time.sleep(0.15)
            d = c.js(f"return G6.flying() ? null : {DESVIO}")
            if d and abs(d[0]) < 3 and abs(d[1]) < 3 and 0 < d[2] < 60:
                return
        raise AssertionError(f'{quando}: o patch nao esta no centro (dx, dy, folga) = {d}')
    anda = lambda: c.js("G6.zoom(1.3); G6.cam.x += 2500; G6.cam.y -= 900; return 1")
    time.sleep(0.8)
    anda()
    c.send('Page.reload')
    time.sleep(1.0)
    for _ in range(60):
        time.sleep(0.15)
        try:
            if c.js("return !!(G6 && G6.scene && G6.scene.nodes.length > 2)"):
                break
        except RuntimeError:
            pass
    no_centro('abrir')
    c.js("looseNode([G6.scene.nodes[0].x - 900, G6.scene.nodes[0].y - 700], prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }])); return 1")
    no_centro('modulo novo fora da vista')
    c.js("undo(); return 1")
    no_centro('desfazer')
    c.send('Emulation.setDeviceMetricsOverride', width=1240, height=560, deviceScaleFactor=1, mobile=False)
    try:
        no_centro('janela menor')
    finally:
        c.send('Emulation.clearDeviceMetricsOverride')
    no_centro('janela de volta')
    g = c.js("const r = document.getElementById('gcv').getBoundingClientRect(); return [r.left + r.width / 2, r.top + 30]")
    c.drag([g, (g[0] + 300, g[1] + 200)], button='right')   # andou com a mao: a vista e' dela
    time.sleep(0.3)
    v = c.js("return [G6.cam.x, G6.cam.y]")
    c.js("looseNode(G6.viewPt(0.5, 0.5), prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }])); return 1")
    time.sleep(0.8)
    assert c.js("return [G6.cam.x, G6.cam.y]") == v, 'mexi na vista e ela andou sozinha'
    c.key('h')
    no_centro('H')
    c.drag([g, (g[0] + 300, g[1] + 200)], button='right')
    c.key('h')
    no_centro('H, andar, H (antes o 2o H voltava pra vista velha)')


@v6
def t6_vista_centra_na_cena(c):
    """/v6: trocar de cena com a vista longe = a cena nova no centro; e o cabo que estava na mao cai sem mudar a cena nova"""
    import dash_server as DS
    cur, ini = c.js("return activeScene"), json.loads(c.js(f"return {LIDOS}"))
    c.js("scenePost('/scene-new', { name: 'vista x' }); return 1")
    time.sleep(1.3)
    assert c.js("return activeScene") == 'vista x', 'a cena do teste nao nasceu'

    def vai(nm):
        c.js("G6.zoom(1.4); G6.cam.x += 3000; return 1")
        DS.apply_scene(nm)
        for _ in range(40):
            time.sleep(0.15)
            if c.js(f"return activeScene === {json.dumps(nm)} && !revHold.ov && !revHold.b"):
                break
        time.sleep(0.4)
    vai(cur)
    assert json.loads(c.js(f"return {LIDOS}")) == ini, 'a cena voltou diferente'
    d = c.js(f"return {DESVIO}")
    assert abs(d[0]) < 3 and abs(d[1]) < 3, f'a cena nova nao veio pro centro: {d}'
    c.click(*scr(c, f"G6.outAt({NK('Matiz')})"))
    time.sleep(0.2)
    assert c.js("return !!cable"), 'o cabo nao ficou na mao'
    vai('vista x')
    assert not c.js("return !!cable"), 'o cabo da cena velha ficou na mao'
    vai(cur)
    assert json.loads(c.js(f"return {LIDOS}")) == ini, 'trocar de cena com o cabo na mao mudou a cena'


@v6
def t6_novo_nasce_onde_cliquei(c):
    """/v6 (2026-12-18, bug: "na hora de adicionar coisa nova"): perto da beirada de cima/esquerda (posicao negativa no mundo) o modulo nasce ONDE o
    mouse esta'; antes ia pra posicao 0 e empurrava o patch inteiro. E arrastar pra la' nao desloca os outros (a MAO ficava pra tras)"""
    c.js("G6.zoom(0.35); return 1")
    c.js("const s = G6.scene.nodes, x = Math.min(...s.map(n => n.x)), y = Math.min(...s.map(n => n.y)); G6.cam.x = x - 900; G6.cam.y = y - 800; return 1")
    time.sleep(0.2)
    x, y = c.js("const r = document.getElementById('gcv').getBoundingClientRect(); return [r.left + 130, r.top + 60]")
    w = c.js(f"return G6.world({{ clientX: {x}, clientY: {y} }})")
    assert w[0] < 0 and w[1] < 0, f'o teste precisa de um ponto negativo: {w}'
    t0 = c.js(f"return {NA_TELA}")
    _wheel_pick(c, x, y, 'lente')
    t1 = c.js(f"return {NA_TELA}")
    novo = [k for k in t1 if k not in t0]
    assert len(novo) == 1, f'devia nascer 1: {novo}'
    p = c.js(f"const n = G6.scene.nodes.find(n => rowOf(n.key).id === {json.dumps(novo[0])}); return [n.x, n.y, n.w, n.h]")
    assert p[0] <= w[0] <= p[0] + p[2] and p[1] - 12 <= w[1] <= p[1] + p[3], f'nasceu longe do mouse: {p} x {w}'
    assert all(t1[k] == t0[k] for k in t0), f'os outros andaram: {t0} -> {t1}'
    c.js("newMao([300, 1500]); return 1")
    time.sleep(0.5)
    lug = "const m = G6.scene.maos[0]; return [G6.scr(m.x, m.y).map(Math.round), G6.scr(" + SRC + ".x, " + SRC + ".y).map(Math.round)]"
    a0 = c.js(lug)
    a = scr(c, f"[{NK('Matiz')}.x + 120, {NK('Matiz')}.y + 60]")
    c.drag([a, (x + 250, y + 40)])
    time.sleep(0.6)
    assert c.js(lug) == a0, f'arrastar um modulo pra zona negativa deslocou os outros: {a0} -> {c.js(lug)}'
    # alterador solto em cima de um modulo: nasce ao lado, sem empurrar ninguem
    c.js(f"window._p0 = JSON.stringify(lastOverlays.map(o => o.xy)); newCtl({{ kind: 'lfo' }}, [{SRC}.x + 20, {SRC}.y + 20]); return 1")
    time.sleep(0.5)
    r = c.js("const k = G6.scene.ctls.filter(c => !c.mao).pop(); return [JSON.stringify(lastOverlays.map(o => o.xy)) === _p0, G6.scene.nodes.filter(n => k.x < n.x + n.w && k.x + k.w > n.x && k.y < n.y + n.h && k.y + k.h > n.y).length]")
    assert r == [True, 0], f'alterador novo: [ninguem andou, quantos ele cobre] = {r}'


@v6
def t6_efeito_solto_no_vazio(c):
    """/v6 (2026-12-18): um efeito ARRASTADO da lista e solto no VAZIO nasce ali (antes: nada acontecia, sem aviso)"""
    e = c.js(f"return {FREE}")
    c.click(*e)
    c.click(*e)
    time.sleep(0.4)
    open_sector(c)
    x, y = c.js("const r = document.querySelectorAll('.wh-list .nm-it')[0].getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]")
    n0 = c.js("return lastOverlays.length")
    c.drag([(x, y), ((x + e[0]) / 2, (y + e[1]) / 2 + 20), e])
    time.sleep(0.5)
    w = c.js(f"return G6.world({{ clientX: {e[0]}, clientY: {e[1]} }})")
    r = c.js("const o = lastOverlays.find(o => atomNode(chKey(o)) && o.file.startsWith('@-')); return [lastOverlays.length, o && o.xy]")
    assert r[0] == n0 + 1 and r[1], f'o efeito solto no vazio nao nasceu: {r}'
    assert abs(r[1][0] + 116 - w[0]) < 40 and abs(r[1][1] + 18 - w[1]) < 40, f'nasceu longe de onde soltei: {r[1]} x {w}'


@v6
def t6_out_com_cabo_ate_um_in(c):
    """/v6 (2026-12-18, bug: "uns bugs na hora de soltar a cordinha"): o cabo puxado de um OUT que JA' tem cabo, solto no IN (ou no corpo) de outro
    modulo = esse OUT entra ali e o cabo antigo fica. Antes ligava a saida do modulo de destino no lugar da nossa, e a ligacao antiga sumia"""
    c.js("const f = lastShaderList.find(f => /Lente/.test(f)), y = Math.max(...G6.scene.nodes.map(n => n.y + n.h)) + 120; window.LID = looseNode([400, y], prepItems([{ file: f }])).id; window.MID = newMix('mix', null, [1300, y], 4).id; return 1")
    time.sleep(0.7)
    c.js("window.ND = id => G6.scene.nodes.find(n => (rowOf(n.key) || {}).id === id); G6.fit(true); return 1")
    time.sleep(0.3)
    le = lambda: json.loads(c.js(f"return {LIDOS}"))
    mat, lid, mix = c.js(f"return [rowOf({NK('Matiz')}.key).id, LID, MID]")
    ini = le()
    def puxa(js, clique):
        a, b = scr(c, f"G6.outAt({NK('Matiz')})"), scr(c, js)
        if clique:
            c.click(*a); time.sleep(0.25); c.click(*b)
        else:
            c.drag([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 40), b])
        time.sleep(0.6)
    for clique in (False, True):
        for onde, js, quem, quer in (('IN', "G6.inAt(ND(LID), 'a', 0)", lid, [['a', None, '@' + mat]]), ('corpo', "[ND(LID).x + 120, ND(LID).y + 70]", lid, [['a', None, '@' + mat]]),
                                     ('jack do mixer', "(n => [n.x + n.ports.L[2][0], n.y + n.ports.L[2][1]])(ND(MID))", mix, [['L', 0, '@' + mat]])):
            puxa(js, clique)
            r = le()
            assert r[quem] == quer, f'{onde} (clique={clique}): devia ler o OUT de onde puxei: {r[quem]}'
            assert all(r[k] == ini[k] for k in ini if k != quem), f'{onde} (clique={clique}): mexeu noutra ligacao: {ini} -> {r}'
            c.js("undo(); return 1")
            time.sleep(0.5)
            assert le() == ini, f'{onde}: um Ctrl+Z devia desfazer'
        puxa(f"[{NK('Matiz')}.x + 120, {NK('Matiz')}.y + 70]", clique)   # o proprio corpo: volta
        assert le() == ini, f'solto no proprio corpo tirou o cabo (clique={clique})'


@v6
def t6_cabo_volta_pro_lugar(c):
    """/v6 (2026-12-18): o gesto cortado pelo sistema (pointercancel), o Ctrl+Z com o cabo na mao e soltar em cima do MONITOR = o cabo volta; antes saia"""
    le = lambda: json.loads(c.js(f"return {LIDOS}"))
    ini = le()
    IN = "(n => G6.inAt(n, 'L', 0))(G6.scene.nodes.find(n => (rowOf(n.key) || {}).kind === 'out'))"
    for que, js in (('IN', IN), ('OUT', f"G6.outAt({NK('Matiz')})")):
        a = scr(c, js)
        c.mouse('mouseMoved', *a)
        c.mouse('mousePressed', a[0], a[1], 'left', 1, 1)
        for k in range(1, 8):
            c.mouse('mouseMoved', a[0] + k * 9, a[1] + k * 14, 'left', 0, 1)
        c.js("document.getElementById('gcv').dispatchEvent(new PointerEvent('pointercancel', { pointerId: 1 })); return 1")
        time.sleep(0.3)
        c.mouse('mouseReleased', a[0] + 63, a[1] + 98, 'left', 1, 0)
        time.sleep(0.5)
        assert le() == ini and not c.js("return !!cable"), f'pointercancel com a ponta do {que} na mao tirou o cabo'
        c.click(*a)
        time.sleep(0.3)
        assert c.js("return !!(cable && cable.sticky)"), 'o clique nao pegou o cabo'
        n = c.js("return undoStack.length")
        c.key('z', 2)
        time.sleep(0.4)
        assert le() == ini and not c.js("return !!cable") and c.js("return undoStack.length") == n, f'Ctrl+Z com a ponta do {que} na mao devia so devolver o cabo'
    c.js("setPvw({ st: 'win' }); return 1")
    time.sleep(0.6)
    m = c.js("const r = document.getElementById('pvw').getBoundingClientRect(); return r.width > 40 ? [r.left + r.width / 2, r.top + r.height / 2] : null")
    assert m, 'sem monitor na tela'
    a = scr(c, IN)
    c.drag([a, ((a[0] + m[0]) / 2, (a[1] + m[1]) / 2), m])
    time.sleep(0.5)
    assert le() == ini and not c.js("return !!document.querySelector('.wheel')"), 'soltar em cima do monitor mexeu no cabo'
    c.js("setPvw({ st: 'off' }); return 1")


def main(filt):
    filt = [w for w in filt if '/' not in w]
    vai = [t for t in T if not filt or any(w in t.__name__ for w in filt)]
    if PARTE:
        i, n = PARTE
        vai = vai[len(vai) * (i - 1) // n:len(vai) * i // n]
    c, br, tmp, tpath = boot()
    fails = 0
    try:
        for t in vai:
            c.events.clear()
            try:
                c.mods = 0
                t(c)
                err = errors(c)
                if err:
                    raise AssertionError('erro de JS: ' + err[0])
                print(f'ok    {t.__name__[2:]:24} {t.__doc__.strip().splitlines()[0]}')
            except Exception as e:
                fails += 1
                ln = next((f.lineno for f in reversed(traceback.extract_tb(e.__traceback__)) if f.name == t.__name__), 0)
                print(f'FALHA {t.__name__[2:]:24} {t.__doc__.strip().splitlines()[0]}\n      -> linha {ln}: {e}')
    finally:
        kill_browser(br)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{len(vai) - fails} ok, {fails} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
