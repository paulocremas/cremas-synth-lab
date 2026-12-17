"""ARQUIVO DE CENAS (.prisma): todas as cenas num arquivo so', pra guardar ou levar pra outro PC (2026-12-17).

E' um zip sem compressao no que ja' e' comprimido:
  cenas.json            {formato, app, data, ativa, transicao, cenas: [...], midia: [...], efeitos: [...], transicoes: [...], midi}
  media/<set>/<x.mp4>   as midias que as cenas usam (opcional)
  shaders/<x.frag>      os efeitos que as cenas usam
  transitions/<x.glsl>  as transicoes que as cenas usam

E' uma COPIA (o estado vivo segue no tuning.py). NUNCA leva o que e' da maquina: CAM_NAME, SCREENS, PIXEL_MAP, SILENCIO, LUGARES — so' entra
no arquivo o que esta' na lista de cima.

Abrir nunca pisa em arquivo que ja' existe: igual = usa o de casa; outro conteudo com o mesmo nome = entra com nome novo e a cena aponta pra ele;
efeito que nao era do usuario (veio com o app) e mudou = fica o de casa (a versao do app daqui). Aqui so' ha' disco e dicionarios: quem poe as
cenas no ar e grava o tuning.py e' o dash_server.

Self-check: .venv/bin/python src/arquivo_cenas.py
"""
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import time
import zipfile

FORMATO = 1
EXT = '.prisma'
INDICE = 'cenas.json'
MIDIA_EXT = {'image': {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'},
             'video': {'.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v'}}
_BLOCO = 1 << 20
_FOLGA = 256 << 20        # o que tem que sobrar no disco
_MAX_INDICE = 64 << 20    # um indice maior que isso nao e' nosso
_MAX_TEXTO = 2 << 20      # idem um .frag/.glsl


# ---------------------------------------------------------------- o que uma cena usa
def _anda(x, out):
    if isinstance(x, dict):
        f = x.get('file')
        if isinstance(f, str) and f and not f.startswith('@'):
            out.add(f)
        for v in x.values():
            _anda(v, out)
    elif isinstance(x, (list, tuple)):
        for v in x:
            _anda(v, out)


def usados(cenas):
    """-> (midias, efeitos, transicoes) que as cenas usam, cada um uma lista em ordem. Camera e tela ('webcam:', 'screen:') nao sao arquivo."""
    md, fx, tr = set(), set(), set()
    for sc in cenas:
        fs = set()
        _anda([sc.get('sources'), sc.get('bindings')], fs)
        for f in fs:
            ext = os.path.splitext(f)[1].lower()
            if ext == '.frag':
                fx.add(f)
            elif ':' not in f and any(ext in e for e in MIDIA_EXT.values()):
                md.add(f)
        if sc.get('transition') not in (None, '', 'none'):
            tr.add(sc['transition'])
    return sorted(md), sorted(fx), sorted(tr)


def limpa(v):
    """so' o que o tuning.py sabe guardar como literal: True/False viram 1/0, None e numero infinito saem."""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return v if math.isfinite(v) else 0.0
    if isinstance(v, (int, str)):
        return v
    if isinstance(v, dict):
        return {str(k): limpa(x) for k, x in v.items() if x is not None}
    if isinstance(v, (list, tuple)):
        return [limpa(x) for x in v if x is not None]
    return str(v)


# ---------------------------------------------------------------- nomes e caminhos
def nome_de_arquivo(nome):
    """o nome que a pessoa digitou -> um nome de arquivo que serve no Linux e no Windows (acento e espaco ficam)."""
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', str(nome or ''))
    n = re.sub(r'\s+', ' ', n).strip(' .')
    if n.lower().endswith(EXT):
        n = n[:-len(EXT)].strip(' .')
    n = n[:80].strip(' .')
    if re.fullmatch(r'(?i)con|prn|aux|nul|com\d|lpt\d', n):
        n += '_'
    return n


def _rel(f, exts):
    """caminho relativo seguro (vem de um arquivo de fora): sem '..', sem raiz, sem letra de disco, com a extensao certa."""
    f = str(f or '')
    p = f.split('/')
    if not f or '\\' in f or ':' in f or '\x00' in f or any(x in ('', '.', '..') or x.startswith('.') for x in p) or len(p) > 6:
        raise ValueError(f'caminho estranho no arquivo: {f[:80]!r}')
    if os.path.splitext(f)[1].lower() not in exts:
        raise ValueError(f'tipo de arquivo inesperado: {f[:80]!r}')
    return f


def _livre(base, rel, igual):
    """'default/x.mp4' e' outro arquivo aqui -> (o nome a usar, ja' esta' la'?): 'default/x-2.mp4', o 1o livre ou o 1o com o MESMO conteudo
    (abrir duas vezes nao enche a pasta de copias)."""
    a, ext = os.path.splitext(rel)
    n = 2
    while os.path.exists(os.path.join(base, f'{a}-{n}{ext}')):
        if igual(os.path.join(base, f'{a}-{n}{ext}')):
            return f'{a}-{n}{ext}', True
        n += 1
    return f'{a}-{n}{ext}', False


def _sha(path, conta=None):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        while True:
            b = f.read(_BLOCO)
            if not b:
                return h.hexdigest()
            h.update(b)
            if conta:
                conta(len(b))


# ---------------------------------------------------------------- salvar
def salvar(dst, cenas, pastas, ativa='', midias=(), com_midia=True, midi=None, transicao='', app='', entregue=None, conta=None):
    """Grava `dst` (atomico: um .part que so' vira o arquivo no fim).
    pastas = {'media', 'shaders', 'transitions'} (as pastas de verdade) · midias = os itens do tuning.MEDIA · midi = {map, scenes} do painel ·
    entregue = {'shaders/x.frag': sha1 do que o app entregou} (sem ele nao da' pra dizer o que e' do usuario) · conta(bytes, total).
    -> {cenas, bytes, midias, faltam}"""
    md, fx, tr = usados(cenas)
    tr = sorted(set(tr) | ({transicao} if transicao not in ('', 'none', None) else set()))
    por = {m.get('file'): m for m in midias}
    faltam, lm, dentro = [], [], []
    for f in md:
        p = os.path.join(pastas['media'], f)
        if not os.path.isfile(p):
            faltam.append(f)
            lm.append({'file': f, 'falta': 1})
            continue
        m = limpa({k: v for k, v in (por.get(f) or {}).items() if k in ('name', 'kind', 'fit', 'transition', 'bounce')})
        lm.append(dict(m, file=f, tam=os.path.getsize(p)))
        if com_midia:
            dentro.append((p, 'media/' + f))
    textos = {}
    for tipo, pasta, fs in (('efeitos', 'shaders', fx), ('transicoes', 'transitions', tr)):
        textos[tipo] = []
        for f in fs:
            p = os.path.join(pastas[pasta], f)
            if not os.path.isfile(p):
                faltam.append(f)
                continue
            e, velho = {'file': f, 'sha1': _sha(p)}, (entregue or {}).get(f'{pasta}/{f}')
            if entregue is not None and velho != e['sha1']:   # editado ou criado pela pessoa
                e['meu'] = 1
            textos[tipo].append(e)
            dentro.append((p, f'{pasta}/{f}'))
    total, feito = sum(os.path.getsize(p) for p, _ in dentro), [0]
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(os.path.abspath(dst))).free < total + _FOLGA:
        raise ValueError(f'sem espaço em disco: o arquivo teria {total // 1000000} MB')
    part = dst + '.part'
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_STORED, allowZip64=True) as z:
            for p, nome in dentro:
                h, txt = hashlib.sha1(), not nome.startswith('media/')
                zi = zipfile.ZipInfo.from_file(p, nome)
                zi.compress_type = zipfile.ZIP_DEFLATED if txt else zipfile.ZIP_STORED
                with open(p, 'rb') as f, z.open(zi, 'w', force_zip64=True) as g:
                    while True:
                        b = f.read(_BLOCO)
                        if not b:
                            break
                        h.update(b)
                        g.write(b)
                        feito[0] += len(b)
                        if conta:
                            conta(feito[0], total)
                if not txt:
                    next(m for m in lm if m['file'] == nome[6:])['sha1'] = h.hexdigest()
            ind = {'formato': FORMATO, 'app': str(app or ''), 'data': time.strftime('%Y-%m-%d %H:%M:%S'), 'ativa': str(ativa or ''),
                   'transicao': str(transicao or ''), 'cenas': limpa(list(cenas)), 'midia': lm, 'midi': limpa(midi or {}), **textos}
            z.writestr(INDICE, json.dumps(ind, ensure_ascii=False, indent=1, allow_nan=False), zipfile.ZIP_DEFLATED)
        with open(part, 'rb+') as f:
            os.fsync(f.fileno())
        os.replace(part, dst)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return {'cenas': len(cenas), 'bytes': os.path.getsize(dst), 'midias': len(md), 'faltam': faltam}


# ---------------------------------------------------------------- ler
def ler(path):
    """O indice do arquivo, conferido (o arquivo pode vir de qualquer lugar). ValueError com a frase pra tela."""
    try:
        with zipfile.ZipFile(path) as z:
            nomes = {i.filename: i.file_size for i in z.infolist()}
            if nomes.get(INDICE, _MAX_INDICE + 1) > _MAX_INDICE:
                raise ValueError('este arquivo não é um arquivo de cenas do PRISMA')
            ind = json.loads(z.read(INDICE).decode('utf-8'))
    except (zipfile.BadZipFile, zipfile.LargeZipFile, UnicodeDecodeError, json.JSONDecodeError, EOFError, NotImplementedError, RuntimeError):
        raise ValueError('o arquivo está estragado ou não é um arquivo de cenas do PRISMA') from None
    if not isinstance(ind, dict) or not isinstance(ind.get('formato'), int) or not isinstance(ind.get('cenas'), list):
        raise ValueError('este arquivo não é um arquivo de cenas do PRISMA')
    if ind['formato'] > FORMATO:
        raise ValueError(f"o arquivo foi salvo por um PRISMA mais novo ({ind.get('app') or '?'}): atualize este antes de abrir")
    cenas, vistos = [], set()
    for sc in limpa(ind['cenas']):
        nome = str(sc.get('name') or '').strip() if isinstance(sc, dict) else ''
        if nome and nome not in vistos:
            vistos.add(nome)
            cenas.append(dict(sc, name=nome))
    if not cenas:
        raise ValueError('o arquivo não tem nenhuma cena')
    lista = lambda k: [x for x in ind.get(k) or [] if isinstance(x, dict)]
    ok = {e for s in MIDIA_EXT.values() for e in s}
    midia = [dict(limpa(m), file=_rel(m.get('file'), ok)) for m in lista('midia')]
    for m in midia:
        m['dentro'] = int('media/' + m['file'] in nomes)
        if m['dentro']:
            m['tam'] = nomes['media/' + m['file']]
    fx = [dict(limpa(e), file=_rel(e.get('file'), {'.frag'})) for e in lista('efeitos') if 'shaders/' + str(e.get('file')) in nomes]
    tr = [dict(limpa(e), file=_rel(e.get('file'), {'.glsl'})) for e in lista('transicoes') if 'transitions/' + str(e.get('file')) in nomes]
    if any(nomes[p + e['file']] > _MAX_TEXTO for p, es in (('shaders/', fx), ('transitions/', tr)) for e in es):
        raise ValueError('um efeito do arquivo é grande demais')
    mi = ind.get('midi') if isinstance(ind.get('midi'), dict) else {}
    midi = {k: limpa(mi.get(k)) if isinstance(mi.get(k), dict) else {} for k in ('map', 'scenes')}
    return {'formato': ind['formato'], 'app': str(ind.get('app') or ''), 'data': str(ind.get('data') or ''), 'ativa': str(ind.get('ativa') or ''),
            'transicao': str(ind.get('transicao') or ''), 'cenas': cenas, 'midia': midia, 'efeitos': fx, 'transicoes': tr, 'midi': midi}


# ---------------------------------------------------------------- abrir
def _igual(z, nome, path, tam):
    """o arquivo de dentro do zip e o de casa tem o mesmo conteudo?"""
    if os.path.getsize(path) != tam:
        return False
    with z.open(nome) as a, open(path, 'rb') as b:
        while True:
            x, y = a.read(_BLOCO), b.read(_BLOCO)
            if x != y:
                return False
            if not x:
                return True


def instalar(path, pastas, conta=None):
    """Poe no disco o que o arquivo traz e aqui nao tem. -> (indice, {'midia': {velho: novo}, 'efeitos': {...}, 'transicoes': {...}} so' dos que
    mudaram de nome, criados [(pasta, rel)], faltam [file]). Deu errado no meio = apaga o que criou e levanta ValueError."""
    ind = ler(path)
    troca, criados, faltam = {'midia': {}, 'efeitos': {}, 'transicoes': {}}, [], []
    plano = [('midia', 'media', m) for m in ind['midia'] if m['dentro']] + [('efeitos', 'shaders', e) for e in ind['efeitos']] + \
            [('transicoes', 'transitions', e) for e in ind['transicoes']]
    for m in ind['midia']:
        if not m['dentro'] and not os.path.isfile(os.path.join(pastas['media'], m['file'])):
            faltam.append(m['file'])
    _, fx, tr = usados(ind['cenas'])
    for lista, pasta, tem in ((fx, 'shaders', ind['efeitos']), (tr, 'transitions', ind['transicoes'])):
        faltam += [f for f in lista if f not in {e['file'] for e in tem} and not os.path.isfile(os.path.join(pastas[pasta], f))]
    try:
        with zipfile.ZipFile(path) as z:
            tam = {i.filename: i.file_size for i in z.infolist()}
            copiar = []
            for tipo, pasta, e in plano:
                nome, p = f"{pasta}/{e['file']}", os.path.join(pastas[pasta], e['file'])
                if os.path.exists(p):
                    if _igual(z, nome, p, tam[nome]) or (tipo != 'midia' and not e.get('meu')):
                        continue
                    e['para'], ja = _livre(pastas[pasta], e['file'], lambda q: _igual(z, nome, q, tam[nome]))
                    troca[tipo][e['file']] = e['para']
                    if ja:
                        continue
                copiar.append((pasta, nome, e.get('para') or e['file']))
            total, feito = sum(tam[n] for _, n, _ in copiar), 0
            os.makedirs(pastas['media'], exist_ok=True)
            if shutil.disk_usage(pastas['media']).free < total + _FOLGA:
                raise ValueError(f'sem espaço em disco: faltam {total // 1000000} MB')
            for pasta, nome, rel in copiar:
                p = os.path.join(pastas[pasta], rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with z.open(nome) as f:
                    criados.append((pasta, rel))
                    with open(p + '.part', 'wb') as g:
                        while True:
                            b = f.read(_BLOCO)
                            if not b:
                                break
                            g.write(b)
                            feito += len(b)
                            if conta:
                                conta(feito, total)
                os.replace(p + '.part', p)
    except BaseException as e:
        desfaz(criados, pastas)
        if isinstance(e, (zipfile.BadZipFile, EOFError, NotImplementedError, RuntimeError)):
            raise ValueError('o arquivo está estragado: nada foi aberto') from None
        raise
    return ind, troca, criados, faltam


def desfaz(criados, pastas):
    for pasta, rel in criados:
        for p in (os.path.join(pastas[pasta], rel), os.path.join(pastas[pasta], rel) + '.part'):
            if os.path.exists(p):
                os.remove(p)


def remapeia(cenas, troca):
    """As cenas apontando pros nomes novos (o `troca` do instalar). Em qualquer profundidade: file, chave da pilha ('x.mp4#2'), selected, pool."""
    nomes = {**troca.get('midia', {}), **troca.get('efeitos', {})}

    def txt(v):
        b, sep, n = v.rpartition('#')
        return nomes[v] if v in nomes else nomes[b] + '#' + n if sep and n.isdigit() and b in nomes else v

    def anda(v):
        if isinstance(v, str):
            return txt(v)
        if isinstance(v, dict):
            return {txt(k): anda(x) for k, x in v.items()}
        return [anda(x) for x in v] if isinstance(v, (list, tuple)) else v
    tr = troca.get('transicoes', {})
    return [dict({k: v if k == 'name' else anda(v) for k, v in sc.items()},
                 **({'transition': tr[sc['transition']]} if sc.get('transition') in tr else {})) for sc in cenas]


def remapeia_midi(midi, vira):
    """Os mapas MIDI com os nomes de cena daqui: os botoes 'scene:<nome>' e a camada de cada cena."""
    def alvo(a):
        return [alvo(x) for x in a] if isinstance(a, list) else 'scene:' + vira.get(a[6:], a[6:]) if isinstance(a, str) and a.startswith('scene:') else a
    mapa = lambda m: {k: alvo(a) for k, a in m.items()} if isinstance(m, dict) else {}
    return {'map': mapa(midi.get('map')), 'scenes': {vira.get(n, n): mapa(m) for n, m in (midi.get('scenes') or {}).items()}}


def soma(atuais, novas):
    """As cenas do arquivo DEPOIS das de agora. Nome repetido ganha numero ('show' -> 'show 2'); a tecla que ja' tem dona fica com ela.
    -> (lista, {nome no arquivo: nome aqui})"""
    nomes, teclas, out, vira = {s.get('name') for s in atuais}, {s.get('key') for s in atuais if s.get('key')}, list(atuais), {}
    for sc in novas:
        n, i = sc['name'], 2
        while n in nomes:
            n, i = f"{sc['name']} {i}", i + 1
        nomes.add(n)
        vira[sc['name']] = n
        out.append(dict(sc, name=n, key='' if sc.get('key') in teclas else sc.get('key') or ''))
    return out, vira


if __name__ == '__main__':   # self-check
    def w(p, b):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f_:
            f_.write(b)

    def r(p):
        with open(p, 'rb') as f_:
            return f_.read()

    def casa(t, n):
        d = {k: os.path.join(t, n, k) for k in ('media', 'shaders', 'transitions')}
        for k in d.values():
            os.makedirs(k)
        return d

    def falha(f, *a):
        try:
            f(*a)
        except ValueError as e:
            return str(e)
        raise AssertionError('devia recusar')

    with tempfile.TemporaryDirectory() as t:
        A, B = casa(t, 'a'), casa(t, 'b')
        w(os.path.join(A['media'], 'default/v.mp4'), b'video A' * 400000)
        w(os.path.join(A['media'], 'default/solto.mp4'), b'ninguem usa')
        w(os.path.join(A['shaders'], 'presets/atomos/Meu.frag'), b'// meu\n')
        w(os.path.join(A['shaders'], 'presets/atomos/Cor.frag'), b'// do app\n')
        w(os.path.join(A['transitions'], 'corte.glsl'), b'// ms: 300\n')
        ent = {'shaders/presets/atomos/Cor.frag': _sha(os.path.join(A['shaders'], 'presets/atomos/Cor.frag'))}
        cenas = [{'name': 'ção', 'key': 'q', 'transition': 'corte.glsl', 'selected': 'default/v.mp4',
                  'sources': [{'file': 'default/v.mp4', 'id': 'c1'}, {'file': '@c1', 'id': 'c2'}, {'file': 'webcam:/dev/video0', 'id': 'c3'},
                              {'file': 'default/sumiu.png', 'id': 'c4'}],
                  'bindings': {'@c1': {'shaders': [{'file': 'presets/atomos/Meu.frag', 'x': True, 'n': None, 'i': float('inf')}],
                                       'matte': {'items': [{'file': 'presets/atomos/Cor.frag'}]}}}},
                 {'name': 'B', 'key': '', 'transition': '', 'sources': [], 'bindings': {}}]
        assert usados(cenas) == (['default/sumiu.png', 'default/v.mp4'], ['presets/atomos/Cor.frag', 'presets/atomos/Meu.frag'], ['corte.glsl'])
        f = os.path.join(t, 'x', 'show.prisma')
        passos = []
        s = salvar(f, cenas, A, 'ção', [{'name': 'v', 'file': 'default/v.mp4', 'kind': 'video', 'fit': 'fit', 'bounce': 1}], True,
                   {'map': {'note/1/4': 'scene:B'}, 'scenes': {'B': {'cc/1/2': 'x'}}}, entregue=ent, conta=lambda a, b: passos.append((a, b)))
        assert s['cenas'] == 2 and s['faltam'] == ['default/sumiu.png'] and passos[-1][0] == passos[-1][1], s
        assert not os.path.exists(f + '.part')
        ind = ler(f)
        it = ind['cenas'][0]['bindings']['@c1']['shaders'][0]
        assert it == {'file': 'presets/atomos/Meu.frag', 'x': 1, 'i': 0.0} and type(it['x']) is int, it
        assert [bool(e.get('meu')) for e in ind['efeitos']] == [False, True] and ind['midi']['map'] == {'note/1/4': 'scene:B'}
        assert 'solto' not in json.dumps(ind) and not {'SCREENS', 'PIXEL_MAP', 'CAM_NAME', 'SILENCIO', 'LUGARES'} & set(ind)

        # casa VAZIA: tudo chega; de novo = nada muda (igual = usa o de casa)
        _, tr_, cr, fa = instalar(f, B)
        assert len(cr) == 4 and tr_ == {'midia': {}, 'efeitos': {}, 'transicoes': {}} and fa == ['default/sumiu.png'], (cr, tr_, fa)
        assert r(os.path.join(B['media'], 'default/v.mp4')) == r(os.path.join(A['media'], 'default/v.mp4'))
        assert instalar(f, B)[2] == [], 'abrir de novo nao copia nada'
        # mesmo nome, OUTRO conteudo: midia e efeito da pessoa entram com nome novo; o efeito do app fica o de casa; nada e' sobrescrito
        w(os.path.join(B['media'], 'default/v.mp4'), b'outro')
        w(os.path.join(B['shaders'], 'presets/atomos/Meu.frag'), b'// o de casa')
        w(os.path.join(B['shaders'], 'presets/atomos/Cor.frag'), b'// do app, mais novo')
        _, tr_, cr, _ = instalar(f, B)
        assert tr_['midia'] == {'default/v.mp4': 'default/v-2.mp4'} and tr_['efeitos'] == {'presets/atomos/Meu.frag': 'presets/atomos/Meu-2.frag'}, tr_
        assert r(os.path.join(B['media'], 'default/v.mp4')) == b'outro' and r(os.path.join(B['shaders'], 'presets/atomos/Cor.frag')) == b'// do app, mais novo'
        _, tr_, cr, _ = instalar(f, B)
        assert tr_['midia'] == {'default/v.mp4': 'default/v-2.mp4'} and cr == [], 'abrir outra vez acha a copia que ja\' fez'
        # sem midia dentro: fica a lista do que falta
        leve = os.path.join(t, 'leve.prisma')
        salvar(leve, cenas, A, com_midia=False)
        assert os.path.getsize(leve) < 10000 and instalar(leve, casa(t, 'c'))[3] == ['default/sumiu.png', 'default/v.mp4']

        # arquivo de fora: estragado, de outra coisa, mais novo, com caminho que foge
        w(os.path.join(t, 'lixo.prisma'), b'nao sou zip')
        assert 'estragado' in falha(ler, os.path.join(t, 'lixo.prisma'))

        def feito(ind_, extra=()):
            p = os.path.join(t, 'feito.prisma')
            with zipfile.ZipFile(p, 'w') as z_:
                z_.writestr(INDICE, json.dumps(ind_))
                for n_, b_ in extra:
                    z_.writestr(n_, b_)
            return p
        ok = {'formato': 1, 'cenas': [{'name': 'a'}]}
        assert ler(feito(ok))['cenas'] == [{'name': 'a'}]
        assert 'mais novo' in falha(ler, feito(dict(ok, formato=99)))
        assert 'nenhuma cena' in falha(ler, feito(dict(ok, cenas=[])))
        for ruim in ('../../fora.mp4', '/etc/x.mp4', 'a\\..\\x.mp4', 'C:/x.mp4', 'default/.x.mp4', 'default/x.sh'):
            falha(ler, feito(dict(ok, midia=[{'file': ruim}]), [('media/' + ruim, b'x')]))
        # estragado NO MEIO de uma midia: nada fica no disco
        b = bytearray(r(f))
        i = b.find(b'video A' * 10)
        b[i + 100] ^= 0xFF
        w(os.path.join(t, 'meio.prisma'), bytes(b))
        D = casa(t, 'd')
        assert 'estragado' in falha(instalar, os.path.join(t, 'meio.prisma'), D)
        assert not [x for k in D.values() for _, _, fs in os.walk(k) for x in fs], 'sobrou arquivo de uma abertura que falhou'

        l_, v_ = soma([{'name': 'B', 'key': 'q'}, {'name': 'B 2'}], ind['cenas'])
        assert [x['name'] for x in l_] == ['B', 'B 2', 'ção', 'B 3'] and v_ == {'ção': 'ção', 'B': 'B 3'} and l_[2]['key'] == '', (l_, v_)
        rm = remapeia([{'name': 'x.mp4', 'transition': 'a.glsl', 'selected': 'd/x.mp4#2', 'pool': {'sources': ['d/x.mp4']},
                        'bindings': {'d/x.mp4#2': {'shaders': [{'file': 'e.frag', 'ins': ['@c1']}], 'fx': {'e.frag': {'a': 1}}}}}],
                      {'midia': {'d/x.mp4': 'd/x-2.mp4'}, 'efeitos': {'e.frag': 'e-2.frag'}, 'transicoes': {'a.glsl': 'a-2.glsl'}})[0]
        assert rm == {'name': 'x.mp4', 'transition': 'a-2.glsl', 'selected': 'd/x-2.mp4#2', 'pool': {'sources': ['d/x-2.mp4']},
                      'bindings': {'d/x-2.mp4#2': {'shaders': [{'file': 'e-2.frag', 'ins': ['@c1']}], 'fx': {'e-2.frag': {'a': 1}}}}}, rm
        assert remapeia_midi({'map': {'n1': 'scene:B', 'n2': ['scene:next', 'master']}, 'scenes': {'B': {'c1': 'bar:@c1:x'}}}, v_) == \
            {'map': {'n1': 'scene:B 3', 'n2': ['scene:next', 'master']}, 'scenes': {'B 3': {'c1': 'bar:@c1:x'}}}
        assert nome_de_arquivo(' Show: 18/12 .prisma') == 'Show 18 12' and nome_de_arquivo('../..') == '' and nome_de_arquivo('con') == 'con_'
    print('arquivo_cenas: ok')
