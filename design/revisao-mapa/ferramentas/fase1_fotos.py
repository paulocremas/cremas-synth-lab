"""FASE 1: as fotos do A1 (fio e plugue), do A5 (a lista do L) e do A6 (o ■ do título), na mesma mesa. Rodar no painel de antes e no de depois:
    GESTOS_SLOT=1 .venv/bin/python design/revisao-mapa/ferramentas/fase1_fotos.py <pasta> <antes|depois>"""
import sys, os, time, base64
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tests'))
import dash_gestos as T
out, tag = sys.argv[1], sys.argv[2]
c, br, tmp, _ = T.boot()
foto = lambda n: open(os.path.join(out, f'{n}-{tag}.png'), 'wb').write(base64.b64decode(c.send('Page.captureScreenshot', format='png')['data']))
try:
    c.send('Emulation.setDeviceMetricsOverride', width=1366, height=768, deviceScaleFactor=1, mobile=False)
    T.v6_open(c)
    c.js(f"""const a = rowOf({T.KX('Contornar')}), b = rowOf({T.KX('Matiz')}), s = lastOverlays.find(o => '@' + o.id === a.file), m = newMix('mix', '@' + s.id, [1340, 900]);
      plug('@' + a.id, {{key: chKey(m), port: 'L', idx: 901}}); plug('@' + b.id, {{key: chKey(m), port: 'L', idx: 902}}); newMix('out', '@' + m.id, [1800, 900]); MAPAV.refaz(true); return 1""")
    larg = {}
    for n, f, kn in (('a1-0mov', None, 0), ('a1-1mov', 'Matiz', 'giro'), ('a1-2mov', 'Contornar', 'espessura')):
        if f: c.js(f"applyPreset({T.KX(f)}, 0, '{kn}', 'pulsa'); return 1")
        c.js("MAPAV.refaz(true); return 1"); time.sleep(1.0)
        larg[n] = [c.js("return MAPAV.dados().L.W"), c.js(f"return {T._REV_FIOS}")]; foto(n)
    r = c.js(f"return {T.RX('Contornar')}"); T.foca(c, r, 1); T.tecm(c, 'l'); time.sleep(0.5); foto('a5-lista'); T.tecm(c, 'Escape')
    p = T.mx(c, f'.bx[data-id="{r}"] > h3 .lg'); c.click(*p); time.sleep(0.6); foto('a6-clique')
    print(tag, larg)
finally:
    T.kill_browser(br)
