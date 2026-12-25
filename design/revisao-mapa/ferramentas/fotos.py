"""FOTOS de todas as superfícies (tests/estetica.py) em qualquer largura: o estetica só faz 1366.
    GESTOS_SLOT=1 .venv/bin/python design/revisao-mapa/ferramentas/fotos.py 1920 1080 /tmp/f1920      (até 3 larguras juntas, um slot cada)"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tests'))
W, H = int(sys.argv[1]), int(sys.argv[2]); out = sys.argv[3]
import dash_gestos as T, estetica as E
b0 = T.boot
def boot(*a, **k):
    r = b0(*a, **k); c = r[0]; s0 = c.send
    def send(m, **kw):
        if m == 'Emulation.setDeviceMetricsOverride': kw['width'], kw['height'] = W, H
        return s0(m, **kw)
    c.send = send
    return r
T.boot = boot
E.main(out, sys.argv[4:])
