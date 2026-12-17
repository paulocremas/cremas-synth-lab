"""SVG NO APP INSTALADO, sem esperar a entrega geral (pedido de 17/12/2026: "faça agora").

Remenda SO' o dash5.html do app (versao 59c6e87): o painel desenha o .svg num PNG grande e transparente ao enviar, e o poe encaixado. Nao toca no
motor, no tuning.py, nas cenas nem na midia. O dash5.html e' relido por mtime: nao precisa fechar o PRISMA, so' recarregar o painel.
  .venv/bin/python design/refatora/svg_no_app.py            = so' confere (nao grava nada)
  .venv/bin/python design/refatora/svg_no_app.py --aplica   = copia o de agora pra ~/prisma-backup/svg-<data>/ e grava nos dois lugares
  .venv/bin/python design/refatora/svg_no_app.py --desfaz ~/prisma-backup/svg-<data>   = volta como estava"""
import hashlib
import os
import re
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALVOS = {'dist': os.path.join(ROOT, 'dist', 'prisma', 'dash5.html'),              # o app recopia este a cada abertura
         'dados': os.path.expanduser('~/.local/share/prisma/dash5.html')}         # o que esta' no ar agora
MD5 = '219f47dcaa22bf6d046f951dc2b300ed'                                          # o dash5.html do 59c6e87, sem remendo


def remenda(s):
    novo = open(os.path.join(ROOT, 'dash5.html'), encoding='utf-8').read()
    fn = re.search(r'^// SVG \(2026-12-17.*?^}\n(?=function uploadFiles)', novo, re.S | re.M).group(0)   # a svgPng daqui, igual

    def troca(a, b):
        nonlocal s
        if s.count(a) != 1:
            raise SystemExit(f'o dash5.html do app nao e\' o esperado ({s.count(a)}x): {a[:60]}')
        s = s.replace(a, b)
    troca('accept="image/*,video/*,.png,', 'accept="image/*,video/*,.svg,.png,')
    troca('function uploadFiles(files){\n', fn + 'function uploadFiles(files){\n  const enc = [];   // os que vieram de SVG: entram ENCAIXADOS (o servidor deste app grava "fill", que estica)\n')
    troca("""    fetch('/media-add?name=' + encodeURIComponent(f.name), { method: 'POST', headers: { 'Content-Type': f.type || 'application/octet-stream' }, body: f })
      .then(r => r.ok ? r.json() : r.text().then(t => Promise.reject(t)))
""", """    const svg = /\\.svg$/i.test(f.name);
    (svg ? svgPng(f) : Promise.resolve(f)).then(b => fetch('/media-add?name=' + encodeURIComponent(svg ? f.name.replace(/\\.svg$/i, '.png') : f.name), { method: 'POST', headers: { 'Content-Type': b.type || 'application/octet-stream' }, body: b }))
      .then(r => r.ok ? r.json() : r.text().then(t => Promise.reject(t))).then(m => { if (svg) enc.push(m.file); })
""")
    troca("if (!msg.classList.contains('err')) msg.textContent = ''; loadMedia(); } });\n  }\n}\n$('#media-pick')",
          "if (!msg.classList.contains('err')) msg.textContent = '';\n"
          "        if (enc.length) fetch('/media').then(r => r.json()).then(d => post('/media', { media: (d.list || []).map(m => enc.includes(m.file) ? { ...m, fit: 'fit' } : m) })).catch(e => toast('mídia: ' + e, 'err')).finally(loadMedia);\n"
          "        else loadMedia(); } });\n  }\n}\n$('#media-pick')")
    return s


def grava(p, s):
    with open(p + '.novo', 'w', encoding='utf-8') as f:
        f.write(s)
    os.replace(p + '.novo', p)


if __name__ == '__main__':
    if '--desfaz' in sys.argv:
        de = os.path.expanduser(sys.argv[sys.argv.index('--desfaz') + 1])
        for n, p in ALVOS.items():
            grava(p, open(os.path.join(de, n + '-dash5.html'), encoding='utf-8').read())
        print('voltou como estava; recarregue o painel')
        sys.exit()
    txt = {}
    for n, p in ALVOS.items():
        b = open(p, 'rb').read()
        if b'svgPng' in b:
            sys.exit(f'{p}: ja\' esta\' remendado')
        if hashlib.md5(b).hexdigest() != MD5:
            sys.exit(f'{p}: mudou desde o 59c6e87; confira antes de remendar')
        txt[n] = remenda(b.decode('utf-8'))
    if '--aplica' not in sys.argv:
        sys.exit('confere: os dois arquivos sao os esperados e o remendo encaixa. Nada foi gravado (--aplica grava).')
    bk = os.path.expanduser(time.strftime('~/prisma-backup/svg-%Y-%m-%d-%H%M%S'))
    os.makedirs(bk)
    for n, p in ALVOS.items():
        shutil.copy2(p, os.path.join(bk, n + '-dash5.html'))
    for n, p in ALVOS.items():
        grava(p, txt[n])
    print(f'aplicado. Copia do que havia: {bk}. Recarregue o painel (F5).')
