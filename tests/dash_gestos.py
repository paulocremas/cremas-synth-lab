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


# ---------------------------------------------------------------- rodada 1: nos e cabos (itens 1-19 da revisao)
def graph(c):
    """o GRAFO, sem ordem de chave nem campo que o servidor acrescenta: nos (id, de onde le, camadas) + atomo/entrada B/mascara"""
    return c.js("""const B = k => (lastBindings[k] || {});
      return JSON.stringify(lastOverlays.map(o => { const k = chKey(o); return [o.id, o.file, (o.layers || []).map(L => L.from + (L.off ? '-' : '')),
        (B(k).shaders || []).map(x => [x.file, (x.ins || []).join(), x.off ? 1 : 0]), ((B(k).matte || {}).items || []).map(x => [x.file, (x.ins || []).join()])]; }).sort())""")


# ---------------------------------------------------------------- /v6: os MESMOS gestos no canvas de jogo (migracao 1: arrastar + cabos)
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


# ---------------------------------------------------------------- (rodada 5, faixa 1) ajudantes destes testes: o mapa pela FILEIRA (o rótulo muda
# quando a corrente muda: o Matiz sem entrada vira outra faixa), a lista/paleta aberta e as linhas extras da lente
def _f1_rot(c, rid):   # o rótulo da caixa da fileira rid (o id da linha do OVERLAYS); com átomo: o 1o átomo dela
    return c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {{}}).id === {json.dumps(rid)}) || null")


def _f1_rid(c, f):   # o id da fileira do nó do átomo f
    return c.js(f"return rowOf({KX(f)}).id")


def _f1_pal(c, txt, enter=True):   # a lista/paleta aberta do mapa: digita (filtra) e Enter (o 1o que sobrou)
    assert c.js("return MAPAV.estado().pal"), f'a lista do mapa devia estar aberta: {c.js("return MAPAV.estado()")}'
    c.send('Input.insertText', text=txt)
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, f'"{txt}" devia achar um item na lista: {_f1_itens(c)}'
    if enter:
        tecm(c, 'Enter')
        time.sleep(0.6)


def _f1_itens(c):   # o que a lista aberta mostra (tipo · nome · tecla)
    return c.js("return [...MAPAV.sh.querySelectorAll('.pal .li')].map(e => [...e.children].map(x => x.textContent).join(' · '))")


def _f1_lista(c, r, nome, mouse=True):
    """abre a LENTE da caixa r e a lista da linha extra nome (recebe de, fonte, + entrada): pelo clique na linha ou por ↓ + Enter"""
    foca(c, r, 0, 'lente')
    x = c.js("return MAPAV.estado().xl")
    nomes = [t.split(':', 1)[1] for t in x['linhas']]
    assert nome in nomes, f'a lente de {r} devia ter a linha "{nome}": {x}'
    i = nomes.index(nome)
    if mouse:
        p = mx(c, f'.le [data-x="{i}"] [data-xl]') or mx(c, f'.le [data-x="{i}"]')
        assert p, f'a linha "{nome}" não está na lente'
        c.click(*p)
    else:
        foca(c, r, x['n0'] + i)
        assert c.js("return MAPAV.estado().xl.em") == nome, c.js("return MAPAV.estado().xl")
        tecm(c, 'Enter')
    time.sleep(0.4)
    assert c.js("return (MAPAV.estado().pal || {}).modo") == 'opcao', f'a linha "{nome}" devia abrir a lista: {c.js("return MAPAV.estado()")}'


def _f1_le(c):   # quem lê quem: [id, [[porta, i, ref]]] por fileira (o grafo de imagem, sem posição)
    return {k: v for k, v in json.loads(c.js("return JSON.stringify(lastOverlays.map(o => [o.id, inputsOf(o).map(w => [w.port, w.i ?? null, w.ref])]))"))}


def _f1_leitores(c, key_js):   # quantas entradas (de fileira ou camada) leem a chave
    return c.js(f"const k = {key_js}; return lastOverlays.reduce((n, o) => n + inputsOf(o).filter(w => nodeKeyOfRef(w.ref) === k).length, 0)")


@v6
def t6_puxar_ponta_e_ligar(c):
    """/v6: puxar a ENTRADA ligada solta a ponta (no vazio = fio tirado); da SAIDA com Shift sai um cabo NOVO que liga numa entrada.
    (rodada 5: o cabo virou a LENTE — "recebe de" do Matiz › nada = o fio sai; › a fonte = liga nela, e os outros cabos da fonte ficam)"""
    mid = _f1_rid(c, 'Matiz')
    _f1_lista(c, _f1_rot(c, mid), 'recebe de')
    _f1_pal(c, 'nada')
    assert c.js(f"return !nodeKeyOfRef(rowById({json.dumps(mid)}).file)"), '"recebe de › nada" nao tirou o fio'
    assert not c.js("return MAPAV.estado().pal"), 'a lista devia fechar depois de escolher'
    sk = c.js(f"return {SRCK}")
    n0 = _f1_leitores(c, json.dumps(sk))
    _f1_lista(c, _f1_rot(c, mid), 'recebe de', mouse=False)
    _f1_pal(c, c.js(f"return {RK(json.dumps(sk))}"))
    assert c.js(f"return nodeKeyOfRef(rowById({json.dumps(mid)}).file)") == sk, 'escolher a fonte nao ligou o Matiz nela'
    assert _f1_leitores(c, json.dumps(sk)) == n0 + 1, 'ligar o Matiz na fonte tirou outro cabo dela (o antigo fica)'


@v6
def t6_clique_pega_cabo(c):
    """/v6 (VCV): clique numa saida com cabo PEGA o ultimo cabo; clicar no vazio = tira; Esc no meio = volta.
    (rodada 5: pela ENTRADA da saída, com a lente aberta — Enter abre a lista dela; Esc fecha sem mudar nada; "tirar a entrada" tira o cabo; Ctrl+Z volta)"""
    n0 = c.js("return outRows().filter(o => (o.layers || []).length).length")
    r = c.js(f"return {RK(OUTK())}")
    foca(c, r, 0, 'lente')
    assert c.js("return MAPAV.estado().k.n") == 'entrada', f'o foco devia estar na entrada da saída: {c.js("return MAPAV.estado()")}'
    g0 = graph(c)
    tecm(c, 'Enter')
    time.sleep(0.4)
    assert c.js("return (MAPAV.estado().pal || {}).modo") == 'opcao', 'Enter na entrada devia abrir a lista dela'
    tecm(c, 'Escape')
    time.sleep(0.3)
    assert not c.js("return MAPAV.estado().pal") and graph(c) == g0, 'Esc devia fechar a lista sem mudar nada'
    tecm(c, 'Enter')
    time.sleep(0.4)
    _f1_pal(c, 'tirar a entrada')
    assert c.js("return outRows().filter(o => (o.layers || []).length).length") == n0 - 1, '"tirar a entrada" nao tirou o cabo'
    c.key('z', 2)
    time.sleep(0.6)
    assert graph(c) == g0, 'Ctrl+Z devia voltar o cabo'


@v6
def t6_out_pega_cabo(c):
    """/v6 (2026-12-06, 3a, pedido: "puxar um cabo que ja' sai de um OUT pega esse cabo; cabo novo = com Shift ou Ctrl"): ARRASTAR do OUT
    com cabo = pega a PONTA desse cabo e leva pra OUTRO OUT; Shift ou Ctrl = cabo NOVO (o antigo fica).
    (rodada 5: a SAÍDA que lia a fonte passa a ler o Matiz pelo "recebe de" dela = a ponta mudou de OUT; ligar uma entrada na fonte
    = cabo novo, os outros da fonte ficam; Esc na lista não mexe em nada; Ctrl+Z desfaz)"""
    sk = json.dumps(c.js(f"return {SRCK}"))
    mk = json.dumps(c.js(f"return {KX('Matiz')}"))
    nw = lambda: _f1_leitores(c, sk)
    nm = lambda: _f1_leitores(c, mk)
    w0, m0 = nw(), nm()
    assert w0 >= 2, 'a fonte do teste devia ja ter cabos'
    so = c.js(f"return {RK(OUTK(sk))}")
    _f1_lista(c, so, 'recebe de')
    _f1_pal(c, c.js(f"return {RX('Matiz')}"))
    assert (nw(), nm()) == (w0 - 1, m0 + 1), f'a saída devia trocar a fonte pelo Matiz: {(w0, m0)} -> {(nw(), nm())}'
    c.key('z', 2)
    time.sleep(0.6)
    assert (nw(), nm()) == (w0, m0), 'Ctrl+Z desfaz'
    g0 = graph(c)
    _f1_lista(c, c.js(f"return {RX('Contornar')}"), 'recebe de', mouse=False)
    tecm(c, 'Escape')
    time.sleep(0.3)
    assert graph(c) == g0, 'Esc na lista mexeu nos cabos'
    _f1_lista(c, c.js(f"return {RX('Matiz')}"), 'recebe de')
    _f1_pal(c, c.js(f"return {RK(sk)}"))
    assert nw() == w0 + 1, f'ligar o Matiz na fonte = cabo NOVO dela (os antigos ficam): {w0} -> {nw()}'


@v6
def t6_in_ate_o_out(c):
    """/v6 (2026-12-17, bug: "se eu arrasto um cabo de um IN para um OUT, além de não conectar ele desconecta o IN do módulo destino"): o cabo
    pego de um IN e solto num OUT = esse OUT entra NO IN de onde ele saiu, e o modulo do OUT nao ganha cabo; no mesmo OUT = nada muda.
    (rodada 5: pela lente — "recebe de" do B = o A; a entrada do mixer › o B; escolher o que já chega = nada muda; um Ctrl+Z volta)"""
    c.js("const S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), r = '@' + ensureRowId(S), x = S.xy[0], y = S.xy[1] + 900, f = lastShaderList.find(f => /Lente/.test(f));"
         "const A = looseNode([x, y], prepItems([{ file: f }]), r), B = looseNode([x + 700, y], prepItems([{ file: f }]), r), M = newMix('mix', r, [x + 1400, y]); window.IDS = [S.id, A.id, B.id, M.id]; return 1")
    time.sleep(0.8)
    S, A, B, mid = c.js("return IDS")
    le = lambda: _f1_le(c)
    for mouse in (True, False):
        ini = le()
        _f1_lista(c, _f1_rot(c, B), 'recebe de', mouse)
        _f1_pal(c, _f1_rot(c, A))
        r = le()
        assert r[B] == [['a', None, '@' + A]], f'o B devia ler o A (mouse={mouse}): {r[B]}'
        assert r[A] == ini[A], f'o A nao podia mudar de entrada: {ini[A]} -> {r[A]}'
        assert c.js(f"return stackOf(chKey(rowById({json.dumps(B)}))).length") == 1, 'o efeito do modulo sumiu na troca'
        _f1_lista(c, _f1_rot(c, B), 'recebe de', mouse)
        _f1_pal(c, 'agora')   # o MESMO (o que já chega): nada muda
        assert le() == r, 'escolher o que ja chega mudou a mesa'
        c.key('z', 2)
        time.sleep(0.6)
        assert le() == ini, f'um Ctrl+Z devia voltar tudo: {ini} -> {le()}'
        i = ini[mid][0][1]
        m = _f1_rot(c, mid)
        foca(c, m, 0, 'lente')
        assert c.js("return MAPAV.estado().k.n") == 'entrada' or c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].en.length") >= 1, 'o mixer sem a entrada no mapa'
        if mouse:
            c.click(*mx(c, '.painel.le [data-ea="de"]'))
        else:
            tecm(c, 'Enter')
        time.sleep(0.4)
        _f1_pal(c, _f1_rot(c, B))
        r = le()
        assert r[mid] == [['L', i, '@' + B]] and r[B] == ini[B], f'entrada do mixer: {ini[mid]} -> {r[mid]}; B: {r[B]}'
        c.key('z', 2)
        time.sleep(0.6)
        assert le() == ini, 'Ctrl+Z do mixer'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    assert not errors(c), errors(c)


@v6
def t6_fio_escolhe_delete(c):
    """/v6: clique no cabo ESCOLHE ele; Delete tira so' ele; clicar no vazio solta a escolha.
    (rodada 5: o fio fonte → saída sai pela ENTRADA da saída — o botão "de onde vem" › "tirar a entrada"; nenhum nó sai junto)"""
    sk = c.js(f"return {SRCK}")
    r = c.js(f"return {RK(OUTK())}")
    n0 = c.js("return lastOverlays.length")
    foca(c, r, 0, 'lente')
    c.click(*mx(c, '.painel.le [data-ea="de"]'))
    time.sleep(0.4)
    _f1_pal(c, 'tirar a entrada')
    assert c.js("return lastOverlays.length") == n0, 'tirar o fio apagou um nó'
    assert not c.js(f"return outRows().some(o => (o.layers || []).some(L => nodeKeyOfRef(L.from) === {json.dumps(sk)}))"), 'o fio fonte → saída nao saiu'


@v6
def t6_ctrl_duplica(c):
    """/v6: Ctrl+arrastar = copia SEM fios; o original fica no lugar. (rodada 5: Ctrl+D na etapa em foco do mapa)"""
    mid = _f1_rid(c, 'Matiz')
    k, f0 = c.js(f"const o = rowById({json.dumps(mid)}); return [chKey(o), o.file]")
    n0 = c.js("return lastOverlays.length")
    foca(c, _f1_rot(c, mid), 0)
    tecm(c, 'd', mods=2)
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0 + 1, 'Ctrl+D nao copiou'
    assert c.js(f"return rowById({json.dumps(mid)}).file") == f0, 'o original mudou de entrada'
    cp = c.js("return lastOverlays[lastOverlays.length - 1]")
    assert c.js("return inputsOf(lastOverlays[lastOverlays.length - 1]).filter(w => nodeKeyOfRef(w.ref)).length") == 0, f'a copia veio com fio: {cp}'
    assert c.js("return stackOf(chKey(lastOverlays[lastOverlays.length - 1]))[0].file") == c.js(f"return stackOf({json.dumps(k)})[0].file"), 'a copia sem o efeito'


def _f1_alterador(c, f='Contornar'):   # um alterador na cena (o "pulsa" no 1o knob de f) e o id dele
    c.js(f"const k = {KX(f)}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[0], 'pulsa'); syncCtls(true); mesa('b', {{ ctl: 1 }}); return 1")
    time.sleep(0.6)
    cid = c.js("const x = ctlStore().find(c => !isMaoId(c.id) && c.mod && c.mod.sinal); return x ? x.id : null")
    assert cid, 'o preset nao criou o alterador'
    return cid


def _f1_liga_l(c, r, nome, txt='ja na cena'):   # L no controle nome da caixa r e escolhe na lista (o movimento que já existe)
    ci = ci_de(c, r, nome)
    assert ci is not None, f'a caixa {r} sem o controle {nome}'
    foca(c, r, ci)
    tecm(c, 'l')
    time.sleep(0.4)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'mexe', f'L devia abrir "quem mexe aqui": {c.js("return MAPAV.estado()")}'
    if txt:
        _f1_pal(c, txt)
    return ci


@v6
def t6_cabo_de_controle(c):
    """/v6: do jack do CONTROLADOR ate' um knob = o knob passa a seguir ele (o cabo aparece).
    (rodada 5: L no controle › o alterador que já está na cena; a linha passa a dizer quem mexe nela)"""
    cid = _f1_alterador(c)
    n0 = c.js(f"return mvUses({json.dumps(cid)}).length")
    m = c.js(f"return {RX('Matiz')}")
    ci = _f1_liga_l(c, m, 'giro')
    assert c.js(f"return mvUses({json.dumps(cid)}).length") == n0 + 1, 'o knob nao ligou no alterador'
    q = c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].cs[{ci}].q")
    assert q and q != 'mao', f'a linha do giro devia mostrar que um movimento mexe nela: {q}'


@v6
def t6_cabo_clique_clique(c):
    """/v6 (2026-11-26, "arrastar os cabos no note e' muito ruim"): CLIQUE PEGA, CLIQUE SOLTA em todo cabo; direito cancela; a ponta no
    vazio tira; juntar knobs liga os juntados. (rodada 5: sem arrasto nenhum — L abre a lista, Esc desiste sem ligar, Enter liga, Del no
    controle solta o movimento, e cada controle que se liga no mesmo alterador soma um alvo dele)"""
    cid = _f1_alterador(c)
    uses = lambda: c.js(f"return mvUses({json.dumps(cid)}).length")
    n0 = uses()
    m = c.js(f"return {RX('Matiz')}")
    _f1_liga_l(c, m, 'giro', txt=None)
    tecm(c, 'Escape')
    time.sleep(0.3)
    assert uses() == n0 and not c.js("return MAPAV.estado().pal"), 'Esc na lista devia desistir sem ligar'
    _f1_liga_l(c, m, 'giro')
    assert uses() == n0 + 1, f'Enter na lista nao ligou: {uses()} (era {n0})'
    tecm(c, 'Delete')
    time.sleep(0.5)
    assert uses() == n0, 'Del no controle ligado nao soltou o movimento'
    _f1_liga_l(c, m, 'giro')
    _f1_liga_l(c, m, 'opacidade')
    assert uses() == n0 + 2, f'dois controles no mesmo alterador = dois alvos dele: {uses()} (era {n0})'


@v6
def t6_fio_recebe_modulo(c):
    """/v6 (fase 0): modulo SOLTO arrastado ate' um fio entra no MEIO dele; quem estava em cima abre espaco (nada se sobrepoe depois).
    (rodada 5: o solto mora na PRATELEIRA; com a fonte em foco, o clique nele = entra DEPOIS dela, no meio do fio fonte → saída)"""
    sk = c.js(f"return {SRCK}")
    src_id, out_key = c.js(f"return [rowOf({json.dumps(sk)}).id, {OUTK(json.dumps(sk))}]")
    lid = c.js("const ov = looseNode([160, 160], prepItems([{ file: 'presets/atomos/Matiz.frag' }])); return ov.id")
    time.sleep(0.8)
    so = c.js(f"const d = MAPAV.dados(); return d.G.soltos.find(r => (d.T.un[r].row || {{}}).id === {json.dumps(lid)}) || null")
    assert so, f'o modulo solto nao apareceu na prateleira: {c.js("return MAPAV.dados().G.soltos")}'
    foca(c, _f1_rot(c, src_id), 0)
    c.click(*mx(c, f'[data-solto="{so}"]'))
    time.sleep(0.7)
    r = c.js(f"""const o = rowById({json.dumps(lid)}), out = rowOf({json.dumps(out_key)}); return [o.file, (out.layers || []).map(L => L.from)]""")
    assert r[0] == '@' + src_id and '@' + lid in r[1], f'o modulo solto nao entrou no meio do fio fonte -> saida: {r}'
    ruim = c.js("""const sh = MAPAV.sh, cx = [...sh.querySelectorAll('.bx')], R = cx.map(e => e.getBoundingClientRect()), ruim = [];
      for (let i = 0; i < R.length; i++) for (let j = i + 1; j < R.length; j++){ const a = R[i], b = R[j];
        if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) ruim.push(cx[i].dataset.id + ' x ' + cx[j].dataset.id); } return ruim""")
    assert not ruim, f'caixas se sobrepondo depois de entrar no fio: {ruim}'


@v6
def t6_sacudir_solta(c):
    """/v6 (fase 0): SACUDIR um modulo arrastando = ele sai da corrente (quem lia ele passa a ler o que ele lia) e fica sem entrada.
    (rodada 5: o menu da etapa pelo direito › "soltar da corrente"; Ctrl+Z volta)"""
    mid, cid = _f1_rid(c, 'Matiz'), _f1_rid(c, 'Contornar')
    out_key = c.js(f"return {OUTK(KX('Matiz'))}")
    g0 = graph(c)
    c.click(*caixa(c, _f1_rot(c, mid)), 'right')
    time.sleep(0.4)
    menu_click(c, 'soltar da corrente')
    time.sleep(0.5)
    r = c.js(f"""const o = rowById({json.dumps(mid)}), out = rowOf({json.dumps(out_key)}); return [nodeKeyOfRef(o.file), (out.layers || []).map(L => L.from)]""")
    assert r[0] is None and '@' + cid in r[1], f'soltar nao tirou da corrente / a corrente nao fechou: {r}'
    c.key('z', 2)
    time.sleep(0.6)
    assert graph(c) == g0, 'Ctrl+Z devia voltar o Matiz pra corrente'


@v6
def t6_teclas_e_desfazer(c):
    """/v6 (os testes do canvas HTML portados): Delete apaga o escolhido e Ctrl+Z volta; Ctrl+D duplica sem fios (a copia fica escolhida).
    (rodada 5, as teclas do mapa: Del sozinho só solta movimento — nunca apaga; Shift+Del apaga a etapa em foco; Ctrl+Z volta; Ctrl+D
    duplica e a cópia fica escolhida; Esc fecha a lente)"""
    m = c.js(f"return {RX('Matiz')}")
    foca(c, m, 0)
    g0 = graph(c)
    tecm(c, 'Delete')
    time.sleep(0.4)
    assert graph(c) == g0, 'Del (sem Shift) apagou algo: devia só soltar o movimento do controle'
    n0 = c.js("return lastOverlays.length")
    tecm(c, 'Delete', mods=8)
    time.sleep(0.5)
    assert c.js("return lastOverlays.length") == n0 - 1, 'Shift+Del nao apagou a etapa em foco'
    c.key('z', 2)
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0 and graph(c) == g0, 'Ctrl+Z nao trouxe de volta'
    foca(c, c.js(f"return {RX('Matiz')}"), 0)
    k = c.js("return MAPAV.estado().foco.key")
    tecm(c, 'd', mods=2)
    time.sleep(0.6)
    nk = c.js("return mkBase(sel.key)")
    assert c.js("return lastOverlays.length") == n0 + 1 and nk and nk != k, f'Ctrl+D nao duplicou / a copia nao ficou escolhida: {nk}'
    assert c.js(f"return rowOf({json.dumps(nk)}).file").startswith('@-'), 'a copia veio com fio'
    foca(c, m, 0, 'lente')
    tecm(c, 'Escape')
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().painel") is None, 'Esc nao fechou a lente'


@v6
def t6_desempenho(c):
    """/v6: o quadro com a cena fixa fica leve. (rodada 5, vira conferência: o MAPA — o quadro dele, medido em volta do MAPAV.frame, e os
    quadros do navegador por segundo)"""
    st = c.js("""const f0 = MAPAV.frame, ms = []; MAPAV.frame = t => { const a = performance.now(); try { return f0(t); } finally { ms.push(performance.now() - a); } };
      try { let n = 0; const t0 = performance.now(); await new Promise(ok => { const f = () => { n++; if (performance.now() - t0 < 1500) requestAnimationFrame(f); else ok(); }; requestAnimationFrame(f); });
        const dt = performance.now() - t0; ms.sort((a, b) => a - b); return { fps: n * 1000 / dt, ms: ms.reduce((a, b) => a + b, 0) / Math.max(1, ms.length), p90: ms[Math.floor(ms.length * 0.9)] || 0, n: ms.length };
      } finally { MAPAV.frame = f0; }""")
    print('      desempenho:', json.dumps(st))
    assert st['n'] > 0, 'o laço não chamou o quadro do mapa'
    assert st['fps'] > 30 and st['ms'] < 16, f'quadro pesado: {st}'


@v6
def t6_uma_fonte_um_arquivo(c):
    """/v6 (2026-12-16, pedido: "no source da' pra selecionar mais de um video, nao quero isso: sempre um unico video"): a fonte tem UMA tecla
    (trocar a fonte), sem bandeja nem ▶▶; trocar SUBSTITUI (nada fica guardado na camada) e a corrente que le ela fica; uma cena de antes,
    com bandeja, abre so' com a fonte que toca. (rodada 5: a tecla = a linha "fonte" da lente, que abre a lista das fontes)"""
    sk = c.js(f"return {SRCK}")
    sid = c.js(f"return ensureRowId(rowOf({json.dumps(sk)}))")
    its = c.js("return srcItems().map(x => x[0])")
    other = next((f for f in its if f != sk and not f.startswith('webcam:')), None) or next((f for f in its if f != sk), None)
    assert other, f'o teste precisa de outra fonte na lista: {its}'
    c.js(f"const o = rowById({json.dumps(sid)}); o.tray = [o.file, {json.dumps(other)}]; sendOverlays(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    r = _f1_rot(c, sid)
    foca(c, r, 0, 'lente')
    linhas = c.js("return MAPAV.estado().xl.linhas")
    assert linhas == ['lista:fonte'], f"a fonte devia ter so' a linha de trocar (sem bandeja nem ▶▶): {linhas}"
    h_, w_ = c.js("const b = MAPAV.sh.querySelector('.le [data-x=\"0\"]').getBoundingClientRect(); return [b.height, b.width]")
    assert h_ >= 24 and w_ >= 120, f"a linha de trocar e' pequena demais pro touchpad: {w_}x{h_}"
    readers = _f1_leitores(c, f"chKey(rowById({json.dumps(sid)}))")
    c.click(*mx(c, '.le [data-x="0"] [data-xl]') or mx(c, '.le [data-x="0"]'))
    time.sleep(0.4)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'fonte', f'a linha devia abrir a lista das fontes: {c.js("return MAPAV.estado()")}'
    _f1_pal(c, other)
    assert c.js(f"return rowById({json.dumps(sid)}).file") == other, 'trocar a fonte nao trocou o arquivo'
    assert _f1_leitores(c, f"chKey(rowById({json.dumps(sid)}))") == readers, 'trocar a fonte mexeu na corrente'


@v6
def t6_mais_fontes_no_mixer(c):
    """/v6 (12-17, pedido: "uma fonte e' um arquivo so'; se eu quiser mais fontes, ligo uma por uma num mixer"): a escolhida entra num jack
    livre do mixer (1 Ctrl+Z desfaz); o mixer NAO TEM LIMITE de entradas (12-25, pedido); a SAIDA segue com UMA entrada. (rodada 5: Ctrl+K › "mixer" e
    "fonte nova"; a lente do mixer › "+ entrada" › a fonte)"""
    m0 = c.js("return lastOverlays.filter(o => o.kind === 'mix').map(o => o.id)")
    tecm(c, 'k', mods=2)
    time.sleep(0.4)
    _f1_pal(c, 'novo mixer')
    mid = c.js(f"const o = lastOverlays.find(o => o.kind === 'mix' && !{json.dumps(m0)}.includes(o.id)); return o ? o.id : null")
    assert mid and c.js(f"return rowById({json.dumps(mid)}).jacks"), 'Ctrl+K › mixer nao criou o mixer'
    assert _f1_itens(c), 'o mixer novo devia abrir ja a lista do que entra nele'
    tecm(c, 'Escape'); time.sleep(0.3)
    nl = lambda: c.js(f"return (rowById({json.dumps(mid)}).layers || []).map(L => [L.slot, (rowOf(nodeKeyOfRef(L.from)) || {{}}).kind || (isTapKey((rowOf(nodeKeyOfRef(L.from)) || {{}}).file) ? 'no' : 'fonte')])")
    n0 = c.js("return lastOverlays.length")
    s0 = c.js("return lastOverlays.filter(o => !o.kind && !isTapKey(o.file)).map(o => o.id)")
    nome = c.js("return srcItems()[0][2]")
    tecm(c, 'k', mods=2)
    time.sleep(0.4)
    _f1_pal(c, 'fonte nova ' + nome)
    nid = c.js(f"const o = lastOverlays.find(o => !o.kind && !isTapKey(o.file) && !{json.dumps(s0)}.includes(o.id)); return o ? o.id : null")
    assert nid and c.js("return lastOverlays.length") == n0 + 1, 'Ctrl+K › fonte nova nao criou a fonte'
    _f1_lista(c, _f1_rot(c, mid), '+ entrada')
    _f1_pal(c, _f1_rot(c, nid))
    assert nl() == [[0, 'fonte']], f'a fonte nao entrou no 1o jack livre do mixer: {nl()}'
    c.key('z', 2)
    time.sleep(0.6)
    assert nl() == [] and c.js("return lastOverlays.length") == n0 + 1, 'um Ctrl+Z devia desfazer a entrada (a fonte fica)'
    for k in (1, 2):
        _f1_lista(c, _f1_rot(c, mid), '+ entrada', mouse=k == 1)
        _f1_pal(c, _f1_rot(c, nid if k == 1 else s0[0]))
        assert len(nl()) == k and all(q[1] == 'fonte' for q in nl()), f'a fonte nao entrou no jack livre: {nl()}'
    # SEM LIMITE: 38 etapas entram pelo mesmo caminho do menu "entrar no mix" (40 no total) e o servidor guarda todas, na ordem
    c.js(f"""const r = '@' + {json.dumps(nid)}, f = lastShaderList.find(f => /atomos\\/Matiz/.test(f));
      for (let i = 0; i < 38; i++){{ const n = newNode(r, [40, 9000 + i * 300], newModule(f)); entraNoMix(chKey(n), 0, rowById({json.dumps(mid)})); }} MAPAV.refaz(true); return 1""")
    time.sleep(1.5)
    assert sorted(q[0] for q in nl()) == list(range(40)), f'o mixer devia ter 40 entradas, uma por lugar: {nl()}'
    srv = next(len(o['layers']) for o in __import__('dash_server')._state['overlays'] if o.get('id') == mid)
    assert srv == 40, f'o servidor cortou as entradas do mixer: {srv}'
    foca(c, _f1_rot(c, mid), 0, 'lente')
    _f1_lista(c, _f1_rot(c, mid), '+ entrada')
    assert c.js("return MAPAV.estado().pal"), 'com 40 entradas o "+ entrada" devia continuar abrindo a lista'
    tecm(c, 'Escape')
    time.sleep(0.3)
    o = c.js(f"return {RK('chKey(outRows()[0])')}")
    _f1_lista(c, o, 'recebe de')
    _f1_pal(c, _f1_rot(c, mid))
    assert c.js("return Math.max(...outRows().map(o => (o.layers || []).length))") == 1, 'a saida devia seguir com UMA entrada'


@v6
def t6_cruzar_em_varias_etapas(c):
    """/v6 (2026-12-25, pedido: "multiplos mixers em diferentes etapas, por exemplo para cruzar duas imagens cruas"): "cruzar com outra imagem" põe um
    mixer DEPOIS da etapa (quem lia ela lê o mixer; ela fica na frente, na 1a entrada) e abre a lista; a lista traz fonte nova e não repete quem já
    entra; um 2o mixer mais adiante lê o que veio do 1o; o mapa desenha os dois sem nada em cima de nada; 2 Ctrl+Z desfazem cada um"""
    import dash_server
    T_ = "JSON.stringify(lastOverlays.map(o => [o.id, o.kind || '', o.kind ? (o.layers || []).map(L => [L.from, L.slot]) : isTapKey(o.file) ? o.file : '-']))"
    le = lambda: json.loads(c.js(f"return {T_}"))
    mixes = lambda: c.js("return lastOverlays.filter(o => o.kind === 'mix').map(o => o.id)")
    c.js("""for (const m of lastOverlays.filter(o => o.kind === 'mix')) if (!lastOverlays.some(x => x.file === '@' + m.id || (x.layers || []).some(L => L.from === '@' + m.id))) lastOverlays = lastOverlays.filter(x => x !== m);
      const f = lastShaderList.find(f => /Matiz/.test(f)), o = newBox(srcItems()[1][0], [40, 5000]), s = lastOverlays[lastOverlays.length - 1]; window.SID = ensureRowId(s);
      window.EID = newNode('@' + SID, [700, 5000], newModule(f)).id; newMix('out', '@' + EID, [1400, 5000]); MAPAV.refaz(true); return 1""")
    time.sleep(0.8)
    sid, eid = c.js("return [SID, EID]")
    ini, m0 = le(), mixes()
    # 1) duas imagens CRUAS: pelo direito na fonte, e a 2a é uma fonte nova
    r = _f1_rot(c, sid)
    c.js(f"menuOf({json.dumps(c.js(f'return chKey(rowById({json.dumps(sid)}))'))}, -1); const b = [...document.querySelectorAll('.nmenu .nm-it')].find(x => x.textContent.startsWith('cruzar com outra imagem')); b.click(); return 1")
    time.sleep(0.6)
    m1 = [m for m in mixes() if m not in m0]
    assert len(m1) == 1, f'"cruzar" devia criar 1 mixer: {m1}'
    m1 = m1[0]
    its = _f1_itens(c)
    assert any('fonte nova' in i for i in its) and not any(i.startswith('recebe de') and (' ' + _f1_rot(c, sid) + ' ') in i for i in its), f'a lista devia trazer fonte nova e não a que já entra: {its[:8]}'
    _f1_pal(c, 'fonte nova')
    d = {x[0]: x for x in le()}
    assert len(d[m1][2]) == 2 and d[m1][2][-1] == ['@' + sid, 0] and d[m1][2][0][1] == 1, f'o mixer devia ter as 2 fontes, a da etapa na frente: {d[m1]}'
    assert d[eid][2] == '@' + m1, f'o efeito que lia a fonte devia ler o mixer: {d[eid]}'
    # 2) outro mixer, mais adiante: depois do efeito, com a fonte crua de novo
    foca(c, _f1_rot(c, eid))
    tecm(c, 'k', mods=2); time.sleep(0.4)
    _f1_pal(c, 'cruzar com outra')
    _f1_pal(c, 'recebe de ' + _f1_rot(c, sid))
    m2 = [m for m in mixes() if m not in m0 + [m1]][0]
    d = {x[0]: x for x in le()}
    assert d[m2][2] == [['@' + sid, 1], ['@' + eid, 0]], f'o 2o mixer devia cruzar o efeito com a fonte crua: {d[m2]}'
    assert any(x[1] == 'out' and x[2] and x[2][0][0] == '@' + m2 for x in d.values()), 'a saída que lia o efeito devia ler o 2o mixer'
    srv = {o['id']: o for o in dash_server._state['overlays'] if o.get('kind') == 'mix'}
    assert len(srv[m1]['layers']) == 2 and len(srv[m2]['layers']) == 2, f'o servidor não guardou os 2 mixers: {srv}'
    col = lambda i: c.js(f"return MAPAV.dados().L.caixas[{json.dumps(_f1_rot(c, i))}].x")
    assert col(sid) < col(m1) < col(eid) < col(m2), 'no mapa as etapas deviam andar da esquerda pra direita'
    ruim = c.js("return " + _F3_CONFERE)
    assert not ruim, ruim[:8]
    if os.environ.get('GESTOS_FOTO'):
        open(os.environ['GESTOS_FOTO'], 'wb').write(__import__('base64').b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    for _ in range(4):
        c.js("undo(); return 1"); time.sleep(0.4)
    assert le() == ini, f'4 Ctrl+Z (2 por mixer) deviam voltar tudo: {ini} -> {le()}'


@v6
def t6_ligar_na_caixa(c):
    """/v6 (2026-12-25, pedido: "não consigo selecionar fontes para o mixer… quero adicionar mix logo depois das fontes… na saída está difícil colocar a
    fonte que eu desejo"): tudo na própria caixa, sem a lente. O + da borda: clique = a lista (mixer novo aqui em 1º), arrastar = o fio até a caixa;
    "+ entrada" no mixer; "← …" na saída; o nome da entrada abre a lista dela. Fonte não recebe; Esc desiste; 1 Ctrl+Z por ligação"""
    le = lambda i: json.loads(c.js(f"const o = rowById({json.dumps(i)}); return JSON.stringify(o.kind ? (o.layers || []).map(L => L.from) : [o.file])"))
    rot = lambda i: _f1_rot(c, i)
    pal = lambda: c.js("return !!MAPAV.sh.querySelector('.pal')")
    def clica(sel):
        p = mx(c, sel); assert p, f'nao achei {sel}'
        c.click(*p); time.sleep(0.5)
    def puxa(a, b, **k):   # o + da caixa a até o meio da caixa b (os dois à vista: zoom menor)
        p, q = mx(c, f'[data-jk="{rot(a)}"]'), c.js(f"const b = MAPAV.sh.querySelector('.bx[data-id=\"{rot(b)}\"] .th').getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")
        c.drag([p, [p[0] + 14, p[1] + 5], [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2], q, q], **k); time.sleep(0.6)
    sid, out = c.js(f"return [ensureRowId(rowOf({SRCK})), rowOf({OUTK()}).id]")
    aid, mid_ = c.js(f"return [rowOf({KX('Contornar')}).id, rowOf({KX('Matiz')}).id]")
    m0 = c.js("return lastOverlays.filter(o => o.kind === 'mix').map(o => o.id)")   # (a cena fixa já tem um)
    # 1) MIXER LOGO DEPOIS DA FONTE: o + da fonte › o 1º item; a lista do que entra abre sozinha; a fonte segue na frente e os efeitos leem o mixer
    clica(f'[data-jk="{rot(sid)}"]')
    its = _f1_itens(c)
    assert its and 'mixer aqui' in its[0], f'o + da fonte devia abrir a lista com o mixer em 1º: {its[:4]}'
    assert any('vai pra saída' in i for i in its) and any('entra no efeito' in i for i in its), f'a lista devia ter as saídas e os efeitos: {its}'
    tecm(c, 'Enter'); time.sleep(0.6)
    m1 = c.js(f"const m = lastOverlays.filter(o => o.kind === 'mix' && !{json.dumps(m0)}.includes(o.id)); return m.length === 1 ? m[0].id : null")
    assert m1 and pal() and le(m1) == ['@' + sid] and le(aid) == ['@' + m1], f'o mixer devia nascer entre a fonte e o efeito: {m1}'
    _f1_pal(c, 'fonte nova')
    assert len(le(m1)) == 2 and le(m1)[1] == '@' + sid, f'a fonte nova devia entrar atras: {le(m1)}'
    # 2) "+ entrada" na caixa do mixer, e o nome de uma entrada abre a lista dela
    clica(f'.bx[data-id="{rot(m1)}"] [data-abre]')
    assert pal() and c.js("return MAPAV.estado().painel") != 'lente', 'o "+ entrada" devia abrir a lista sem a lente'
    _f1_pal(c, 'fonte nova')
    assert len(le(m1)) == 3, f'devia ter 3 entradas: {le(m1)}'
    clica(f'.bx[data-id="{rot(m1)}"] [data-en]')
    assert any('tirar esta entrada' in i for i in _f1_itens(c)), 'o nome da entrada devia abrir a lista dela'
    _f1_pal(c, 'tirar esta entrada')
    assert len(le(m1)) == 2, 'a entrada devia sair'
    # 3) a SAÍDA: o botão diz quem está ligado e troca; também por uma fonte nova
    b = f'.bx[data-id="{rot(out)}"] [data-abre]'
    txt = lambda: c.js(f"return MAPAV.sh.querySelector({json.dumps(b)}).textContent")
    assert txt().startswith('← ' + rot(le(out)[0][1:]) + ' '), f'a saída devia dizer quem chega: {txt()}'
    clica(b); _f1_pal(c, 'recebe de ' + rot(aid) + ' ')
    assert le(out) == ['@' + aid] and txt().startswith('← ' + rot(aid) + ' '), f'a saída devia ler o Contornar: {le(out)} {txt()}'
    clica(b); _f1_pal(c, 'fonte nova')
    assert le(out)[0][1:] not in (aid, sid, m1) and len(le(out)) == 1, f'a saída devia ler a fonte nova: {le(out)}'
    # 4) ARRASTAR o +: na saída troca, no mixer soma, no efeito troca; na fonte não liga; Esc desiste; Ctrl+Z desfaz
    try:
        c.send('Emulation.setDeviceMetricsOverride', width=1366, height=1500, deviceScaleFactor=1, mobile=False); time.sleep(0.4)   # (as duas pontas à vista)
        c.js("MAPAV.sh.querySelector('.rola').scrollTo(0, 0); return 1")
        for _ in range(6):
            c.js("const r = MAPAV.sh.querySelector('.rola').getBoundingClientRect(); MAPAV.sh.querySelector('.mapa').dispatchEvent(new WheelEvent('wheel', {deltaY: 60, ctrlKey: true, bubbles: true, cancelable: true, composed: true, clientX: r.x, clientY: r.y})); return 1")
        time.sleep(0.3)
        antes = le(out)
        puxa(mid_, out)
        assert le(out) == ['@' + mid_], f'arrastar até a saída devia trocar: {le(out)}'
        c.key('z', 2); time.sleep(0.6)
        assert le(out) == antes, f'1 Ctrl+Z devia voltar a saída: {le(out)}'
        n = le(m1)
        if os.environ.get('GESTOS_FOTO'):
            puxa(aid, m1, check=lambda i: open(os.environ['GESTOS_FOTO'], 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data'])))
        else:
            puxa(aid, m1)
        assert set(le(m1)) == set(n) | {'@' + aid} and len(le(m1)) == 3, f'arrastar até o mixer devia somar: {le(m1)}'
        puxa(sid, mid_)
        assert le(mid_) == ['@' + sid], f'arrastar até o efeito devia trocar o que chega nele: {le(mid_)}'
        g0 = graph(c)
        puxa(mid_, sid)
        assert graph(c) == g0, 'uma fonte não recebe imagem'
        # Esc no meio do arrasto: nada liga
        p = mx(c, f'[data-jk="{rot(aid)}"]')
        c.drag([p, [p[0] + 14, p[1] + 5], [p[0] + 60, p[1] + 60]], cancel=True); time.sleep(0.4)
        assert graph(c) == g0, 'Esc devia desistir do fio'
        assert not c.js("return !!MAPAV.sh.querySelector('.puxa, .cai')") and not pal(), 'sobrou fio, caixa acesa ou lista aberta'
        ruim = c.js("return " + _F3_CONFERE)
        assert not ruim, ruim[:8]
    finally:
        c.send('Emulation.clearDeviceMetricsOverride')


def _f1_bloco(c, chave):   # o bloco do Q pela chave (c:<id> alterador · ev:<evento>), com a lente dele aberta
    assert c.js(f"return MAPAV.abreBloco({json.dumps(chave)})"), f'o Q nao tem o bloco {chave}: {c.js("return MAPAV.estado().blocos")}'
    time.sleep(0.4)
    return c.js("return MAPAV.estado().ql")


@v6
def t6_evento_cabo(c):
    """/v6 (fase 3): o evento liga/desliga a etapa a cada kick; o alterador dispara num evento (o knob que ele move tambem); num seletor =
    a proxima opcao; tirar a ligacao nao apaga o modulo; Esc cancela. (rodada 5: o RELÓGIO E SOM saiu — L na etapa/no controle lista os
    eventos ("kick → Matiz liga e desliga"); o "quando" do alterador mora na lente do bloco dele no Q; Del na linha do evento no Q tira)"""
    cid = _f1_alterador(c)
    k = c.js(f"return {KX('Contornar')}")
    mk = c.js(f"return {KX('Matiz')}")
    m = c.js(f"return {RX('Matiz')}")
    g0 = graph(c)
    _f1_liga_l(c, m, 'opacidade', txt=None)
    tecm(c, 'Escape')
    time.sleep(0.3)
    assert graph(c) == g0, 'Esc na lista de L mudou a mesa'
    _f1_liga_l(c, m, 'opacidade', txt='kick liga e desliga')
    assert c.js(f"return (stackOf({json.dumps(mk)})[0].acao || {{}}).alterna") == 'kick', 'o LIGA nao ficou ligado no kick'
    ql = _f1_bloco(c, 'c:' + cid)
    assert c.js(f"return modeOf(ctlStore().find(c => c.id === {json.dumps(cid)}).mod.sinal)") == 'disparo', 'o "pulsa" devia nascer disparando'
    linhas = [t.split(':', 1)[1] for t in ql['linhas']]
    assert 'quando' in linhas, f'a lente do alterador (disparo) sem o "quando": {ql}'
    c.click(*mx(c, f'.ql [data-q="{linhas.index("quando")}"] [data-ql]') or mx(c, f'.ql [data-q="{linhas.index("quando")}"]'))
    time.sleep(0.4)
    _f1_pal(c, 'batida')
    r = c.js(f"const s = ctlStore().find(c => c.id === {json.dumps(cid)}).mod.sinal, m = stackOf({json.dumps(k)})[0].mod[knobsOf(stackOf({json.dumps(k)})[0].file)[0]]; return [s.modo, s.ev.src, m.ev && m.ev.src]")
    assert r == ['disparo', 'batida', 'batida'], f'o alterador (e o knob dele) nao passou a disparar na batida: {r}'
    tecm(c, 'Escape')
    time.sleep(0.3)
    op = c.js("""const d = MAPAV.dados(); for (const [r, n] of Object.entries(d.G.nos)) { const i = (n.cs || []).findIndex(k => k.os && k._o.evLiga); if (i >= 0) return [r, i, d.T.un[r].key, n.cs[i]._o.kn]; } return null""")
    if op:   # (a cena fixa pode nao ter seletor)
        foca(c, op[0], op[1])
        tecm(c, 'l')
        time.sleep(0.4)
        _f1_pal(c, 'compasso proxima opcao')
        assert c.js(f"return (stackOf({json.dumps(op[2])})[0].acao || {{}})['opcao:' + {json.dumps(op[3])}]") == 'compasso', 'o seletor nao ficou ligado no compasso'
    ql = _f1_bloco(c, 'ev:kick')
    assert ql and ql['n'] >= 1, f'o Q devia mostrar o kick ligado no Matiz: {ql}'
    tecm(c, 'Delete')
    time.sleep(0.5)
    assert not c.js(f"return (stackOf({json.dumps(mk)})[0].acao || {{}}).alterna"), 'Del na linha do evento no Q nao tirou a ligacao'
    assert c.js(f"return rowOf({json.dumps(mk)}) !== null"), 'tirar a ligacao apagou o modulo'


@v6
def t6_evento_sem_modulo(c):
    """(fase 5, stress: a _pele_unica falhava depois do _evento_cabo) evento sem módulo de origem — de SEÇÃO/pad — e o dash SEGUE VIVO.
    (rodada 5: o mapa segue desenhando e o Q mostra o bloco do evento de seção)"""
    c.js(f"const k = {KX('Matiz')}; stackOf(k)[0].acao = {{ alterna: 'secao:drop' }}; sendBindings(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.8)
    n0 = c.js("""const f0 = MAPAV.frame; let n = 0; MAPAV.frame = t => { n++; return f0(t); };
      return new Promise(ok => setTimeout(() => { MAPAV.frame = f0; ok(n); }, 600))""")
    assert n0 > 0, 'o laço do mapa parou de desenhar com um evento sem módulo de origem'
    assert 'ev:secao:drop' in c.js("return MAPAV.estado().blocos"), f'o evento de seção nem apareceu no Q: {c.js("return MAPAV.estado().blocos")}'
    c.js(f"const k = {KX('Matiz')}; delete stackOf(k)[0].acao; sendBindings(true); cvSig = ''; renderBoxes(); return 1")


@v6
def t6_pele_unica(c):
    """/v6 (fase 4): BLACKOUT sob TAMPA (1o clique levanta, o 2o aperta; ligado, 1 clique desliga); segurar Esc e soltar antes de 2 s NAO
    fecha (o anel some); o visual tem um tema so' (o botao saiu). (rodada 5: a cor dos cabos por tipo saiu com o canvas: no mapa o fio é um só)"""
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
    assert c.js("return !document.getElementById('tema-btn')"), 'o botao de tema continua na tela'   # (repaginada: saiu do arquivo)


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
    """/v6: cabo NOVO solto no VAZIO abre o menu (o no' nasce ali, ja' ligado). (rodada 5: Enter na fonte em foco abre "ligar depois de";
    o efeito escolhido nasce ligado nela, no meio do fio que sai dela)"""
    sk = c.js(f"return {SRCK}")
    foca(c, c.js(f"return {RK(json.dumps(sk))}"), 0)
    n0 = c.js("return lastOverlays.length")
    ids0 = c.js("return lastOverlays.map(o => o.id)")
    tecm(c, 'Enter')
    time.sleep(0.4)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', f'Enter na fonte devia abrir "ligar depois de": {c.js("return MAPAV.estado()")}'
    _f1_pal(c, 'Lente')
    r = c.js(f"const o = lastOverlays.find(o => !{json.dumps(ids0)}.includes(o.id)); return o ? [lastOverlays.length, nodeKeyOfRef(o.file), stackOf(chKey(o)).map(x => x.file)] : [lastOverlays.length]")
    assert r[0] == n0 + 1 and len(r) == 3, f'escolher na lista nao criou o no: {r}'
    assert r[1] == sk, f'o no novo nao veio ligado na fonte: {r}'
    assert r[2] and 'Lente' in r[2][0], f'o no novo sem o efeito escolhido: {r}'


def _f1_bar(c, r, ci):   # a BARRA da linha ci da caixa r, com a lente dela aberta: [x0, y, largura]
    foca(c, r, ci, 'lente')
    p = c.js(f"const e = MAPAV.sh.querySelector('.painel.le [data-k=\"{r}|{ci}\"] .bar'); if (!e) return null; e.scrollIntoView({{block: 'nearest'}});"
             " const b = e.getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
    assert p, f'a linha {r}|{ci} sem barra'
    return p


@v6
def t6_knob_gira(c):
    """/v6: knob = arrasto (o valor vai junto) e grava no átomo. (rodada 5: o knob é a BARRA da linha na lente — arrastar leva o valor pro
    lugar do ponteiro; o "2 cliques = padrão" do canvas não tem par no mapa: PENDENTE)"""
    m = c.js(f"return {RX('Matiz')}")
    ci = ci_de(c, m, 'giro')
    k, n = c.js(f"const k = {KX('Matiz')}; return [k, 'giro']")
    x0, y, w = _f1_bar(c, m, ci)
    c.drag([(x0 + w * 0.2, y), (x0 + w * 0.45, y), (x0 + w * 0.7, y)])
    time.sleep(0.4)
    v1 = c.js(f"return knobV({json.dumps(k)}, stackOf({json.dumps(k)})[0], {json.dumps(n)})")
    assert abs(v1 - 0.7) < 0.03, f'arrastar a barra até 70% nao levou o giro a 0,7: {v1}'
    assert c.js(f"const k = {json.dumps(k)}, s = stackOf(k)[0]; return fxVal(k, s, {json.dumps(n)})") == round(v1, 3), 'nao gravou no atomo'
    assert c.js("return MAPAV.estado().foco") == {'id': m, 'ci': ci, 'key': k, 'j': 0}, 'arrastar a barra devia por o foco nela'


def _f1_preset(c, f, n, preset):   # um movimento (preset) no controle n do átomo f, com o alterador na cena; devolve o id dele
    c.js(f"const k = {KX(f)}; applyPreset(k, 0, {json.dumps(n)}, {json.dumps(preset)}); syncCtls(true); mesa('b', {{ ctl: 1 }}); return 1")
    time.sleep(0.6)
    return c.js(f"const k = {KX(f)}; return ((stackOf(k)[0].mod || {{}})[{json.dumps(n)}] || {{}}).id || null")


@v6
def t6_knob_jack(c):
    """/v6: o KNOB e' o JACK do cabo de controle: ligado, pega o cabo — noutro knob a ligacao muda de knob, no vazio sai.
    (rodada 5: L no outro controle › o movimento que já está na cena liga ele; Del no 1o solta — a ligação mudou de controle, o mesmo id)"""
    k, n = c.js(f"const k = {KX('Matiz')}; return [k, 'giro']")
    mid = _f1_preset(c, 'Matiz', n, 'respira')
    assert mid, 'o preset nao ligou o movimento no giro'
    m = c.js(f"return {RX('Matiz')}")
    ci = ci_de(c, m, 'giro')
    assert c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].cs[{ci}].q") != 'mao', 'o controle ligado devia mostrar quem mexe nele'
    k2 = c.js(f"return {KX('Contornar')}")
    n2 = c.js(f"return knobsOf(stackOf({json.dumps(k2)})[0].file)[0]")
    _f1_liga_l(c, c.js(f"return {RX('Contornar')}"), c.js(f"return knobLabel({json.dumps(n2)})"))
    foca(c, m, ci)
    tecm(c, 'Delete')
    time.sleep(0.5)
    r = c.js(f"return [!!(stackOf({json.dumps(k)})[0].mod || {{}})[{json.dumps(n)}], ((stackOf({json.dumps(k2)})[0].mod || {{}})[{json.dumps(n2)}] || {{}}).id]")
    assert not r[0] and r[1] == mid, f'a ligacao nao mudou de controle: {r} (id {mid})'
    foca(c, c.js(f"return {RX('Contornar')}"), ci_de(c, c.js(f"return {RX('Contornar')}"), c.js(f"return knobLabel({json.dumps(n2)})")))
    tecm(c, 'Delete')
    time.sleep(0.5)
    assert not c.js(f"return !!(stackOf({json.dumps(k2)})[0].mod || {{}})[{json.dumps(n2)}]"), 'Del no controle ligado nao soltou'


@v6
def t6_fader_liga(c):
    """/v6: o fader de opacidade vai pra esquerda e grava; o LIGA desliga/liga; a roda nunca mexe no valor (no show). (rodada 5: o fader =
    a 1a linha da caixa (a barra, na lente); o LIGA = a tecla 0 na etapa em foco; − = mudam o valor (Shift = passo de 10); a roda em cima da barra
    não gira nada)"""
    k = c.js(f"return {KX('Matiz')}")
    m = c.js(f"return {RX('Matiz')}")
    assert c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].cs[0]._o.kn") == 'opacity', 'o fader do Matiz devia ser a opacidade (1a linha)'
    x0, y, w = _f1_bar(c, m, 0)
    c.drag([(x0 + w * 0.9, y), (x0 + w * 0.6, y), (x0 + w * 0.3, y)])
    time.sleep(0.4)
    op = c.js(f"return stackOf({json.dumps(k)})[0].opacity")
    assert op is not None and op < 0.8, f'o fader nao baixou a opacidade: {op}'
    foca(c, m, 0)
    off0 = bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0"))
    tecm(c, '0', code='Digit0', vk=48)
    time.sleep(0.4)
    assert bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0")) != off0, 'a tecla 0 nao mudou o liga'
    tecm(c, '0', code='Digit0', vk=48)
    time.sleep(0.4)
    assert bool(c.js(f"return stackOf({json.dumps(k)})[0].off || 0")) == off0, 'o liga nao voltou'
    ci = ci_de(c, m, 'giro')
    foca(c, m, ci)
    v = lambda: c.js(f"return knobV({json.dumps(k)}, stackOf({json.dumps(k)})[0], 'giro')")
    c.js(f"setFxVal({json.dumps(k)}, stackOf({json.dumps(k)})[0], 'giro', 0.5); return 1")
    tecm(c, '=', code='Equal', vk=187)
    time.sleep(0.3)
    v1 = v()
    assert abs(v1 - 0.51) < 0.006, f'= devia subir 1 passo: 0,5 -> {v1}'
    tecm(c, '-', code='Minus', vk=189, mods=8)
    time.sleep(0.3)
    v2 = v()
    assert abs(v2 - 0.41) < 0.006, f'Shift+− devia descer 10 passos: {v1} -> {v2}'
    x0, y, w = _f1_bar(c, m, ci)
    for _ in range(3):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x0 + w / 2, y=y, deltaX=0, deltaY=-100)
        time.sleep(0.03)
    for _ in range(3):
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=x0 + w / 2, y=y, deltaX=0, deltaY=-100, modifiers=1)
        time.sleep(0.03)
    time.sleep(0.4)
    assert abs(v() - v2) < 1e-6, f'a roda em cima da barra mexeu no valor: {v2} -> {v()}'


@v6
def t6_saida_fader_olho(c):
    """/v6: a entrada da SAIDA tem fader (quanto entra) e olho (liga/desliga) como no dash5; MIDI: o controle do no' esta' registrado (CTRL).
    (rodada 5: a barra da linha "entrada" da saída, na lente; o olho = o botão "ligada/desligada" da entrada na lente)"""
    sk = c.js(f"return {SRCK}")
    ok = c.js(f"return {OUTK(json.dumps(sk))}")
    r = c.js(f"return {RK(json.dumps(ok))}")
    li = c.js(f"return rowOf({json.dumps(ok)}).layers.findIndex(L => nodeKeyOfRef(L.from) === {json.dumps(sk)})")
    x0, y, w = _f1_bar(c, r, 0)
    c.drag([(x0 + w * 0.95, y), (x0 + w * 0.7, y), (x0 + w * 0.5, y)])
    time.sleep(0.4)
    op = c.js(f"return rowOf({json.dumps(ok)}).layers[{li}].opacity")
    assert op is not None and op < 0.9, f'o fader da entrada nao mexeu: {op}'
    foca(c, r, 0, 'lente')
    c.click(*mx(c, '.painel.le [data-ea="olho"]'))
    time.sleep(0.4)
    assert c.js(f"return !!rowOf({json.dumps(ok)}).layers[{li}].off"), 'o olho nao desligou a entrada'
    m = c.js(f"return {RX('Matiz')}")
    ids = c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].cs.map(k => k._o.id)")
    assert ids and all(c.js(f"return !!CTRL[{json.dumps(i)}]") for i in ids), f'os controles do no nao estao no CTRL (MIDI): {ids}'
    c.js(f"CTRL[{json.dumps(ids[-1])}].set(0.25); return 1")
    time.sleep(0.2)
    assert abs(c.js(f"return MAPAV.dados().G.nos[{json.dumps(m)}].cs.find(k => k._o.id === {json.dumps(ids[-1])})._o.get()") - 0.25) < 1e-3, 'o MIDI (CTRL.set) nao mexeu o controle'


@v6
def t6_menu_modulo(c):
    """/v6 (revisao de design, fase 1): o painel grande SAIU. Clique so' ESCOLHE; DIREITO parado no modulo = o MENU DO MODULO (verbo + 1 linha,
    ✓ estado, ▸ escolha); DIREITO num controle = o menu dele (+ "o módulo"). Nenhum gesto abre o painel antigo. (rodada 5, no mapa: 2 cliques
    = a LENTE (era enquadrar); o movimento do controle = "quem mexe aqui" (a lista do L, era o popover); a entrada da saída: a mistura dela e
    os eventos pelo L; o corpo da saída: renomear)"""
    k = c.js(f"return {KX('Matiz')}")
    m = c.js(f"return {RX('Matiz')}")
    b = caixa(c, m)
    c.click(*b)
    time.sleep(0.4)
    assert c.js("return MAPAV.estado().foco.id") == m, 'clique nao escolheu'
    assert c.js("return MAPAV.estado().painel") is None, 'um clique abriu um painel'
    c.click(*b)
    c.click(*b, clicks=2)
    time.sleep(0.5)
    assert c.js("return MAPAV.estado().painel") == 'lente', '2 cliques deviam abrir a lente'
    tecm(c, 'Escape')
    time.sleep(0.3)
    c.click(*caixa(c, m), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    for want in ('mistura', 'espelhar', 'variações', 'duplicar', 'apagar'):
        assert want in its, f'o menu do atomo nao tem "{want}": {its}'
    assert c.js("return document.querySelector('.ctxm .ctx-h b').textContent").strip(), 'o menu sem titulo'
    menu_click(c, 'mistura')
    its = c.js(f"return {MENU}")
    assert 'soma' in its and c.js("return document.querySelector('.ctxm .nm-it.ckon b').textContent").endswith('normal'), f'submenu da mistura: {its}'
    menu_click(c, 'soma')
    assert c.js(f"return stackOf({json.dumps(k)})[0].blend") == 'soma', 'a mistura nao mudou pelo menu'
    assert not c.js("return !!document.querySelector('.ctxm')"), 'o menu nao fechou depois de escolher'
    # DIREITO num CONTROLE: quem mexe aqui (= L) + aprender MIDI + o módulo
    m = c.js(f"return {RX('Matiz')}")
    ci = ci_de(c, m, 'giro')
    c.click(*linha(c, m, ci), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert its[0] == 'quem mexe aqui' and 'aprender MIDI' in its and 'o módulo' in its, f'menu do controle: {its}'
    menu_click(c, 'quem mexe aqui')
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'mexe', 'quem mexe aqui devia abrir a lista do L'
    _f1_pal(c, 'novo envelope')
    assert c.js(f"return !!(stackOf({json.dumps(k)})[0].mod || {{}}).giro"), 'o movimento novo da lista nao ligou no giro'
    # SAIDA: direito na ENTRADA › a mistura da entrada; os eventos dela pelo L
    ok = c.js(f"return {OUTK()}")
    so = c.js(f"return {RK(json.dumps(ok))}")
    c.click(*linha(c, so, 0), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert 'mistura desta entrada' in its, f'menu da entrada da saída: {its}'
    menu_click(c, 'mistura desta entrada')
    menu_click(c, 'tela')
    assert c.js(f"return rowOf({json.dumps(ok)}).layers[0].blend") == 'tela', 'a mistura da entrada nao mudou'
    foca(c, so, 0)
    tecm(c, 'l')
    time.sleep(0.4)
    its = _f1_itens(c)
    c.send('Input.insertText', text='entra e sai')
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, f'o L da entrada sem os eventos (entra e sai): {its}'
    tecm(c, 'Escape')
    time.sleep(0.3)
    # SAIDA: corpo › renomear (o campo no proprio menu)
    c.click(*caixa(c, so), 'right')
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    for want in ('renomear', 'virar mistura', 'no palco', 'posição e tamanho no palco'):
        assert want in its, f'o menu da saida nao tem "{want}": {its}'
    menu_click(c, 'renomear')
    c.js("const q = document.querySelector('.ctxm input'); q.value = 'palco A'; q.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); return 1")
    time.sleep(0.3)
    assert c.js(f"return mixName(rowOf({json.dumps(ok)}))") == 'palco A', 'renomear pelo menu nao gravou'


MENU = "[...document.querySelectorAll('.ctxm .nm-it b')].map(b => b.textContent.replace(/^(✓ |\\u2003)/, '').replace(/[ ▸…]+$/, ''))"


def menu_click(c, label):   # clica no item do menu do modulo pelo ROTULO (sem o ✓/▸)
    i = c.js(f"return {MENU}.indexOf({json.dumps(label)})")
    assert i >= 0, f'o menu nao tem "{label}": {c.js("return " + MENU)}'
    c.js(f"[...document.querySelectorAll('.ctxm .nm-it')][{i}].click(); return 1")
    time.sleep(0.25)


@v6
def t6_menu_nada_sem_caminho(c):
    """(fase 1) cada acao do PAINEL antigo tem um lugar (INVENTARIO.md): o menu do modulo oferece cada uma no tipo certo, e
    as de cena antiga so' aparecem quando a cena tem. Chama o construtor do menu com os dados de cada caso. (rodada 5) o alterador
    mora no Q: o "sinal" do menu dele abre a lente do BLOCO dele; "apagar" tira."""
    k = c.js(f"return {KX('Matiz')}")
    L = lambda: c.js(f"return nodeMenuItems({json.dumps(k)}, 0).filter(x => x && x !== '-').map(x => x[0])")
    base = L()
    assert not any('cena antiga' in x for x in base), f'item de cena antiga sem a cena ter: {base}'
    c.js(f"const s = stackOf({json.dumps(k)})[0]; s.in = 'src'; s.kick = 1; s.region = 'subject'; return 1")
    leg = L()
    c.js(f"const s = stackOf({json.dumps(k)})[0]; delete s.in; delete s.kick; delete s.region; return 1")
    assert sum('cena antiga' in x for x in leg) == 3, f'os 3 consertos de cena antiga: {leg}'
    src = c.js(f"return {SRCK}")
    its = c.js(f"return nodeMenuItems({json.dumps(src)}, -1).filter(x => x && x !== '-').map(x => x[0])")
    for want in ('tirar do ar', 'preencher a tela', 'auto-nível'):
        assert want in its, f'o menu da fonte nao tem "{want}": {its}'
    a0 = c.js(f"return !!rowOf({json.dumps(src)}).auto")
    c.js(f"nodeMenuItems({json.dumps(src)}, -1).find(x => x && x[0] === 'auto-nível')[2](); return 1")
    assert c.js(f"return !!rowOf({json.dumps(src)}).auto") != a0, 'auto-nível pelo menu nao trocou'
    c.js(f"nodeMenuItems({json.dumps(src)}, -1).find(x => x && x[0] === 'auto-nível')[2](); return 1")
    # ALTERADOR: o menu dele › "sinal" = a lente do BLOCO no Q (o editor da receita); apagar tira
    c.js("newCtl({ kind: 'lfo' }, [40, 2000]); return 1")
    time.sleep(0.6)
    j = c.js("return ctlStore().length - 1")
    cid = c.js(f"return ctlStore()[{j}].id")
    c.js(f"menuOf(CTL_KEY, {j}); return 1")
    time.sleep(0.3)
    its = c.js(f"return {MENU}")
    assert its[0] == 'sinal' and 'apagar' in its, f'menu do alterador: {its}'
    menu_click(c, 'sinal')
    time.sleep(0.4)
    e = c.js("return MAPAV.estado()")
    assert e['painel'] == 'qml' and c.js("return MAPAV.dados().painel") == 'qml', f'o "sinal" devia abrir a lente do bloco no Q: {e}'
    assert c.js(f"const d = MAPAV.estado(); return JSON.stringify(d.bloco || '')").find(cid) >= 0, f'a lente aberta devia ser a do alterador {cid}: {e["bloco"]}'
    c.key('Escape')
    time.sleep(0.2)
    c.js(f"menuOf(CTL_KEY, {j}); return 1")
    time.sleep(0.3)
    menu_click(c, 'apagar')
    assert not c.js(f"return ctlStore().some(q => q.id === {json.dumps(cid)})"), 'apagar pelo menu nao tirou o alterador'


@v6
def t6_menus_sem_corte(c):
    """(revisão de design 2b, 2026-12-05, pedido: legibilidade 1º — os menus cortavam a explicação com "…"): TODO menu do botão
    direito — cada tipo de módulo, cada submenu ▸, o direito num knob e numa entrada, cena (no ar / próxima / outra) e o título
    de CADA átomo — mostra rótulo e explicação INTEIROS na largura do menu (o que não cabe em 2 linhas é encurtado no texto).
    (rodada 5) os módulos = as caixas do MAPA, com o menu que o direito do mapa abre (o de "abrir na lente")."""
    if not c.js("return ctlStore().length"):
        c.js("newCtl({ kind: 'lfo' }, [40, 2000]); return 1")
        time.sleep(0.6)
    r = c.js(_F2_MENUS_SEM_CORTE)
    assert r['n'] > 150, f'mediu pouco texto ({r["n"]}): os menus nao abriram?'
    assert not r['bad'], f'{len(r["bad"])} texto(s) cortado(s) nos menus:\n  ' + '\n  '.join(r['bad'][:40])


_F2_MENUS_SEM_CORTE = r"""
const bad = [], cut = el => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1; let n = 0;
const look = (m, where) => { if (!m) return; for (const el of m.querySelectorAll('.ctx-h b, .ctx-h small, .nm-it b, .nm-it small')){ n++;
  if (cut(el)) bad.push(where + ' | ' + el.textContent); } m.remove(); };
const subs = (items, where, d = 0) => { if (d > 1) return; for (const it of items) if (it && it !== '-' && it[3] && it[3].sub){ const s = it[3].sub();
  look(ctxMenu({ clientX: 300, clientY: 60 }, s, { t: it[0], d: it[1] }), where + ' › ' + it[0]); subs(s, where + ' › ' + it[0], d + 1); } };
const st = window.setTimeout; window.setTimeout = () => 0;   // ctxMenu arma o "fechar fora/Esc" num setTimeout: aqui nao (o menu sai na hora)
try {
  const d = MAPAV.dados(), U = Object.entries(d.T.un).filter(([r]) => d.G.nos[r]).map(([r, u]) => u);
  for (const u of U){ const j = u.kind === 'atom' ? u.j : -1;
    look(moduleMenu({ clientX: 300, clientY: 60, preventDefault(){} }, { key: u.key, j, lente: () => 0 }), 'módulo ' + visName(u.key));
    look(menuOf(u.key, j), 'módulo ' + visName(u.key) + ' (menuOf)'); subs(nodeMenuItems(u.key, j), 'módulo ' + visName(u.key)); }
  ctlStore().forEach((q, j) => { const m = menuOf(CTL_KEY, j); if (m) look(m, 'alterador ' + j); });
  { const m = menuOf(MAO_KEY, -1); if (m) look(m, 'mão'); }
  const an = U.find(u => u.kind === 'atom'), kn = an && knobsOf(stackOf(an.key)[an.j].file)[0];
  const out = U.find(u => u.kind === 'out' && (rowOf(u.key).layers || []).length);
  const ctl = [kn && [{ key: an.key, j: an.j, n: kn }, 'x', 'knob'], out && [{ layer: 1, key: out.key, i: 0 }, 'x', 'entrada']].filter(Boolean);
  for (const [kt, mid, w] of ctl){ const it = ctrlMenuItems(kt, mid); look(ctxMenu({ clientX: 300, clientY: 60 }, it, { t: w, d: '' }), w); subs(it, w); }
  for (const sc of lastScenes.slice(0, 3)) for (const [dd, x] of [['NO AR', { activeScene: sc.name }], ['PRÓXIMA', {}], ['3ª da lista', {}]]){
    const a0 = activeScene; if (x.activeScene) activeScene = x.activeScene; else if (activeScene === sc.name) activeScene = '';
    const it = sceneMenuItems(sc); activeScene = a0;
    look(ctxMenu({ clientX: 300, clientY: 60 }, it, { t: sc.name, d: dd }), 'cena ' + sc.name + ' (' + dd + ')'); subs(it, 'cena ' + sc.name); }
  for (const f of Object.keys(lastMeta)) look(ctxMenu({ clientX: 300, clientY: 60 }, [], { t: fxName(f), d: atomHead(f) }), 'título do átomo ' + fxName(f));
} finally { window.setTimeout = st; document.querySelectorAll('.nmenu').forEach(x => x.remove()); }
return { n, bad };"""


@v6
def t6_contrato_dos_modulos(c):
    """(revisão de design, fase 3, 2026-12-05) o CONTRATO dos módulos (dash_data.MODULES, servido no /vocab) é o que o painel TEM: cada
    módulo de verdade (fonte, átomos com B / memória / seletor, mistura, saída, alterador, ADSR, MÃO) só tem família e itens de menu que
    estão no contrato — verbo novo entra no contrato primeiro. (rodada 5) os módulos de imagem = as caixas do MAPA, com o menu que o DIREITO
    nelas abre (e o menuOf); o direito numa LINHA de controle só tem itens do ctrl_menu; o "relógio e som" saiu com o G6 (os eventos moram no
    L de quem recebe) e as portas/controles do canvas não existem mais."""
    import dash_data as D
    assert c.js("return VOCAB.modules") == json.loads(json.dumps(D.MODULES)), 'o /vocab nao serve o contrato do dash_data'
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src); let i = 0;
      for (const f of ['Misturar', 'Reação', 'Paleta', 'Contornar'].map(n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'))).filter(Boolean))
        newNode(ref, [40 + 700 * i++, 1400], newModule(f));
      newCtl({ kind: 'lfo' }, [40, 2000]); newCtl({ kind: 'adsr' }, [40, 2400]); newMao([1600, 2000]); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return 1""")
    time.sleep(1.2)
    r = c.js("""const M = VOCAB.modules, KIND = { src: 'fonte', atom: 'atomo', mix: 'mistura', out: 'saida' }, bad = [], seen = new Set();
      const norm = t => t.replace(/^(✓ |\\u2003)/, '').replace(/[ ▸…]+$/, '');
      const st = window.setTimeout; window.setTimeout = () => 0;
      const itens = m => { if (!m) return []; const L = [...m.querySelectorAll('.nm-it b')].map(b => norm(b.textContent)); document.querySelectorAll('.nmenu').forEach(x => x.remove()); return L; };
      const direito = el => { const b = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, composed: true, cancelable: true, clientX: b.x + 6, clientY: b.y + 6 }));
        return itens(document.querySelector('.ctxm')); };
      try {
        const d = MAPAV.dados();
        for (const [r, u] of Object.entries(d.T.un)){ if (!d.G.nos[r]) continue; const k = KIND[u.kind], C = M[k]; seen.add(k);
          if (u.kind === 'atom' && !C.fam.includes(catOf(u.file) || 'outros')) bad.push(`${k} ${r}: familia ${catOf(u.file)}`);
          const el = MAPAV.sh.querySelector(`.bx[data-id="${r}"] h3`) || MAPAV.sh.querySelector(`.bx[data-id="${r}"]`);
          if (el) for (const t of direito(el)) if (!C.menu.includes(t)) bad.push(`${k} ${r}: menu do mapa "${t}"`);
          for (const t of itens(menuOf(u.key, u.kind === 'atom' ? u.j : -1))) if (!C.menu.includes(t)) bad.push(`${k} ${r}: menu "${t}"`); }
        ctlStore().forEach((q, j) => { if (isMaoId(q.id)) return; const k = isAdsrCtl(q) ? 'adsr' : 'alterador'; seen.add(k);
          for (const t of itens(menuOf(CTL_KEY, j))) if (!M[k].menu.includes(t)) bad.push(`${k}: menu "${t}"`); });
        if (maoStore().length){ seen.add('mao'); for (const t of itens(menuOf(MAO_KEY, -1))) if (!M.mao.menu.includes(t)) bad.push(`mao: menu "${t}"`); }
        let linhas = 0;
        for (const el of [...MAPAV.sh.querySelectorAll('.r[data-k*="|"]')].slice(0, 12)){ linhas++;
          for (const t of direito(el)) if (!VOCAB.ctrl_menu.includes(t)) bad.push(`controle ${el.dataset.k}: menu "${t}"`); }
        if (!linhas) bad.push('nenhuma linha de controle no mapa');
      } finally { window.setTimeout = st; document.querySelectorAll('.nmenu').forEach(x => x.remove()); }
      return { bad, seen: [...seen].sort() }""")
    assert r['seen'] == sorted(set(D.MODULES) - {'evento'}), f'o teste nao viu todo tipo de modulo: {r["seen"]}'
    assert not r['bad'], f'{len(r["bad"])} coisa(s) do painel fora do CONTRATO (dash_data.MODULES):\n  ' + '\n  '.join(r['bad'][:30])


@v6
def t6_midi_mao_sem_caixa(c):
    """(rodada 5, 2026-12-23; o stress midi pegou) os faders M1-M4 da MÃO não moram mais na página (o #macros saiu com o G6) e o midiRun1 pula
    alvo com elemento SOLTO: CC no macro:N não fazia nada. Nenhum alvo do MIDI pode ter elemento solto, e o CC no macro:1 move o M1 (e grava)"""
    r = c.js("""const solto = Object.keys(CTRL).filter(k => CTRL[k].el && !CTRL[k].el.isConnected);
      const tk = MIDI.takeover, m0 = macroV.slice(), g = midiLayerMap('global', true); MIDI.takeover = false;
      g['cc/1/77'] = 'macro:1'; const posts = []; const F = window.fetch;
      window.fetch = (u, o) => { if (String(u).includes('/macros')) posts.push(JSON.parse(o.body)); return F(u, o); };
      try { midiMsg({ data: [0xB0, 77, 64] }); midiMsg({ data: [0xB0, 77, 96] }); }
      finally { window.fetch = F; delete g['cc/1/77']; MIDI.takeover = tk; }
      return { solto, m0, m1: macroV[0], posts: posts.length }""")
    assert not r['solto'], f"alvos do MIDI com elemento fora da página (o MIDI ignora): {r['solto']}"
    assert abs(r['m1'] - 96 / 127) < 0.01, f'o CC no macro:1 não moveu o M1: {r}'
    time.sleep(0.5)
    c.js("macroV[0] = 0; macroSend(true); return 1")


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
    """(painel novo, PROMPT 3 rodada 2, 2026-12-22) o MAPA.topo sobre a mesa VIVA do dash: todo módulo de imagem da mesa (fonte, átomo,
    mistura, saída) vira uma caixa do mapa ou um solto, com a mesma chave; os alteradores e a MÃO NÃO (moram no Q, DECISOES 12-22); e o
    LY.monta monta a mesa na medida do clicável. O layout por dentro: tests/mapa_layout.py (node). (rodada 5) a lista dos módulos = os DADOS."""
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src); let i = 0;
      for (const f of ['Misturar', 'Paleta', 'Contornar'].map(n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'))).filter(Boolean))
        newNode(ref, [40 + 700 * i++, 1400], newModule(f));
      newCtl({ kind: 'lfo' }, [40, 2000]); newMao([1600, 2000]); cvSig = ''; renderBoxes(); return 1""")
    time.sleep(1)
    r = c.js("""const T = MAPA.topo(lastOverlays, lastBindings, catOf), chaves = new Set(Object.values(T.un).map(u => u.key));
      const desenha = rowsVisible().map(chKey), falta = desenha.filter(k => !chaves.has(k));
      const G = MAPA.veste(T, (u, r) => ({ nm: r, cs: [] }), (u, x, de) => ({ nm: de, md: 'normal', c: { n: 'opac.', v: 100, q: 'mao', r: '' } }));
      const L = MAPA.LY.monta(G, { foco: Object.keys(G.nos)[0], Wm: 1406, Hm: 687 });
      return { falta, caixas: Object.keys(G.nos).length, soltos: G.soltos.length, monta: !!L, ctl: [...chaves].filter(k => /^~|^ctl/.test(k)),
        nos: desenha.length }""")
    assert not r['falta'], f"a mesa tem módulos que o mapa perdeu: {r['falta']}"
    assert not r['ctl'], f"alterador no mapa (devia morar no Q): {r['ctl']}"
    assert r['monta'], 'o LY.monta não montou a mesa viva'
    assert r['caixas'] + r['soltos'] >= r['nos'], r


@v6
def t6_mapa_desenho(c):
    """(painel novo, PROMPT 3 rodada 3, 2026-12-22) o MAPA desenhado no dash: toda caixa do grafo aparece (ou dobrada), nenhuma em cima de
    outra nem fora do mapa, cada uma com a tela da prévia; o controle ligado num alterador mostra a etiqueta dele; 2 cliques numa caixa abre a
    LENTE e a barra dela arrasta o valor de verdade; a escolha troca no clique; "quem mexe" lista os movimentos; um módulo novo vira alvo do
    MIDI. (rodada 5) o mapa é a ÚNICA vista: o botão "mapa novo" e as colunas saíram; reabrir volta no mapa."""
    sh = "MAPAV.sh"
    c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const f = n => lastShaderList.find(x => x.endsWith('/' + n + '.frag'));
      const antes = new Set(lastOverlays.map(chKey)), novo = m => { newNode(ref, [40 + 700 * Object.keys(window.__mk || {}).length, 1400], newModule(f(m)));
        (window.__mk = window.__mk || {})[m] = lastOverlays.map(chKey).find(k => !antes.has(k) && !Object.values(window.__mk).includes(k)); };
      window.__mk = {}; novo('Paleta'); novo('Contornar'); newCtl({ kind: 'lfo' }, [40, 2000]); cvSig = ''; renderBoxes(); return 1""")
    time.sleep(0.6)
    c.js("linkMv(__mk.Paleta, 0, 'matiz', ctlStore()[ctlStore().length - 1].id); return 1")
    time.sleep(0.8)
    r = c.js(f"""const d = MAPAV.dados(), sh = {sh}, cx = [...sh.querySelectorAll('.bx')], m = sh.querySelector('#main .mapa').getBoundingClientRect();
      const R = e => {{ const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }}, cai = cx.map(R), ruim = [];
      for (let i = 0; i < cai.length; i++){{ const a = cai[i]; if (a[0] < m.left - 1 || a[2] > m.right + 1 || a[1] < m.top - 1 || a[3] > m.bottom + 1) ruim.push('fora ' + cx[i].dataset.id);
        for (let j = i + 1; j < cai.length; j++){{ const b = cai[j]; if (a[0] < b[2] - 1 && b[0] < a[2] - 1 && a[1] < b[3] - 1 && b[1] < a[3] - 1) ruim.push(cx[i].dataset.id + ' x ' + cx[j].dataset.id); }} }}
      return {{ mapa: document.body.classList.contains('mapa') && MAPAV.on, grid: !!document.getElementById('grid'),
        faltam: Object.keys(d.G.nos).filter(r => !d.L.caixas[r] && !(d.L.rep || {{}})[r]), ruim, nos: Object.keys(d.G.nos).length,
        telas: sh.querySelectorAll('.bx:not(.dobra) .th canvas').length, cheias: sh.querySelectorAll('.bx:not(.dobra)').length,
        lfo: [...sh.querySelectorAll('.tg.alt')].map(e => e.textContent), dobra: sh.querySelectorAll('.bx.dobra, .bx.dob, .bx.mini, .tira').length }}""")
    assert r['mapa'] and not r['grid'], f'o mapa devia ser a vista (sem as colunas antigas): {r}'
    assert r['nos'] >= 4 and not r['faltam'], f"caixa do grafo sem lugar no mapa: {r['faltam']}"
    assert not r['ruim'], f"caixa em cima de caixa / fora do mapa: {r['ruim'][:4]}"
    assert not r['dobra'], f"(rodada 6) no mapa solto nada dobra nem encolhe: {r['dobra']} caixas dobradas/mini/tiras"
    assert r['telas'] == r['cheias'], f"toda caixa tem a tela da prévia: {r['telas']} de {r['cheias']}"
    assert any(t.startswith('LFO') for t in r['lfo']), f"o matiz ligado no LFO devia mostrar a etiqueta dele: {r['lfo']}"
    def dois(m):   # 2 cliques no título da caixa do módulo novo m (o rótulo dela pela chave)
        x, y = c.js(f"""const d = MAPAV.dados(), r = Object.keys(d.G.nos).find(r => d.T.un[r].key === __mk['{m}']);
          const e = {sh}.querySelector(`.bx[data-id="${{r}}"] h3`); e.scrollIntoView({{block: 'nearest', inline: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]""")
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
    time.sleep(1.2)
    ok = c.js("return !!__gk && Object.keys(CTRL).some(id => id.startsWith('bar:' + __gk + ':'))")
    assert ok, 'o módulo novo devia virar alvo do MIDI (CTRL bar:…)'
    v6_open(c)   # REABRIR = como estava (o mapa)
    time.sleep(0.6)
    assert c.js("return document.body.classList.contains('mapa') && MAPAV.on"), 'reabrir o dash devia voltar no mapa'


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
        time.sleep(0.15); tecm(c, 'k', mods=2); time.sleep(0.15)   # (23/12, pedido dele) Ctrl+K de novo, com o cursor na busca = fecha
        assert est()['pal'] is None, f'Ctrl+K de novo devia FECHAR a paleta: {est()}'
        tecm(c, 'k', mods=2)
        assert (est()['pal'] or {}).get('modo') == 'tudo', f'Ctrl+K devia reabrir a paleta: {est()}'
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
        r = c.js(f"const e = MAPAV.sh.querySelector({json.dumps(sel)}); if (!e) return null; e.scrollIntoView({{block: 'nearest', inline: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")
        assert r, f'não achei {sel} no mapa'
        return r
    return est, rot, rid, nome, lente, extra, escolhe, xy


@v6
def t6_mapa_solto(c):
    """(rodada 6, 2026-12-23, pedidos dele: "prefiro arrastar a tela ao invés de comprimir", "a lente pode ser um modal, quero evitar mexer no
    formato das coisas") o mapa SOLTO: nada dobra nem encolhe (toda caixa cheia; o mapa passa da janela e ROLA); o foco não move caixa; a lente é
    uma janela por cima (o mapa não encolhe; clique fora fecha); arrastar o FUNDO move a tela (menos de 8 px = clique) e o soltar não vira clique;
    a roda sozinha não mexe em controle; Ctrl+roda (a pinça) = zoom em volta do mouse; H = a vista inicial; refazer o mapa não perde a rolagem."""
    sh = "MAPAV.sh"
    _mapa_monta(c, """let r = __mk.Grao; for (let i = 0; i < 4; i++){ const a = new Set(lastOverlays.map(chKey));
        newNode('@' + ensureRowId(rowOf(r)), [0, 0], newModule(f('Paleta'))); r = lastOverlays.map(chKey).find(k => !a.has(k)); }""")
    est, rot, rid, nome, lente, extra, escolhe, xy = _mapa_aj(c)
    pos = lambda: c.js(f"return JSON.stringify([...{sh}.querySelectorAll('.bx')].map(e => [e.dataset.id, e.style.left, e.style.top, e.style.width, e.style.height]))")
    v = est()['vista']
    assert v['w'] > v['cw'] + 50, f'o mapa (10 caixas em fila) devia passar da janela e rolar, sem encolher: {v}'
    r = c.js(f"const s = {sh}; return [s.querySelectorAll('.bx').length, s.querySelectorAll('.bx.cheia').length, s.querySelectorAll('.bx.dobra, .tira').length]")
    assert r[0] >= 8 and r[0] == r[1] and not r[2], f'toda caixa cheia, nada dobrado: {r}'
    # o foco não mexe em caixa
    p0 = pos(); c.js(f"MAPAV.focaEm({json.dumps(rot('Paleta'))}); return 1"); time.sleep(0.3)
    assert pos() == p0, 'mudar o foco moveu caixas'
    # a lente é modal: o mapa não encolhe, as caixas ficam onde estavam, clique fora fecha
    lente(rot('Contornar'))
    r = c.js(f"""const s = {sh}, m = s.getElementById('main'), ro = s.querySelector('.rola'), le = s.querySelector('.painel.le'), b = le.getBoundingClientRect(), mb = m.getBoundingClientRect();
      return [ro.offsetHeight, m.clientHeight, !!s.querySelector('.veu'), Math.abs((b.top + b.bottom) / 2 - (mb.top + mb.bottom) / 2), Math.abs((b.left + b.right) / 2 - (mb.left + mb.right) / 2)]""")
    assert r[0] == r[1] and r[2], f'com a lente o mapa devia seguir com a altura toda e o véu por cima: {r}'
    assert r[3] < 30 and r[4] < 30, f'a lente devia ficar no meio, por cima do mapa: {r}'
    assert pos() == p0, 'abrir a lente moveu caixas'
    mb = c.js(f"const b = {sh}.getElementById('main').getBoundingClientRect(); return [b.left + 12, b.top + 12]")
    c.click(*mb); time.sleep(0.4)
    assert est()['painel'] is None, f'clique fora da lente devia fechar: {est()}'
    # arrastar o fundo move a tela
    c.js(f"const r = {sh}.querySelector('.rola'); r.scrollLeft = 0; r.scrollTop = 0; return 1"); time.sleep(0.2)
    pt = c.js(f"""const s = {sh}, ro = s.querySelector('.rola'), R = ro.getBoundingClientRect();
      for (let y = R.top + ro.clientHeight - 12; y > R.top + 40; y -= 14) for (let x = R.left + 300; x < R.left + ro.clientWidth - 40; x += 20){{ const t = s.elementFromPoint(x, y);
        if (t && t.closest('.rola') && !t.closest('.bx, .cenas, .shelf, .sat, .tira, .nv, button, [data-k], [data-id], [data-cena]')) return [x, y]; }}
      return null""")
    assert pt, 'não achei fundo vazio no mapa'
    f0 = est()['foco']
    c.drag([pt, (pt[0] - 240, pt[1])]); time.sleep(0.3)
    v = est()['vista']
    assert v['x'] >= 180, f'arrastar o fundo 240 px pra esquerda devia rolar a vista: {v}'
    assert est()['foco'] == f0, 'soltar depois de arrastar a tela não é clique (o foco mudou)'
    x1 = v['x']; c.drag([pt, (pt[0] - 4, pt[1] + 3)]); time.sleep(0.3)
    assert est()['vista']['x'] == x1, f'menos de 8 px (o tremido do touchpad) não arrasta: {est()["vista"]}'
    # refazer o mapa não perde a rolagem
    c.js("MAPAV.refaz(true); return 1"); time.sleep(0.2)
    assert est()['vista']['x'] == x1, f'refazer o mapa perdeu a rolagem: {est()["vista"]}'
    # a roda sozinha nunca mexe em controle
    bar = c.js(f"const r = {sh}.querySelector('.bx .r .bar'); if (!r) return null; r.scrollIntoView({{block: 'nearest', inline: 'nearest'}}); const b = r.getBoundingClientRect(), row = r.closest('.r'); return [b.x + b.width / 2, b.y + b.height / 2, row.dataset.k]")
    assert bar, 'devia haver uma barra numa caixa'
    v0 = c.js(f"return {sh}.querySelector('[data-k=\"{bar[2]}\"] .v').textContent")
    c.send('Input.dispatchMouseEvent', type='mouseWheel', x=bar[0], y=bar[1], deltaX=0, deltaY=120); time.sleep(0.3)
    assert c.js(f"return {sh}.querySelector('[data-k=\"{bar[2]}\"] .v').textContent") == v0, 'a roda em cima da barra mexeu no controle'
    # Ctrl+roda (a pinça) = zoom; H = a vista inicial
    c.send('Input.dispatchMouseEvent', type='mouseWheel', x=pt[0], y=pt[1], deltaX=0, deltaY=-200, modifiers=2); time.sleep(0.3)
    z1 = est()['vista']['z']
    assert z1 > 1.05, f'Ctrl+roda pra cima devia aproximar: {est()["vista"]}'
    c.send('Input.dispatchMouseEvent', type='mouseWheel', x=pt[0], y=pt[1], deltaX=0, deltaY=600, modifiers=2); time.sleep(0.3)
    assert est()['vista']['z'] < 1, f'Ctrl+roda pra baixo devia afastar: {est()["vista"]}'
    assert c.js(f"return {sh}.getElementById('vis').textContent.includes('%')"), 'com zoom, a linha de cima mostra o zoom (e H volta)'
    assert pos() == p0, 'o zoom moveu caixas (no mapa, não na tela)'
    tecm(c, 'h', 'KeyH'); time.sleep(0.4)
    v = est()['vista']
    assert v['z'] == 1 and v['x'] == 0, f'H devia voltar à vista inicial (100%, o começo): {v}'


@v6
def t6_mapa_arrasta(c):
    """(rodada 6b, 2026-12-23, pedido dele: "caixa livre + soltar no fio") MOVER A CAIXA: arrastar pelo título leva a caixa (o lugar fica no ÁTOMO,
    mp; só ela mexe; ela fica em foco) e o lugar sobrevive ao eco do servidor e ao REABRIR; soltar em cima do fio Contornar → Grão liga ali (o
    Grão lê o novo, o novo lê o Contornar; um Ctrl+Z volta tudo); sem segurar o clique: direito › mover (a caixa segue o mouse, o clique solta);
    Alt+↓ = 20 px, Shift+Alt+→ = 100; Esc no meio do arrasto = volta; direito › lugar automático tira o lugar; a paleta "arrumar o mapa" tira todos."""
    sh = "MAPAV.sh"
    _mapa_monta(c)
    est, rot, rid, nome, lente, extra, escolhe, xy = _mapa_aj(c)
    ids = {m: rid(m) for m in ('Paleta', 'Contornar', 'Grao')}
    rotI = lambda m: c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {{}}).id === {json.dumps(ids[m])} && d.T.un[r].kind === 'atom') || null")
    mp = lambda m: c.js(f"const o = lastOverlays.find(x => x.id === {json.dumps(ids[m])}); return o ? (stackOf(chKey(o))[0] || {{}}).mp || null : 'sem fileira'")
    le = lambda m: c.js(f"return (lastOverlays.find(x => x.id === {json.dumps(ids[m])}) || {{}}).file")
    caixa = lambda r: c.js(f"const b = MAPAV.dados().L.caixas[{json.dumps(r)}]; return b && [b.x, b.y, !!b.solta]")
    todas = lambda: c.js("const L = MAPAV.dados().L; return Object.fromEntries(Object.entries(L.caixas).map(([r, b]) => [r, [b.x, b.y]]))")
    SCR = f"const ro = {sh}.querySelector('.rola'), R = ro.getBoundingClientRect(), z = MAPAV.estado().vista.z, scr = (x, y) => [R.left + x * z - ro.scrollLeft, R.top + y * z - ro.scrollTop];"
    def afasta():   # zoom 60% e o começo do mapa: tudo à vista (o gesto e o zoom juntos)
        c.js(f"const r = {sh}.querySelector('.rola'); r.scrollLeft = 0; r.scrollTop = 0; return 1")
        m = c.js(f"const b = {sh}.querySelector('.rola').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]")
        c.send('Input.dispatchMouseEvent', type='mouseWheel', x=m[0], y=m[1], deltaX=0, deltaY=200, modifiers=2); time.sleep(0.3)
        c.js(f"const r = {sh}.querySelector('.rola'); r.scrollLeft = 0; r.scrollTop = 0; return 1"); time.sleep(0.2)
        assert est()['vista']['z'] < 0.8, f'Ctrl+roda devia afastar: {est()["vista"]}'
    def titulo(r):   # o meio do título da caixa r (na tela)
        p = c.js(f"const e = {sh}.querySelector('.bx[data-id=\"{r}\"] > h3'); if (!e) return null; const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]")
        assert p, f'sem o título de {r}'
        return p
    def livre():   # um ponto do FUNDO à vista, longe de todo fio (30 px do mapa) e das bordas da vista (lá a vista rola)
        p = c.js(SCR + f"""const L = MAPAV.dados().L, d = (px, py, [ax, ay], [bx, by]) => {{ const dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l)) : 0; return Math.hypot(px - ax - t * dx, py - ay - t * dy); }};
          for (let my = 60; my < 3000; my += 20) for (let mx = 200; mx < 4000; mx += 20){{ const [x, y] = scr(mx, my);
            if (x < R.left + 60 || y < R.top + 60 || x > R.left + ro.clientWidth - 60 || y > R.top + ro.clientHeight - 60) continue;
            const t = {sh}.elementFromPoint(x, y); if (!t || !t.closest('.rola') || t.closest('.bx, .cenas, .shelf, .tira, .nv, button')) continue;
            if (L.fios.every(f => f.pts.slice(1).every((q, i) => d(mx, my, f.pts[i], q) >= 30))) return [x, y, mx, my]; }}
          return null""")
        assert p, 'não achei fundo livre longe dos fios'
        return p
    afasta()
    rP, rC, rG = rotI('Paleta'), rotI('Contornar'), rotI('Grao')
    c.js(f"MAPAV.focaEm({json.dumps(rC)}); return 1"); time.sleep(0.3)
    # 1. arrastar pelo título: só ela mexe, o lugar fica no átomo, ela fica em foco
    antes, b0, g, P = todas(), caixa(rP), titulo(rP), livre()
    z = est()['vista']['z']
    c.drag([g, ((g[0] + P[0]) / 2, (g[1] + P[1]) / 2), (P[0], P[1])]); time.sleep(0.6)
    m1 = mp('Paleta')
    assert m1, f'arrastar o título devia gravar o lugar no átomo: {mp("Paleta")}'
    ex, ey = b0[0] + (P[0] - g[0]) / z, b0[1] + (P[1] - g[1]) / z
    assert abs(m1[0] - ex) <= 3 and m1[1] >= ey - 3, f'a caixa devia ficar onde soltei ({ex:.0f}, {ey:.0f}; ou logo abaixo, se encavalava): {m1}'
    assert caixa(rP) == [m1[0], m1[1], True], f'o mapa devia pôr a caixa no lugar gravado: {caixa(rP)} × {m1}'
    depois = todas()
    assert {r: v for r, v in depois.items() if r != rP} == {r: v for r, v in antes.items() if r != rP}, 'mover uma caixa mexeu em outras'
    assert est()['foco']['id'] == rP and est()['painel'] is None, f'a caixa arrastada fica em foco (e o soltar não abre nada): {est()["foco"]} {est()["painel"]}'
    assert le('Paleta') == c.js("return window.__srcRef"), 'só mover (longe de fio) não religa nada'
    time.sleep(1.2); c.js("MAPAV.refaz(true); return 1"); time.sleep(0.3)
    assert mp('Paleta') == m1, f'o lugar não sobreviveu ao eco do servidor: {mp("Paleta")}'
    # 2. soltar em cima do fio Contornar → Grão: liga ali (só aquele fio); um Ctrl+Z volta
    rP = rotI('Paleta')
    alvo = c.js(SCR + f"""const f = MAPAV.dados().L.fios.find(f => f.de === {json.dumps(rC)} && f.para === {json.dumps(rG)}); if (!f) return null;
      let best = null; f.pts.slice(1).forEach((q, i) => {{ const p = f.pts[i], l = Math.abs(q[0] - p[0]) + Math.abs(q[1] - p[1]); if (!best || l > best[2]) best = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, l]; }});
      return scr(best[0], best[1])""")
    assert alvo, 'não achei o fio Contornar → Grão'
    g = titulo(rP)
    def olha(i):   # (FOTOA=<pasta>: a foto da caixa andando em cima do fio aceso)
        if i == 2 and os.environ.get('FOTOA'):
            open(os.path.join(os.environ['FOTOA'], 'arrasta-fio.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
        return est()['mov']
    viu = c.drag([g, ((g[0] + alvo[0]) / 2, (g[1] + alvo[1]) / 2), tuple(alvo), tuple(alvo)], check=olha)
    assert viu[-1] and viu[-1]['fio'] >= 0, f'em cima do fio, o fio devia acender: {viu}'
    time.sleep(0.6)
    if os.environ.get('FOTOA'):
        open(os.path.join(os.environ['FOTOA'], 'arrasta-ligado.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    assert le('Grao') == '@' + ids['Paleta'] and le('Paleta') == '@' + ids['Contornar'], f'soltar no fio devia ligar ali: Grão lê {le("Grao")}, Paleta lê {le("Paleta")}'
    assert mp('Paleta'), 'soltar no fio também grava o lugar'
    c.js("undo(); return 1"); time.sleep(0.6)
    assert le('Grao') == '@' + ids['Contornar'] and le('Paleta') == c.js("return window.__srcRef") and mp('Paleta') == m1, \
        f'um Ctrl+Z devia voltar tudo (fios e lugar): Grão {le("Grao")}, Paleta {le("Paleta")} {mp("Paleta")}'
    c.js("redo(); return 1"); time.sleep(0.6)
    assert le('Grao') == '@' + ids['Paleta'], 'refazer devia religar no fio'
    # 3. clique-clique: direito › mover; a caixa segue o mouse sem botão; o clique solta
    rP = rotI('Paleta')
    c.click(*titulo(rP), button='right'); time.sleep(0.4)
    it = c.js("const b = [...document.querySelectorAll('.nmenu.ctxm .nm-it')].find(b => b.querySelector('b').textContent === 'mover'); if (!b) return null; const q = b.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]")
    assert it, 'o direito na caixa devia ter "mover"'
    c.click(*it); time.sleep(0.3)
    Q = livre()
    for k in range(1, 7):
        c.mouse('mouseMoved', it[0] + (Q[0] - it[0]) * k / 6, it[1] + (Q[1] - it[1]) * k / 6); time.sleep(0.03)
    m = est()['mov']
    assert m and m['clique'] and m['xy'], f'depois de "mover", a caixa devia seguir o mouse: {m}'
    c.mouse('mousePressed', Q[0], Q[1], 'left', 1, 1); c.mouse('mouseReleased', Q[0], Q[1], 'left', 1, 0); time.sleep(0.6)
    m3 = mp('Paleta')
    assert not est()['mov'] and abs(m3[0] - (Q[2] - 24)) <= 3 and m3[1] >= Q[3] - 13, f'o clique devia soltar a caixa ali ({Q[2] - 24}, {Q[3] - 10}): {m3} {est()["mov"]}'
    assert le('Grao') == '@' + ids['Paleta'], 'soltar longe de fio não desliga nada'
    # 4. Alt+setas
    c.js(f"MAPAV.focaEm({json.dumps(rotI('Paleta'))}); return 1"); time.sleep(0.3)
    tecm(c, 'ArrowDown', mods=1); time.sleep(0.4)
    assert mp('Paleta') == [m3[0], m3[1] + 20], f'Alt+↓ = 20 px: {mp("Paleta")} (antes {m3}) ' + str(c.js("return [!!document.querySelector('.nmenu, .wheel'), typeof drawer !== 'undefined' && !!drawer, MAPAV.estado().foco, MAPAV.estado().mov, document.activeElement && document.activeElement.tagName]"))
    tecm(c, 'ArrowRight', mods=9); time.sleep(0.4)
    m4 = mp('Paleta')
    assert m4 == [m3[0] + 100, m3[1] + 20], f'Shift+Alt+→ = 100 px: {m4}'
    # 5. Esc no meio do arrasto = volta (nada grava)
    rP = rotI('Paleta'); g = titulo(rP)
    c.drag([g, (g[0] + 120, g[1] + 60)], cancel=True); time.sleep(0.5)
    assert mp('Paleta') == m4 and caixa(rP)[:2] == m4 and not est()['mov'], f'Esc devia devolver a caixa: {mp("Paleta")} {caixa(rP)}'
    # 6. o lugar volta ao REABRIR
    c.send('Page.reload'); time.sleep(1.0)
    for _ in range(60):
        time.sleep(0.15)
        try:
            if c.js("return !!(MAPAV.on && MAPAV.dados().L && Object.keys(MAPAV.dados().G.nos || {}).length > 2)"):
                break
        except RuntimeError:
            pass
    time.sleep(0.5)
    rP = rotI('Paleta')
    assert mp('Paleta') == m4 and caixa(rP) == [m4[0], m4[1], True], f'reabrir devia trazer a caixa no lugar: {mp("Paleta")} {caixa(rP)}'
    # 7. direito › lugar automático
    c.js(f"MAPAV.focaEm({json.dumps(rP)}); return 1"); time.sleep(0.3)
    c.click(*xy(f'.bx[data-id="{rP}"] > h3'), button='right'); time.sleep(0.4)
    it = c.js("const b = [...document.querySelectorAll('.nmenu.ctxm .nm-it')].find(b => b.querySelector('b').textContent === 'lugar automático'); if (!b) return null; const q = b.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]")
    assert it, 'com lugar escolhido, o direito devia ter "lugar automático"'
    c.click(*it); time.sleep(0.6)
    assert mp('Paleta') is None and not caixa(rotI('Paleta'))[2], f'"lugar automático" devia tirar o lugar: {mp("Paleta")}'
    # 8. a paleta: arrumar o mapa (tira todos)
    for m in ('Paleta', 'Contornar'):
        c.js(f"MAPAV.focaEm({json.dumps(rotI(m))}); return 1"); time.sleep(0.3)
        tecm(c, 'ArrowDown', mods=1); time.sleep(0.4)
        assert mp(m), f'Alt+↓ devia dar um lugar a {m}'
    tecm(c, 'k', mods=2); time.sleep(0.3)
    c.send('Input.insertText', text='arrumar o mapa'); time.sleep(0.3)
    assert est()['pal']['n'] >= 1, 'a paleta devia ter "arrumar o mapa"'
    tecm(c, 'Enter'); time.sleep(0.6)
    assert mp('Paleta') is None and mp('Contornar') is None, f'"arrumar o mapa" devia tirar todos os lugares: {mp("Paleta")} {mp("Contornar")}'
    assert not c.js("return lastOverlays.some(o => o.mp) || Object.values(lastBindings).some(B => ((B && B.shaders) || []).some(x => x.mp))"), 'sobrou lugar escolhido'


# ---------------------------------------------------------------- (revisão do mapa, fase 1, 25/12/2026) os achados A1 a A7: design/revisao-mapa/ACHADOS.md
_REV_FIOS = """(() => { const L = MAPAV.dados().L, ruim = L.avisos.filter(a => /sem caminho/.test(a)), cx = Object.entries({...L.caixas, ...L.sats});
  for (const f of L.fios) for (let i = 1; i < f.pts.length; i++){ const [p, q] = [f.pts[i - 1], f.pts[i]], lx = Math.min(p[0], q[0]), hx = Math.max(p[0], q[0]), ly = Math.min(p[1], q[1]), hy = Math.max(p[1], q[1]);
    for (const [id, b] of cx){ if ((id == f.A && lx >= b.x + b.w - 1) || (id == f.B && hx <= b.x + 1)) continue;
      if (hx > b.x + .5 && lx < b.x + b.w - .5 && hy > b.y + .5 && ly < b.y + b.h - .5) ruim.push(`${f.de}→${f.para} por dentro de ${id}`); } }
  return [...new Set(ruim)]; })()"""   # os fios que passam por dentro de uma caixa (nem a de onde sai, nem a onde chega) ou que ficaram sem caminho


@v6
def t6_mapa_fio_plugue(c):
    """(revisão, A1) o fio não passa por cima de caixa quando o efeito do caminho ganha um movimento: 0, 1 (cada um) e 2 movimentos, com o MIX e as
    três saídas lendo o meio da faixa; tirar os movimentos devolve o mapa de antes, ponto a ponto."""
    c.js(f"""const a = rowOf({KX('Contornar')}), b = rowOf({KX('Matiz')}), s = lastOverlays.find(o => '@' + o.id === a.file), m = newMix('mix', '@' + s.id, [1340, 900]);
      plug('@' + a.id, {{key: chKey(m), port: 'L', idx: 901}}); plug('@' + b.id, {{key: chKey(m), port: 'L', idx: 902}}); newMix('out', '@' + m.id, [1800, 900]); newMix('out', '@' + a.id, [1800, 1300]); MAPAV.refaz(true); return 1""")
    time.sleep(0.6)
    lugar = lambda: c.js("return JSON.stringify(Object.entries(MAPAV.dados().L.caixas).map(([r, b]) => [r, b.x, b.y, b.w, b.h]))")
    n = c.js("const L = MAPAV.dados().L; return [L.fios.length, Object.keys(L.caixas).length]")
    assert n[0] >= 7 and n[1] >= 7, f'a mesa do teste devia ter 7 fios ou mais: {n}'
    l0, r0 = lugar(), c.js(f"return {_REV_FIOS}")
    ruim = {'sem movimento': r0} if r0 else {}
    for nomes in (['Matiz'], ['Contornar'], ['Contornar', 'Matiz']):
        for f in nomes:
            c.js(f"const k = {KX(f)}, x = stackOf(k)[0]; applyPreset(k, 0, x.file.includes('Matiz') ? 'giro' : 'espessura', 'pulsa'); return 1")
        c.js("MAPAV.refaz(true); return 1"); time.sleep(0.4)
        assert c.js("return MAPAV.sh.querySelectorAll('.bx .plug, .bx .pg, .bx .tg').length") >= len(nomes), f'o movimento em {nomes} devia mostrar o plugue'
        r = c.js(f"return {_REV_FIOS}")
        if r:
            ruim['+'.join(nomes)] = r
        c.js("for (const B of Object.values(lastBindings)) for (const x of (B && B.shaders) || []) delete x.mod; sendBindings(true); MAPAV.refaz(true); return 1"); time.sleep(0.4)
    assert not ruim, f'fio por cima de caixa ou sem caminho: {ruim}'
    assert lugar() == l0, 'sem movimento, o mapa devia voltar ao de antes'


@v6
def t6_mapa_teclas_seguras(c):
    """(revisão, A2) com a lista de teclas (?) aberta, nada age no mapa por trás: Shift+Del, 0, setas, Enter e Ctrl+D não fazem nada; o GO e o blackout
    seguem; ? ou Esc fecham e as teclas voltam."""
    foca(c, c.js(f"return {RX('Contornar')}"))
    tecm(c, '?', 'Slash', 191, 8); time.sleep(0.2)
    assert c.js("return MAPAV.estado().aj"), '? devia abrir a lista de teclas'
    g0, f0 = graph(c), c.js("return JSON.stringify(MAPAV.estado().foco)")
    agiu = []
    for nome, a in (('Shift+Del', ('Delete', 'Delete', 46, 8)), ('0', ('0', 'Digit0', 48)), ('→', ('ArrowRight',)), ('Ctrl+D', ('d', None, 0, 2)), ('Z', ('z',)), ('Enter', ('Enter',))):
        tecm(c, *a); time.sleep(0.3)
        e = c.js("return MAPAV.estado()")
        if graph(c) != g0 or json.dumps(e['foco'], separators=(',', ':'), ensure_ascii=False) != f0 or e['painel'] or e['pal']:
            agiu.append(nome); g0, f0 = graph(c), c.js("return JSON.stringify(MAPAV.estado().foco)")
        if e['pal']:
            tecm(c, 'Escape')
    assert not agiu, f'teclas que agiram no mapa por trás da lista: {agiu}'
    c.js("window.__kk = []; window.addEventListener('keydown', window.__kf = e => __kk.push([e.key, e.defaultPrevented])); return 1")   # (chegou no teclado de sempre E ele agiu)
    m0 = c.js("return masterVal()")
    tecm(c, ' ', 'Space', 32); tecm(c, '.', 'Period', 190); time.sleep(0.2)
    kk, m1 = c.js("window.removeEventListener('keydown', __kf); return __kk"), c.js("return masterVal()")
    tecm(c, '.', 'Period', 190); time.sleep(0.2)
    assert kk == [[' ', True], ['.', True]] and m0 > 0 and m1 == 0 and c.js("return masterVal()") == m0, f'GO e blackout deviam seguir com a lista aberta: {kk}, master {m0} → {m1}'
    tecm(c, 'Escape'); time.sleep(0.2)
    assert not c.js("return MAPAV.estado().aj"), 'Esc devia fechar a lista'
    tecm(c, 'z'); time.sleep(0.2)
    assert c.js("return MAPAV.estado().painel") == 'lente', 'fechada a lista, as teclas voltam pro mapa'
    tecm(c, 'z')


@v6
def t6_mapa_gaveta_cenas(c):
    """(revisão, A3) a gaveta Cenas aberta fica com as teclas: as setas não andam no mapa atrás dela e Esc fecha; com um menu aberto por cima, o
    1o Esc fecha só o menu; com o cursor num campo, Esc não fecha a gaveta."""
    aberta = lambda: c.js("return document.body.classList.contains('cn-open')")
    foca(c, c.js(f"return {RX('Contornar')}"))
    f0 = c.js("return JSON.stringify(MAPAV.estado().foco)")
    c.click(*center(c, '#cn-btn')); time.sleep(0.3)
    assert aberta(), 'o nome da cena devia abrir a gaveta'
    tecm(c, 'ArrowRight'); tecm(c, 'ArrowDown')
    assert c.js("return JSON.stringify(MAPAV.estado().foco)") == f0, 'a seta andou no mapa atrás da gaveta'
    p = center(c, '#left .pad[data-sc]')
    c.click(*p, button='right'); time.sleep(0.3)
    assert c.js("return !!document.querySelector('.nmenu')"), 'o direito numa cena devia abrir o menu dela'
    tecm(c, 'Escape'); time.sleep(0.2)
    assert not c.js("return !!document.querySelector('.nmenu')") and aberta(), 'o 1o Esc fecha só o menu'
    c.js("const i = document.createElement('input'); i.id = 'zz-campo'; document.getElementById('left').append(i); i.focus(); return 1")
    tecm(c, 'Escape'); time.sleep(0.2)
    campo = aberta()
    c.js("document.getElementById('zz-campo').remove(); return 1")
    assert campo, 'Esc num campo da gaveta não fecha a gaveta'
    tecm(c, 'Escape'); time.sleep(0.2)
    assert not aberta(), 'Esc devia fechar a gaveta Cenas'
    tecm(c, 'ArrowRight'); time.sleep(0.2)
    assert c.js("return JSON.stringify(MAPAV.estado().foco)") != f0, 'fechada a gaveta, as setas voltam pro mapa'


@v6
def t6_mapa_lista_rola(c):
    """(revisão, A4) a lista de efeitos ROLA com dois dedos (a roda): chega no último, não mexe no mapa atrás, e clicar num item à vista escolhe
    ELE; ↓ e ↑ seguem andando e trazem o escolhido pra vista."""
    foca(c, c.js(f"return {RX('Contornar')}"))
    tecm(c, 'Enter'); time.sleep(0.4)
    its = c.js("return MAPAV.palItens()")
    assert len(its) > 40, f'a lista de efeitos devia ser longa: {len(its)}'
    VE = """const ls = MAPAV.sh.querySelector('.pal .ls').getBoundingClientRect();
      return [...MAPAV.sh.querySelectorAll('.pal .li')].filter(e => { const r = e.getBoundingClientRect(); return r.top >= ls.top - 1 && r.bottom <= ls.bottom + 1; }).map(e => +e.dataset.pi)"""
    v0 = c.js(VE); m = c.js("const r = MAPAV.sh.querySelector('.pal .ls').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]")
    vista = lambda: c.js("const v = MAPAV.estado().vista; return [v.z, v.x, v.y]")
    m0 = vista()
    roda = lambda dy: (c.send('Input.dispatchMouseEvent', type='mouseWheel', x=m[0], y=m[1], deltaX=0, deltaY=dy), time.sleep(0.35))
    roda(260)
    v1 = c.js(VE)
    assert v0[0] == 0 and v1 and v1[0] > v0[0], f'rolar em cima da lista devia andar a lista: {v0[:3]} → {v1[:3]}'
    for _ in range(40):
        if len(its) - 1 in c.js(VE):
            break
        roda(400)
    assert len(its) - 1 in c.js(VE), f'rolando, o último dos {len(its)} devia aparecer: {c.js(VE)[-3:]}'
    roda(2000)   # no fim da lista: o mapa atrás não anda
    assert vista() == m0, f'rolar a lista mexeu no mapa atrás: {m0} → {vista()}'
    alvo = max(j for j, x in enumerate(its[:-20]) if x[0] == its[60][0])   # um EFEITO longe do começo (o fim da lista são as receitas, que não mudam o foco)
    for _ in range(40):
        v = c.js(VE)
        if alvo in v:
            break
        roda(-200 if alvo < v[0] else 200)
    i = alvo
    c.click(*c.js(f"const r = MAPAV.sh.querySelector('.pal [data-pi=\"{i}\"]').getBoundingClientRect(); return [r.left + 200, r.top + r.height / 2]")); time.sleep(0.6)
    nm = c.js("const d = MAPAV.dados(); return (d.G.nos[d.foco.id] || {}).nm")
    assert nm == its[i][1], f'clicar num item da lista rolada devia escolher ELE ({its[i][1]}): {nm}'
    c.js("undo(); return 1"); time.sleep(0.5)
    foca(c, c.js(f"return {RX('Contornar')}"))
    tecm(c, 'Enter'); time.sleep(0.3)
    tecm(c, 'ArrowUp'); time.sleep(0.2)
    assert c.js("return MAPAV.estado().pal.i") == len(its) - 1 and len(its) - 1 in c.js(VE), '↑ no 1o devia ir pro último, à vista'
    tecm(c, 'ArrowDown'); time.sleep(0.2)
    assert c.js("return MAPAV.estado().pal.i") == 0 and 0 in c.js(VE), '↓ no último devia voltar pro 1o, à vista'
    tecm(c, 'Escape')


@v6
def t6_mapa_lista_sem_corte(c):
    """(revisão, A5) nenhum texto cortado nas listas do mapa (quem mexe, ligar um efeito, Ctrl+K) em 1280, 1366 e 1920."""
    CORTE = """return [...MAPAV.sh.querySelectorAll('.pal .li')].filter(e => { const R = e.getBoundingClientRect(); return e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1 ||
      [...e.children].some(x => x.scrollWidth > x.clientWidth + 1 || x.getBoundingClientRect().right > R.right + 1); }).map(e => [...e.children].map(x => x.textContent).join(' | '))"""
    ruim = {}
    try:
        for w, hh in ((1280, 720), (1366, 768), (1920, 1080)):
            c.send('Emulation.setDeviceMetricsOverride', width=w, height=hh, deviceScaleFactor=1, mobile=False); time.sleep(0.4)
            foca(c, c.js(f"return {RX('Contornar')}"), 1)
            for modo in ('mexe', 'ligar', 'pal'):
                c.js(f"MAPAV.act('{modo}'); return 1"); time.sleep(0.3)
                assert c.js("return !!MAPAV.sh.querySelector('.pal .li')"), f'{modo} devia abrir a lista'
                r = c.js(CORTE)
                if r:
                    ruim[f'{w} {modo}'] = [len(r), r[:3]]
                tecm(c, 'Escape'); time.sleep(0.1)
    finally:
        c.send('Emulation.clearDeviceMetricsOverride')
    assert not ruim, f'textos cortados na lista: {ruim}'


@v6
def t6_mapa_liga_no_titulo(c):
    """(revisão, A6) o ■ do título liga e desliga a etapa (inventário, seção 4: o "liga" no título): efeito e fonte; o alvo tem 24 px de largura ou mais;
    2 cliques rápidos não abrem a lente; arrastar por ele move a caixa; o efeito com uma marca (▒, ↺) também tem o ■."""
    rid = _f1_rid(c, 'Contornar')
    off = lambda: c.js(f"const o = lastOverlays.find(x => x.id === {json.dumps(rid)}); return !!(stackOf(chKey(o))[0] || {{}}).off")
    rot = lambda: _f1_rot(c, rid)
    LG = lambda r: mx(c, f'.bx[data-id="{r}"] > h3 [data-lg]') or mx(c, f'.bx[data-id="{r}"] > h3 .lg')
    outra = c.js(f"return {RX('Matiz')}")
    foca(c, outra)
    c.click(*LG(rot())); time.sleep(0.5)
    assert off(), 'clicar no ■ do título devia desligar a etapa'
    assert '‖' in c.js(f"return MAPAV.sh.querySelector('.bx[data-id=\"{rot()}\"] > h3').textContent"), 'desligada, o título mostra ‖'
    c.click(*LG(rot())); time.sleep(0.5)
    assert not off(), 'clicar de novo devia ligar'
    w = c.js(f"const r = MAPAV.sh.querySelector('.bx[data-id=\"{rot()}\"] > h3 [data-lg]').getBoundingClientRect(); return [r.width, r.height]")
    assert w[0] >= 24 and w[1] >= 17, f'o alvo do ■ é pequeno: {w}'
    p = LG(rot())
    c.click(*p); c.click(*p, clicks=2); time.sleep(0.5)
    assert not off() and c.js("return MAPAV.estado().painel") is None, f'2 cliques = desliga e liga, sem abrir a lente: {off()} {c.js("return MAPAV.estado().painel")}'
    p = LG(rot())
    c.drag([p, (p[0] + 60, p[1] + 200)]); time.sleep(0.6)
    assert not off() and c.js(f"return !!(stackOf(chKey(lastOverlays.find(x => x.id === {json.dumps(rid)})))[0] || {{}}).mp"), 'arrastar por ali move a caixa e não desliga'
    c.js("undo(); return 1"); time.sleep(0.5)
    # a fonte
    src = c.js(f"return {RK(SRCK)}")
    sid = c.js(f"return MAPAV.dados().T.un[{json.dumps(src)}].row.id")
    lig = lambda: c.js(f"return JSON.stringify(lastOverlays.map(o => (o.layers || []).filter(L => L.from === '@' + {json.dumps(sid)}).map(L => L.off || 0)))")   # (a fonte sai e volta nas SAÍDAS que a leem)
    a = lig(); c.click(*LG(src)); time.sleep(0.5); b = lig(); c.click(*LG(src)); time.sleep(0.5)
    assert a != b and lig() == a, f'o ■ da fonte devia desligar e ligar: {a} → {b} → {lig()}'
    # a etapa com marca (entrada B): a marca e o ■
    c.js(f"const k = {KX('Matiz')}; stackOf(k)[0].ins = ['@' + ensureRowId(rowOf({SRCK}))]; sendBindings(true); MAPAV.refaz(true); return 1"); time.sleep(0.5)
    r = c.js(f"return {RX('Matiz')}")
    t = c.js(f"const e = MAPAV.sh.querySelector('.bx[data-id=\"{r}\"] > h3'); return [e.textContent, !!e.querySelector('[data-lg]'), e.scrollWidth <= e.clientWidth + 1]")
    assert '▒' in t[0] and t[1] and t[2], f'a etapa com marca devia ter a marca e o ■, sem cortar: {t}'


@v6
def t6_mapa_aviso_saida_nova(c):
    """(revisão, A7) o aviso da saída nova diz onde ela se posiciona, com os nomes que estão na tela: Equipamento › Telão › 3 · saídas."""
    c.js("window.__tt = []; window.__t0 = toast; toast = (t, k) => { __tt.push(String(t)); return __t0(t, k); }; return 1")
    try:
        c.js(f"newMix('out', '@' + ensureRowId(rowOf({SRCK})), [1340, 1500]); return 1"); time.sleep(0.5)
        t = c.js("return __tt.find(x => /saída/.test(x)) || ''")
    finally:
        c.js("toast = __t0; return 1")
    nomes = c.js("return [document.querySelector('#eq-btn').getAttribute('title') || document.querySelector('#eq-btn').textContent, EQ_LIN.find(x => x[0] === 'telao')[1], document.querySelector('#stg-view [data-s=fontes]').textContent]")
    assert 'Equipamento › Telão › ' + nomes[2] in t and 'equipamento' in nomes[0].lower() and nomes[1] == 'Telão', f'o aviso devia citar o caminho da tela {nomes}: {t}'


@v6
def t6_mapa_previa_nao_segura(c):
    """(rodada 5, 2026-12-23; o stress monkey pegou: +700 nós do DOM a cada 100 gestos) a prévia de uma caixa que saiu da vista (a lente
    fechada, a caixa de outra) ficava no PV do mapa pendurada na árvore VELHA e segurava o mapa e a lente inteiros de antes. Abrir e fechar a
    lente de 3 caixas, refazer: nenhum painel nem mapa velho fica vivo depois do GC"""
    _mapa_monta(c)
    est, rot, rid, nome, lente, extra, escolhe, xy = _mapa_aj(c)
    for m in ('Paleta', 'Contornar', 'Grao', 'Paleta'):
        lente(rot(m)); time.sleep(0.3)
        tecm(c, 'Escape'); time.sleep(0.3)
    c.js("MAPAV.liga(false); MAPAV.liga(true); return 1"); time.sleep(0.6)
    c.send('HeapProfiler.collectGarbage'); time.sleep(0.3)
    soltos = []
    for d in c.send('DOM.getDetachedDomNodes').get('detachedNodes', []):
        at = (d.get('treeNode') or {}).get('attributes') or []
        cl = dict(zip(at[::2], at[1::2])).get('class', '')
        if cl.split(' ')[0] in ('painel', 'rola', 'mapa'):
            soltos.append(cl)
    assert not soltos, f'pedaços do mapa velho seguem vivos (presos pelas prévias?): {soltos}'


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
        _mapa_monta(c, f"""const vm = lastMedia.find(m => m.kind === 'video') || {{}}, vf = vm.file; window.__vid = vf; delete vm.bounce;   // (A8: o vídeo com "rebater" trava a marca — a mídia de cada PC é uma)
          window.__vidId = 'c' + rid(); window.__imgId = 'c' + rid();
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
        # entrar no mix 
        mx = c.js("""const m = lastOverlays.find(o => o.kind === 'mix'); if (!m) return null;
          return [chKey(m), mixName(m)]""")
        assert mx, 'a cena devia ter um mixer'
        time.sleep(0.4)
        direito(cont); item('entrar no mix'); item(mx[1])
        assert c.js(f"return rowOf({json.dumps(mx[0])}).layers.some(L => L.from === '@{crid}')"), '"entrar no mix" devia ligar o Contornar numa entrada do mixer'
        time.sleep(0.3); cont = rot('Contornar')   # (rodada 6) entrar no mix reordena as faixas (pela ordem das entradas): a letra pode mudar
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


# ---------------------------------------------------------------- /v6 migracao 4: sem filhos (teclas no card) + a roda
@v6
def t6_teclas_no_card(c):
    """/v6: SEM filhos — a escolha do Contornar (fundo: imagem | preto) vira TECLAS no proprio card; clique troca o valor; o MIDI (trig) segue.
    (rodada 5) as teclas = as opções da LINHA da escolha no mapa (caixa e lente)"""
    r = c.js(f"return {RX('Contornar')}")
    k = c.js(f"return {KX('Contornar')}")
    x = c.js(f"""const n = MAPAV.dados().G.nos[{json.dumps(r)}], i = n.cs.findIndex(q => q.os); return i < 0 ? null : [i, n.cs[i]._o.kn, n.cs[i].os]""")
    assert x and len(x[2]) >= 2, f'o Contornar nao tem a linha de teclas (escolha): {r} {x}'
    ci, n = x[0], x[1]
    foca(c, r, ci, 'lente')
    v0 = c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, {json.dumps(n)})")
    other = c.js(f"const L = [...MAPAV.sh.querySelectorAll('.painel [data-k=\"{r}|{ci}\"] [data-op]')]; return L.findIndex(e => !e.classList.contains('on'))")
    assert other is not None and other >= 0, 'a linha da escolha sem as teclas das opções'
    c.click(*mx(c, f'.painel [data-k="{r}|{ci}"] [data-op="{other}"]'))
    time.sleep(0.4)
    v1 = c.js(f"const s = stackOf({json.dumps(k)})[0]; return fxVal({json.dumps(k)}, s, {json.dumps(n)})")
    assert v1 != v0, f'a tecla nao trocou a escolha: {v0} -> {v1}'
    assert c.js(f"const e = MAPAV.sh.querySelector('.painel [data-k=\"{r}|{ci}\"] [data-op=\"{other}\"]'); return !!e && e.classList.contains('on')"), 'a tecla clicada nao acendeu'
    sid = c.js(f"return stackOf({json.dumps(k)})[0].id || 0")
    tid = f"bar:{k}:{sid}:{n}"
    assert c.js(f"return (CTRL[{json.dumps(tid)}] || {{}}).kind") == 'trig', f'a escolha nao esta no MIDI: {tid}'


@v6
def t6_roda_vazio(c):
    """/v6: 2 cliques no VAZIO abrem a roda; escolher um atomo = no' novo ALI (sem entrada). (rodada 5) o vazio do canvas saiu: o que nasce
    SEM ENTRADA vem da paleta (Ctrl+K › "receita solta") e aparece no mapa"""
    assert c.js("return lastRecipes.length"), 'sem receitas (shaders/receitas) pra testar'
    n0 = c.js("return lastOverlays.length")
    tecm(c, 'k', mods=2)
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'tudo', f'Ctrl+K devia abrir a paleta: {c.js("return MAPAV.estado()")}'
    c.send('Input.insertText', text='receita solta')
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, 'a paleta devia ter as receitas soltas'
    tecm(c, 'Enter')
    time.sleep(0.6)
    r = c.js(f"""const nv = lastOverlays.slice({n0}), d = MAPAV.dados(), vis = new Set([...Object.keys(d.G.nos), ...d.G.soltos].map(r => d.T.un[r].key));
      return [lastOverlays.length, nv.filter(o => !nodeKeyOfRef(o.file)).length, nv.filter(o => !vis.has(chKey(o))).map(chKey)]""")
    assert r[0] > n0, 'escolher na paleta nao criou o no'
    assert r[1] == 1, f'a corrente nova devia nascer SEM ENTRADA (o 1o no sem fio): {r}'
    assert not r[2], f'o no novo devia aparecer no mapa (caixa ou solto): {r[2]}'


@v6
def t6_roda_no_fio(c):
    """/v6: 2 cliques no CABO abrem a roda "no fio"; o atomo escolhido entra NO MEIO do fio. (rodada 5) no mapa = foco na FONTE + Enter
    (ligar depois desta etapa): o novo entra no meio do fio, quem lia a fonte passa a ler ele"""
    out = c.js(f"return {OUTK()}")
    src = c.js(f"return {SRCK}")
    assert out and src, f'sem o fio fonte -> saida: {src} {out}'
    foca(c, RK(json.dumps(src)))
    assert c.js("return MAPAV.estado().foco.key") == src, 'o foco nao foi pra fonte'
    tecm(c, 'Enter')
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', f'Enter devia abrir a lista dos efeitos: {c.js("return MAPAV.estado()")}'
    c.send('Input.insertText', text='Grão')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    r = c.js(f"const o = rowOf({json.dumps(out)}), sk = nodeKeyOfRef(o.layers[0].from); return [sk, atomNode(sk), nodeKeyOfRef(rowOf(sk).file)]")
    assert r[1] and r[2] == src, f'o atomo nao entrou no meio do fio (fonte -> atomo -> saida): {r}'


@v6
def t6_lista_arrasta_pro_card(c):
    """/v6: um atomo da lista ARRASTADO ate' um card (zona acesa) = no' novo DEPOIS dele. (rodada 5) = foco no card + Enter + o efeito"""
    mid = c.js(f"return rowOf({KX('Matiz')}).id")
    c.click(*caixa(c, c.js(f"return {RX('Matiz')}")))
    time.sleep(0.4)
    assert c.js(f"return MAPAV.estado().foco.key") == c.js(f"return {KX('Matiz')}"), 'o clique no card nao pos o foco nele'
    n0 = c.js("return lastOverlays.length")
    tecm(c, 'Enter')
    time.sleep(0.3)
    c.send('Input.insertText', text='Grão')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    r = c.js("const o = lastOverlays[lastOverlays.length - 1]; return [lastOverlays.length, o.file]")
    assert r[0] == n0 + 1 and r[1] == '@' + mid, f'nao virou um no depois do Matiz: {r}'


# ---------------------------------------------------------------- o JOGO e' o principal: os gestos do v5 que faltavam no t6
@v6
def t6_teclado(c):
    """/v6: Delete apaga o escolhido e Ctrl+Z volta; Ctrl+D copia o escolhido (sem fios). (rodada 5) no mapa: Del solta o MOVIMENTO do
    controle (nunca apaga a etapa), Shift+Del apaga a etapa em foco, Ctrl+Z volta, Ctrl+D duplica a etapa em foco (a cópia fica em foco).
    O Ctrl+A / seleção de vários era do canvas (o mapa age na etapa em foco)."""
    n0 = c.js("return lastOverlays.length")
    k = c.js(f"return {KX('Matiz')}")
    c.click(*caixa(c, c.js(f"return {RX('Matiz')}")))
    time.sleep(0.5)
    assert c.js("return MAPAV.estado().foco.key") == k, 'clique nao escolheu'
    tecm(c, 'Delete')
    time.sleep(0.4)
    assert c.js("return lastOverlays.length") == n0, 'Delete sozinho apagou a etapa (devia só soltar o movimento)'
    tecm(c, 'Delete', mods=8)
    time.sleep(0.5)
    assert c.js("return lastOverlays.length") == n0 - 1, 'Shift+Delete nao apagou a etapa'
    tecm(c, 'z', mods=2)
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0, 'Ctrl+Z nao trouxe de volta'
    c.click(*caixa(c, c.js(f"return {RX('Matiz')}")))
    time.sleep(0.5)
    tecm(c, 'd', mods=2)
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0 + 1, 'Ctrl+D nao copiou'
    r = c.js("const o = lastOverlays[lastOverlays.length - 1]; return [chKey(o), nodeKeyOfRef(o.file) || null]")
    assert r[1] is None, f'a copia devia nascer sem fios: {r}'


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


def _f2_knob(c, f):   # (rodada 5) o 1o KNOB (não a opacidade) da caixa do átomo f no mapa: [rótulo, ci, id do alvo MIDI]
    r = c.js(f"return {RX(f)}")
    ci, kid = c.js(f"""const n = MAPAV.dados().G.nos[{json.dumps(r)}], i = n.cs.findIndex(k => k._o.kn && k._o.kn !== 'opacity' && !k.os);
      return [i, i < 0 ? null : n.cs[i]._o.id]""")
    assert kid, f'a caixa {r} ({f}) sem knob no mapa'
    return r, ci, kid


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
    kr, kci, kid = _f2_knob(c, 'Matiz')
    lab = c.js(f"return alvoNome({json.dumps(kid)})")   # "matiz do Matiz"
    c.click(*linha(c, kr, kci))   # (rodada 5) a LINHA do knob no mapa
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
    kid = _f2_knob(c, 'Matiz')[2]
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
    kr, kci, kid = _f2_knob(c, 'Matiz')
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
    # (rodada 5) a peça do MIDI ligada aparece NA LINHA do controle no mapa (era o selo embaixo do módulo, de longe)
    c.js(f"MIDI.scenes[activeScene] = {{ 'cc/1/47': {json.dumps(kid)} }}; saveMidi(); openDrawer(''); MAPAV.refaz(true); return 1")
    time.sleep(0.8)
    if os.environ.get('SHOT2'):
        c.js("MIDI.scenes[activeScene]['note/1/1'] = 'blackout'; saveMidi(); return 1"); time.sleep(0.4)
        open(os.environ['SHOT2'], 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
    r = c.js(f"const e = MAPAV.sh.querySelector('[data-k=\"{kr}|{kci}\"]'); return e ? e.textContent : null")
    assert r and 'knob 5 do meio' in r, f'a linha do knob no mapa devia dizer a peça do MIDI ligada (knob 5 do meio): {r}'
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
    """/v6 (REPAGINADA 2026-11-27, as macros: "viram o modulo MAO"): a MAO tem 4 faders M1-M4 e 4 pads. Arrastar o fader muda a macro; o
    knob segue a macro (faixa de/ate' dentro da MAO); o pad manda pad:N na hora; tirar a MAO solta os knobs. (rodada 5) a MÃO mora no Q
    (a ação "MÃO" cria e abre a lente dela): o fader e o pad são LINHAS da lente; o knob liga pelo L ("quem mexe aqui"); Shift+Del tira o bloco"""
    c.js("MAPAV.act('mao'); return 1")
    time.sleep(0.8)
    assert c.js("return [maoStore().length, ctlStore().filter(c => isMaoId(c.id)).length].join()") == '1,4', 'a MAO nao nasceu inteira'
    e = c.js("return MAPAV.estado()")
    assert e['painel'] == 'qml' and (e['bloco'] or {}).get('tipo') == 'mao' and len(e['ql']['linhas']) >= 8, f'a ação MÃO devia abrir a lente dela no Q: {e}'
    c.js("newMao([0, 0]); return 1")
    assert c.js("return maoStore().length") == 1, 'so\' uma MAO por cena'
    b = c.js("const e = MAPAV.sh.querySelector('.painel [data-q=\"1\"] .bar'); if (!e) return null; const r = e.getBoundingClientRect(); return [r.x, r.y + r.height / 2, r.width]")
    assert b, 'a linha do fader M2 sem a barra'
    c.drag([(b[0] + b[2] * 0.1, b[1]), (b[0] + b[2] * 0.6, b[1]), (b[0] + b[2] * 0.97, b[1])])
    time.sleep(0.4)
    assert c.js("return macroV[1]") > 0.8, f'arrastar o fader M2 devia subir a macro: {c.js("return macroV")}'
    c.js("window.__grid = []; const f0 = window.fetch; window.fetch = (u, o) => { if (String(u).includes('/grid')) __grid.push(o && o.body); return f0(u, o); }; return 1")
    c.click(*_f2_qx(c, 4))
    time.sleep(0.4)
    assert any('pad:1' in (x or '') for x in c.js("return __grid")), 'o pad 1 nao mandou o evento'
    kr, kci, kid = _f2_knob(c, 'Matiz')
    k = c.js(f"return {KX('Matiz')}"); kn = c.js(f"return knobsOf(stackOf({json.dumps(k)})[0].file).find(n => n !== 'opacity')")
    tecm(c, 'Escape'); tecm(c, 'Escape')   # (fecha a lente da MÃO: qml -> qm -> nada)
    foca(c, kr, kci)
    tecm(c, 'l')
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'mexe', f'L devia abrir "quem mexe aqui": {c.js("return MAPAV.estado()")}'
    c.send('Input.insertText', text='fader M1')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    assert _f2_mv(c, k, kn) == 'mao-m1', f'o knob devia seguir o M1: {_f2_mv(c, k, kn)!r}'
    e = _f2_q(c, 'mao')
    assert any(t.startswith('faixa:') for t in e['ql']['linhas']), f'a faixa do M1 devia aparecer na lente da MÃO: {e["ql"]}'
    tecm(c, 'Delete', mods=8)
    time.sleep(0.7)
    r = c.js(f"return [maoStore().length, ctlStore().filter(c => isMaoId(c.id)).length]") + [_f2_mv(c, k, kn)]
    assert r == [0, 0, ''], f'Shift+Del no bloco devia tirar a MAO e soltar o knob: {r}'


@v6
def t6_envelope_e2(c):
    """/v6 (REPAGINADA 2026-11-27, E2): o GATILHO (entrada de evento) do envelope; o evento sem modulo (secao) vira o NOME do gatilho; o
    gatilho e' alvo. (rodada 5) no Q: o bloco do envelope diz o gatilho ("envelope · seção drop"), a lente dele tem a linha "quando" com o
    evento, e a lista dessa linha troca o evento (o gatilho recebe qualquer evento)"""
    for f, i, p in (('Matiz', 0, 'pulsa'), ('Contornar', 1, 'drop')):
        c.js(f"const k = {KX(f)}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[{i}], '{p}'); cvSig = ''; renderBoxes(); return 1")
        time.sleep(0.5)
    c.js("MAPAV.act('qm'); return 1")
    time.sleep(0.5)
    e = c.js("return MAPAV.estado()")
    assert e['painel'] == 'qm' and len([b for b in e['blocos'] if b.startswith('c:')]) == 2, f'os 2 envelopes deviam estar no Q: {e}'
    tx = c.js("return [...MAPAV.sh.querySelectorAll('.nq')].map(e => e.textContent).join(' | ')")
    assert 'envelope · kick' in tx and 'envelope · seção drop' in tx, f'o bloco devia dizer o gatilho (o evento sem modulo vira o nome): {tx}'
    cid = c.js(f"const k = {KX('Contornar')}; return Object.values(stackOf(k)[0].mod || {{}})[0].id")
    e = _f2_q(c, 'c:' + cid)
    li = e['ql']['linhas']
    assert 'lista:quando' in li, f'a lente do envelope sem a linha do gatilho (quando): {li}'
    i = li.index('lista:quando')
    assert 'seção drop' in c.js(f"return MAPAV.sh.querySelector('.painel [data-q=\"{i}\"]').textContent"), 'a linha "quando" devia mostrar a seção drop'
    for _ in range(i - e['ql']['ci']):
        tecm(c, 'ArrowDown')
    assert c.js("return MAPAV.estado().ql.ci") == i, f'nao cheguei na linha quando: {c.js("return MAPAV.estado().ql")}'
    tecm(c, 'Enter')
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'opcao', 'Enter na linha "quando" devia abrir a lista dos eventos'
    c.send('Input.insertText', text='caixa')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.5)
    ev = c.js(f"return ((ctlStore().find(q => q.id === {json.dumps(cid)}).mod.sinal || {{}}).ev || {{}}).src")
    assert ev == 'caixa', f'o gatilho devia receber o evento escolhido (caixa): {ev}'


@v6
def t6_peles(c):
    """/v6 (PELES 2026-11-27, "faça todas podendo mudar" + "faça tudo escuro"): trocar a pele na hora (lembrada); cada pele desenha sem
    erro e e' ESCURA (corpo dos modulos); 'Hoje' volta ao de sempre. (rodada 5) a troca vem da paleta (Ctrl+K › pele; era o ⋯ do canvas);
    o contraste por pele (skinContrast) media o desenho do G6 e saiu com ele: aqui fica o "escura" e o mapa seguir desenhando"""
    ids = c.js("return Object.keys(SKINS)")
    assert len(ids) >= 10, ids
    tecm(c, 'k', mods=2)
    time.sleep(0.3)
    c.send('Input.insertText', text='pele ' + c.js("return SKINS.neon.nome"))
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, 'a paleta devia listar as peles'
    tecm(c, 'Enter')
    time.sleep(0.6)
    assert c.js("return [document.body.dataset.skin, document.body.classList.contains('skinned'), LS.get('v6skin', '')].join()") == 'neon,true,neon', 'a paleta nao trocou a pele'
    LUM = """const g = document.createElement('canvas').getContext('2d'), L = col => { g.clearRect(0, 0, 1, 1); g.fillStyle = '#000'; g.fillStyle = col; g.fillRect(0, 0, 1, 1);
      const [r, gg, b] = [...g.getImageData(0, 0, 1, 1).data].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * gg + 0.0722 * b; };"""
    for sk in ids:
        c.js(f"setSkin({json.dumps(sk)}); return 1")
        time.sleep(0.4)
        if sk != 'atual':
            dk = c.js(LUM + " return SK.mod ? [L(SK.mod.base[0]), L(SK.mod.base[1])] : null")
            assert dk and max(dk) < 0.2, f'{sk}: os modulos deviam ser escuros: {dk}'
        assert c.js("return Object.keys(MAPAV.dados().G.nos).length > 0 && MAPAV.sh.querySelectorAll('.bx').length > 0"), f'{sk}: o mapa parou de desenhar'
    c.js("setSkin('atual'); return 1")
    time.sleep(0.4)
    assert c.js("return [document.body.dataset.skin, document.body.classList.contains('skinned'), !!SK.mod].join()") == 'atual,false,false', 'Hoje devia voltar ao de sempre'


@v6
def t6_inverter_alterador(c):
    """/v6 (2026-11-26, pedido: "botao no envelope pra inverter o sinal: o que sobe no kick passa a descer"): inverter vira a faixa de TODAS
    as ligacoes (de > ate'); ligacao nova de um invertido ja' nasce invertida; de novo = volta; (2026-12-02) a tecla ⇅ de CADA linha inverte
    so' aquela ligacao. (rodada 5) o ⇅ mora em cada linha de faixa da lente do bloco no Q; o "inverter todas" de cima do alterador era do
    canvas e não tem tecla no Q (aqui pelo ctlInvert, a mesma regra)"""
    k = c.js(f"return {KX('Matiz')}")
    kn = c.js(f"const k = {json.dumps(k)}, n = knobsOf(stackOf(k)[0].file)[0]; applyPreset(k, 0, n, 'pulsa'); cvSig = ''; renderBoxes(); return n")
    time.sleep(0.6)
    cid = _f2_mv(c, k, kn)
    lohi = lambda: c.js(f"return mvUseLoHi(ctlRowsOf({json.dumps(cid)})[0])")
    lo, hi = lohi()
    assert lo < hi, f'o pulsa devia nascer subindo: {lo} {hi}'
    c.js(f"ctlInvert({json.dumps(cid)}); return 1")
    time.sleep(0.4)
    lo2, hi2 = lohi()
    assert abs(lo2 - hi) < 1e-3 and abs(hi2 - lo) < 1e-3, f'inverter nao virou a faixa: {lo},{hi} -> {lo2},{hi2}'
    assert c.js(f"return ctlInverted({json.dumps(cid)})"), 'o alterador nao ficou invertido'
    c.js(f"const k = {KX('Contornar')}; linkMv(k, 0, knobsOf(stackOf(k)[0].file)[0], {json.dumps(cid)}); return 1")
    time.sleep(0.4)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert len(r) == 2 and all(a > b_ for a, b_ in r), f'a ligacao nova de um invertido devia nascer invertida: {r}'
    c.js(f"ctlInvert({json.dumps(cid)}); return 1")
    time.sleep(0.4)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert all(a < b_ for a, b_ in r), f'a 2a vez nao voltou ao normal: {r}'
    # o ⇅ da 2a linha de faixa (na lente do bloco) inverte SO' ela
    e = _f2_q(c, 'c:' + cid)
    fx = [i for i, t in enumerate(e['ql']['linhas']) if t.startswith('faixa:')]
    assert len(fx) == 2, f'a lente do bloco devia ter uma linha de faixa por ligacao: {e["ql"]}'
    c.click(*_f2_qx(c, fx[1], ' [data-qa="inv"]'))
    time.sleep(0.5)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert r[0][0] < r[0][1] and r[1][0] > r[1][1], f'o ⇅ da 2a linha devia inverter SO ela: {r}'
    assert not c.js(f"return ctlInverted({json.dumps(cid)})"), 'com uma so invertida o alterador nao esta invertido'
    assert c.js(f"return MAPAV.sh.querySelector('.painel [data-q=\"{fx[1]}\"] [data-qa=\"inv\"]').classList.contains('on')"), 'o ⇅ invertido devia acender'
    c.click(*_f2_qx(c, fx[1], ' [data-qa="inv"]'))
    time.sleep(0.5)
    r = c.js(f"return ctlRowsOf({json.dumps(cid)}).map(u => mvUseLoHi(u))")
    assert all(a < b_ for a, b_ in r), f'de novo = volta ao normal: {r}'


@v6
def t6_forca_no_fader(c):
    """/v6 (2026-12-18, pedido: "mudar opacidade por força nos modulos que tem essa propriedade"): o fader = a FORCA onde ela e' o "quanto" (o
    knob dela sai da fileira); o alterador e o arrasto mexem nela; a opacidade so' aparece, como knob, em cena antiga que a deixou mexida; quem
    desenha (Linhas), a forca de dois lados (Torcer) e o Brilhar (// fader: opacidade) seguem com a opacidade. (rodada 5) o fader = a 1a LINHA
    da caixa no mapa (faderDe), arrastada na lente; o alterador liga pelo L nela (o cabo até a tela do módulo era do canvas)"""
    k = c.js(f"return {KX('Matiz')}"); K = json.dumps(k); R = RK(K)
    def vira(f, extra=''):
        c.js(f"const s = stackOf({K})[0]; s.file = 'presets/atomos/{f}.frag'; s.fx = {{}}; s.opacity = 1; delete s.mod; {extra}; sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return 1")
        time.sleep(0.6)
        return c.js(f"""const n = MAPAV.dados().G.nos[{R}], cs = n.cs || [];
          return {{ id: cs[0]._o.kn, kn: cs.slice(1).filter(q => !q.os && q._o.kn).map(q => q._o.kn), lbl: cs[0].n }}""")
    for f, kn in (('Onda', ['tamanho', 'velocidade']), ('Esticar', [])):
        r = vira(f)
        assert r['id'] == 'forca' and r['kn'] == kn and r['lbl'] == 'força', f'{f}: o fader devia ser a forca: {r}'
    for f in ('Linhas', 'Torcer', 'Matiz', 'Raios', 'Vinheta', 'Grao', 'Afiar', 'Paleta', 'Tingir', 'Niveis', 'Limiar'):
        r = vira(f)
        assert r['id'] == 'opacity' and 'opacity' not in r['kn'] and r['lbl'] != 'força', f'{f}: o fader devia seguir a opacidade: {r}'
        assert f in ('Linhas', 'Torcer', 'Matiz') or 'forca' in r['kn'], f'{f}: a forca devia seguir knob: {r}'
    def arrasta(de, ate):   # a barra do fader (linha 0) na lente
        foca(c, R, 0, 'lente')
        b = c.js(f"const d = MAPAV.dados(), r = {R}, e = MAPAV.sh.querySelector(`.painel [data-k=\"${{r}}|0\"] .bar`); if (!e) return null; const q = e.getBoundingClientRect(); return [q.x, q.y + q.height / 2, q.width]")
        assert b, 'a lente sem a barra do fader'
        c.drag([(b[0] + b[2] * de, b[1]), (b[0] + b[2] * (de + ate) / 2, b[1]), (b[0] + b[2] * ate, b[1])]); time.sleep(0.5)
        tecm(c, 'Escape')
    # Brilhar: a forca e' knob e o som pode mexer nela com o fader LIVRE
    r = vira('Brilhar', "s.opacity = 0.8; s.mod = { forca: { b: ['agudo'], lo: 0, hi: 0.46, modo: 'segue', seg: { a: 10, r: 200 }, id: 'brl' } }")
    assert r['id'] == 'opacity' and r['kn'] == ['forca', 'limiar', 'tamanho'] and r['lbl'] != 'força', f'Brilhar: o fader e a opacidade, a forca e knob: {r}'
    arrasta(0.8, 0.3)
    v = c.js(f"const s = stackOf({K})[0]; return [s.opacity, (s.mod.forca || {{}}).id]")
    assert v[0] < 0.7 and v[1] == 'brl', f'com o som na forca, o fader do Brilhar devia mexer na opacidade: {v}'
    r = vira('Onda', 's.fx = { forca: 0.5 }')
    arrasta(0.5, 0.15)
    v = c.js(f"const s = stackOf({K})[0]; return [s.fx.forca, s.opacity ?? 1]")
    assert v[0] < 0.4 and v[1] == 1, f'arrastar o fader devia baixar a forca, nao a opacidade: {v}'
    # cena antiga: a opacidade mexida aparece como knob, com o valor; em 100% (e sem alterador) some
    assert 'opacity' in vira('Onda', 's.opacity = 0.4')['kn'], 'a opacidade guardada ficou escondida'
    c.js(f"const n = MAPAV.dados().G.nos[{R}], q = n.cs.find(q => q._o.kn === 'opacity'); q._o.set(1); sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return 1"); time.sleep(0.6)
    assert 'opacity' not in c.js(f"return MAPAV.dados().G.nos[{R}].cs.map(q => q._o.kn)"), 'de volta em 100%, o knob da opacidade devia sumir'
    # o alterador ligado no FADER (L na linha 0) = a forca
    c.js(f"const k = {KX('Contornar')}; applyPreset(k, 0, knobsOf(stackOf(k)[0].file)[0], 'pulsa'); cvSig = ''; renderBoxes(); return 1"); time.sleep(0.7)
    c.js(f"delete stackOf({K})[0].mod; sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return 1"); time.sleep(0.5)
    foca(c, R, 0)
    tecm(c, 'l')
    time.sleep(0.3)
    c.send('Input.insertText', text='já na cena')
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, 'o L devia oferecer o alterador que já está na cena'
    tecm(c, 'Enter')
    time.sleep(0.6)
    r = c.js(f"return Object.keys(stackOf({K})[0].mod || {{}})")
    assert r == ['forca'], f'o alterador ligado no fader devia mexer na forca: {r}'


@v6
def t6_sem_fim(c):
    """/v6 (2026-12-18, pedido: "o girar do polar com algum modulador seja capaz de girar infinito"): a tecla ∞ so' aparece na linha de um knob que
    fecha a volta (// volta: do atomo), marca SO' aquela ligacao (gira = 1), sobrevive a mudar o alterador e nao vai junto pra ligacao nova.
    (rodada 5) as linhas = as faixas da lente do bloco no Q"""
    k = c.js(f"const k = {KX('Matiz')}, s = stackOf(k)[0]; s.file = 'presets/atomos/Polar.frag'; s.fx = {{ giro: 0.5 }}; delete s.mod; applyPreset(k, 0, 'giro', 'respira'); cvSig = ''; renderBoxes(); return k")
    time.sleep(0.6)
    cid = _f2_mv(c, k, 'giro')
    c.js(f"const k = {KX('Contornar')}; linkMv(k, 0, knobsOf(stackOf(k)[0].file)[0], {json.dumps(cid)}); return 1")
    time.sleep(0.6)
    e = _f2_q(c, 'c:' + cid)
    fx = [i for i, t in enumerate(e['ql']['linhas']) if t.startswith('faixa:')]
    rows = c.js(f"return {json.dumps(fx)}.map(i => {{ const e = MAPAV.sh.querySelector(`.painel [data-q=\"${{i}}\"]`); return [e.textContent.includes('Polar'), !!e.querySelector('[data-qa=\"gira\"]')]; }})")
    assert len(rows) == 2 and all(p == g for p, g in rows), f'a tecla ∞ so no knob que fecha a volta: {rows}'
    i = fx[[p for p, _ in rows].index(True)]
    MOD = f"return stackOf({json.dumps(k)})[0].mod.giro"
    antes = c.js(MOD)
    c.click(*_f2_qx(c, i, ' [data-qa="gira"]'))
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
    _f2_q(c, 'c:' + cid)
    c.click(*_f2_qx(c, i, ' [data-qa="gira"]'))
    time.sleep(0.5)
    assert 'gira' not in c.js(MOD), 'de novo = volta a ser vai e volta'


@v6
def t6_trocar_fonte(c):
    """/v6 (2026-11-26, pedido: "trocar a fonte de algo que ja' existe direto no canvas"): a lista de TODAS as fontes (a que toca marcada);
    escolher outra = ela entra no LUGAR da que estava; Esc fecha. (rodada 5) no mapa = a caixa da fonte + a ação "trocar a fonte" (a lente
    também abre pela linha dela)"""
    src = c.js(f"return {SRCK}")
    foca(c, RK(json.dumps(src)))
    c.js("MAPAV.act('fonte'); return 1")
    time.sleep(0.4)
    p = c.js("return MAPAV.estado().pal")
    n_src, has = c.js(f"return [srcItems().length, srcItems().some(x => x[0] === rowOf({json.dumps(src)}).file)]")
    assert p and p['modo'] == 'fonte' and p['n'] == n_src, f'trocar a fonte devia abrir a lista de TODAS as fontes ({n_src}): {p}'
    li = c.js("return [...MAPAV.sh.querySelectorAll('.pal .li')].map(e => e.textContent)")
    if has and n_src <= 12:
        assert sum('agora' in t for t in li) == 1, f'a que toca devia vir marcada: {li}'
    i = next((j for j, t in enumerate(li) if 'agora' not in t), None)
    if i is not None:
        sid, f0 = c.js(f"const o = rowOf({json.dumps(src)}); return [o.id, o.file]")
        c.js("tpCfg.quant = ''; return 1")
        c.click(*mx(c, '.pal .li', i))
        time.sleep(0.8)
        f1 = c.js(f"return rowById({json.dumps(sid)}).file")
        assert f1 != f0, 'escolher outra fonte nao trocou o leitor'
    else:
        print("      (nenhuma outra fonte no ambiente: a troca em si nao foi testada)")
        tecm(c, 'Escape')
        time.sleep(0.3)
        assert not c.js("return MAPAV.estado().pal"), 'Esc nao fechou a lista'


@v6
def t6_cabecalho_colunas(c):
    """(2026-12-25, rodada 6c, escolha dele: C) o cabeçalho = 4 colunas no passo do mapa: a CENA e os NÍVEIS começam na borda de uma coluna de caixas,
    nada sai da janela nem é cortado, com os nomes compridos e o aviso da proteção ligado"""
    try:
        for w in (1920, 1366, 1280, 1150):
            c.send('Emulation.setDeviceMetricsOverride', width=w, height=700, deviceScaleFactor=1, mobile=False); time.sleep(0.4)
            r = c.js("""const R = e => e.getBoundingClientRect(), T = document.getElementById('top'), q = s => document.querySelector(s);
              q('#cn-name').textContent = 'uma cena de nome bem comprido mesmo'; renderLimit({ g: 1, why: 'flash', piscadas: 6 });
              const cols = [...T.children].map(e => R(e).left), fora = [...T.querySelectorAll('.btn, #blk, #cue-tag, .fader, .f-lb, .f-val, .tc-t > b, #m-sec')]
                .filter(e => { const p = R(e.closest('#top > *')), x = R(e); return x.right > Math.min(innerWidth, p.right) + 1 || x.left < p.left - 1 || (e.matches('.f-lb') && e.scrollWidth > e.clientWidth); }).map(e => e.id || e.className);
              return [cols, fora, R(T).bottom, R(document.getElementById('mapa')).top, R(document.getElementById('mapa')).right <= innerWidth + 1]""")
            assert len(r[0]) == 4 and all((x - 8) % 208 == 0 for x in r[0]), f'{w}: colunas fora do passo do mapa (8 + 208·n): {r[0]}'
            assert not r[1] and abs(r[2] - r[3]) <= 1 and r[4], f'{w}: cortado ou fora da coluna: {r}'
    finally:
        c.js("renderLimit({ g: 1, why: '' }); document.getElementById('cn-name').textContent = noAr || '—'; return 1")
        c.send('Emulation.clearDeviceMetricsOverride'); time.sleep(0.3)


@v6
def t6_modo_unico(c):
    """/v6 (2026-11-26, pedido: "abandonar o TOCAR: toca nessa tela mesmo, tipo um VCV"): sem TOCAR|MONTAR, F1 nao muda nada, sem o botao
    MISTURA (o mixer vem da paleta), SOCORRO = so' o icone sem tampa. (rodada 5) a tela = o mapa"""
    r = c.js("return [document.body.dataset.mode, !!document.getElementById('mode-seg'), !!document.getElementById('add-mix'), document.getElementById('sos-btn').textContent.replace(/\\d+/g, '').trim(), !!document.getElementById('sos-btn').dataset.guard]")
    assert r == ['montar', False, False, '', False], f'modo unico / barra: {r}'
    c.key('F1')
    time.sleep(0.3)
    assert c.js("return document.body.dataset.mode === 'montar' && document.getElementById('mapa').getBoundingClientRect().width > 300"), 'F1 mexeu na tela'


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
            if c.js("return typeof MAPAV !== 'undefined' && MAPAV.on && typeof lastScenes !== 'undefined' && lastScenes.length > 0"):   # (rodada 5: o mapa no lugar do G6)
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
    """/v6: ENTER abre a lista de modulos; Esc fecha; escolher = o no' nasce ali. (rodada 5) no mapa o Enter abre a lista dos efeitos que
    ligam DEPOIS da etapa em foco (Shift+Enter = em paralelo); Esc fecha sem mudar nada (escolher: t6_lista_arrasta_pro_card)"""
    foca(c, c.js(f"return {RX('Matiz')}"))
    n0 = c.js("return lastOverlays.length")
    for mods, modo in ((0, 'ligar'), (8, 'paralelo')):
        tecm(c, 'Enter', mods=mods)
        time.sleep(0.3)
        p = c.js("return MAPAV.estado().pal")
        assert p and p['modo'] == modo and p['n'] > 5, f'Enter (mods {mods}) devia abrir a lista "{modo}": {p}'
        tecm(c, 'Escape')
        time.sleep(0.3)
        assert not c.js("return MAPAV.estado().pal"), 'Esc nao fechou a lista'
    assert c.js("return lastOverlays.length") == n0, 'abrir e fechar a lista mudou a mesa'


@v6
def t6_mascara_vira_no(c):
    """/v6: o no' recebe uma MASCARA; ela vira um no' de mascara ligado na 'másc' dele. (rodada 5) no mapa = a etapa em foco + Ctrl+K ›
    "máscara: só onde ela acha" › a máscara (era soltar o átomo na zona do canvas); o nó da máscara aparece no mapa"""
    k = c.js(f"return {KX('Matiz')}")
    f = c.js("return lastShaderList.find(f => isMaskFile(f) && f !== LUMA && /Cor|Brilho/.test(f))")
    assert f, 'sem atomo de mascara'
    foca(c, RK(json.dumps(k)))
    n0 = c.js("return lastOverlays.length")
    tecm(c, 'k', mods=2)
    time.sleep(0.3)
    c.send('Input.insertText', text='máscara: só onde')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.3)
    p = c.js("return MAPAV.estado().pal")
    assert p and p['modo'] == 'opcao', f'devia abrir a lista das máscaras: {p}'
    c.send('Input.insertText', text=c.js(f"return fxName({json.dumps(f)})"))
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    assert c.js("return lastOverlays.length") == n0 + 1, 'nao criou o no de mascara'
    ok = c.js(f"""const nv = lastOverlays[lastOverlays.length - 1], m = matteOf({json.dumps(k)}) || {{}}; return (m.items || []).some(x => (x.ins || [])[0] === '@' + nv.id)""")
    assert ok, 'o no de mascara nao esta na másc do alvo'
    assert c.js("const nv = lastOverlays[lastOverlays.length - 1], d = MAPAV.dados(); return Object.values(d.T.un).some(u => u.key === chKey(nv))"), 'o nó da máscara nao aparece no mapa'


def _f2_q(c, ch):   # (rodada 5) a lente do BLOCO ch (c:<id> | mao | ev:<evento>) no Q: o estado do mapa (ql.linhas = 'tipo:nome')
    assert c.js(f"return MAPAV.abreBloco({json.dumps(ch)})"), f'o Q nao tem o bloco {ch}: {c.js("return MAPAV.estado().blocos")}'
    time.sleep(0.4)
    e = c.js("return MAPAV.estado()")
    assert e['painel'] == 'qml' and e['ql'], f'a lente do bloco {ch} nao abriu: {e}'
    return e


def _f2_qx(c, i, sel=''):   # o meio da linha i da lente do bloco (ou de um pedaço dela: sel = ' .bar', ' [data-qa=inv]'…)
    return mx(c, f'.painel [data-q="{i}"]{sel}')


def _f2_mv(c, key, n):   # o id do movimento do knob n do nó key
    return c.js(f"return ((stackOf({json.dumps(key)})[0].mod || {{}})[{json.dumps(n)}] || {{}}).id || ''")


@v6
def t6_midi_mapa_de_modulo_abre(c):
    """/v6: abrir com atalhos MIDI de MODULO (botao, camada, video, knob) no mapa global nao derruba o painel (17/12: "os botoes nao funcionam");
    (rodada 5) o painel desenhou a mesa = o MAPA tem as caixas"""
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
                if c.js("return !!(MAPAV.on && Object.keys(MAPAV.dados().G.nos || {}).length && MAPAV.sh.querySelector('.bx'))"):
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
    """/v6: abrir o app = painel FECHADO, mesmo com um no' escolhido da ultima vez (a escolha volta); (rodada 5) o painel = a lente / o Q
    do mapa: aberto antes de recarregar, volta fechado"""
    k = c.js(f"return {KX('Matiz')}")
    foca(c, c.js(f"return {RX('Matiz')}"), 0, 'lente')
    c.js(f"localStorage.setItem('v5sel', JSON.stringify({{ key: {json.dumps(k)}, j: 0 }})); return 1")
    c.send('Page.reload')
    for _ in range(60):
        time.sleep(0.15)
        try:
            if c.js("return !!(MAPAV.on && Object.keys(MAPAV.dados().G.nos || {}).length)"):
                break
        except RuntimeError:
            pass
    time.sleep(0.6)
    assert c.js("return mkBase(sel.key)") == k, 'a escolha nao voltou'
    assert c.js("return MAPAV.estado().painel") is None, f'abriu com o painel aberto: {c.js("return MAPAV.estado().painel")}'
    assert not c.js("return !!MAPAV.sh.querySelector('.painel')"), 'abriu com o painel desenhado'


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
    """/v6 (bug "drag and drop bugado"): arrastando com ritmo de gente (o stream chega entre apertar e andar), o que se arrastou FICA onde
    foi solto — antes voltava pro lugar. (rodada 5) no mapa o arrasto é a BARRA do controle (na lente) e a FAIXA de um alvo (na lente do
    bloco); ligar = o L com o stream chegando no meio: o movimento fica ligado"""
    r = c.js(f"return {RX('Contornar')}")
    ci = ci_de(c, r, 'limiar')
    key = c.js(f"return {KX('Contornar')}")
    K = json.dumps(key)
    foca(c, r, ci, 'lente')
    val = lambda: c.js(f"return knobV({K}, stackOf({K})[0], 'limiar')")
    for i, (u0, u1) in enumerate(((0.2, 0.7), (0.7, 0.3), (0.3, 0.55))):
        b = c.js(f"const b = MAPAV.sh.querySelector('.painel [data-k=\"{r}|{ci}\"] .bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
        slow_drag(c, (b[0] + b[2] * u0, b[1]), (b[0] + b[2] * u1, b[1]))
        time.sleep(0.7)   # mais stream depois de soltar
        assert abs(val() - u1) < 0.03, f'tentativa {i}: o valor voltou ({val()} != {u1})'
    c.js(f"applyPreset({K}, 0, 'limiar', 'pulsa'); const s = stackOf({K})[0]; s.mod.limiar = Object.assign({{}}, s.mod.limiar, {{ lo: 0.3, hi: 0.7 }}); sendBindings(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    cid = c.js(f"return stackOf({K})[0].mod.limiar.id")
    assert c.js(f"return MAPAV.abreBloco('c:' + {json.dumps(cid)})"), 'o alterador devia virar um bloco no Q'
    time.sleep(0.4)
    lohi = lambda: c.js(f"const m = stackOf({K})[0].mod.limiar; return [m.lo, m.hi]")
    b = _f3_qbar(c, '› limiar')
    slow_drag(c, (b[0] + b[2] * 0.5, b[1]), (b[0] + b[2] * 0.35, b[1]))
    time.sleep(0.7)
    lo, hi = lohi()
    assert abs((hi - lo) - 0.4) < 0.01 and abs(lo - 0.15) < 0.03, f'a faixa arrastada com ritmo de gente voltou: {lo, hi}'
    c.js("MAPAV.act('qm'); return 1")   # fecha o Q
    time.sleep(0.3)
    foca(c, c.js(f"return {RX('Matiz')}"), ci_de(c, c.js(f"return {RX('Matiz')}"), 'giro'))
    c.js("MAPAV.act('mexe'); return 1")
    time.sleep(0.7)   # o stream chega com a lista aberta
    c.send('Input.insertText', text='ja na cena')
    time.sleep(0.7)
    tecm(c, 'Enter')
    time.sleep(0.8)
    assert c.js(f"return ((stackOf({KX('Matiz')})[0].mod || {{}}).giro || {{}}).id") == cid, 'o L em ritmo de gente nao ligou o movimento'


@v6
def t6_oscilador_opacidade(c):
    """/v6: o CONTROLADOR (oscilador) liga no FADER de opacidade do atomo (fica fader, com a faixa) e no fader de uma ENTRADA da
    saida/mixer; tirar solta. (rodada 5) ligar = L na linha + "já na cena" (era o cabo); tirar = Del na linha (era arrastar o jack pro vazio)"""
    k0 = c.js(f"return {KX('Contornar')}")
    c.js(f"applyPreset({json.dumps(k0)}, 0, 'limiar', 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    cid = c.js(f"return stackOf({json.dumps(k0)})[0].mod.limiar.id")
    k = c.js(f"return {KX('Matiz')}")
    r = c.js(f"return {RX('Matiz')}")
    ci = ci_de(c, r, 'opacidade')
    assert ci is not None, 'o Matiz devia ter a linha da opacidade (o fader dele)'
    foca(c, r, ci)
    _f3_liga(c, 'ja na cena')
    s = c.js(f"const s = stackOf({json.dumps(k)})[0]; return [((s.mod || {{}}).opacity || {{}}).id, !!MAPAV.sh.querySelector('.bx[data-id=\"{r}\"] [data-k=\"{r}|{ci}\"] .bar .fa'), MAPAV.estado().k]")
    assert s[0] == cid, f'o fader de opacidade do atomo nao recebeu o oscilador: {s}'
    assert s[1] and s[2]['q'] != 'mao', f'ligada, a opacidade continua barra (com a faixa) e mostra quem mexe: {s}'
    so = c.js("""const d = MAPAV.dados(); for (const [r, n] of Object.entries(d.G.nos)){ if (d.T.un[r].kind !== 'out') continue;
        const i = (n.cs || []).findIndex(k => k._o.ent); if (i >= 0) return [r, i, d.T.un[r].key]; } return null""")
    assert so, 'sem saida com entrada ligada'
    foca(c, so[0], so[1])
    _f3_liga(c, 'ja na cena')
    r2 = c.js(f"const o = rowOf({json.dumps(so[2])}); return ((o.layers[0].mod || {{}}).opacity || {{}}).id")
    assert r2 == cid, f'a entrada da saida nao recebeu o oscilador: {r2}'
    tecm(c, 'Delete')
    time.sleep(0.6)
    assert not c.js(f"return !!(rowOf({json.dumps(so[2])}).layers[0].mod || {{}}).opacity"), 'Del na entrada nao tirou o oscilador'
    assert c.js(f"return ((stackOf({json.dumps(k)})[0].mod || {{}}).opacity || {{}}).id") == cid, 'tirar da entrada nao pode tirar do fader do atomo'


# ---------------------------------------------------------------- /v6 rodada 6
_F3_CONFERE = r"""(() => { const sh = MAPAV.sh, M = sh.getElementById('main'), ruim = [], CX = '.bx, .cenas, .tira, .shelf';
  const w = document.createTreeWalker(M, NodeFilter.SHOW_TEXT); let n;
  while (n = w.nextNode()){
    if (!n.textContent.trim() || n.parentElement.closest('svg, .painel, .pal, .aj')) continue;
    const g = document.createRange(); g.selectNodeContents(n); const r = g.getBoundingClientRect(); if (r.width < 1) continue;
    const t = n.textContent.trim(), cx = n.parentElement.closest(CX), k = cx && cx.getBoundingClientRect();
    if (k && n.parentElement.closest('.pl')){   // (rodada 6a: toda caixa CHEIA) o PLUGUE fica de propósito à esquerda, no vão: não pode cair em cima de OUTRA caixa
      if (r.left < k.left - 60 || r.right > k.left + 1) ruim.push('plugue longe da caixa: ' + t + ' [' + cx.dataset.id + ']');
      for (const o of M.querySelectorAll('.bx, .cenas, .tira')){ if (o === cx) continue; const q = o.getBoundingClientRect();
        if (Math.min(r.right, q.right) - Math.max(r.left, q.left) > 1 && Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top) > 1) ruim.push('plugue em cima de outra caixa: ' + t + ' [' + cx.dataset.id + ' x ' + (o.dataset.id || o.className) + ']'); }
      continue; }
    if (k && (r.right > k.right + 1 || r.left < k.left - 1 || r.bottom > k.bottom + 2 || r.top < k.top - 2)) ruim.push('fora da caixa: ' + t + ' [' + (cx.dataset.id || cx.className) + ']');
    if (parseFloat(getComputedStyle(n.parentElement).fontSize) < 10) ruim.push('texto < 10 px: ' + t); }
  const cx = [...M.querySelectorAll('.bx, .cenas, .tira')].map(e => [e.getBoundingClientRect(), e]);
  for (let i = 0; i < cx.length; i++) for (let j = i + 1; j < cx.length; j++){ const a = cx[i][0], b = cx[j][0];
    if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2) ruim.push('caixa sobre caixa: ' + (cx[i][1].dataset.id || cx[i][1].className) + ' x ' + (cx[j][1].dataset.id || cx[j][1].className)); }
  const m = (M.querySelector('.mapa') || M).getBoundingClientRect();   // (rodada 6a) o MAPA (rola), não a janela
  for (const [r, e] of cx) if (r.left < m.left - 1 || r.right > m.right + 1) ruim.push('caixa fora do mapa: ' + (e.dataset.id || e.className));
  return ruim; })()"""


@v6
def t6_dentro_do_relevo(c):
    """/v6 (rodada 6, item 4): NADA invade — (rodada 5: vira CONFERÊNCIA do mapa, o confere() do clicável) com TODO átomo da biblioteca,
    mixer e alteradores com 0, 1 e 3 ligações na mesa: nenhum texto sai da caixa dele, nenhum texto < 10 px, nenhuma caixa em cima
    de outra nem fora do mapa; toda etapa tem caixa (ou está dobrada/solta); o Q mostra os blocos com 0, 1 e 3 alvos"""
    r = c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const files = lastShaderList.filter(f => /presets\\/atomos\\//.test(f)); let i = 0, made = [];
      for (const f of files){ const o = newNode(ref, [40 + (i % 6) * 700, 900 + Math.floor(i / 6) * 420], newModule(f)); made.push(o); i++; }
      const m2 = newMix('mix', ref, [40, 9000]); newMix('mix', ref, [800, 9000]); newMix('mix', ref, [1600, 9000]);
      const kn = o => knobsOf(stackOf(chKey(o))[0].file);
      const mz = made.find(o => kn(o).length >= 3) || made[0], ks = kn(mz);
      applyPreset(chKey(mz), 0, ks[0], 'respira');   // alterador com 1 ligacao
      const m1 = made.find(o => o !== mz && kn(o).length >= 1); applyPreset(chKey(m1), 0, kn(m1)[0], 'pulsa');
      const id = stackOf(chKey(m1))[0].mod[kn(m1)[0]].id; linkMv(chKey(mz), 0, ks[1], id); linkLayerMv(chKey(m2), 0, id);   // 3 ligacoes
      binding(CTL_KEY, true).shaders.push({ file: 'ctl', opacity: 1, id: 'vsolto', xy: [40, 9600], mod: { sinal: { b: ['lfo'], lfo: { forma: 'seno', bat: 4 } } } });   // 0 ligacoes
      sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); MAPAV.refaz(true); return [files.length, id]""")
    time.sleep(1.2)
    n, id3 = r
    d = c.js("""const d = MAPAV.dados(); return { nos: Object.keys(d.G.nos).length, sem: Object.keys(d.G.nos).filter(r => !d.L.caixas[r] && !(d.L.rep || {})[r] && !d.G.soltos.includes(r)),
      atomos: Object.values(d.T.un).filter(u => u.kind === 'atom').length }""")
    assert d['atomos'] >= n, f'o mapa perdeu átomos: {d["atomos"]} de {n}'
    assert not d['sem'], f'etapa sem lugar no mapa: {d["sem"]}'
    ruim = c.js("return " + _F3_CONFERE)
    assert not ruim, f'{len(ruim)} problemas no mapa cheio:\n        ' + '\n        '.join(ruim[:12])
    c.js("MAPAV.act('qm'); return 1")
    time.sleep(0.5)
    q = c.js("""const sh = MAPAV.sh, ruim = []; for (const b of sh.querySelectorAll('.nq')){ const k = b.getBoundingClientRect();
        for (const e of b.querySelectorAll('*')){ if (!e.childNodes.length || ![...e.childNodes].some(x => x.nodeType === 3 && x.textContent.trim())) continue;
          const r = e.getBoundingClientRect(); if (r.right > k.right + 1 || r.left < k.left - 1) ruim.push(e.textContent.trim()); } }
      return { ruim, b: MAPAV.estado().blocos }""")
    assert not q['ruim'], f'texto fora do bloco no Q: {q["ruim"][:6]}'
    assert 'c:vsolto' in q['b'] and 'c:' + id3 in q['b'], f'o Q devia ter o alterador sem ligação e o de 3: {q["b"]}'
    al = c.js(f"""const d = MAPAV.dados(); MAPAV.abreBloco('c:' + {json.dumps(id3)}); const a = MAPAV.estado().bloco.alvos; MAPAV.abreBloco('c:vsolto'); return [a, MAPAV.estado().bloco.alvos]""")
    assert al == [3, 0], f'os alvos dos blocos (3 e 0): {al}'


@v6
def t6_fader_ao_lado_da_tela(c):
    """/v6 (2026-11-18): o FADER de opacidade (rodada 5: vira CONFERÊNCIA no mapa) — o fader do átomo é a linha "opacidade" da caixa, com o
    MESMO id bar:…:opacity no MIDI; ligado num alterador a linha mostra a FAIXA e o dono, e arrastar a barra anda a faixa (a largura fica, o
    valor da mão não muda); a entrada da saída/mixer é uma linha com o id dela no MIDI e, na lente, o "ligada" (era o olho) ao lado"""
    r = c.js(f"return {RX('Matiz')}")
    k = c.js(f"return {KX('Matiz')}")
    K = json.dumps(k)
    ci = ci_de(c, r, 'opacidade')
    g = c.js(f"const d = MAPAV.dados(), o = d.G.nos[{json.dumps(r)}].cs[{ci}]._o; return [o.id, !!CTRL[o.id], midiAlvoExiste(o.id)]")
    assert g[0].endswith(':opacity') and g[1] and g[2], f'o id do fader mudou ou saiu do MIDI: {g}'
    c.js(f"applyPreset({K}, 0, 'opacity', 'pulsa'); const s = stackOf({K})[0]; s.mod.opacity = Object.assign({{}}, s.mod.opacity, {{ lo: 0.2, hi: 0.6 }}); sendBindings(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.8)
    foca(c, r, ci, 'lente')
    t = c.js(f"const e = MAPAV.sh.querySelector('.painel [data-k=\"{r}|{ci}\"]'); return e && [!!e.querySelector('.bar .fa'), e.querySelector('.q').textContent, e.querySelector('.sb').textContent]")
    assert t and t[0] and t[1].strip(), f'ligado, o fader mostra a faixa e o dono: {t}'
    op0 = c.js(f"return stackOf({K})[0].opacity ?? 1")
    b = c.js(f"const b = MAPAV.sh.querySelector('.painel [data-k=\"{r}|{ci}\"] .bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
    c.drag([(b[0] + b[2] * 0.4, b[1]), (b[0] + b[2] * 0.55, b[1]), (b[0] + b[2] * 0.7, b[1])])
    time.sleep(0.5)
    m = c.js(f"const s = stackOf({K})[0]; return [s.opacity ?? 1, s.mod.opacity.lo, s.mod.opacity.hi]")
    assert m[0] == op0, f'ligado, arrastar nao muda o valor da mao: {m}'
    assert abs((m[2] - m[1]) - 0.4) < 0.01 and abs(m[1] - 0.5) < 0.04, f'ligado, arrastar anda a FAIXA (a largura fica): {m}'
    e = c.js("""const d = MAPAV.dados(); for (const [r, n] of Object.entries(d.G.nos)){ if (d.T.un[r].kind !== 'mix') continue;
        const e = (n.en || [])[0]; if (e) return [r, (n.cs || []).length, e.c._o.id, !!CTRL[e.c._o.id]]; } return null""")
    assert e and e[3] and re.match(r'^(lay|row):', e[2]), f'a entrada do mixer devia ser uma linha com o id dela no MIDI: {e}'
    foca(c, e[0], e[1], 'lente')
    assert c.js(f"const L = MAPAV.sh.querySelector('.painel [data-k=\"{e[0]}|{e[1]}\"]'); return !!(L && L.querySelector('[data-ea=\"olho\"]') && L.querySelector('.bar'))"), \
        'na lente, a entrada do mixer tem a barra e o "ligada" ao lado'


def _f3_qbar(c, nome):
    """a BARRA da linha da lente do bloco (o Q aberto) cujo nome tem `nome`: [x, y do meio, largura]"""
    r = c.js(f"""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => r.querySelector('.n').textContent.includes({json.dumps(nome)}));
      if (!r) return null; const b = r.querySelector('.bar[data-qb]'); r.scrollIntoView({{block: 'nearest'}}); const q = b.getBoundingClientRect(); return [q.x, q.y + q.height / 2, q.width]""")
    assert r, f'a lente do bloco devia ter a linha "{nome}": {c.js("return MAPAV.estado().ql")}'
    return r


def _f3_liga(c, busca):
    """L no controle em foco + digita + Enter (o item da lista de "quem mexe aqui")"""
    c.js("MAPAV.act('mexe'); return 1")
    time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'mexe', f'L devia abrir "quem mexe aqui": {c.js("return MAPAV.estado()")}'
    c.send('Input.insertText', text=busca)
    time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, f'"{busca}" devia achar um item (no controle {c.js("return MAPAV.estado().k")})'
    tecm(c, 'Enter')
    time.sleep(0.6)


@v6
def t6_alterador_faixa(c):
    """/v6 (rodada 6, item 3): a FAIXA de/ate muda NO ALTERADOR — ponta esquerda = de, direita = ate, MEIO = as duas juntas (a largura
    fica); (rodada 5) no mapa = a linha do alvo na LENTE DO BLOCO (Q › Z): as pontas e o meio da barra, [ ] abre/fecha em volta do meio (era a
    roda); na caixa, a barra do knob ligado anda a faixa inteira (a largura fica) e nao vira "alcance" """
    k = c.js(f"return {KX('Matiz')}")
    K = json.dumps(k)
    n = 'giro'
    c.js(f"applyPreset({K}, 0, '{n}', 'pulsa'); const s = stackOf({K})[0]; s.mod.{n} = Object.assign({{}}, s.mod.{n}, {{ lo: 0.3, hi: 0.7 }}); sendBindings(true); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    rg = lambda: c.js(f"const m = stackOf({K})[0].mod.{n}; return [m.lo, m.hi]")
    assert rg() == [0.3, 0.7], f'faixa inicial: {rg()}'
    cid = c.js(f"return stackOf({K})[0].mod.{n}.id")
    assert c.js(f"return MAPAV.abreBloco('c:' + {json.dumps(cid)})"), 'o alterador devia ser um bloco no Q'
    time.sleep(0.4)
    b = _f3_qbar(c, f'› {n}')
    pt = lambda v: (b[0] + b[2] * v, b[1])
    a = pt(0.3)
    c.drag([a, (a[0] + b[2] * 0.05, a[1]), (a[0] + b[2] * 0.1, a[1])])
    time.sleep(0.3)
    lo, hi = rg()
    assert abs(lo - 0.4) < 0.03 and abs(hi - 0.7) < 1e-6, f'arrastar a ponta esquerda: {lo, hi}'
    a = pt(hi)
    c.drag([a, (a[0] + b[2] * 0.05, a[1]), (a[0] + b[2] * 0.15, a[1])])
    time.sleep(0.3)
    lo2, hi2 = rg()
    assert abs(lo2 - lo) < 1e-6 and abs(hi2 - 0.85) < 0.03, f'arrastar a ponta direita: {lo2, hi2}'
    a = pt((lo2 + hi2) / 2)
    c.drag([a, (a[0] - b[2] * 0.05, a[1]), (a[0] - b[2] * 0.2, a[1])])
    time.sleep(0.3)
    lo3, hi3 = rg()
    assert abs((hi3 - lo3) - (hi2 - lo2)) < 0.005 and lo3 < lo2 - 0.15, f'arrastar o MEIO nao moveu as duas juntas: {lo2, hi2} -> {lo3, hi3}'
    for _ in range(3):
        tecm(c, ']', 'BracketRight', 221)
        time.sleep(0.1)
    time.sleep(0.5)
    lo4, hi4 = rg()
    assert hi4 - lo4 > hi3 - lo3 + 0.03 and abs((lo4 + hi4) / 2 - (lo3 + hi3) / 2) < 0.01, f'] nao abriu em volta do meio: {lo3, hi3} -> {lo4, hi4}'
    # a barra do knob ligado, na caixa: anda a faixa (a largura fica)
    c.js("MAPAV.act('qm'); return 1")
    time.sleep(0.3)
    r = c.js(f"return {RX('Matiz')}")
    ci = ci_de(c, r, n)
    foca(c, r, ci)
    q = c.js(f"const b = MAPAV.sh.querySelector('.bx[data-id=\"{r}\"] [data-k=\"{r}|{ci}\"] .bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
    c.drag([(q[0] + q[2] * 0.5, q[1]), (q[0] + q[2] * 0.6, q[1]), (q[0] + q[2] * 0.7, q[1])])
    time.sleep(0.4)
    lo5, hi5 = rg()
    assert abs((hi5 - lo5) - (hi4 - lo4)) < 0.01, f'a barra do knob ligado devia andar a faixa sem mudar a largura: {lo4, hi4} -> {lo5, hi5}'
    assert 'alcance' not in c.js(f"return MAPAV.sh.querySelector('.bx[data-id=\"{r}\"] [data-k=\"{r}|{ci}\"]').textContent"), 'o knob ligado ainda vira ALCANCE'


@v6
def t6_roda_categorias(c):
    """/v6 (rodada 6, item 6; PAINEL em 2026-12-05): a RODA = as familias — (rodada 5) a roda saiu: a lista é a PALETA. Enter numa etapa
    (ligar depois) = todo átomo UMA vez, com a família dele (máscaras inclusive), e as receitas; Ctrl+K = fonte nova, mixer, saída nova e
    receita solta (o que nascia no vazio); nenhuma categoria antiga; a paleta inteira dentro da tela"""
    foca(c, c.js(f"return {RX('Contornar')}"))
    tecm(c, 'Enter')
    time.sleep(0.4)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', 'Enter numa etapa devia abrir a lista de ligar'
    its = c.js("return MAPAV.palItens()")
    p = c.js("const e = MAPAV.sh.querySelector('.pal').getBoundingClientRect(); return e.left >= 0 && e.top >= 0 && e.right <= innerWidth && e.bottom <= innerHeight")
    tecm(c, 'Escape')
    time.sleep(0.2)
    r = c.js("""const all = lastShaderList.filter(f => isAtomFile(f) && metaOf(f).atom && f !== LUMA && !metaOf(f).oculto);
      return { all: all.map(f => [fxName(f), CAT_NAME[catOf(f)] || 'efeito']), cats: Object.values(CAT_NAME), rec: lastRecipes.length }""")
    vis = {}
    for tp, t, _ in its:
        vis.setdefault(t, []).append(tp)
    falta = [nm for nm, fam in r['all'] if fam not in vis.get(nm, [])]
    dup = [nm for nm, fam in r['all'] if vis.get(nm, []).count(fam) > 1]
    assert not falta and not dup, f'atomo fora da lista {falta} ou repetido {dup}'
    fams = {fam for _, fam in r['all']}
    assert 'máscara' in ' '.join(fams).lower() or any('másc' in f.lower() for f in fams), f'a família das máscaras devia estar na lista: {fams}'
    assert sum(1 for tp, _, _ in its if tp == 'receita') == r['rec'], 'as receitas na lista de ligar'
    assert not ({'Movimentos', 'Misturas', 'mistura e saída', 'outros', 'alteradores'} & {tp for tp, _, _ in its}), 'categoria antiga na lista'
    assert p, 'a paleta passou da borda da tela'
    tecm(c, 'k', mods=2)
    time.sleep(0.4)
    tudo = c.js("return MAPAV.palItens()")
    tecm(c, 'Escape')
    tps = {tp for tp, _, _ in tudo}
    assert {'fonte nova', 'novo'} <= tps, f'Ctrl+K devia ter fonte nova e mixer: {sorted(tps)}'
    livres = c.js("return outItems(null, null).filter(i => !i.cur).length")   # saída nova = só tela SEM saída (toda tela com saída = nada a criar)
    assert ('saída nova' in tps) == bool(livres), f'Ctrl+K: "saída nova" devia aparecer só com tela livre ({livres}): {sorted(tps)}'
    assert not r['rec'] or 'receita solta' in tps, 'Ctrl+K devia ter a receita solta'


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
    corpo, Mao); o envelope num ATAQUE por faixa (chimbal) nasce controlador e PASSA pelo servidor; (rodada 5) a lista = o L ("novo ·
    família"); o "quando" = a linha da lente do bloco, com o chimbal escolhido e a linha "sem som" nos eventos do som"""
    foca(c, c.js(f"return {RX('Matiz')}"), ci_de(c, c.js(f"return {RX('Matiz')}"), 'giro'))
    c.js("MAPAV.act('mexe'); return 1")
    time.sleep(0.4)
    its = c.js("return MAPAV.palItens()")
    tecm(c, 'Escape')
    novos = [(tp, t) for tp, t, _ in its if tp.startswith('novo')]
    ordem = []
    for tp, _ in novos:
        f = tp.split(' · ', 1)[-1]
        if f not in ordem:
            ordem.append(f)
    assert ordem == ['Relógio', 'Som', 'Imagem e corpo', 'Mão'], f'familias no L: {ordem}'
    assert len(novos) == c.js("return ctlItems().length"), 'todo alterador no L'
    nomes = [t for _, t in novos]
    assert 'envelope: chimbal' in nomes and 'envelope: caixa' in nomes and 'segue o grave' in nomes, nomes
    c.js("newCtl({ kind: 'ev', src: 'chimbal' }, [40, 40]); return 1")
    time.sleep(1.2)
    m = c.js("const x = ctlStore()[ctlStore().length - 1]; return x && x.mod && x.mod.sinal")
    assert m and m.get('modo') == 'disparo' and m['ev']['src'] == 'chimbal', f'envelope no chimbal nao voltou do servidor: {m}'
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    assert c.js(f"return MAPAV.abreBloco('c:' + {json.dumps(cid)})"), 'o envelope devia ser um bloco no Q'
    time.sleep(0.4)
    ql = c.js("return MAPAV.estado().ql.linhas")
    assert any(x.endswith(':quando') for x in ql) and any(x.endswith(':sem som') for x in ql), f'"quando" e "sem som" na lente do bloco: {ql}'
    v = c.js("""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => r.querySelector('.n').textContent === 'quando'); return r && r.querySelector('.ls').textContent""")
    assert v and 'chimbal' in v.lower(), f'o "quando" mostra o chimbal: {v}'
    p = c.js("""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => r.querySelector('.n').textContent === 'sem som'); const e = r && r.querySelector('[data-qo="1"]');
      if (!e) return null; e.scrollIntoView({block: 'nearest'}); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2]""")
    assert p, 'a linha "sem som" devia ter a opção ⏱ relógio'
    c.click(*p)
    time.sleep(0.5)
    assert c.js(f"return ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal.ev.rel || 0") == 1, 'sem som › relógio devia pôr ev.rel'
    c.js("MAPAV.act('qm'); removeCtl(ctlStore().length - 1); return 1")


def _f3_esc(c, kx, n):   # a opção viva (índice) da escolha n do 1º átomo da chave (expressão JS)
    return c.js(f"const k = {kx}, s = stackOf(k)[0]; return Math.floor(fxVal(k, s, {json.dumps(n)}) * metaOf(s.file).escolha[{json.dumps(n)}].length)")


def _f3_toasts(c):   # guarda TODO aviso em window._av (o "telão novo" cobria os outros)
    c.js("if (!window._toast0){ window._toast0 = toast; toast = (m, k) => { _av.push(m); _toast0(m, k); }; } window._av = []; return 1")


@v6
def t6_seletores(c):
    """/v6 (rodada 6, item 8): ESCOLHA = seletor que APONTA — o rotulo da opcao = direto, Shift+clique = volta uma, clique = a proxima;
    o MESMO id bar: (MIDI, trig); o ALTERADOR liga na escolha e ela CONTINUA seletor, e o clique nao troca na mao. (rodada 5) no mapa a
    escolha é a linha com as opções (lente); a roda virou o − = do teclado; rotativo / fader de entalhes / alvo de 24 px eram do desenho do G6"""
    k = c.js("""const src = lastOverlays.find(o => !isTapKey(o.file) && !o.kind), ref = '@' + ensureRowId(src);
      const n = newNode(ref, [40, 300 + Math.max(0, ...lastOverlays.map(o => (o.xy || [0, 0])[1]))], newModule('presets/atomos/Misturar.frag')); MAPAV.refaz(true); return chKey(n)""")
    time.sleep(0.6)
    K = json.dumps(k)
    r = c.js(f"return {RK(K)}")
    ci = ci_de(c, r, 'modo')
    assert ci is not None, 'o Misturar devia ter a linha "modo"'
    assert c.js(f"return metaOf(stackOf({K})[0].file).escolha.modo.length") == 5, 'Misturar tem 5 opções'
    foca(c, r, ci, 'lente')
    OP = lambda i: mx(c, f'.painel [data-k="{r}|{ci}"] .os [data-op="{i}"]')
    assert OP(4), 'a escolha na lente mostra as opções'
    c.click(*OP(3))   # rotulo = direto
    time.sleep(0.3)
    assert _f3_esc(c, K, 'modo') == 3, f'clique no rotulo nao foi direto: {_f3_esc(c, K, "modo")}'
    x, y = mx(c, f'.painel [data-k="{r}|{ci}"] .n')
    c.send('Input.dispatchMouseEvent', type='mousePressed', x=x, y=y, button='left', clickCount=1, modifiers=8)
    c.send('Input.dispatchMouseEvent', type='mouseReleased', x=x, y=y, button='left', clickCount=1, modifiers=8)
    time.sleep(0.3)
    assert _f3_esc(c, K, 'modo') == 2, f'Shift+clique nao voltou uma: {_f3_esc(c, K, "modo")}'
    c.click(x, y)
    time.sleep(0.3)
    assert _f3_esc(c, K, 'modo') == 3, f'o clique na linha nao passou pra proxima: {_f3_esc(c, K, "modo")}'
    tecm(c, '=', 'Equal', 187)   # (era a roda)
    time.sleep(0.3)
    assert _f3_esc(c, K, 'modo') == 4, f'= nao passou pra proxima: {_f3_esc(c, K, "modo")}'
    sid = c.js(f"return stackOf({K})[0].id || 0")
    assert c.js(f"return (CTRL['bar:{k}:{sid}:modo'] || {{}}).kind") == 'trig', 'o seletor saiu do MIDI'
    assert c.js("return MAPAV.estado().k.id") == f'bar:{k}:{sid}:modo', 'o id da linha no mapa = o do MIDI'
    # 2 opcoes (Contornar fundo): o clique na outra troca
    CK = KX('Contornar')
    rc = c.js(f"return {RX('Contornar')}")
    cf = ci_de(c, rc, 'fundo')
    foca(c, rc, cf, 'lente')
    v0 = _f3_esc(c, CK, 'fundo')
    c.click(*mx(c, f'.painel [data-k="{rc}|{cf}"] .os [data-op="{1 - v0}"]'))
    time.sleep(0.3)
    assert _f3_esc(c, CK, 'fundo') == 1 - v0, f'a escolha de 2 nao trocou: {v0} -> {_f3_esc(c, CK, "fundo")}'
    # ALTERADOR na escolha: continua seletor e nao muda na mao
    c.js(f"applyPreset({KX('Matiz')}, 0, 'giro', 'pulsa'); cvSig = ''; renderBoxes(); return 1")
    time.sleep(0.6)
    cid = c.js(f"return stackOf({KX('Matiz')})[0].mod.giro.id")
    foca(c, r, ci, 'lente')
    _f3_liga(c, 'ja na cena')
    assert c.js(f"return ((stackOf({K})[0].mod || {{}}).modo || {{}}).id") == cid, 'o L na escolha nao ligou o alterador'
    foca(c, r, ci, 'lente')
    assert OP(0), 'ligada, a escolha deixou de ser seletor'
    v1 = c.js(f"const s = stackOf({K})[0]; return fxVal({K}, s, 'modo')")
    _f3_toasts(c)
    c.click(*OP(0))
    time.sleep(0.3)
    assert c.js(f"const s = stackOf({K})[0]; return fxVal({K}, s, 'modo')") == v1, 'ligada, o rotulo ainda troca a opcao na mao'
    assert 'a opção muda por ele' in c.js("return _av.join(' | ')"), 'ligada, o clique devia avisar quem escolhe'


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
    """/v6 (revisao geral C5): a LETRA de uma cena so' poe no ar SEGURADA (como 1-9); tocada sem querer so' avisa. (rodada 5) a letra que é
    do mapa (Q) tocada = a função dela (quem mexe), segurada = a cena"""
    c.js("window._went = []; window._goScene0 = goScene; goScene = n => _went.push(n); lastScenes.push({name: 'teste j', key: 'j'}, {name: 'teste q', key: 'q'}); return 1")
    _f3_toasts(c)
    def tecla(k, segura):
        c.send('Input.dispatchKeyEvent', type='keyDown', key=k, code='Key' + k.upper(), windowsVirtualKeyCode=ord(k.upper()), text=k)
        time.sleep(0.7 if segura else 0.05)
        c.send('Input.dispatchKeyEvent', type='keyUp', key=k, code='Key' + k.upper(), windowsVirtualKeyCode=ord(k.upper()))
        time.sleep(0.4)
    try:
        tecla('j', False)
        assert c.js("return _went.length") == 0, 'uma letra TOCADA pos a cena no ar'
        assert 'segure J' in c.js("return _av.join(' | ')"), 'o toque nao avisou que e pra segurar'
        tecla('j', True)
        assert c.js("return _went") == ['teste j'], 'segurar a letra nao pos a cena no ar'
        foca(c, c.js(f"return {RX('Matiz')}"))
        tecla('q', False)
        assert c.js("return [_went.length, MAPAV.estado().painel]") == [1, 'qm'], 'Q tocada (letra do mapa e de uma cena) devia abrir quem mexe, sem trocar a cena'
        tecla('q', True)
        assert c.js("return _went") == ['teste j', 'teste q'], 'Q segurada devia pôr a cena no ar'
    finally:
        c.js("goScene = _goScene0; lastScenes = lastScenes.filter(s => !/^teste [jq]$/.test(s.name)); return 1")


def _f3_qpt(c, nome, sel):   # o meio de `sel` dentro da linha `nome` da lente do bloco (Q › Z)
    p = c.js(f"""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => {{ const t = r.querySelector('.n').textContent.trim(); return t === {json.dumps(nome)} || t.endsWith({json.dumps(nome)}); }});
      const e = r && r.querySelector({json.dumps(sel)}); if (!e) return null; e.scrollIntoView({{block: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x + b.width / 2, b.y + b.height / 2, b.x, b.width]""")
    assert p, f'a lente do bloco devia ter "{sel}" na linha "{nome}": {c.js("return MAPAV.estado().ql")}'
    return p


@v6
def t6_envelope_de_botao(c):
    """/v6 (2026-12-05, pedido: "o botao envelope de botao, que ativa no ratio que eu definir conforme aperto"): o alterador BOTAO (familia
    Mão) — SEGURAR = sobe e fica enquanto segura, cai ao soltar; DISPARAR = cada aperto sobe e cai sozinho; quanto/sobe/cai valem em
    TODA ligacao (mesmo id); o aperto vai pro /btn; MIDI: o botao solta na nota off. (rodada 5) o botão = a lente do bloco no Q (APERTA,
    jeito, quanto)"""
    assert any(i['name'] == 'botão' and i['g'] == 'mao' for i in c.js("return ctlItems().map(i => ({ name: i.name, g: i.g }))")), 'sem o botão na família Mão'
    c.js("newCtl({kind: 'btn'}, [40, 40]); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    c.js(f"btnSet({json.dumps(cid)}, b => {{ Object.assign(b, {{ a: 0, d: 0, s: 1, r: 0 }}); delete b.adsr; }}, true); return 1")   # o GATE de antes (12-20: o novo nasce com a forma)
    k = c.js(f"return {KX('Matiz')}")
    kn = 'giro'
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {json.dumps(cid)}); return 1")
    time.sleep(0.6)
    assert c.js(f"return MAPAV.abreBloco('c:' + {json.dumps(cid)})"), 'o botão devia ser um bloco no Q'
    time.sleep(0.5)
    b = _f3_qpt(c, 'aperto', '[data-qp]')
    lvl = lambda: c.js(f"return [btnHeld({json.dumps(cid)}).on, modLevel(ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal, lastAudio)]")
    c.mouse('mousePressed', b[0], b[1], 'left', 1, 1)
    time.sleep(0.4)
    r = lvl()
    assert r[0] and r[1] > 0.9, f'segurando o APERTA: o sinal devia subir e ficar: {r}'
    c.mouse('mouseReleased', b[0], b[1], 'left', 1, 0)
    time.sleep(1.0)
    r = lvl()
    assert not r[0] and r[1] < 0.05, f'soltou: o sinal devia cair (gate puro: na hora): {r}'
    q = _f3_qpt(c, 'quanto', '.bar[data-qb]')
    c.drag([(q[2] + q[3] * 0.9, q[1]), (q[2] + q[3] * 0.7, q[1]), (q[2] + q[3] * 0.5, q[1])])
    time.sleep(0.6)
    r = c.js(f"return [ctlStore().find(x => x.id === {json.dumps(cid)}).mod.sinal.btn.q, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].btn.q]")
    assert r[0] < 0.8 and r[0] == r[1], f'o QUANTO (arrastar pra esquerda = menos) devia valer na ligacao tambem: {r}'
    c.click(*_f3_qpt(c, 'jeito', '[data-qo="1"]')[:2])
    time.sleep(0.5)
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].btn.g") == 0, 'DISPARAR nao trocou o modo'
    r = c.js(f"const id = {json.dumps(cid)}, s = []; MIDI.map = {{ 'note/1/40': 'btn:' + id }}; midiRun('note/1/40', 0, true); s.push(btnHeld(id).on);"
             "midiRun('note/1/40', 0, false); s.push(btnHeld(id).on); MIDI.map = {}; return s")
    assert r == [True, False], f'MIDI: nota = aperta, nota off = solta: {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


def _f3_xi(c, linha):   # o índice da extra `linha` (t:n) da lente aberta
    L = (c.js("return MAPAV.estado().xl") or {}).get('linhas') or []
    assert linha in L, f'a lente devia ter a extra "{linha}": {L}'
    return L.index(linha)


@v6
def t6_fundo_da_imagem(c):
    """/v6 (2026-12-17, pedido: "quando a fonte e' uma SVG o fundo fica so' o da SVG; um botao para decidir fundo preenchido ou nao, claro ou
    escuro, na fonte"): a fonte de IMAGEM tem o FUNDO: sem -> claro -> escuro -> sem (− volta), gravado em OVERLAYS[].fundo; video e camera
    nao tem; MIDI learn. (rodada 5) a tecla FUNDO virou a linha "fundo" da lente da fonte (as opções; − = no teclado)"""
    import dash_server
    f = 'default/zz-fundo.png'
    c.js(f"lastMedia = [...lastMedia, {{ name: 'zz-fundo', file: '{f}', kind: 'image', fit: 'fit', transition: '' }}]; mediaTouched = now(); "
         f"newBox('{f}', [40, 300 + Math.max(0, ...lastOverlays.map(o => (o.xy || [0, 0])[1]))]); MAPAV.refaz(true); return 1")
    time.sleep(0.8)
    key = c.js(f"return chKey(lastOverlays.find(o => o.file === '{f}'))")
    K = json.dumps(key)
    assert c.js("return lastOverlays.filter(o => !o.kind && !isTapKey(o.file) && (/^(webcam|screen):/.test(o.file) || (lastMedia.find(m => m.file === o.file) || {}).kind === 'video'))"
                ".every(o => !temFundo(chKey(o)))"), 'camera/tela/video nao tem fundo'
    r = c.js(f"return {RK(K)}")
    foca(c, r, 0, 'lente')
    i = _f3_xi(c, 'esc:fundo')
    val = lambda: (c.js(f"return rowOf({K}).fundo || ''"), next(o.get('fundo', '') for o in dash_server._state['overlays'] if o.get('file') == f))
    visto = []
    c.click(*mx(c, f'.le [data-x="{i}"] [data-xo="1"]'))
    time.sleep(0.5)
    visto.append(val())
    for _ in range(2):
        tecm(c, '=', 'Equal', 187)
        time.sleep(0.5)
        visto.append(val())
    tecm(c, '-', 'Minus', 189)
    time.sleep(0.5)
    visto.append(val())
    assert visto == [('claro',) * 2, ('escuro',) * 2, ('', ''), ('escuro',) * 2], f'sem -> claro -> escuro -> sem (− volta), aqui e no servidor: {visto}'
    oid = c.js(f"return rowOf({K}).id")
    assert c.js(f"return MAPAV.estado().xl.em") == 'fundo', 'o foco ficou na linha do fundo'
    assert c.js(f"const k = CTRL['fundo:{oid}']; k.fire(); return [k.kind, k.get(), midiLayer('fundo:{oid}')]") == ['trig', 0, 'scene'], 'MIDI learn no FUNDO (escuro -> sem)'


@v6
def t6_lista_da_fonte(c):
    """/v6 (2026-12-20, pedido: "trocar a imagem da fonte com um botão — lista por fonte"): direito no módulo › lista da fonte (o submenu fica
    aberto pra marcar vários) = OVERLAYS[].lista; o ▶▶ mostra o de agora / o total e passa pra próxima (dá a volta), pelo ponteiro, pelo
    MIDI (vnext:<id>) e pelo EVENTO (acao.proxima); a chave muda com o arquivo, o id fica; tudo no servidor. (rodada 5) a tecla ▶▶ do módulo
    virou a linha "lista" da lente da fonte; o cabo de evento virou o L da fonte ("kick → a próxima da lista")"""
    import dash_server as _ds
    fs = ['default/zz-l1.png', 'default/zz-l2.png', 'default/zz-l3.png']
    c.js(f"lastMedia = [...lastMedia, ...{json.dumps(fs)}.map((f, i) => ({{ name: 'zz-l' + (i + 1), file: f, kind: 'image', fit: 'fit', transition: '' }}))]; mediaTouched = now(); "
         f"newBox('{fs[0]}', [40, 300 + Math.max(0, ...lastOverlays.map(o => (o.xy || [0, 0])[1]))]); MAPAV.refaz(true); return 1")
    time.sleep(0.8)
    oid = c.js(f"return lastOverlays.find(o => o.file === '{fs[0]}').id")
    O = json.dumps(oid)
    KEY = f"chKey(lastOverlays.find(o => o.id === {O}))"
    srv = lambda: next((o for o in _ds._current_overlays() if o.get('id') == oid), {})
    r = c.js(f"return {RK(KEY)}")
    foca(c, r, 0, 'lente')
    assert 'lista:lista' not in c.js("return MAPAV.estado().xl.linhas"), 'sem lista, sem o ▶▶'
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
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    foca(c, c.js(f"return {RK(KEY)}"), 0, 'lente')
    i = _f3_xi(c, 'lista:lista')
    txt = lambda: c.js(f"const e = MAPAV.sh.querySelector('.le [data-x=\"{i}\"] [data-xl]'); return e && e.textContent")
    assert c.js(f"return listaPos({KEY})") == [1, 3] and (txt() or '').startswith('1 de 3'), f'mostra 1 de 3: {txt()}'
    seq = []
    for _ in range(3):
        p = mx(c, f'.le [data-x="{i}"] [data-xl]')
        assert p, f'o ▶▶ sumiu da lente depois de trocar a imagem: {c.js("return MAPAV.estado()")}'
        c.click(*p)
        time.sleep(0.6)
        seq.append((c.js(f"return [rowOf({KEY}).file, listaPos({KEY})[0]]"), srv().get('file')))
    assert seq == [([fs[1], 2], fs[1]), ([fs[2], 3], fs[2]), ([fs[0], 1], fs[0])], f'cada clique = a próxima (dá a volta), no servidor também: {seq}'
    c.js(f"CTRL['vnext:' + {O}].fire(); return 1")
    time.sleep(0.6)
    assert c.js(f"return [rowOf({KEY}).file, midiLayer('vnext:' + {O}), midiAlvoExiste('vnext:' + {O})]") == [fs[1], 'scene', True] and srv().get('file') == fs[1], 'MIDI: vnext:<id> (camada da cena)'
    tecm(c, 'Escape')
    foca(c, c.js(f"return {RK(KEY)}"), 0)
    _f3_liga(c, 'kick proxima da lista')
    assert c.js(f"return (rowOf({KEY}).acao || {{}}).proxima ?? null") == 'kick' and srv().get('acao') == {'proxima': 'kick'}, f"o L do kick no ▶▶ = acao.proxima: {srv().get('acao')}"
    c.js(f"removeRow({KEY}); sendOverlays(true); return 1")
    time.sleep(0.5)
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_um_modulo_por_vez(c):
    """/v6 (2026-12-17, bug: "ao adicionar um modulo ele adiciona mais de um"): a pilha mora na chave do que o modulo LE (@-, @fonte#2): a do
    modulo APAGADO ficava la', e o proximo que caia na mesma chave nascia com os efeitos dele (cada um virava um modulo). Agora apagar leva a
    pilha, e quem nasce numa chave com sobra (cenas gravadas antes) nasce limpo. (rodada 5) pôr = Enter na fonte + digitar + Enter (era a
    roda no vazio); apagar = Shift+Del no mapa, o menu, vários de uma vez (removeMsel)"""
    at = lambda nome: f"lastShaderList.find(f => /atomos/.test(f) && fxName(f) === '{nome}')"
    est = lambda: c.js("return [lastOverlays.length, Object.keys(lastBindings).filter(k => isTapKey(k) && !rowOf(k))]")
    def roda(nome):   # Enter na FONTE + digitar + Enter (o novo nasce depois dela)
        foca(c, c.js(f"return {RK(SRCK)}"))
        tecm(c, 'Enter')
        time.sleep(0.3)
        assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', 'Enter na fonte devia abrir a lista de ligar'
        c.send('Input.insertText', text=nome)
        time.sleep(0.2)
        tecm(c, 'Enter')
        time.sleep(0.7)
    # 1) apagar e por outro no lugar, nos 3 jeitos de apagar
    n0 = est()[0]
    c.js("window._ids0 = new Set(lastOverlays.map(o => o.id)); window._novos = () => lastOverlays.filter(o => !_ids0.has(o.id)); return 1")   # (o novo entra no MEIO da lista: depois da fonte)
    ultimos = lambda: c.js("return _novos().map(o => stackOf(chKey(o)).map(s => fxName(s.file)).join('+') || o.file)")
    def apaga_menu():
        c.js("delModule({ key: chKey(_novos().at(-1)), j: 0 }); MAPAV.refaz(true); return 1")   # = botao direito > apagar
    def apaga_varios():
        roda('Ruído')
        c.js("msel = new Set(_novos().map(chKey)); removeMsel(); MAPAV.refaz(true); return 1")
    def apaga_mapa():   # o novo ficou em foco: Shift+Del
        tecm(c, 'Delete', 'Delete', 46, mods=8)
    for como, apaga in (('Shift+Del no mapa', apaga_mapa), ('o menu', apaga_menu), ('varios de uma vez', apaga_varios)):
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
    apaga_mapa()
    time.sleep(0.5)
    c.key('z', 2)
    time.sleep(0.6)
    assert ultimos() == ['Matiz'], f'Ctrl+Z nao trouxe o efeito: {ultimos()}'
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


def _f3_lente(c):   # uma Lente solta lendo a fonte; devolve [chave, rótulo]
    k = c.js("const S = lastOverlays.find(o => !o.kind && !isTapKey(o.file)), ov = looseNode([S.xy[0], S.xy[1] + 900], prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }]), "
             "'@' + ensureRowId(S)); MAPAV.refaz(true); return chKey(ov)")
    time.sleep(0.8)
    return k, c.js(f"return {RK(json.dumps(k))}")


@v6
def t6_cabo_no_knob_mais_perto(c):
    """/v6 (2026-12-17, bug: "fui ligar um pulsar em um knob e ligou em dois"): ligar o alterador num knob liga SÓ NELE (antes: no knob
    principal do modulo, calado, e a 2a tentativa somava outro). (rodada 5) o cabo solto perto do knob virou o L na linha do knob: liga no
    controle em foco e em nenhum outro; "longe de todos = o principal" não tem par no mapa (não há tela do módulo onde soltar)"""
    k, r = _f3_lente(c)
    K = json.dumps(k)
    for alvo in ('olho', 'distancia', 'onde'):
        c.js("ctlStore().length = 0; for (const b of Object.values(lastBindings)) for (const s of b.shaders || []) delete s.mod; sendBindings(true); "
             "newCtl(ctlItems()[0].spec, [40, 40]); MAPAV.refaz(true); return 1")
        time.sleep(0.6)
        ci = ci_de(c, r, alvo)
        assert ci is not None, f'a Lente devia ter a linha {alvo}'
        foca(c, r, ci)
        _f3_liga(c, 'ja na cena')
        m = c.js(f"return Object.keys(stackOf({K})[0].mod || {{}})")
        assert m == [alvo], f'L no {alvo} ligou em {m}'


@v6
def t6_shift_so_onde_parou(c):
    """/v6 (2026-12-17, bug: "às vezes ao ligar um gatilho num knob ele liga em vários ao mesmo tempo"): arrastar o cabo com Shift ligava todo
    knob do caminho; agora so' entra o knob em que o cabo PAROU e o do fim. (rodada 5) o Shift+arrasto virou um L por knob: ligar no 2º e
    no último = exatamente esses dois (andar pelos outros com ↑ ↓ não liga nada)"""
    k, r = _f3_lente(c)
    K = json.dumps(k)
    c.js("newCtl({ kind: 'preset', name: 'gatilho' }, [40, 40]); MAPAV.refaz(true); return 1")
    time.sleep(0.6)
    ks = c.js(f"const d = MAPAV.dados(); return (d.G.nos[{json.dumps(r)}].cs || []).filter(k => !k._o.ent && k._o.kn).map(k => k._o.kn)")
    assert len(ks) >= 4, ks
    for para, quer in ((None, {ks[-1]}), (1, {ks[1], ks[-1]})):
        c.js("for (const b of Object.values(lastBindings)) for (const s of b.shaders || []) if (s.file !== 'ctl') delete s.mod; sendBindings(true); MAPAV.refaz(true); return 1")
        time.sleep(0.4)
        foca(c, r, ci_de(c, r, ks[0]))
        for i, n in enumerate(ks):
            if i:
                tecm(c, 'ArrowDown', 'ArrowDown', 40)
                time.sleep(0.05)
            if i == para:
                _f3_liga(c, 'ja na cena')
        _f3_liga(c, 'ja na cena')
        s = set(c.js(f"return Object.keys(stackOf({K})[0].mod || {{}})"))
        assert s == quer, f'L parando em {para} e no fim: ligou em {s}, devia {quer}'


def _f3_video(c):
    """uma fonte de VIDEO nova (da galeria) com a lente aberta: [vf, chave, K (json), oid, rótulo, índice da extra "vídeo"]"""
    vf = c.js("const m = lastMedia.find(m => m.kind === 'video' && !m.bounce); return m ? m.file : null")
    assert vf, 'o teste precisa de um video na galeria (media/)'
    oid = c.js("const ids = new Set(lastOverlays.map(o => o.id)); newBox(" + json.dumps(vf) + ", [40, 300 + Math.max(0, ...lastOverlays.map(o => (o.xy || [0, 0])[1]))]); "
               "MAPAV.refaz(true); return lastOverlays.find(o => !ids.has(o.id)).id")
    time.sleep(0.8)
    key = c.js(f"return chKey(lastOverlays.find(o => o.id === {json.dumps(oid)}))")
    K = json.dumps(key)
    r = c.js(f"return {RK(K)}")
    foca(c, r, 0, 'lente')
    c.js("const t = document.getElementById('toast'); t.style.pointerEvents = 'none'; t.className = ''; return 1")
    return vf, key, K, oid, r, _f3_xi(c, 'video:vídeo')


def _f3_vb(c, i, u):   # o ponto u (0..1) da barra do vídeo (extra i da lente)
    p = c.js(f"const e = MAPAV.sh.querySelector('.le [data-x=\"{i}\"] .vb'); if (!e) return null; e.scrollIntoView({{block: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x + b.width * {u}, b.y + b.height / 2]")
    assert p, f'a lente devia ter a barra do vídeo: {c.js("return MAPAV.estado()")}'
    return p


def _f3_xa(c, i, a):   # o botão a (go | pau | rev | next) da extra do vídeo
    p = mx(c, f'.le [data-x="{i}"] [data-xa="{a}"]')
    assert p, f'a extra do vídeo devia ter o botão {a}'
    return p


@v6
def t6_video_marca_inverter(c):
    """/v6 (2026-12-08, pedido: "o botao da play no video em uma parte da duracao escolhida — algo pra arrastar e escolher a parte, como a
    barra de progresso de um player; o botao reinicia a partir do momento que foi setado · ao lado um botao de inverter o sentido, toggle ·
    pode remover o botao de velocidade"): a fonte de VIDEO tem a BARRA (arrastar = a marca, OVERLAYS[].ini; Ctrl+clique = do comeco), o ▶
    (POST /vid -> state['vgo']) e o ◀ (OVERLAYS[].rev, toggle); sem o knob de velocidade; camera/tela nao tem; MIDI learn nos tres;
    (12-08) video com 🔊 tambem inverte. (rodada 5) a barra e os botões = a extra "vídeo" da lente da fonte"""
    import dash_server as _ds
    vf, key, K, oid, r, i = _f3_video(c)
    bs = c.js(f"return [...MAPAV.sh.querySelectorAll('.le [data-x=\"{i}\"] [data-xa]')].map(b => b.dataset.xa).sort()")
    assert bs == ['go', 'pau', 'rev'], f'a fonte de video devia ter o ▶, o ⏸ e o ◀ ao lado da barra: {bs}'
    assert not c.js(f"const d = MAPAV.dados(); return (d.G.nos[{json.dumps(r)}].cs || []).some(k => /veloc/i.test(k.n))"), 'sem o knob de velocidade'
    cam = c.js("const d = MAPAV.dados(); return Object.keys(d.G.nos).filter(r => d.T.un[r].kind === 'src' && /^(webcam|screen):/.test((rowOf(d.T.un[r].key) || {}).file || ''))")
    assert cam, 'o teste precisa da câmera na mesa'
    for rr in cam:
        foca(c, rr, 0, 'lente')
        assert not [x for x in c.js("return MAPAV.estado().xl.linhas") if x.startswith('video:')], f'camera/tela nao tem barra ({rr})'
    foca(c, r, 0, 'lente')
    a, b = _f3_vb(c, i, 0.25), _f3_vb(c, i, 0.75)
    c.drag([a, ((a[0] + b[0]) / 2, a[1]), b])
    time.sleep(0.8)
    ini = c.js(f"return rowOf({K}).ini ?? null")
    assert ini and abs(ini - 0.75) < 0.04, f'arrastar na barra devia levar a marca pra onde soltou: {ini}'
    srv = [o.get('ini') for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    assert srv == [ini], f'a marca devia chegar no servidor: {srv} != {ini}'
    n0 = (_ds._state.get('vgo') or {}).get(vf, 0)
    c.click(*_f3_xa(c, i, 'go'))
    time.sleep(0.6)
    assert (_ds._state.get('vgo') or {}).get(vf, 0) == n0 + 1, 'o ▶ devia pedir pro motor recomecar na marca (/vid)'
    c.click(*_f3_xa(c, i, 'rev'))
    time.sleep(0.6)
    srv = [o.get('rev') for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    assert c.js(f"return rowOf({K}).rev ?? null") == 1 and srv == [1], f'o ◀ liga o inverter (e vai pro servidor): {srv}'
    c.click(*_f3_xa(c, i, 'rev'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).rev ?? null") is None, 'o ◀ de novo desliga'
    a = _f3_vb(c, i, 0.25)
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
    🔊"): o ⏸ e' toggle (OVERLAYS[].pausa, vai pro servidor; MIDI learn com LED); o ▶ a' mao tira a pausa e toca da marca; o EVENTO do
    relogio no ▶ = acao.tocar (vai pro servidor; o motor soma um /vid a cada evento); o video com 🔊 tem a barra, o ⏸ e o ◀. (rodada 5) os
    botões = a extra "vídeo" da lente; o cabo de evento virou o L da fonte ("kick → o vídeo volta pra marca")"""
    import dash_server as _ds
    vf, key, K, oid, r, i = _f3_video(c)
    srv = lambda f: [o.get(f) for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    c.click(*_f3_xa(c, i, 'pau'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).pausa ?? null") == 1 and srv('pausa') == [1], f"o ⏸ pausa (e vai pro servidor): {srv('pausa')}"
    assert c.js(f"return CTRL['vpau:' + {json.dumps(oid)}].get()") == 1, 'MIDI learn no ⏸: o LED acende pausado'
    n0 = (_ds._state.get('vgo') or {}).get(vf, 0)
    c.click(*_f3_xa(c, i, 'go'))
    time.sleep(0.6)
    assert c.js(f"return rowOf({K}).pausa ?? null") is None and srv('pausa') == [None], 'o ▶ a mao tira a pausa'
    assert (_ds._state.get('vgo') or {}).get(vf, 0) == n0 + 1, 'e toca da marca (/vid)'
    tecm(c, 'Escape')
    foca(c, r, 0)
    _f3_liga(c, 'kick volta pra marca')
    assert c.js(f"return (rowOf({K}).acao || {{}}).tocar ?? null") == 'kick' and srv('acao') == [{'tocar': 'kick'}], \
        f"o kick no ▶ = acao.tocar (no servidor tambem): {srv('acao')}"
    c.js(f"const o = rowOf({K}); o.audio = 1; MAPAV.refaz(true); return 1")
    time.sleep(0.6)
    foca(c, r, 0, 'lente')
    i = _f3_xi(c, 'video:vídeo')
    r2 = c.js(f"return [[...MAPAV.sh.querySelectorAll('.le [data-x=\"{i}\"] [data-xa]')].map(b => b.dataset.xa).sort(), !!MAPAV.sh.querySelector('.le [data-x=\"{i}\"] .vb'), vidLock({K})]")
    assert r2 == [['go', 'pau', 'rev'], True, ''], f'o video com 🔊 tem a barra, o ▶, o ⏸ e o ◀ (sem trava): {r2}'
    c.js(f"const o = rowOf({K}); delete o.audio; removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


@v6
def t6_video_inverter_falha(c):
    """/v6 (2026-12-09, pedido: "o botao de reverse nao funciona" — o motor recusava video > 120 s com um print so' no console e o ◀
    ficava aceso sem fazer nada): o motor manda o MOTIVO no vpos[5] -> o dash AVISA ("nao deu pra inverter: ...") e APAGA o ◀ (no
    servidor tambem: apertar de novo tenta de novo); preparando, a barra mostra o % pronto. (rodada 5) o ◀ = o botão da extra "vídeo" da lente"""
    import dash_server as _ds
    vf, key, K, oid, r, i = _f3_video(c)
    srv = lambda f: [o.get(f) for o in _ds._current_overlays() if (o.get('id') or '') == oid]
    c.click(*_f3_xa(c, i, 'rev'))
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
    assert not c.js(f"const e = MAPAV.sh.querySelector('.le [data-x=\"{i}\"] [data-xa=\"rev\"]'); return !!e && e.classList.contains('on')"), 'o ◀ da lente apagou'
    _ds._state['vpos'] = {}
    c.js(f"removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


@v6
def t6_video_lugar_atual(c):
    """/v6 (2026-12-09, pedido: "integrar o MIDI com o ponto de partida e com o lugar atual do video; o controle do ponto atual deve ser
    manipulavel tambem, arrastando"; decisoes: segue TOCANDO dali, pegar a AGULHA = o lugar, o resto da barra = a marca, knob absoluto):
    arrastar a agulha manda /vid {t} (o lugar, nao a marca); clicar longe dela move a MARCA (nao o lugar); o knob MIDI vpos: manda o
    lugar; no MIDI learn, clicar na agulha arma vpos:, no resto da barra vini:. (rodada 5) a barra = a extra "vídeo" da lente"""
    import dash_server as _ds
    vf, key, K, oid, r, i = _f3_video(c)
    _ds._state['vpos'] = {vf: [25.0, 100.0, 0, 0, 1, '']}   # o motor: parado (pausado) em 25% — a agulha fica quieta pro teste
    _ds._state.pop('vseek', None)
    time.sleep(1.0)
    ini0 = c.js(f"return rowOf({K}).ini ?? 0")
    x0, y0 = _f3_vb(c, i, 0.25)
    x1, y1 = _f3_vb(c, i, 0.75)
    c.drag([(x0 + 2, y0), (x1, y1)])   # pega a agulha (2 px ao lado: o tremido do touchpad) e arrasta
    time.sleep(0.5)
    sk = (_ds._state.get('vseek') or {}).get(vf)
    assert sk and abs(sk[1] - 0.75) < 0.02, f'arrastar a AGULHA manda o lugar atual (/vid t): {sk}'
    assert c.js(f"return rowOf({K}).ini ?? 0") == ini0, 'e nao mexe na marca'
    n1 = sk[0]
    _ds._state['vpos'] = {vf: [25.0, 100.0, 0, 0, 1, '']}   # (o motor de mentira nao anda: a agulha volta pros 25%)
    time.sleep(0.8)
    c.click(*_f3_vb(c, i, 0.5))   # longe da agulha: a MARCA
    time.sleep(0.5)
    assert abs((c.js(f"return rowOf({K}).ini ?? 0")) - 0.5) < 0.02, 'clicar longe da agulha move a MARCA'
    assert (_ds._state.get('vseek') or {}).get(vf, [0])[0] == n1, 'e nao o lugar atual'
    c.js(f"CTRL['vpos:' + {json.dumps(oid)}].set(0.3); return 1")
    time.sleep(0.5)
    sk = (_ds._state.get('vseek') or {}).get(vf)
    assert sk and abs(sk[1] - 0.3) < 0.01, f'o knob MIDI vpos: manda o lugar atual: {sk}'
    _ds._state['vpos'] = {vf: [25.0, 100.0, 0, 0, 1, '']}
    c.js("setLearn(true); return 1")
    time.sleep(0.8)   # (a agulha volta pro que o motor diz: 25%)
    c.click(*_f3_vb(c, i, 0.25))
    a1 = c.js("return MIDI.armed")
    c.click(*_f3_vb(c, i, 0.6))
    a2 = c.js("return MIDI.armed")
    c.js("MIDI.armed = null; setLearn(false); return 1")
    assert a1 == 'vpos:' + oid and a2 == 'vini:' + oid, f'MIDI learn: a agulha arma o lugar, o resto da barra a marca: {a1}, {a2}'
    _ds._state['vpos'] = {}
    _ds._state.pop('vseek', None)
    c.js(f"removeRow({K}); sendOverlays(true); return 1")
    time.sleep(0.5)


def _f3_kid(c, nome='Matiz', kn='giro'):   # o id (MIDI) da linha do controle kn da caixa do átomo nome, no mapa
    r = c.js(f"return {RX(nome)}")
    ci = ci_de(c, r, kn)
    assert ci is not None, f'a caixa {nome} devia ter a linha {kn}'
    return c.js(f"return MAPAV.dados().G.nos[{json.dumps(r)}].cs[{ci}]._o.id")


@v6
def t6_midi_mesmo_botao(c):
    """/v6 (2026-12-08, pedido: "ser possivel selecionar o mesmo botao do midi para mais de um elemento"): aprender uma tecla que ja' tem
    alvo SOMA (nao troca); a tecla dispara todos; cada alvo segue com UMA tecla (aprender outra tira dela); cena + global somam; tirar
    um alvo (o menu do controle) deixa os outros. (rodada 5) o knob da cena = a linha "giro" do Matiz no mapa"""
    kid = _f3_kid(c)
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


def _f3_qarrasta(c, nome, u0, u1):   # arrasta a barra da linha `nome` da lente do bloco de u0 a u1 (0..1)
    q = _f3_qpt(c, nome, '.bar[data-qb]')
    c.drag([(q[2] + q[3] * u0, q[1]), (q[2] + q[3] * (u0 + u1) / 2, q[1]), (q[2] + q[3] * u1, q[1])])
    time.sleep(0.6)


def _f3_qnum(c):   # os nomes das linhas de número (knobs) da lente do bloco
    return [x.split(':', 1)[1] for x in c.js("return MAPAV.estado().ql.linhas") if x.startswith('num:')]


@v6
def t6_frequencia_do_tempo(c):
    """/v6 (2026-12-06, pedido: "no envelope de tempo quero fazer algo mais tipo lfo, podendo controlar a frequencia por knob"): os
    alteradores de RELOGIO (envelope de batida/compasso, LFOs) tem a FREQUENCIA; mais pra direita = mais rapido (paradas = divisoes
    do compasso); no envelope poe env.r (repete sozinho, como LFO) em TODA ligacao; o de kick nao tem; MIDI frq:. (rodada 5) os knobs
    FREQUÊNCIA e SEGURA = linhas da lente do bloco (Q › Z); "2 cliques = volta pro evento" não tem gesto no mapa (pendente)"""
    c.js("newCtl({kind: 'ev', src: 'batida'}, [40, 40]); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    C = json.dumps(cid)
    k, kn = c.js(f"return {KX('Matiz')}"), 'giro'
    c.js(f"linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {C}); return 1")
    time.sleep(0.6)
    assert c.js(f"return MAPAV.abreBloco('c:' + {C})"), 'o envelope devia ser um bloco no Q'
    time.sleep(0.4)
    ql = c.js("return MAPAV.estado().ql.linhas")
    assert 'passos:frequência' in ql and 'passos:segura' in ql, f'o envelope de batida devia ter FREQUENCIA e SEGURA: {ql}'
    _f3_qarrasta(c, 'frequência', 0.5, 0.75)
    r = c.js(f"return [ctlStore().find(x => x.id === {C}).mod.sinal.env.r, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].env.r]")
    assert r[0] is not None and r[0] < 1 and r[0] == r[1], f'mais pra direita = mais rapido (menos batidas por ciclo), em toda ligacao: {r}'
    lv = c.js(f"const m = ctlStore().find(x => x.id === {C}).mod.sinal, r = m.env.r, s = []; for (let i = 0; i < 8; i++) s.push(envCiclo(m.env, 'batida', 10 + i * r / 4)); return s")
    assert lv[0] == 1 and lv[4] == 1 and min(lv) < 0.2, f'o envelope repete sozinho a cada r batidas (soco no inicio de cada ciclo): {lv}'
    c.js("MAPAV.act('qm'); return 1")
    c.js("newCtl({kind: 'preset', name: 'respira'}, [340, 40]); return 1")
    time.sleep(0.6)
    lid = c.js("return ctlStore()[ctlStore().length - 1].id")
    r = c.js(f"const id = {json.dumps(lid)}, C_ = CTRL['frq:' + id]; if (!C_) return null; C_.set(1); C_.commit(); return ctlStore().find(x => x.id === id).mod.sinal.lfo.r")
    assert r == 0.125, f'LFO: MIDI no maximo = 1/8 de batida por ciclo: {r}'
    c.js("newCtl({kind: 'ev', src: 'kick'}, [640, 40]); return 1")
    time.sleep(0.6)
    kid = c.js("return ctlStore()[ctlStore().length - 1].id")
    assert c.js(f"return MAPAV.abreBloco('c:' + {json.dumps(kid)})"), 'o envelope de kick devia ser um bloco no Q'
    time.sleep(0.4)
    ql = c.js("return MAPAV.estado().ql.linhas")
    assert 'passos:segura' in ql and 'passos:frequência' not in ql, f'o envelope de KICK (som) tem SEGURA e nao tem frequencia: {ql}'
    # SEGURA: mais pra direita = mais tempo no topo (env.h); a conta (envJs h) = a do motor (dash_data.env)
    _f3_qarrasta(c, 'segura', 0.1, 0.7)
    h = c.js(f"return ctlStore().find(x => x.id === {json.dumps(kid)}).mod.sinal.env.h ?? null")
    assert h and h >= 0.25, f'SEGURA: arrastar pra direita devia segurar no topo: {h}'
    r = c.js(f"return [envJs(0, 0.5, {h} * 0.9, {h}), envJs(0, 0.5, {h} + 0.25, {h})]")
    assert r[0] == 1 and 0 < r[1] < 1, f'SEGURA: fica no topo h batidas e depois cai: {r}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_adsr_no_fio(c):
    """/v6 (2026-12-06, pedido: "faça o módulo ADSR no fio"): o BOTÃO virou gate puro (1 knob: quanto) e a forma mora no alterador ADSR,
    que entra NO FIO: a ENTRADA do ADSR = um alterador (ent); a saída dele vai no knob; o sinal da entrada passando de ½ abre o gate
    (adsrStepJs = dash_data.adsr_step); os 4 knobs valem em toda ligação; tirar a entrada solta; o botão antigo com forma migra pra um ADSR
    no fio (o "quanto" vai pra faixa). (rodada 5) ligar a entrada = a linha "entrada" da lente do bloco (a lista; "nenhuma" tira), era
    arrastar o ∿ até a entrada; os knobs = linhas da lente"""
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
    c.js("newCtl({kind: 'btn'}, [40, 40]); newCtl({kind: 'adsr'}, [360, 40]); return 1")
    time.sleep(0.8)
    bid, aid = c.js("const L = ctlStore(); return [L[L.length - 2].id, L[L.length - 1].id]")
    B, A = json.dumps(bid), json.dumps(aid)
    c.js(f"btnSet({B}, b => {{ Object.assign(b, {{ a: 0, d: 0, s: 1, r: 0 }}); delete b.adsr; }}, true); return 1"); time.sleep(0.4)   # o GATE de antes
    assert c.js(f"return MAPAV.abreBloco('c:' + {B})"), 'o botão devia ser um bloco no Q'
    time.sleep(0.4)
    assert _f3_qnum(c) == ['quanto'], f'1 knob no botão gate: {_f3_qnum(c)}'
    assert c.js(f"return MAPAV.abreBloco('c:' + {A})"), 'o ADSR devia ser um bloco no Q'
    time.sleep(0.4)
    c.click(*_f3_qpt(c, 'entrada', '[data-ql]')[:2])
    time.sleep(0.4)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'opcao', 'a entrada do ADSR devia abrir a lista dos alteradores'
    its = [t for _, t, _ in c.js("return MAPAV.palItens()")]
    bt = [t for t in its if 'botão' in t.lower()]
    assert its[0] == 'nenhuma' and len(bt) == 1, f'a lista da entrada: nenhuma + o botão: {its}'
    nome = bt[0]
    c.send('Input.insertText', text=nome)
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    assert c.js(f"return ctlStore().find(x => x.id === {A}).mod.sinal.ent") == bid, 'escolher o botão na entrada não ligou o ADSR'
    assert nome in (c.js("""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => r.querySelector('.n').textContent === 'entrada'); return r && r.querySelector('.ls').textContent""") or ''), \
        'a linha da entrada mostra quem entra'
    k, kn = c.js(f"return {KX('Matiz')}"), 'giro'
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
    assert c.js(f"return MAPAV.abreBloco('c:' + {A})"), 'o ADSR no Q'
    time.sleep(0.4)
    _f3_qarrasta(c, 'cai', 0.6, 0.15)
    r = c.js(f"return [ctlStore().find(x => x.id === {A}).mod.sinal.adsr.r, stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].adsr.r]")
    assert r[0] < 0.3 and r[0] == r[1], f'o CAI (pra esquerda = menos) devia valer na ligação também: {r}'
    c.click(*_f3_qpt(c, 'entrada', '[data-ql]')[:2])
    time.sleep(0.4)
    c.send('Input.insertText', text='nenhuma')
    time.sleep(0.3)
    tecm(c, 'Enter')
    time.sleep(0.6)
    assert c.js(f"return ctlStore().find(x => x.id === {A}).mod.sinal.ent || null") is None, '"nenhuma" na entrada devia tirar'
    assert c.js(f"return stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}].ent || null") is None, 'a ligação do knob segue o ADSR (sem entrada)'
    # BOTAO ANTIGO COM FORMA (12-20): vira o BOTAO ADSR no lugar — só ganha a marca; a forma, o "quanto", a faixa e o id ficam (nada novo na mesa)
    c.js(f"MAPAV.act('qm'); removeCtl(ctlStore().findIndex(x => x.id === {A})); return 1"); time.sleep(0.4)
    n0 = c.js("return ctlStore().length")
    c.js(f"""linkMv({json.dumps(k)}, 0, {json.dumps(kn)}, {B}); const mm = stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}]; mm.lo = 0.2; mm.hi = 0.8;
      const b = ctlStore().find(x => x.id === {B}); b.mod.sinal.btn = {{ g: 1, a: 0.3, d: 0.3, s: 0.5, r: 0.4, q: 0.5 }}; shareMv(b.mod.sinal); graphFix(); sendBindings(true); return 1""")
    time.sleep(0.8)
    r = c.js(f"""const b = ctlStore().find(x => x.id === {B}), mm = stackOf({json.dumps(k)})[0].mod[{json.dumps(kn)}];
      return [b.mod.sinal.btn, mm.btn, mm.modo, mm.id, mm.hi, ctlStore().length]""")
    assert c.js(f"return MAPAV.abreBloco('c:' + {B})"), 'o botão no Q'
    time.sleep(0.4)
    assert r[0] == {'g': 1, 'a': 0.3, 'd': 0.3, 's': 0.5, 'r': 0.4, 'q': 0.5, 'adsr': 1} and r[1] == r[0], f'o botão com forma vira o BOTÃO ADSR (só a marca, na ligação também): {r[:2]}'
    assert r[2] == 'botao' and r[3] == bid and abs(r[4] - 0.8) < 1e-6 and r[5] == n0 and len(_f3_qnum(c)) == 5, f'nada muda de lugar: a faixa, o id, nenhum módulo novo; 5 knobs: {r[2:]} {_f3_qnum(c)}'
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'


@v6
def t6_botao_adsr(c):
    """/v6 (2026-12-20, pedido: "UM módulo: o botão (tela, MIDI, teclado) abre o gate e o próprio módulo tem os knobs A, D, S e R. Segurar =
    sustenta; soltar = release. A saída vai direto num knob"): o "botão" nasce com a forma (5 knobs: quanto, sobe, assenta, nível,
    cai); apertar pelo ponteiro, segurar e soltar = o valor do knob ligado segue a curva; DISPARAR = a forma inteira de um toque; MIDI (nota
    e nota off; os knobs no learn); B segurado com ele escolhido; btnStepJs = dash_data.btn_step com a forma. (rodada 5) o módulo = a lente
    do bloco no Q (APERTA, jeito, as 5 linhas); "escolhido" = o bloco no Q"""
    import dash_data as D
    for bt in ({'g': 1, 'q': 1, 'a': 0.15, 'd': 0.3, 's': 0.7, 'r': 0.4}, {'g': 0, 'q': 0.8, 'a': 0.2, 'd': 0.3, 's': 0.5, 'r': 0.4}):
        st, sq = {}, [(i / 60, int(30 <= i < 90), int(i >= 30)) for i in range(150)]
        py = [round(D.btn_step(dict(bt, adsr=1), st, t, bool(on), n), 6) for t, on, n in sq]
        js = c.js(f"const st = {{}}, b = Object.assign({{}}, BTN_PADRAO, {json.dumps(bt)}, {{ adsr: 1 }}); "
                  f"return {json.dumps(sq)}.map(([t, on, n]) => Math.round(btnStepJs(b, st, t, !!on, n) * 1e6) / 1e6)")
        assert max(py) > 0.5 and max(abs(a - b) for a, b in zip(js, py)) < 2e-6, f'btnStepJs != dash_data.btn_step com a forma: {bt}'
    assert c.js("return ctlItems().filter(i => i.g === 'mao').map(i => i.name).filter(n => /botão|ADSR/.test(n))") == ['botão', 'ADSR'], 'na lista: o botão (com a forma) e o ADSR no fio'
    c.js("newCtl(ctlItems().find(i => i.name === 'botão').spec, [40, 40]); return 1")
    time.sleep(0.6)
    cid = c.js("return ctlStore()[ctlStore().length - 1].id")
    I = json.dumps(cid)
    assert c.js(f"return ctlStore().find(x => x.id === {I}).mod.sinal.btn") == {'g': 1, 'a': 0.15, 'd': 0.3, 's': 0.7, 'r': 0.4, 'q': 1, 'adsr': 1}, 'o botão nasce com a forma'
    k, kn = c.js(f"return {KX('Matiz')}"), 'giro'
    K, KN = json.dumps(k), json.dumps(kn)
    c.js(f"linkMv({K}, 0, {KN}, {I}); return 1")
    time.sleep(0.6)
    m = c.js(f"return stackOf({K})[0].mod[{KN}]")
    assert m['modo'] == 'botao' and m['id'] == cid and m['btn'].get('adsr') == 1, f'a saída vai direto no knob, com a forma: {m}'
    c.js(f"btnSet({I}, b => Object.assign(b, {{ a: 0.4, d: 0.5, s: 0.5, r: 0.5 }}), true); return 1")   # A 0,65 s · D 1 s · S 50% · R 1 s
    time.sleep(0.5)
    assert c.js(f"return MAPAV.abreBloco('c:' + {I})"), 'o botão devia ser um bloco no Q'
    time.sleep(0.4)
    assert _f3_qnum(c) == ['quanto', 'sobe', 'assenta', 'nível', 'cai'], f'5 knobs no botão: {_f3_qnum(c)}'
    rec = lambda: c.js(f"window.__rec = []; clearInterval(window.__ri); const m = () => stackOf({K})[0].mod[{KN}]; "
                       f"window.__ri = setInterval(() => __rec.push([performance.now() / 1000, btnHeld({I}).on, modLevel(m(), lastAudio)]), 16); return 1")
    def curva():
        R = c.js("clearInterval(window.__ri); return window.__rec")
        t0 = next(t for t, on, v in R if on or v > 0.005)   # (no DISPARAR o clique solta antes de uma amostra: vale o 1o valor que sobe)
        tr = next((t for t, on, _ in R if t > t0 and not on), None)
        return R, t0, tr, lambda a, b, base=None: [v for t, _, v in R if (base or t0) + a <= t <= (base or t0) + b]
    b = _f3_qpt(c, 'aperto', '[data-qp]')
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
    _f3_qarrasta(c, 'nível', 0.5, 0.2)
    r = c.js(f"return [ctlStore().find(x => x.id === {I}).mod.sinal.btn.s, stackOf({K})[0].mod[{KN}].btn.s]")
    assert r[0] < 0.45 and r[0] == r[1], f'o NÍVEL (arrastar pra esquerda = menos) vale na ligação também: {r}'
    c.click(*_f3_qpt(c, 'jeito', '[data-qo="1"]')[:2])
    time.sleep(0.5)
    assert c.js(f"return stackOf({K})[0].mod[{KN}].btn.g") == 0, 'DISPARAR'
    b = _f3_qpt(c, 'aperto', '[data-qp]')
    rec()
    time.sleep(0.2)
    c.click(b[0], b[1])
    time.sleep(3.0)
    R, t0, tr, w = curva()
    assert max(w(0.4, 1.0) or [0]) > 0.93 and max(w(2.6, 2.9) or [1]) < 0.02, 'disparar: um toque = sobe ao topo e volta a zero sozinho'
    c.js(f"btnSet({I}, b => {{ b.g = 1; }}, true); return 1")
    r = c.js(f"const id = {I}, s = []; MIDI.map = {{ 'note/1/40': 'btn:' + id }}; midiRun('note/1/40', 0, true); s.push(btnHeld(id).on);"
             "midiRun('note/1/40', 0, false); s.push(btnHeld(id).on); MIDI.map = {}; return s")
    assert r == [True, False], f'MIDI: nota = aperta, nota off = solta: {r}'
    assert all(c.js(f"return ['q', 'a', 'd', 's', 'r'].map(k => !!CTRL[`bk:${{{I}}}:${{k}}`])")), 'os 5 knobs no MIDI learn'
    c.js("document.activeElement && document.activeElement.blur(); return 1")
    tecm(c, 'Escape')   # da lente do bloco volta pro Q, com o bloco dele escolhido
    time.sleep(0.3)
    assert c.js("return [MAPAV.estado().painel, MAPAV.estado().bloco.id]") == ['qm', cid], f'o bloco do botão escolhido no Q: {c.js("return MAPAV.estado()")}'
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
    está no ar; o GO leva ela já editada e o PRÉ desliga; sair volta a do ar como estava. (rodada 5) o knob = a barra da linha no mapa; o
    monitor do PROGRAMA saiu com o G6 (moldura, faixa e o nome da cena ficam); a troca espera o arrasto da BARRA do mapa (activeDrag)"""
    import dash_server as DS
    a0 = c.js("return activeScene")
    cenas_do_pre(c, 'pr-a', 'pr-b')
    ar = lambda: json.dumps([DS._state['overlays'], DS._state['bindings']], sort_keys=True)
    hue = lambda b: next(x for k, v in b.items() if k != '~ctl' for x in v.get('shaders') or () if 'Matiz' in x['file'])['fx']
    kid = None
    try:
        m0 = ar()
        c.js("cueScene('pr-b'); return 1"); time.sleep(0.4)
        tecla(c, 'p', 'KeyP', 80); time.sleep(0.5)
        assert c.js(PRE_ESTADO) == ['pr-b', 'pr-b', 'pr-a', True], f'P: a mesa na mão é a da PRÓXIMA: {c.js(PRE_ESTADO)}'
        r = c.js("""const q = s => document.querySelector(s), R = q('#pre-bar').getBoundingClientRect(), B = getComputedStyle(document.body, '::after');
          return [q('#pre-bar').textContent, R.left, innerWidth - R.right, q('#cn-name').textContent,
            B.borderTopWidth, B.borderTopColor, q('#pre-btn').classList.contains('on')]""")
        assert 'editando a PRÓXIMA: pr-b' in r[0] and 'o telão segue em pr-a' in r[0] and r[1:3] == [0, 0], f'a faixa, de lado a lado: {r}'
        assert r[3] == 'pr-a', f'o nome da cena no topo segue o que está NO AR: {r}'
        assert r[4] == '4px' and r[5] == 'rgb(177, 140, 255)' and r[6], f'a moldura no painel inteiro, na cor do PRÉ: {r}'
        # knob, fader e apagar um modulo: na PROXIMA
        kid = _f3_kid(c); v0 = c.js(f"return CTRL[{json.dumps(kid)}].get()")
        rm, cm = c.js(f"return {RX('Matiz')}"), ci_de(c, c.js(f"return {RX('Matiz')}"), 'giro')
        foca(c, rm, cm, 'lente')
        BARM = lambda: c.js(f"const b = MAPAV.sh.querySelector('.painel [data-k=\"{rm}|{cm}\"] .bar').getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]")
        b = BARM(); u1 = 0.85 if v0 < 0.5 else 0.15
        c.drag([(b[0] + b[2] * v0, b[1]), (b[0] + b[2] * (v0 + u1) / 2, b[1]), (b[0] + b[2] * u1, b[1])]); time.sleep(0.7)
        v1 = c.js(f"return CTRL[{json.dumps(kid)}].get()")
        assert abs(v1 - v0) > 0.1, f'o knob gira no PRÉ: {v0} -> {v1}'
        f = DS._foto_fora('pr-b')
        assert ar() == m0, 'a mesa NO AR não pode mudar com o knob da PRÓXIMA'
        assert any(abs(v - v1) < 0.01 for v in hue(f['bindings']).values()), f'o knob foi pra PRÓXIMA: {hue(f["bindings"])} x {v1}'
        n0 = c.js("return lastOverlays.length")
        c.js("newBox(lastOverlays.find(o => o.file).file, [40, 300 + Math.max(0, ...lastOverlays.map(o => (o.xy || [0, 0])[1]))]); return 1"); time.sleep(0.8)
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
        # no meio de um arrasto a mesa NAO troca (senao o arrasto gravava uma cena na outra): a BARRA do mapa segurada
        foca(c, rm, cm, 'lente'); b = BARM(); p = (b[0] + b[2] * 0.5, b[1])
        c.mouse('mousePressed', p[0], p[1], 'left', 1, 1); time.sleep(0.2)
        c.js("preLiga(false); return 1"); time.sleep(0.8)
        espera = c.js("return [PRE.cena, PRE.quer, activeDrag]")
        v1 = c.js(f"return CTRL[{json.dumps(kid)}].get()")   # (apertar a barra pôs o valor do ponto: é o que a PRÓXIMA leva pro ar)
        c.mouse('mouseReleased', p[0], p[1], 'left', 1, 0); time.sleep(1.3)
        assert espera == ['pr-b', False, 'mapa'], f'com a barra do mapa na mão a troca espera: {espera}'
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
        tira_cenas(c, a0, 'pr-a', 'pr-b')


@v6
def t6_pre_midi_so_na_proxima(c):
    """/v6 (2026-12-21, pedido: "o MUTE da extrema direita liga e desliga; o MIDI mexe SÓ na próxima; a pegada recomeça ao entrar e ao sair, pra nenhum
    fader pular a cena no ar; LED do MUTE aceso"): MUTE 8 fixo; sem PRÓXIMA marca a seguinte; fader da cena só pega quando passa pelo valor;
    MASTER e botão de cena não chegam no telão; BLACKOUT chega; BANK pula a que está no ar; cena com a letra P: tocar = PRÉ"""
    import dash_server as DS
    a0 = c.js("return activeScene")
    cenas_do_pre(c, 'pm-a', 'pm-b', 'pm-c')
    c.js(MIX_FALSO)
    K = json.dumps(_f3_kid(c))   # (rodada 5) o knob = a linha "giro" do Matiz no mapa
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


def _f4_k(c, f='Matiz'):
    """(rodada 5) o 1o controle CONTÍNUO do átomo f no mapa (knob/fader, não escolha): [rótulo da caixa, ci, id do alvo MIDI]"""
    return c.js(f"const d = MAPAV.dados(), r = {RX(f)}, cs = d.G.nos[r].cs, ci = cs.findIndex(k => !k.os && (k._o.id || '').startsWith('bar:')); return [r, ci, cs[ci]._o.id]")


def _f4_barra(c, r, ci):
    """a BARRA da linha do controle ci da caixa r (onde se arrasta o valor): na caixa; caixa miúda (sem barra) = abre a lente dela"""
    p = mx(c, f'.painel [data-k="{r}|{ci}"] .bar') or mx(c, f'.bx [data-k="{r}|{ci}"] .bar')   # (a lente aberta primeiro: com ela a caixa em foco também ganha barra)
    if not p:
        foca(c, r, ci, 'lente')
        p = mx(c, f'.painel [data-k="{r}|{ci}"] .bar')
    assert p, f'não achei a barra {r}|{ci} no mapa'
    return p


_F4_BARRA_EL = lambda r, ci: f"""(MAPAV.sh.querySelector('.painel [data-k="{r}|{ci}"] .bar') || MAPAV.sh.querySelector('.bx [data-k="{r}|{ci}"] .bar'))"""   # (a MESMA ordem do _f4_barra)


def _f4_vazio(c):
    """(rodada 5) um ponto VAZIO do mapa (nada clicável embaixo): o "vazio do canvas" de antes"""
    p = c.js("""const sh = MAPAV.sh, m = sh.getElementById('main').getBoundingClientRect();
      for (let y = m.bottom - 12; y > m.top + 30; y -= 17) for (let x = m.left + 12; x < m.right - 12; x += 23){ const t = sh.elementFromPoint(x, y);
        if (t && !t.closest('[data-id], [data-k], [data-x], [data-q], [data-solto], [data-cena], [data-gaveta], .painel, .pal, .shelf, .cenas, button')) return [x, y]; }
      return null""")
    assert p, 'o mapa sem um ponto vazio'
    return p


def _f4_q(c, nome, sel=''):
    """(rodada 5) a linha `nome` da lente do bloco no Q (.ql [data-q]) — ou o elemento sel dentro dela: [x da esquerda, y do meio, largura]"""
    return c.js(f"""const r = [...MAPAV.sh.querySelectorAll('.ql [data-q]')].find(r => r.querySelector('.n').lastChild.textContent === {json.dumps(nome)}); if (!r) return null;
      const e = {json.dumps(sel)} ? r.querySelector({json.dumps(sel)}) : r; if (!e) return null; e.scrollIntoView({{block: 'nearest'}}); const b = e.getBoundingClientRect(); return [b.x, b.y + b.height / 2, b.width]""")


@v6
def t6_learn_sessao(c):
    """/v6 (2026-12-21, pedido: "associar várias coisas seguidas e sair quando quiser: faixa fixa MAPEANDO MIDI com botão de sair grande, e um botão do
    controlador que liga e desliga"): Shift+M ou o SOLO (ao soltar) abrem; três controles seguidos sem reabrir; cada alvo mostra a tecla que já
    tem (canvas e HTML); o botão da faixa, o SOLO e o Esc saem; SOLO + outro botão não é toque; quem já usava o SOLO fica com o mapa dele.
    (rodada 5) o 1º alvo = clicar na LINHA do controle no mapa"""
    c.js(MIX_FALSO)
    msg = lambda *b: c.js(f"midiMsg({{ data: {json.dumps(list(b))} }}); return 1")
    try:
        tecla(c, 'M', 'KeyM', 77, 8)
        assert c.js("return [MIDI.learn, MIDI.um]") == [True, False] and 'MAPEANDO MIDI' in c.js('return ' + BARRA), 'Shift+M abre a sessão com a faixa'
        r = c.js("const b = document.getElementById('midi-bar').getBoundingClientRect(), s = document.querySelector('#midi-bar .mb-sai').getBoundingClientRect(), t = document.getElementById('top').getBoundingClientRect(); return [b.left, innerWidth - b.right, b.top - t.bottom, s.width, s.height]")
        assert r[0] == 0 and r[1] <= 1 and abs(r[2]) <= 2 and r[3] >= 90 and r[4] >= 40, f'faixa de lado a lado, colada na barra, e o SAIR grande: {r}'
        r0, ci, kid = _f4_k(c)
        c.click(*_f4_barra(c, r0, ci)); time.sleep(0.2)
        assert c.js("return MIDI.armed") == kid, f'clicar na linha do controle no mapa arma o alvo: {c.js("return MIDI.armed")} x {kid}'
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
    coberto pelo "passe por"; parado no knob, a etiqueta M = MIDI; cena com a letra M: tocar = learn, segurar = a cena.
    (rodada 5) no mapa o alvo do M = o controle EM FOCO (MAPAV.alvo); a caixa da fonte (sem controle) = nada; mexer na barra = "o último em que mexeu\""""
    c.js(MIX_FALSO)
    msg = lambda *b: c.js(f"midiMsg({{ data: {json.dumps(list(b))} }}); return 1")
    try:
        r0, ci, kid = _f4_k(c); K = json.dumps(kid)
        src, free = c.js(f"return {RK(SRCK)}"), _f4_vazio(c)
        c.mouse('mouseMoved', *free); foca(c, src); time.sleep(0.2)
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return MIDI.learn") is False and 'toque M' in c.js("return document.getElementById('toast').textContent"), 'nada em foco nem embaixo do mouse: diz o que fazer'
        foca(c, r0, ci)
        assert c.js("return MAPAV.alvo()") == kid, 'o controle em foco no mapa = o alvo do M'
        tecla(c, 'm', 'KeyM', 77)
        r = c.js("return [MIDI.learn, MIDI.um, MIDI.armed]")
        assert r == [True, True, kid] and 'SÓ ESTE' in c.js('return ' + BARRA), f'M arma só esse: {r}'
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return MIDI.learn") is False, 'M de novo desiste'
        tecla(c, 'm', 'KeyM', 77)
        msg(0xB0, 27, 5); time.sleep(0.2); msg(0xB0, 27, 9); time.sleep(0.05)   # (o fader segue andando na mao)
        r = c.js(f"return [MIDI.learn, midiKeyOf({K}), document.getElementById('toast').textContent, alvoNome({K})]")
        assert r[:2] == [False, 'cc/1/27'] and r[2] == 'fader 3 → ' + r[3] and ' do Matiz' in r[3], f'atribuiu e saiu sozinho, com o aviso: {r}'
        # sem controle em foco: o ultimo em que mexeu (a barra do mapa); o Esc sai
        b = _f4_barra(c, r0, ci)
        c.drag([b, (b[0] + 12, b[1])]); c.mouse('mouseMoved', *free); foca(c, src); time.sleep(0.2)
        tecla(c, 'm', 'KeyM', 77)
        assert c.js("return [MIDI.um, MIDI.armed]") == [True, kid], 'fora de tudo: o último em que mexeu'
        tecla(c, 'Escape', 'Escape', 27)
        assert c.js("return MIDI.learn") is False, 'o Esc sai'
        tecla(c, 'm', 'KeyM', 77); c.click(*free); time.sleep(0.2)
        assert c.js("return MIDI.learn") is False, 'clicar fora (o vazio do mapa) desiste'
        # HTML
        c.mouse('mouseMoved', *center(c, '[data-midi="master"]')); time.sleep(0.2)
        assert 'M = MIDI' in c.js("""return document.querySelector('[data-midi="master"]').title"""), 'a dica do controle diz a tecla'
        tecla(c, 'm', 'KeyM', 77); assert c.js("return MIDI.armed") == 'master', 'vale nos controles em HTML'
        tecla(c, 'm', 'KeyM', 77)
        # cena com a letra M: tocar = learn
        c.mouse('mouseMoved', *free); foca(c, r0, ci); time.sleep(0.2)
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
    k, kn = c.js(f"const k = {KX('Matiz')}; return [k, knobsOf(stackOf(k)[0].file)[0]]")
    c.js("newCtl({kind: 'preset', name: 'respira'}, [40, 2000]); return 1"); time.sleep(0.6)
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
    r = c.js(f"const d = MAPAV.dados(), n = d.G.nos[{RX('Matiz')}], q = n && n.cs.find(q => q._o.kn === {json.dumps(kn)}); return q ? [q.q, q._o.get()] : null")
    assert r and r[0] == 'midi' and abs(r[1] - 100 / 127) < 0.02, f'pausado: o controle no MAPA fica com o MIDI (nao o alterador) e mostra o valor do fader (12-06: "a animacao nao muda"): {r}'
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
    r0, ci = c.js(f"const d = MAPAV.dados(), r = {RX('Matiz')}; return [r, d.G.nos[r].cs.findIndex(q => q._o.kn === {json.dumps(kn)})]")
    c.click(*_f4_barra(c, r0, ci)); time.sleep(0.4)
    r = c.js("return [(MIDI.scenes[activeScene] || {})['cc/1/19'] || null, MIDI.learn, MIDI.pickFor]")
    assert r == [bid, False, ''], f'clicar no controle no MAPA vincula o fader 1 a ele (camada da cena) e fecha: {r} ({bid})'
    c.js("scenePost('/scene-del', { name: 'rq-b' }).catch(() => 0); return 1"); time.sleep(0.4)
    assert c.js("return invariants(invState())") == [], 'invariantes quebradas'
    c.js("MIDI.map = {}; MIDI.scenes = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_rec_arm_learn(c):
    """/v6 (2026-12-06, 3a, pedidos no aparelho): fader com alvo = REC ARM ACESO mesmo sem alterador; segurar o REC ARM = pisca RAPIDO
    depois do REC_SEGURA (ja' trocou); no learn: REC ARM de fader ligado = aceso fixo, livre = pisca; alvo BOTAO = todos acesos;
    REC ARM com alvo continuo escolhido = liga o fader nele; clicar no VAZIO desfaz a escolha; (rodada 5) o alvo = o controle em foco no mapa"""
    r0, ci, kid = _f4_k(c)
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
    free = _f4_vazio(c)
    c.click(*free); time.sleep(0.3)
    assert c.js("return [MIDI.armed, MIDI.learn]") == ['', True], 'clicar no VAZIO do mapa desfaz a escolha (o learn segue aberto)'
    c.js("midiMsg({ data: [0x90, 9, 127] }); midiMsg({ data: [0x80, 9, 0] }); return 1"); time.sleep(0.2)
    assert c.js("return MIDI.pickFor") == 'cc/1/27', 'REC ARM 3 (fader livre) no learn = escolher o alvo do fader 3'
    c.click(*free); time.sleep(0.3)
    assert c.js("return [MIDI.pickFor, MIDI.learn]") == ['', True], 'clicar no VAZIO cancela o "escolha o alvo" do REC ARM; a SESSAO segue (12-21)'
    foca(c, r0, ci)   # (rodada 5) o mapa não acende pelo mouse: o alvo é o controle em FOCO (o que o M e o clique pegam)
    assert c.js("return MAPAV.alvo()") == kid, 'learn: o controle em foco no mapa é o alvo'
    c.js("setLearn(false); MIDI.map = {}; MIDI.scenes = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_frequencia_em_hz(c):
    """/v6 (2026-12-17, pedido: "não é possível fazer as coisas baseada em frequência mesmo?"): a tecla bat|Hz ao lado do knob FREQUENCIA
    troca o relogio sem mudar a velocidade; o knob passa a andar em Hz; voltar tira o hz; o servidor guarda.
    (rodada 5) no mapa = a lente do bloco no Q: a linha "conta em" (batidas | segundos) e a barra da "frequência\""""
    for spec, f in (("{kind: 'preset', name: 'gatilho'}", 'lfo'), ("{kind: 'ev', src: 'batida'}", 'env')):
        c.js(f"newCtl({spec}, [40, 2000]); return 1"); time.sleep(0.6)
        I = json.dumps(c.js("return ctlStore()[ctlStore().length - 1].id"))
        S = f"ctlStore().find(x => x.id === {I}).mod.sinal.{f}"
        assert c.js(f"return MAPAV.abreBloco('c:' + {I})"), f'{f}: o Q devia abrir o bloco do alterador'
        time.sleep(0.5)
        bps = c.js("return (lastBpm || 120) / 60")
        q = _f4_q(c, 'conta em', '[data-qo="1"]')
        assert q, f'{f}: a lente do bloco devia ter "conta em" (batidas | segundos)'
        c.click(q[0] + q[2] / 2, q[1]); time.sleep(0.6)
        hz = c.js(f"return {S}.hz")
        assert hz and abs(hz / bps - 1) < 0.1, f'{f}: em Hz devia manter a velocidade (1 ciclo por batida = {bps}): {hz}'
        b = _f4_q(c, 'frequência', '.bar')
        assert b, f'{f}: a lente devia ter a barra da frequência'
        x0 = b[0] + b[2] * (c.js(f"return stopK(HZ_L, {S}.hz)") + 0.02)
        c.drag([(x0, b[1]), (x0 + b[2] * 0.1, b[1]), (x0 + b[2] * 0.2, b[1])]); time.sleep(0.6)
        h2 = c.js(f"return {S}.hz")
        assert h2 > hz and h2 in c.js("return HZ_L"), f'{f}: arrastar pra direita = mais Hz, numa parada redonda: {hz} -> {h2}'
        c.js(f"CTRL['frq:' + {I}].set(0); CTRL['frq:' + {I}].commit(); return 1"); time.sleep(0.4)
        assert c.js(f"return {S}.hz") == 0.05, f'{f}: MIDI no minimo = 0,05 Hz'
        q = _f4_q(c, 'conta em', '[data-qo="0"]')
        c.click(q[0] + q[2] / 2, q[1]); time.sleep(0.6)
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
    c.js("newCtl({kind: 'preset', name: 'respira'}, [40, 2000]); return 1"); time.sleep(0.6)
    c.js("const s = ctlStore()[ctlStore().length - 1]; s.mod.sinal = { b: ['lfo'], lfo: { f: 'sin', r: 0.125 }, id: s.mod.sinal.id }; lastBpm = 120; mesaMudou(); MAPAV.abreBloco('c:' + s.id); return 1")
    time.sleep(0.5)
    assert not errors(c), f'desenhar o LFO pela formula (a lente do bloco no Q) deu erro: {errors(c)}'


@v6
def t6_midi_some_com_o_modulo(c):
    """/v6 (2026-12-06, pedido: "quando um modulo vinculado e' deletado deve ser deletado o atalho do midi junto; se o atalho ja' foi
    reatribuido e a pessoa da' ctrl z o atalho permanece na nova atribuicao"): apagar o modulo tira o mapa; Ctrl+Z traz de volta;
    reatribuido antes do Ctrl+Z = fica o novo"""
    k, kid = c.js(f"return {KX('Matiz')}"), _f4_k(c)[2]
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
    no fader da mistura, e no Ctrl+Z/refazer. (rodada 5) o módulo novo entra pelo mapa: foco na etapa, Enter, o efeito (= no meio do fio que sai dela)"""
    at = "lastShaderList.find(f => /atomos/.test(f) && fxName(f) === 'Matiz')"
    mapa = lambda: c.js("return MIDI.scenes[activeScene] || {}")
    c.js(f"""const f = {at}, fonte = lastOverlays.find(o => !o.kind && !isTapKey(o.file));
      const a = looseNode([900, 900], prepItems([{{ file: f }}]), '@' + ensureRowId(fonte)), sid = stackOf(chKey(a))[0].id;
      const m = {{ kind: 'mix', id: 'mteste', n: nextNo(), xy: [1500, 900], layers: [{{ from: '@' + fonte.id, opacity: 1 }}, {{ from: '@' + a.id, opacity: 0.5 }}] }};
      lastOverlays.push(m); mesa('ob');
      window._t = {{ a: a.id, sid, f, fonte: fonte.id }};
      MIDI.map = {{}}; MIDI.gone = []; MIDI.scenes = {{ [activeScene]: {{ 'cc/1/16': `bar:${{chKey(a)}}:${{sid}}:giro`, 'cc/1/19': `lay:+mteste:@${{a.id}}` }} }}; saveMidi(); return 1""")
    time.sleep(1.5)   # (o preparo fecha o passo do desfazer dele: o eco do servidor, fora do TOUCH_MS)

    def liga_depois(rid):   # foco na caixa da fileira rid, Enter, "Matiz", Enter
        r = c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {{}}).id === {json.dumps(rid)} && d.T.un[r].kind !== 'mix') || null")
        assert r, f'a fileira {rid} sem caixa no mapa'
        foca(c, r)
        tecm(c, 'Enter'); time.sleep(0.3)
        assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', 'Enter devia abrir o "ligar depois"'
        c.send('Input.insertText', text='matiz'); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(1.2)
    try:
        m0 = mapa()
        certo = lambda: c.js("""const a = lastOverlays.find(o => o.id === window._t.a), m = lastOverlays.find(o => o.id === 'mteste');
          return { 'cc/1/16': `bar:${chKey(a)}:${window._t.sid}:giro`, 'cc/1/19': `lay:+mteste:${m.layers[1].from}` }""")
        assert m0 == certo(), f'preparo: {m0}'
        liga_depois(c.js("return window._t.fonte"))   # um módulo novo ANTES dele: depois da fonte (quem lia a fonte passa a ler o novo)
        time.sleep(1.0)   # (o passo do desfazer fecha quando o eco do servidor chega, fora do TOUCH_MS)
        m1 = mapa()
        assert m1 == certo() and m1['cc/1/16'] != m0['cc/1/16'], f'modulo novo ANTES dele: o knob tinha que seguir: {m0} -> {m1}'
        liga_depois(c.js("return window._t.a"))   # um módulo novo antes da MISTURA: depois dele (a mistura passa a ler o novo)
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
    controle ligado tem o contorno e o selo da peca (antes so' no learn ou de longe); sem mapa, nada. (rodada 5) no mapa = a linha do controle
    fica na cor do MIDI (classe midi) e diz a peça (fader 1, knob…)"""
    r0, ci, kid = _f4_k(c)
    K = json.dumps(kid)
    linha_ = lambda: c.js(f"""const e = MAPAV.sh.querySelector('.bx [data-k="{r0}|{ci}"]'); return e ? [e.classList.contains('midi'), e.textContent] : null""")
    c.js("""MIDI.err = ''; MIDI.access = { inputs: new Map([['i', { name: 'MIDI Mix MIDI 1' }]]), outputs: new Map(), onstatechange: null }; LEDCFG.intro = 0;
      MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; saveMidi(); setLearn(false); return 1""")
    time.sleep(0.8)
    try:
        a = linha_()
        c.js(f"MIDI.scenes = {{ [activeScene]: {{ 'cc/1/16': {K} }} }}; saveMidi(); return 1"); time.sleep(0.6)
        b = linha_()
        peca = c.js("return hwName('cc/1/16')")
        foto = os.environ.get('MIDI_FOTO')
        if foto:
            open(foto, 'wb').write(__import__('base64').b64decode(c.send('Page.captureScreenshot', format='png')['data']))
        assert a and not a[0] and peca not in a[1], f'sem mapa, a linha não tem a marca do MIDI: {a}'
        assert c.js("return MIDI.learn") is False and b and b[0] and peca in b[1], f'a marca no controle ligado, sem learn ({peca}): {a} -> {b}'
    finally:
        c.js("MIDI.access = null; MIDI.map = {}; MIDI.scenes = {}; MIDI.gone = []; LEDCFG.intro = 1; saveMidi(); return 1")


@v6
def t6_midi_pega_na_troca_de_cena(c):
    """(2026-12-18, pedido: "quando trocar de cena quero soft switch tambem para ativar o knob ou fader do midi") trocou a cena: o fader so'
    anda quando passa pelo valor da cena nova. O caso que pulava: mexer o fader na OUTRA cena e voltar pra uma que ficou como o fader a
    deixou; e o teto (alterador manda). Fisico ja' no valor = segue direto; sem a mesa nova = nao mexe; chave desligada = salta"""
    import dash_server as DS
    kid = _f4_k(c)[2]
    K = json.dumps(kid)
    cur = c.js("return activeScene")
    other = next((s['name'] for s in DS._read_scenes() if s.get('name') != cur), None)
    if not other:
        c.js("scenePost('/scene-new', { name: 'pega' }); return 1"); time.sleep(0.8)
        other, cur = cur, 'pega'
        kid = _f4_k(c)[2]; K = json.dumps(kid)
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
    manda. (rodada 5) a MARCA desenhada no canvas saiu com ele: o botão mora no Q e segue alvo (a marca do MIDI no mapa: midi_marca_sempre)"""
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
        r = c.js(f"return [!!CTRL[{B}], midiAlvoExiste({B}), MAPAV.estado().blocos.some(b => b.startsWith('botão') || b.includes('btn') || b.includes('bot'))]")
        assert r[:2] == [True, True], f'(rodada 5) o BOTAO segue alvo do MIDI, com o módulo no Q: {r}'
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
    # (12-06: "a animacao ao desligar o prisma tambem · a saida sempre o contrario da entrada") a de fechar = a de ligar AO CONTRARIO (ledSeq
    # 'apaga'); quem toca e' o servidor ao fechar (luzesFimRegistra -> /luzes-fim: luzes_fim_tudo). (rodada 5: o ledOutro do dash, sem quem chamasse, saiu)
    assert c.js("return LED.seed") == 99, 'a de ligar guarda a variacao (a de fechar toca a mesma)'
    q = c.js("""const a = ledSeq(99, 'acende'), b = ledSeq(99, 'apaga'), n = a.length - LED_FIM.length, J = JSON.stringify;
      return [J(a.slice(0, n).reverse()) === J(b), b.reduce((x, y) => x + y[1], 0)]""")
    assert q[0] and 2900 <= q[1] <= 3000, f'(12-06: "sem as piscadas finais pra fechar") fechar = SO os quadros de ligar de tras pra frente: {q}'
    c.js("MIDI.map = {}; saveMidi(); MIDI.access = null; return 1")


@v6
def t6_sem_saida_mais_saida(c):
    """/v6 (2026-12-05, pedido: "depois de deletar a saida nao consegui adicionar de novo"): sem saida, da' pra criar UMA saida ja' lendo a
    ponta da corrente. (rodada 5) no mapa: o menu da etapa (direito) "mandar pra uma saída", e a paleta (Ctrl+K) oferece a saída nova"""
    c.js("for (const o of [...outRows()]) healRemove(o); sendOverlays(true); setSel('', -1, true); return 1")
    time.sleep(0.8)
    assert c.js("return outRows().length") == 0, 'as saidas nao sairam'
    tecm(c, 'k', mods=2); time.sleep(0.3)
    c.send('Input.insertText', text='saída nova'); time.sleep(0.3)
    n = c.js("return MAPAV.estado().pal.n")
    tecm(c, 'Escape'); time.sleep(0.2)
    assert n >= 1, 'sem saida: a paleta devia oferecer a saída nova'
    r = c.js(f"return {RX('Matiz')}")
    c.click(*caixa(c, r), button='right'); time.sleep(0.4)
    its = c.js("return " + MENU)
    assert 'mandar pra uma saída' in its, f'o menu da etapa sem "mandar pra uma saída": {its}'
    menu_click(c, 'mandar pra uma saída'); time.sleep(0.8)
    k = c.js(f"return {KX('Matiz')}")
    r = c.js("const o = outRows(); return [o.length, o[0] ? (o[0].layers || []).map(L => nodeKeyOfRef(L.from)).filter(Boolean) : []]")
    assert r[0] == 1 and r[1] == [k], f'"mandar pra uma saída" nao criou uma saida lendo a ponta (o Matiz): {r}'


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
    r = c.js("""const k = """ + SRCK + """, b = binding(k, true); b.shaders.push({ file: 'image.frag', opacity: 1, fx: { wave: 1 } });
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


@v6
def t6_ir_ate(c):
    """/v6 (revisao geral C1): IR ATE' = digitar o nome + Enter escolhe o modulo e a vista vai ate' ele. (rodada 5) no mapa = a paleta
    (Ctrl+K): "etapa matiz" + Enter põe o FOCO no Matiz e a caixa dele fica à vista"""
    tecm(c, 'k', mods=2); time.sleep(0.3)
    assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'tudo', 'Ctrl+K nao abriu a paleta'
    c.send('Input.insertText', text='etapa matiz'); time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, 'a busca nao achou o Matiz'
    tecm(c, 'Enter'); time.sleep(0.6)
    r = c.js(f"""const r = {RX('Matiz')}, e = MAPAV.sh.querySelector(`.bx[data-id="${{r}}"]`), b = e && e.getBoundingClientRect(), m = MAPAV.sh.getElementById('main').getBoundingClientRect();
      return [MAPAV.estado().foco.id === r, !!b && b.top >= m.top - 1 && b.bottom <= m.bottom + 1 && b.left >= m.left - 1 && b.right <= m.right + 1, MAPAV.estado().pal]""")
    assert r == [True, True, None], f'nao foi ate o Matiz (foco nele, a caixa a vista, a paleta fechada): {r}'


@v6
def t6_roda_depois_do_escolhido(c):
    """/v6 (revisao geral C2): com um modulo escolhido, o atomo novo ENTRA DEPOIS dele (no fio que sai dele, se for um so'); antes nascia solto.
    (rodada 5) no mapa: foco no Matiz, Enter ("ligar depois"), digitar e Enter"""
    LE = "(k => lastOverlays.reduce((n, o) => n + (nodeKeyOfRef(o.file) === k ? 1 : 0) + (o.layers || []).filter(L => nodeKeyOfRef(L.from) === k).length, 0))"
    k = c.js(f"return {KX('Matiz')}"); K = json.dumps(k)
    nw = c.js(f"return {LE}({K})")
    ids0 = c.js("return lastOverlays.map(o => o.id)")
    foca(c, c.js(f"return {RX('Matiz')}"))
    tecm(c, 'Enter'); time.sleep(0.3)
    c.send('Input.insertText', text='desfocar'); time.sleep(0.3)
    tecm(c, 'Enter'); time.sleep(0.7)
    r = c.js(f"""const o = lastOverlays.find(o => !{json.dumps(ids0)}.includes(o.id)); if (!o) return null; const k = chKey(o);
      return [visName(k), o.file, '@' + rowOf({K}).id, {LE}({K}), {LE}(k)]""")
    assert r and r[0] != 'Matiz' and r[1] == r[2], f'o novo nao le o escolhido: {r}'
    if nw == 1:
        assert r[3] == 1 and r[4] == 1, f'com um fio saindo, o novo devia entrar NO fio (quem lia o Matiz le o novo): {r}'
    c.js("undo(); return 1")
    time.sleep(0.4)


@v6
def t6_alvo_24px(c):
    """/v6 (revisao geral C6): o que se clica tem >= 24 px na tela (WCAG 2.5.8). (rodada 5) vira CONFERÊNCIA no mapa: onde se MEXE — a linha de
    cada controle na LENTE e as linhas extras dela — tem >= 24 px. (As linhas das caixas miúdas são do desenho aprovado, ~16 px: lá se escolhe,
    e o teclado/a lente fazem o resto.)"""
    foca(c, c.js(f"return {RX('Matiz')}"), 0, 'lente')
    r = c.js("""const sh = MAPAV.sh, h = s => [...sh.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => [s, Math.round(e.getBoundingClientRect().height), Math.round(e.getBoundingClientRect().width)]);
      const L = [...h('.painel [data-k]'), ...h('.painel [data-x]')];
      return [L.length, L.filter(([s, a, w]) => a < 24 || w < 24)]""")
    assert r[0] >= 3 and not r[1], f'alvo com menos de 24 px na lente: {r[1][:6]} (de {r[0]})'


@v6
def t6_menu_direito(c):
    """/v6 (revisao geral C9, C10): DIREITO num knob = aprender MIDI ali mesmo. (rodada 5) no mapa = o direito na LINHA do controle; o direito
    no FIO (ir à origem / ao destino / tirar) saiu com o canvas: o fio do mapa não se clica (← → andam pela corrente, "recebe de" na lente troca e tira)"""
    r0, ci, kid = _f4_k(c, 'Contornar')
    c.click(*linha(c, r0, ci), button='right')
    time.sleep(0.3)
    its = c.js("return [...document.querySelectorAll('.ctxm .nm-it b')].map(b => b.textContent)")
    assert its and 'aprender MIDI' in its, f'o menu do controle nao oferece aprender MIDI: {its}'
    c.js(f"[...document.querySelectorAll('.ctxm .nm-it')][{its.index('aprender MIDI')}].click(); return 1")
    time.sleep(0.2)
    r = c.js("return [MIDI.learn, MIDI.armed]")
    c.js("setLearn(false); return 1")
    assert r[0] and r[1] == kid, f'aprender MIDI nao armou o controle: {r} ({kid})'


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
    """/v6 (revisao geral B1-A, B3, B5): a lista abre JA' com a busca e o cursor no campo; sem o Fundo (= Assunto invertido, oculto) e sem
    alterador de nome repetido. (rodada 5) a roda virou a paleta do mapa (Ctrl+K / Enter = "ligar depois"); os favoritos (★) e recentes da roda
    nao foram pra paleta"""
    tecm(c, 'k', mods=2); time.sleep(0.4)
    r = c.js("const q = MAPAV.sh.querySelector('.pal input'); return [!!q, MAPAV.sh.activeElement === q]")
    assert r == [True, True], f'a paleta nao abriu com a busca em foco: {r}'
    tecm(c, 'Escape'); time.sleep(0.2)
    foca(c, c.js(f"return {RX('Matiz')}"))
    tecm(c, 'Enter'); time.sleep(0.3)
    def n(t):
        c.send('Input.insertText', text=t); time.sleep(0.3)
        return c.js("return [...MAPAV.sh.querySelectorAll('.pal .li b')].map(b => b.textContent)")
    a = n('assunto')
    c.js("const i = MAPAV.sh.querySelector('.pal input'); i.value = ''; i.dispatchEvent(new Event('input')); return 1")
    f = n('fundo')
    tecm(c, 'Escape'); time.sleep(0.2)
    assert 'Assunto' in a and 'Fundo' not in f, f'o Fundo (oculto) ainda aparece pra montar: {a} / {f}'
    ct = c.js("return ctlItems().map(c => c.name)")
    assert len(ct) == len(set(ct)), f'alterador com nome repetido: {sorted(ct)}'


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
    r = c.js("return [BAND_NAMES, null, LFO_SHAPES.map(x => x[0]), Object.keys(PRESET_TXT), LAYER_BLENDS.map(x => x[0]), GRP_BANDS]")   # (rodada 5: o SOUND_EV era do canvas e saiu)
    assert r[0] == list(D.BAND_NAMES), f'faixas: {r[0]}'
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
    """/v6 (revisao geral R1): a mesa VAZIA diz por onde comecar (antes: preto, sem dica; a 1a abertura do app vinha com a webcam e um video
    que nao existiam); a gaveta do Equipamento deixa a mesa a' vista (<= 640 px). (rodada 5) a dica e' a do mapa"""
    c.js("lastOverlays = []; for (const k of Object.keys(lastBindings)) delete lastBindings[k]; sendOverlays(true); sendBindings(true); cvSig = ''; renderBoxes(); mesaMudou(); MAPAV.refaz(true); return 1")
    time.sleep(1.2)
    r = c.js("const d = MAPAV.dados(), m = MAPAV.sh.querySelector('.msg'); return [Object.values(d.T.un).filter(u => u.kind === 'src' || u.kind === 'atom').length, m ? m.textContent : '']")
    assert r[0] == 0 and 'Ctrl+K' in r[1] and 'FONTE' in r[1], f'a mesa vazia (sem fonte nem efeito; a saída vazia pode ficar) nao mostrou a dica: {r}'
    c.js("openDrawer('eq', 'entrada'); return 1")
    time.sleep(0.4)
    w = c.js("return Math.round(document.getElementById('eq').getBoundingClientRect().width)")
    c.js("openDrawer(''); return 1")
    assert w <= 640, f'a gaveta do Equipamento cobre o mapa: {w} px'


@v6
def t6_hud_motor(c):
    """/v6 (revisao geral R5): o HUD do canvas mostra o MOTOR (fps de verdade da saida e os ms de trabalho por quadro), nao so' o painel"""
    c.js("renderTop({output: {fps: 41.5, fps_target: 60, ms: 21.3}}); return 1")
    r = c.js("return motorHud && [motorHud.fps, motorHud.tgt, motorHud.ms]")
    assert r == [41.5, 60, 21.3], f'o HUD nao recebeu o motor: {r}'


LIDOS = "JSON.stringify(Object.fromEntries(lastOverlays.map(o => [o.id, inputsOf(o).map(w => [w.port, w.i ?? null, w.ref])])))"

_F4_CABE = """(() => { const d = MAPAV.dados(), sh = MAPAV.sh, m = sh.querySelector('.mapa').getBoundingClientRect(), cx = [...sh.querySelectorAll('.bx')];
  const R = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, cai = cx.map(R), ruim = [];
  for (let i = 0; i < cai.length; i++){ const a = cai[i]; if (a[0] < m.left - 1 || a[2] > m.right + 1 || a[1] < m.top - 1 || a[3] > m.bottom + 1) ruim.push('fora ' + cx[i].dataset.id);
    for (let j = i + 1; j < cai.length; j++){ const b = cai[j]; if (a[0] < b[2] - 1 && b[0] < a[2] - 1 && a[1] < b[3] - 1 && b[1] < a[3] - 1) ruim.push(cx[i].dataset.id + ' x ' + cx[j].dataset.id); } }
  const faltam = Object.keys(d.G.nos).filter(r => !d.L.caixas[r] && !(d.L.rep || {})[r]);
  return { ruim, faltam, caixas: cx.length }; })()"""   # (rodada 5) a mesa inteira a' vista no mapa: cada caixa no lugar (ou dobrada), nenhuma fora nem em cima de outra
# (rodada 6a, 2026-12-23, pedido dele: "prefiro arrastar a tela ao invés de comprimir") o mapa NÃO encolhe pra caber na janela: ROLA. "Fora" = fora
# do MAPA (a área que a vista alcança rolando/arrastando), não da janela


@v6
def t6_vista_padrao_e_o_h(c):
    """/v6 (2026-12-18, pedido: "os quadros nunca aparecem centralizados (...) que o centro fosse por padrão o resultado da tecla H"): abrir, trocar de
    cena e mudar a janela = a vista do H; o que nasce fora dela recentra. (rodada 5) o mapa NÃO tem câmera: a vista é sempre a mesa inteira —
    abrir, um módulo novo, desfazer e mudar a janela = toda caixa à vista (ou dobrada), nenhuma fora nem em cima de outra. (rodada 6a) o mapa
    não encolhe: "à vista" = dentro do MAPA que rola"""
    def cabe(quando):
        for _ in range(25):
            time.sleep(0.15)
            d = c.js(f"return {_F4_CABE}")
            if d and not d['ruim'] and not d['faltam'] and d['caixas'] >= 3:
                return
        raise AssertionError(f'{quando}: a mesa nao cabe a vista no mapa: {d}')
    c.send('Page.reload')
    time.sleep(1.0)
    for _ in range(60):
        time.sleep(0.15)
        try:
            if c.js("return !!(MAPAV.on && Object.keys(MAPAV.dados().G.nos || {}).length > 2)"):
                break
        except RuntimeError:
            pass
    cabe('abrir')
    c.js("looseNode([-900, -700], prepItems([{ file: lastShaderList.find(f => /Lente/.test(f)) }]), '@' + ensureRowId(lastOverlays.find(o => !o.kind && !isTapKey(o.file)))); return 1")
    cabe('modulo novo (lugar fora de tudo)')
    c.js("undo(); return 1")
    cabe('desfazer')
    c.send('Emulation.setDeviceMetricsOverride', width=1240, height=600, deviceScaleFactor=1, mobile=False)
    try:
        cabe('janela menor')
    finally:
        c.send('Emulation.clearDeviceMetricsOverride')
    cabe('janela de volta')


@v6
def t6_vista_centra_na_cena(c):
    """/v6: trocar de cena = a cena nova inteira a' vista; e o que estava na mao cai sem mudar a cena nova. (rodada 5) no mapa: a cena volta igual
    e cabe; a paleta aberta ("ligar depois", o cabo na mão de antes) fecha na troca e não liga nada na cena nova"""
    import dash_server as DS
    cur, ini = c.js("return activeScene"), json.loads(c.js(f"return {LIDOS}"))
    c.js("scenePost('/scene-new', { name: 'vista x' }); return 1")
    time.sleep(1.3)
    assert c.js("return activeScene") == 'vista x', 'a cena do teste nao nasceu'

    def vai(nm):
        DS.apply_scene(nm)
        for _ in range(40):
            time.sleep(0.15)
            if c.js(f"return activeScene === {json.dumps(nm)} && !revHold.ov && !revHold.b"):
                break
        time.sleep(0.4)
    try:
        vai(cur)
        assert json.loads(c.js(f"return {LIDOS}")) == ini, 'a cena voltou diferente'
        d = c.js(f"return {_F4_CABE}")
        assert not d['ruim'] and not d['faltam'], f'a cena nova nao coube a vista: {d}'
        foca(c, c.js(f"return {RX('Matiz')}"))
        tecm(c, 'Enter'); time.sleep(0.3)
        assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'ligar', 'Enter devia abrir o "ligar depois"'
        vai('vista x')
        l2 = c.js(f"return {LIDOS}")
        assert not c.js("return MAPAV.estado().pal"), 'a paleta da cena velha ficou aberta na cena nova'
        tecm(c, 'Enter'); time.sleep(0.4)
        tecm(c, 'Escape'); time.sleep(0.2)
        assert c.js(f"return {LIDOS}") == l2, 'o Enter depois da troca ligou algo na cena nova'
        vai(cur)
        assert json.loads(c.js(f"return {LIDOS}")) == ini, 'trocar de cena com a paleta aberta mudou a cena'
    finally:
        if c.js("return activeScene") != cur:
            vai(cur)
        c.js("scenePost('/scene-del', { name: 'vista x' }).catch(() => 0); return 1"); time.sleep(0.4)


@v6
def t6_novo_nasce_onde_cliquei(c):
    """/v6 (2026-12-18, bug: "na hora de adicionar coisa nova"): o modulo novo nasce sem empurrar o patch (antes ia pra posicao 0 e empurrava
    tudo; a MAO ficava pra tras). (rodada 5) no mapa o lugar no canvas não se vê: o que nasce pela paleta, a MÃO e um alterador não mudam o
    lugar guardado (xy) de ninguém, e o novo ganha a caixa dele"""
    XY = "JSON.stringify(Object.fromEntries(lastOverlays.map(o => [o.id, o.xy])))"
    t0 = json.loads(c.js(f"return {XY}"))
    tecm(c, 'k', mods=2); time.sleep(0.3)
    c.send('Input.insertText', text='novo mixer'); time.sleep(0.3)
    tecm(c, 'Enter'); time.sleep(0.7)
    t1 = json.loads(c.js(f"return {XY}"))
    novo = [k for k in t1 if k not in t0]
    assert len(novo) == 1, f'devia nascer 1: {novo}'
    assert all(t1[k] == t0[k] for k in t0), f'os outros andaram: {t0} -> {t1}'
    assert c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).some(r => (d.T.un[r].row || {{}}).id === {json.dumps(novo[0])}) || (d.G.soltos || []).some(r => (d.T.un[r].row || {{}}).id === {json.dumps(novo[0])})"), 'o novo nao apareceu no mapa'
    c.js("newMao([300, 1500]); newCtl({ kind: 'lfo' }, [lastOverlays[0].xy[0] + 20, lastOverlays[0].xy[1] + 20]); return 1")
    time.sleep(0.6)
    t2 = json.loads(c.js(f"return {XY}"))
    assert all(t2[k] == t1[k] for k in t1), f'a MÃO / o alterador novo deslocaram os outros: {t1} -> {t2}'


@v6
def t6_efeito_solto_no_vazio(c):
    """/v6 (2026-12-18): um efeito solto no VAZIO nasce (antes: nada acontecia, sem aviso). (rodada 5) no mapa: a paleta (Ctrl+K) "receita solta" =
    nasce SEM ENTRADA (uma faixa nova no mapa, que não vai pro ar até ligar: "recebe de" na lente)"""
    ids0 = c.js("return lastOverlays.map(o => o.id)")
    tecm(c, 'k', mods=2); time.sleep(0.3)
    c.send('Input.insertText', text='receita solta'); time.sleep(0.3)
    assert c.js("return MAPAV.estado().pal.n") >= 1, 'a paleta sem receita solta'
    tecm(c, 'Enter'); time.sleep(0.8)
    r = c.js(f"""const d = MAPAV.dados(), novos = lastOverlays.filter(o => !{json.dumps(ids0)}.includes(o.id));
      return [novos.length, novos.map(o => Object.keys(d.G.nos).some(r => (d.T.un[r].row || {{}}).id === o.id) || (d.G.soltos || []).some(r => (d.T.un[r].row || {{}}).id === o.id)), novos.map(o => o.file)]""")
    assert r[0] >= 1 and all(r[1]) and all(f.startswith('@') for f in r[2]), f'a receita solta nao nasceu no mapa (sem entrada): {r}'


@v6
def t6_out_com_cabo_ate_um_in(c):
    """/v6 (2026-12-18, bug: "uns bugs na hora de soltar a cordinha"): o OUT que JA' tem cabo, ligado no IN de outro modulo = esse OUT entra ali e o
    cabo antigo fica. (rodada 5) no mapa (sem cabo): a lente do efeito "recebe de" o Matiz; o Matiz "entrar no mix" (menu da etapa); o cabo
    antigo (Matiz -> saída) fica; um Ctrl+Z desfaz cada um"""
    c.js("""const f = lastShaderList.find(f => /Lente/.test(f)), src = lastOverlays.find(o => !o.kind && !isTapKey(o.file));
      window.LID = looseNode([400, 3000], prepItems([{ file: f }]), '@' + ensureRowId(src)).id; window.MID = newMix('mix', null, [1300, 3000]).id; return 1""")
    time.sleep(0.7)
    le = lambda: json.loads(c.js(f"return {LIDOS}"))
    mat, lid, mix = c.js(f"return [rowOf({KX('Matiz')}).id, LID, MID]")
    ini = le()
    rot = lambda rid: c.js(f"const d = MAPAV.dados(); return Object.keys(d.G.nos).find(r => (d.T.un[r].row || {{}}).id === {json.dumps(rid)}) || null")
    def pal(r, acao, item):
        foca(c, r)
        tecm(c, 'k', mods=2); time.sleep(0.3)
        c.send('Input.insertText', text=acao); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(0.4)
        assert (c.js("return MAPAV.estado().pal") or {}).get('modo') == 'opcao', f'"{acao}" devia abrir a lista: {c.js("return MAPAV.estado()")}'
        c.send('Input.insertText', text=item); time.sleep(0.3)
        tecm(c, 'Enter'); time.sleep(0.7)
    # 1) o efeito LID recebe do Matiz (no lugar da fonte)
    assert rot(lid), 'o efeito novo sem caixa no mapa'
    pal(rot(lid), 'recebe de', 'matiz')
    r = le()
    assert r[lid] == [['a', None, '@' + mat]], f'a lente "recebe de": devia ler o Matiz: {r[lid]}'
    assert all(r[k] == ini[k] for k in ini if k != lid), f'"recebe de" mexeu noutra ligacao (o cabo antigo do Matiz fica): {ini} -> {r}'
    c.js("undo(); return 1"); time.sleep(0.5)
    assert le() == ini, '"recebe de": um Ctrl+Z devia desfazer'
    # 2) o Matiz entra no mix MID (e segue indo pra saida)
    pal(c.js(f"return {RX('Matiz')}"), 'entrar no mix', c.js(f"return mixName(rowById({json.dumps(mix)}))"))
    r = le()
    assert any(x[2] == '@' + mat for x in r[mix]), f'"entrar no mix": o mix devia ler o Matiz: {r[mix]}'
    assert all(r[k] == ini[k] for k in ini if k != mix), f'"entrar no mix" mexeu noutra ligacao: {ini} -> {r}'
    c.js("undo(); return 1"); time.sleep(0.5)
    assert le() == ini, '"entrar no mix": um Ctrl+Z devia desfazer'


@v6
def t6_cabo_volta_pro_lugar(c):
    """/v6 (2026-12-18): o gesto cortado pelo sistema (pointercancel) não deixa nada torto; antes o cabo saia. (rodada 5) no mapa (sem cabo): a
    BARRA do controle arrastada e cortada pelo sistema = o valor fica onde estava no corte, gravado, um Ctrl+Z volta, e o mapa segue respondendo
    (o clique seguinte escolhe outra caixa); as ligações não mudam"""
    le = lambda: json.loads(c.js(f"return {LIDOS}"))
    ini = le()
    r0, ci, kid = _f4_k(c, 'Contornar')
    K = json.dumps(kid)
    v0 = c.js(f"return CTRL[{K}].get()")
    b = _f4_barra(c, r0, ci)
    w = c.js(f"return {_F4_BARRA_EL(r0, ci)}.getBoundingClientRect().width")
    x0 = b[0] - w / 2 + w * 0.2
    c.mouse('mouseMoved', x0, b[1])
    c.mouse('mousePressed', x0, b[1], 'left', 1, 1)
    for k in range(1, 6):
        c.mouse('mouseMoved', x0 + k * w * 0.1, b[1], 'left', 0, 1)
    time.sleep(0.3)   # (o pointermove anda no quadro: o último chega antes do corte)
    c.js(f"{_F4_BARRA_EL(r0, ci)}.dispatchEvent(new PointerEvent('pointercancel', {{ pointerId: 1, bubbles: true }})); return 1")
    time.sleep(0.3)
    c.mouse('mouseReleased', x0 + w * 0.9, b[1] + 90, 'left', 1, 0)
    time.sleep(0.5)
    v1 = c.js(f"return CTRL[{K}].get()")
    assert abs(v1 - 0.7) < 0.06 and le() == ini, f'pointercancel: o valor fica onde estava no corte (~0,7) e as ligações não mudam: {v0} -> {v1}'
    c.js("undo(); return 1"); time.sleep(0.5)
    assert abs(c.js(f"return CTRL[{K}].get()") - v0) < 0.02, 'um Ctrl+Z devia voltar o valor de antes do gesto cortado'
    m = c.js(f"return {RX('Matiz')}")
    c.click(*caixa(c, m)); time.sleep(0.4)
    assert c.js("return MAPAV.estado().foco.id") == m and le() == ini, 'depois do gesto cortado o clique devia escolher a outra caixa (o mapa preso?)'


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
