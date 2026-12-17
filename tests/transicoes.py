"""(2026-12-17, etapa 7: "mais transicoes de cena") AS TRANSICOES, uma por uma, na placa, com o embrulho de verdade do motor.

Cada transitions/*.glsl: compila; no comeco e' EXATAMENTE a cena que sai e no fim EXATAMENTE a que entra (senao a troca da' um pulo no
ultimo quadro); sem NaN; cabecalho completo (ms, cat de uma familia que o painel conhece, uma frase do que faz); nao PISCA (do preto pro branco, em
1 s: ela passa depois do anti-estrobo, entao ninguem a filtra); e quanto custa a 1280x720.
Roda: .venv/bin/python tests/transicoes.py [pasta] [--foto arquivo.png]     (~5 s; sem placa de video avisa e sai)"""
import glob
import os
import re
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
import matriz            # noqa: E402
import native_synth as N  # noqa: E402

FAMS = ('misturar', 'cortina', 'mover', 'desmanchar')   # = TRANS_FAMS no dash5.html
MS_MAX = 2.0             # custo na placa a 1280x720 (o quadro inteiro tem 16,6 ms)


def compila(c, src):
    """o matriz.Ctx.compile poe o preludio dos atomos; aqui o embrulho e' o das transicoes"""
    de = matriz.dash_data.atom_source
    matriz.dash_data.atom_source = lambda rel, s: N._wrap_transition(s)
    try:
        return c.compile('', src)
    finally:
        matriz.dash_data.atom_source = de


def imagens(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    a = np.dstack([0.15 + 0.2 * u, 0.3 + 0.4 * v, 0.6 + 0.3 * u, np.ones_like(u)])
    a[(((u * 16).astype(int) + (v * 9).astype(int)) % 2) == 0] *= (0.8, 0.8, 0.8, 1)
    b = np.dstack([0.8 + 0.2 * v, 0.45 * u + 0.2, 0.15 + 0.1 * v, np.ones_like(u)])
    b[np.hypot((u - 0.5) * w / h, v - 0.5) < 0.3] = (1, 0.95, 0.8, 1)
    return a.astype(np.float32), b.astype(np.float32)


def main(argv):
    foto = argv[argv.index('--foto') + 1] if '--foto' in argv else None
    pasta = next((a for a in argv if a != foto and not a.startswith('--')), os.path.join(ROOT, 'transitions'))
    try:
        c = matriz.Ctx()
    except Exception as e:
        print('transicoes: sem GL aqui (' + str(e).splitlines()[0][:80] + '), pulado')
        return 0
    GL, w, h = c.gl, 320, 180
    U = matriz.UNITS
    U.update(u_from=0, u_to=1)
    A, B = imagens(w, h)
    liso = lambda v: np.dstack([np.full((h, w), v, np.float32)] * 3 + [np.ones((h, w), np.float32)])
    ta, tb, t0, t1, out = c.tex(w, h, A), c.tex(w, h, B), c.tex(w, h, liso(0.0)), c.tex(w, h, liso(1.0)), c.tex(w, h)
    g_out, ga, gb = c.tex(1280, 720), c.tex(1280, 720, imagens(1280, 720)[0]), c.tex(1280, 720, imagens(1280, 720)[1])
    fails, linhas = [], []

    def quadro(prog, p, a, b):
        c.draw(prog, out, w, h, {'u_resolution': (float(w), float(h)), 'u_progress': p}, {'u_from': a, 'u_to': b, 'blank': a})
        return c.read(out, w, h)
    for f in sorted(glob.glob(os.path.join(pasta, '*.glsl'))):
        n, src = os.path.basename(f), open(f, encoding='utf-8').read()
        ruim = []
        ms = re.search(r'//\s*ms:\s*(\d+)', src)
        cat = re.search(r'//\s*cat:\s*(\w+)', src)
        desc = [ln for ln in src.splitlines() if ln.startswith('//') and not re.match(r'//\s*(ms|cat|nome):', ln)]
        if not ms or not cat or cat.group(1) not in FAMS or not desc:
            ruim.append('cabecalho incompleto (ms, cat, uma frase)')
        try:
            prog = compila(c, src)
        except RuntimeError as e:
            fails.append(f'{n}: nao compila: {e}')
            continue
        q0, q1 = quadro(prog, 0.0, ta, tb), quadro(prog, 1.0, ta, tb)
        d0, d1 = np.abs(q0[::-1] - A).max(), np.abs(q1[::-1] - B).max()   # (read devolve de cabeca pra baixo em relacao a' textura)
        if d0 > 2 / 255:
            ruim.append(f'comeco diferente da cena que sai ({d0:.3f})')
        if d1 > 2 / 255:
            ruim.append(f'fim diferente da cena que entra ({d1:.3f})')
        meio = [quadro(prog, p, ta, tb) for p in (0.15, 0.35, 0.5, 0.65, 0.85)]
        if not all(np.isfinite(m).all() for m in meio):
            ruim.append('NaN/Inf')
        # PISCAR: preto -> branco em 1 s a 60 fps; conta, em cada ponto, as idas e voltas de mais de 10% (3 pares por segundo em 1/4 da tela = o
        # limite da protecao) e, na media da tela, qualquer volta
        l = np.stack([quadro(prog, i / 60.0, t0, t1)[:, :, :3].mean(2) for i in range(61)])
        ref, dire, voltas = l[0].copy(), np.zeros((h, w), int), np.zeros((h, w), int)
        for q in l[1:]:
            d = q - ref
            s = np.where(np.abs(d) > 0.1, np.sign(d), 0).astype(int)
            voltas += (s != 0) & (dire != 0) & (s != dire)
            dire = np.where(s != 0, s, dire)
            ref = np.where((s != 0) | (np.sign(d) == dire), q, ref)
        area = float((voltas >= 5).mean())
        med = l.mean((1, 2))
        cai = float((np.maximum.accumulate(med) - med).max())
        if area > 0.25 or (cai > 0.1 and 'black' not in n):
            ruim.append(f'pisca: {area:.0%} da tela com 3 pares/s, a media volta {cai:.2f}')
        uni, tx = {'u_resolution': (1280.0, 720.0), 'u_progress': 0.45}, {'u_from': ga, 'u_to': gb, 'blank': ga}
        for _ in range(5):
            c.draw(prog, g_out, 1280, 720, uni, tx)
        GL.glFinish()
        t = time.perf_counter()
        for _ in range(60):
            c.draw(prog, g_out, 1280, 720, uni, tx)
        GL.glFinish()
        custo = (time.perf_counter() - t) / 60 * 1000
        if custo > MS_MAX:
            ruim.append(f'cara: {custo:.2f} ms por quadro')
        print(f"{'FALHA' if ruim else 'ok   '} {n:18} {cat.group(1) if cat else '?':11} {ms.group(1) if ms else '?':>5} ms  placa {custo:.2f} ms  voltas {area:.0%}  {'; '.join(ruim)}")
        fails += [f'{n}: {r}' for r in ruim]
        linhas.append((n, meio))
    if foto:
        import cv2
        L = []
        for n, m in linhas:
            r = (np.hstack(m)[:, :, :3].clip(0, 1) * 255).astype(np.uint8)[:, :, ::-1].copy()
            cv2.putText(r, n, (6, 24), 0, 0.7, (255, 255, 255), 2)
            L.append(r)
        cv2.imwrite(foto, np.vstack(L))
    print(f'transicoes: {len(linhas)} arquivos,', 'ok' if not fails else f'{len(fails)} falha(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
