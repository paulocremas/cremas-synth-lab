"""COPIAS DE SEGURANCA do que o usuario fez: o tuning.py (cenas, mesa, ajustes) e o tuning.painel.json (mapa MIDI, LEDs, pele).

(2026-12-18) O launcher guardava UMA copia (tuning.py.bom), refeita a cada abertura, e so' conferia a sintaxe: um tuning.py vazio ou
cortado passava e apagava a copia boa. Aqui, a cada abertura, ANTES do `import tuning` (native_synth):
  - abriu bom  -> vira mais uma copia em <raiz>/copias/ (so' se mudou desde a ultima), com data no nome;
  - estragado  -> vai pra tuning.py.quebrado e volta a copia boa mais nova.
Ficam as NOVAS ultimas + a ultima de cada dia (DIAS dias). Voltar a mao: fechar o PRISMA e copiar a escolhida por cima do src/tuning.py.
Roda sozinho: python src/copias.py (self-check)."""
import glob
import json
import os
import re
import time

NOVAS, DIAS = 15, 30
ESSENCIAIS = ('BASS_MID_HZ', 'MID_TREBLE_HZ')   # o motor le sem padrao: sem eles nao abre


def painel_de(tuning_path):
    """o arquivo do painel mora do lado do tuning.py"""
    return os.path.splitext(tuning_path)[0] + '.painel.json'


def n_cenas(path):
    """quantas cenas o tuning.py tem; -1 = nao abre o app (nao existe, nao executa, vazio, cortado)"""
    try:
        with open(path, 'rb') as f:
            ns = {'__name__': 'tuning', '__file__': path}
            exec(compile(f.read(), path, 'exec'), ns)   # (como o import faria: pega o nome solto que a sintaxe nao pega)
        return len(ns.get('SCENES') or []) if all(k in ns for k in ESSENCIAIS) else -1
    except Exception:  # noqa: BLE001 — arquivo estragado pode dar qualquer erro
        return -1


def painel_ok(path):
    try:
        with open(path, encoding='utf-8') as f:
            return isinstance(json.load(f), dict)
    except (OSError, ValueError):
        return False


def _le(path):
    try:
        with open(path, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _grava(path, b):
    tmp = path + '.parte'
    with open(tmp, 'wb') as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def lista(pasta, fim='.tuning.py'):
    """as copias, da mais nova pra mais velha (o nome e' a data)"""
    return sorted(glob.glob(os.path.join(glob.escape(pasta), '*' + fim)), reverse=True)


def _poda(pasta):
    for fim in ('.tuning.py', '.painel.json'):
        dias = []
        for i, p in enumerate(lista(pasta, fim)):
            dia = os.path.basename(p)[:10]
            novo = dia not in dias
            if novo:
                dias.append(dia)
            if i >= NOVAS and not (novo and len(dias) <= DIAS):
                os.remove(p)


def _volta(path, candidatos, ok):
    """o estragado vira .quebrado e entra o 1o candidato bom. -> o que voltou | None (nenhum serve: nao mexe)"""
    c = next((c for c in candidatos if ok(c)), None)
    if c is None:
        return None
    b = _le(c)
    if os.path.exists(path):
        os.replace(path, path + '.quebrado')
    _grava(path, b)
    print(f'{os.path.basename(path)} estragado -> {os.path.basename(path)}.quebrado; voltando {c}', flush=True)
    return c


def ao_abrir(tuning_path, pasta=None):
    """confere, conserta se precisar e guarda a copia. Nunca impede de abrir."""
    pasta = pasta or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(tuning_path))), 'copias')
    try:
        os.makedirs(pasta, exist_ok=True)
        n, velhas = n_cenas(tuning_path), lista(pasta)
        if n < 1:   # sem cena nenhuma so' e' estrago se ja' houve alguma (o app nunca deixa apagar a ultima)
            _volta(tuning_path, velhas + [tuning_path + '.bom'], lambda c: n_cenas(c) >= (1 if n == 0 else 0))
        pn = painel_de(tuning_path)
        if os.path.exists(pn) and not painel_ok(pn):
            if _volta(pn, lista(pasta, '.painel.json'), painel_ok) is None:
                os.replace(pn, pn + '.quebrado')   # (sem copia: o painel manda de novo o que o navegador tem)
        nome = time.strftime('%Y-%m-%d %Hh%Mm%S')
        for path, fim, ok in ((tuning_path, '.tuning.py', lambda p: n_cenas(p) >= 0), (pn, '.painel.json', painel_ok)):
            b, ult = _le(path), lista(pasta, fim)[:1]
            if b and ok(path) and (not ult or _le(ult[0]) != b):
                _grava(os.path.join(pasta, nome + fim), b)
        _poda(pasta)
    except Exception as e:  # noqa: BLE001 — copia de seguranca nunca derruba a abertura
        print('copias de seguranca ->', repr(e), flush=True)


if __name__ == '__main__':
    import tempfile
    d = tempfile.mkdtemp()
    os.makedirs(d + '/src')
    t, pasta = d + '/src/tuning.py', d + '/copias'
    esc = lambda p, s: open(p, 'w', encoding='utf-8').write(s)   # noqa: E731
    bom = lambda i: f'BASS_MID_HZ = 150\nMID_TREBLE_HZ = 4000\nFX = {i}\nSCENES = [{{"name": "a{i}"}}]\n'   # noqa: E731
    esc(t, bom(1)); ao_abrir(t); ao_abrir(t)
    assert len(lista(pasta)) == 1, 'sem mudanca nao faz copia nova'
    pn = painel_de(t); assert pn == d + '/src/tuning.painel.json'
    esc(pn, '{"v2midiMap": {"v": {"cc/1/7": "master"}, "t": 5}}')
    time.sleep(1.1); esc(t, bom(2)); ao_abrir(t)
    assert len(lista(pasta)) == 2 and len(lista(pasta, '.painel.json')) == 1
    for nome, ruim in (('vazio', ''), ('cortado antes dos cortes', 'BASS_MID_HZ = 150\n'), ('cortado antes das cenas', 'BASS_MID_HZ = 150\nMID_TREBLE_HZ = 4000\n'),
                       ('cortado no meio', bom(2)[:-6]), ('true do JSON', bom(2) + 'X = true\n'), ('nulos', '\0' * 300), ('sem cena', bom(2).replace('[{"name": "a2"}]', '[]'))):
        esc(t, ruim); esc(t + '.bom', ruim); ao_abrir(t)   # (o .bom do launcher estragado junto)
        assert open(t, encoding='utf-8').read() == bom(2), f'{nome}: nao voltou a copia mais nova'
        assert open(t + '.quebrado', encoding='utf-8').read() == ruim and len(lista(pasta)) == 2, nome
    os.remove(t); ao_abrir(t); assert open(t, encoding='utf-8').read() == bom(2), 'sumiu: volta a copia'
    esc(pn, '{"v2midi'); ao_abrir(t); assert json.load(open(pn, encoding='utf-8'))['v2midiMap']['v'] == {'cc/1/7': 'master'}, 'o mapa MIDI nao voltou'
    novo = tempfile.mkdtemp(); os.makedirs(novo + '/src'); esc(novo + '/src/tuning.py', bom(1).replace('[{"name": "a1"}]', '[]'))
    ao_abrir(novo + '/src/tuning.py'); assert 'SCENES = []' in open(novo + '/src/tuning.py', encoding='utf-8').read() and len(lista(novo + '/copias')) == 1, 'app novo, ainda sem cena, nao e estrago'
    for i in range(1, 29):   # poda: 28 dias com 2 cada + 20 de hoje
        for h_ in ('08h00m00', '20h00m00'):
            esc(f'{pasta}/2020-01-{i:02d} {h_}.tuning.py', bom(i))
    for i in range(20):
        esc(f'{pasta}/2020-02-01 10h00m{i:02d}.tuning.py', bom(i))
    _poda(pasta); r = [os.path.basename(p)[:-10] for p in lista(pasta)]
    assert sum(x.startswith('2020-02-01') for x in r) == NOVAS - 2 and [x for x in r if x.startswith('2020-01')] == [f'2020-01-{i:02d} 20h00m00' for i in range(28, 0, -1)], r
    assert not re.search('parte', ' '.join(os.listdir(pasta)))
    print('copias ok')
