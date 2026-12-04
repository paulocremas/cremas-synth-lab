"""CAIXA-PRETA DA SAIDA (revisao de design, fase 0B, 2026-12-03): "as vezes a tela de saida simplesmente escurece".

Puro (sem GL, sem numpy): o native empurra ~10 amostras/s com
  luma     = luminancia media da SAIDA pronta (0..1, o que o telao mostra)
  mistura  = luminancia media da MISTURA da cena (antes de transicao/master/protecao)
  entrada  = luminancia media das FONTES cruas (camera/video/tela) — se ELA escureceu, nao e' defeito
  mult     = {id: valor} cada coisa que pode escurecer a saida, no valor de AGORA (1 = nao escurece; a conta e' a
             RAZAO agora/antes, entao serve valor > 1 tambem): 'protecao', 'master', 'efeitos', 'transicao',
             'camada:<nome>', 'fonte:<nome>' (1 = mandando quadro, 0 = travada), 'nivel:<nome>' (auto-nivel)
  info     = o contexto pro texto: {'protecao_why', 'piscadas', 'transicao', 'mv_freeze', 'acao:<camada>'}
e guarda os ultimos JANELA_S segundos num anel. Quando a luma cai mais de QUEDA (50%) em menos de EM_S (1,5 s) a partir
de um pico visivel, SEM a entrada ter caido junto, anota os CULPADOS daquele instante (o multiplicador que mais caiu
primeiro, com texto pra leigo: "limitador anti-estrobo (6 piscadas/s)") e ESPERA: so' vira RETRATO se a saida FICAR escura
por DURA_S (2 s). Voltou antes (a VOLTOU do pico) = era pulso do proprio show (kick, estrobo, dip_black normal), nao acusa
(2026-12-04: sem isso um visual pulsando no kick dava 80 'escureceu' por minuto). A conta usa a MEDIA de MEDIA_N amostras
(0,5 s), nao a amostra solta: o pico de UM quadro branco de um estrobo contra a media suavizada pelo anti-estrobo nao e'
escurecer (o teste do motor de verdade, tests/escurece_motor.py, pegou isso). Um retrato por apagao (rearma quando a
saida volta a REARMA do pico). O dash mostra o ultimo na BOIA do SOCORRO (SSE 'escureceu'); /escureceu da' todos.

Nenhum culpado entre os multiplicadores e a entrada inteira = 'imagem': o proprio desenho (um efeito/atomo escureceu,
um knob com movimento) — tambem e' resposta: nao foi protecao, master nem transicao.
"""
import collections
import time

HZ = 10            # amostras por segundo (o native pergunta `quer(t)` antes de juntar os valores)
JANELA_S = 30.0    # o anel guarda os ultimos 30 s
QUEDA = 0.5        # escureceu = caiu mais que 50% ...
EM_S = 1.5         # ... em ate' 1,5 s ...
DURA_S = 2.0       # ... e FICOU escuro 2 s (antes disso e' pulso do show, nao apagao)
VOLTOU = 0.75      # durante a espera, voltou a 75% do pico = era pulso: esquece
MEDIA_N = 5        # a conta e' na media das ultimas 5 amostras (0,5 s): estrobo tem media estavel, nao "cai"
LUMA_MIN = 0.05    # o pico precisa ser visivel (preto -> preto nao e' apagao)
ENTRADA_CAIU = 0.7  # a entrada caiu pra menos de 70% do que era = a FONTE escureceu (nao acusa sozinho)
CULPA_MIN = 0.12   # um multiplicador que caiu menos de 12% nao e' culpado
REARMA = 0.8       # voltou a 80% do pico (ou passou REARMA_S) -> pode acusar a proxima
REARMA_S = 3.0     # (o pico vale 1,5 s pra tras: depois de 3 s o escuro de agora e' a nova referencia, nao acusa de novo)
REPETE_S = 10.0    # o MESMO 1o culpado de novo em menos de 10 s (estrobo sem protecao) = soma no ultimo retrato, nao cria outro
MAX_RETRATOS = 12

# id (ou prefixo 'x:') -> (texto curto, o que fazer)
TEXTO = {
    'protecao': ('a PROTEÇÃO da saída', 'Equipamento › Saída › Proteção'),
    'antiestrobo': ('o anti-estrobo da PROTEÇÃO segurou o flash', 'Equipamento › Saída › Proteção (força / a partir de)'),
    'master': ('o fader MASTER', 'duplo clique no MASTER = 100%'),
    'blackout': ('o BLACKOUT', 'aperte . ou BLACKOUT de novo'),
    'efeitos': ('o fader EFEITOS (intensidade dos módulos)', 'suba o EFEITOS'),
    'transicao': ('a transição de cena', 'troque a transição da cena (ou “corte”)'),
    'camada': ('a opacidade da camada', 'veja o movimento/evento ligado na camada'),
    'fonte': ('uma fonte parou de mandar quadro', 'reconecte a câmera / tire e ponha a fonte'),
    'nivel': ('o auto-nível da fonte', 'desligue o auto-nível da fonte'),
    'imagem': ('o próprio desenho (um módulo/efeito escureceu a imagem)', 'puxe EFEITOS pra 0 e veja se volta'),
}


ORDEM = ('master', 'protecao', 'antiestrobo', 'efeitos', 'transicao', 'fonte', 'camada', 'nivel')   # empate: o global antes


def _base(mid):
    return mid.split(':', 1)[0]


def explica(mid, de, para, info=None):
    """Texto pra leigo de UM culpado: 'limitador anti-estrobo (6 piscadas/s): 100% → 35%'."""
    info = info or {}
    b = _base(mid)
    nome = mid.split(':', 1)[1] if ':' in mid else ''
    txt = TEXTO.get(b, (mid, ''))[0]
    if b == 'protecao':
        why = info.get('protecao_why') or ''
        if why == 'flash':
            n = info.get('piscadas')
            txt = 'o anti-estrobo da PROTEÇÃO' + (f' ({n:g} piscadas/s)' if n else '')
        elif why == 'brilho':
            txt = 'o teto de brilho da PROTEÇÃO'
    elif b == 'master' and para <= 0.001:
        txt = TEXTO['blackout'][0]
    elif b == 'transicao' and info.get('transicao'):
        txt = f'a transição de cena ({info["transicao"]})'
    elif b in ('camada', 'fonte', 'nivel') and nome:
        txt = f'{txt} “{nome}”'
        ac = info.get('acao:' + nome)
        if b == 'camada' and ac:
            txt += f' (o evento “{ac}” desligou)'
        elif b == 'camada' and info.get('mv_freeze'):
            txt += ' (movimentos congelados)'
    if b == 'antiestrobo':
        n = info.get('piscadas')
        return txt + (f' ({n:g} piscadas/s)' if n else '')
    if b in ('imagem',):
        return txt
    return f'{txt}: {round(de * 100)}% → {round(para * 100)}%'


def culpados(antes, agora, info=None, sumiu_zero=True):
    """Multiplicadores que cairam de `antes` ({id: valor}) pra `agora`, o que mais caiu primeiro:
    [{'id', 'de', 'para', 'queda', 'txt', 'fazer'}]. Camada que SUMIU (a fonte desligada nao desenha) = foi a 0
    (sumiu_zero: so' na mesma cena); fonte que APARECEU travada = antes estava mandando (1)."""
    antes = dict(antes)
    for mid in agora:
        if mid.startswith('fonte:') and mid not in antes:
            antes[mid] = 1.0
    out = []
    for mid, de in antes.items():
        para = agora.get(mid)
        if para is None and sumiu_zero and mid.startswith('camada:'):
            para = 0.0
        if para is None:
            continue
        de, para = float(de), float(para)
        if de <= 1e-3:
            continue
        q = 1.0 - para / de
        if q >= CULPA_MIN:
            out.append({'id': mid, 'de': round(de, 3), 'para': round(para, 3), 'queda': round(q, 3),
                        'txt': explica(mid, de, para, info), 'fazer': TEXTO.get(_base(mid), ('', ''))[1]})
    out.sort(key=lambda c: (-c['queda'], ORDEM.index(_base(c['id'])) if _base(c['id']) in ORDEM else 99, c['id']))
    return out


class CaixaPreta:
    def __init__(self, hz=HZ, janela_s=JANELA_S):
        self.hz = hz
        self.buf = collections.deque(maxlen=max(2, int(hz * janela_s)))
        self.retratos = collections.deque(maxlen=MAX_RETRATOS)
        self.ultimo_t = -1e18
        self.armado = True
        self.pico = 0.0
        self.t_disparo = -1e18
        self.pend = None                # queda anotada esperando DURA_S: {'p', 's', 'cs', 'fonte_caiu'}
        self.n = 0                      # quantos retratos ja' (o dash ve que tem um NOVO)

    def quer(self, t):
        """Ja' e' hora da proxima amostra? (o native so' junta os valores quando sim)"""
        return t - self.ultimo_t >= 1.0 / self.hz - 1e-6

    def push(self, t, luma, entrada=None, mult=None, info=None, mistura=None):
        """Uma amostra. Devolve o RETRATO se esta amostra fechou um escurecimento, senao None."""
        self.ultimo_t = t
        s = {'t': t, 'luma': float(luma), 'entrada': None if entrada is None else float(entrada),
             'mistura': None if mistura is None else float(mistura),
             'mult': dict(mult or {}), 'info': dict(info or {})}
        self.buf.append(s)
        ult = list(self.buf)[-MEDIA_N:]
        s['avg'] = sum(x['luma'] for x in ult) / len(ult)
        if self.pend is not None:      # caiu ha' pouco: ficou escuro (retrato) ou voltou (pulso)?
            P = self.pend
            if max(s['avg'], s['luma']) >= VOLTOU * P['p']['avg']:
                self.pend = None        # voltou (a media, ou um pico cru do proprio pulso): era o show pulsando
                return None
            if t - P['s']['t'] < DURA_S:
                return None
            self.pend = None
            return self._retrato(t, P['p'], P['s'], P['cs'], P['fonte_caiu'])
        if not self.armado:
            if s['avg'] >= REARMA * self.pico or t - self.t_disparo >= REARMA_S:
                self.armado = True
            return None
        jan = [x for x in self.buf if t - x['t'] <= EM_S]
        p = max(jan, key=lambda x: (x['avg'], x['t']))   # empate: o pico mais RECENTE (o 'caiu em N s' fica certo)
        if p['avg'] < LUMA_MIN or s['avg'] > (1.0 - QUEDA) * p['avg']:
            return None
        c0, c1 = p['info'].get('cena'), s['info'].get('cena')
        trocou = c0 is not None and c1 is not None and c0 != c1
        cs = culpados(p['mult'], s['mult'], s['info'], sumiu_zero=not trocou)
        if trocou:                      # a cena trocou: 1o suspeito (depois da transicao, se ela escureceu)
            cs.insert(1 if cs and cs[0]['id'] == 'transicao' else 0, {'id': 'cena', 'de': 1.0, 'para': 1.0, 'queda': 1.0, 'txt': f'a cena trocou: “{c0}” → “{c1}”',
                          'fazer': 'a cena nova é mais escura — confira a cena ou a transição'})
        fonte_caiu = (p['entrada'] is not None and s['entrada'] is not None and p['entrada'] > 0.02
                      and s['entrada'] < ENTRADA_CAIU * p['entrada'])
        if fonte_caiu and not cs:
            return None                 # a camera/video escureceu: e' o conteudo, nao defeito
        if not cs:
            cs = [{'id': 'imagem', 'de': 1.0, 'para': 1.0, 'queda': 0.0, 'txt': explica('imagem', 1, 1),
                   'fazer': TEXTO['imagem'][1]}]
        self.pend = {'p': p, 's': s, 'cs': cs, 'fonte_caiu': fonte_caiu}   # os culpados do INSTANTE da queda; confirma em DURA_S
        return None

    def _retrato(self, t, p, s, cs, fonte_caiu):
        """A queda de `s` (a partir do pico `p`) ficou escura DURA_S: guarda o retrato (ou soma no ultimo, mesmo culpado)."""
        self.armado, self.pico, self.t_disparo = False, p['avg'], t
        u = self.retratos[-1] if self.retratos else None
        if u and u['culpados'][0]['id'] == cs[0]['id'] and t - u['t_fim'] < REPETE_S:
            u['vezes'] += 1
            u['t_fim'] = t
            return None
        self.n += 1
        r = {'n': self.n, 't': t, 't_fim': t, 'vezes': 1, 'quando': time.time(), 'de': round(p['avg'], 3), 'para': round(s['avg'], 3),
             'em_s': round(s['t'] - p['t'], 2), 'queda': round(1.0 - s['avg'] / p['avg'], 3),
             'fonte_caiu': bool(fonte_caiu), 'culpados': cs,
             'resumo': 'a saída escureceu por: ' + '; '.join(c['txt'] for c in cs[:3]),
             'mult_antes': p['mult'], 'mult_agora': s['mult'], 'info': s['info'],
             'amostras': [{k: x[k] for k in ('t', 'luma', 'mistura', 'entrada')} for x in self.buf if t - x['t'] <= 5.0]}
        self.retratos.append(r)
        return r

    def ultimo(self):
        """O ultimo retrato SEM as amostras (o que vai no SSE)."""
        if not self.retratos:
            return None
        return {k: v for k, v in self.retratos[-1].items() if k not in ('amostras', 'mult_antes', 'mult_agora', 'info')}

    def todos(self):
        return list(self.retratos)


def _selfcheck():
    def run(cb, n=40, **kw):
        """cb(i) -> (luma, entrada, mult, info); 10 Hz"""
        C = CaixaPreta()
        rs = []
        for i in range(n):
            luma, ent, mult, info = cb(i)
            r = C.push(i / HZ, luma, ent, mult, info, **kw)
            if r:
                rs.append(r)
        return C, rs

    base = lambda: {'protecao': 1.0, 'master': 1.0, 'efeitos': 1.0, 'transicao': 1.0, 'camada:cam': 1.0}
    # 1) anti-estrobo: a protecao cai pra 0,35 em 0,3 s -> UM retrato, culpado = protecao, texto com as piscadas
    def lim(i):
        g = 1.0 if i < 10 else 0.35
        return 0.6 * g, 0.5, dict(base(), protecao=g), {'protecao_why': 'flash' if i >= 10 else '', 'piscadas': 6}
    C, rs = run(lim)
    assert len(rs) == 1 and rs[0]['culpados'][0]['id'] == 'protecao', rs
    assert '6 piscadas/s' in rs[0]['resumo'] and 'anti-estrobo' in rs[0]['resumo'], rs[0]['resumo']
    # 2) blackout pelo master
    C, rs = run(lambda i: (0.5 if i < 5 else 0.0, 0.5, dict(base(), master=1.0 if i < 5 else 0.0), {}))
    assert len(rs) == 1 and rs[0]['culpados'][0]['id'] == 'master' and 'BLACKOUT' in rs[0]['resumo'], rs
    # 3) transicao dip_black: culpado = transicao, com o nome
    C, rs = run(lambda i: (0.5 * (1 if i < 5 else 0.1), 0.5, dict(base(), transicao=1 if i < 5 else 0.1), {'transicao': 'dip_black.glsl'}))
    assert rs and rs[0]['culpados'][0]['id'] == 'transicao' and 'dip_black' in rs[0]['resumo'], rs
    # 4) camada desligada por evento
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5, dict(base(), **{'camada:cam': 1.0 if i < 5 else 0.0}), {'acao:cam': 'kick'}))
    assert rs and rs[0]['culpados'][0]['id'] == 'camada:cam' and '“kick”' in rs[0]['resumo'], rs
    # 5) fonte travada
    C, rs = run(lambda i: (0.5 if i < 5 else 0.1, 0.5, dict(base(), **({} if i < 5 else {'fonte:cam': 0.0})), {}))
    assert rs and rs[0]['culpados'][0]['id'] == 'fonte:cam', rs
    # 6) DOIS culpados: o que mais caiu vem primeiro
    C, rs = run(lambda i: (0.6 if i < 5 else 0.1, 0.5, dict(base(), master=1.0 if i < 5 else 0.7, efeitos=1.0 if i < 5 else 0.2), {}))
    assert [c['id'] for c in rs[0]['culpados']] == ['efeitos', 'master'], rs[0]['culpados']
    # 7) a ENTRADA escureceu (camera tampada) e nada mais mudou: nao acusa
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5 if i < 5 else 0.05, base(), {}))
    assert not rs, rs
    # 8) nada mudou mas a saida apagou: culpado = 'imagem' (um modulo)
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5, base(), {}))
    assert rs and rs[0]['culpados'][0]['id'] == 'imagem', rs
    # 9) queda LENTA (meia-vida de 3 s: nunca cai a metade em 1,5 s) nao e' apagao; queda pequena (30%) tambem nao;
    #    preto -> preto tambem nao. (fade linear ate' o preto acusa no fim — certo: o culpado e' quem fez o fade)
    C, rs = run(lambda i: (0.6 * 0.5 ** (i / 30), 0.5, dict(base(), master=0.5 ** (i / 30)), {}), n=120)
    assert not rs, rs
    C, rs = run(lambda i: (0.5 if i < 5 else 0.35, 0.5, dict(base(), master=1 if i < 5 else 0.7), {}))
    assert not rs, rs
    C, rs = run(lambda i: (0.02 if i < 5 else 0.0, 0.5, dict(base(), master=1 if i < 5 else 0), {}))
    assert not rs, rs
    # 10) um retrato por apagao: fica escuro 3 s = 1; volta e apaga de novo = 2
    C, rs = run(lambda i: (0.5 if i < 5 or 35 <= i < 40 else 0.05, 0.5, dict(base(), master=1 if i < 5 or 35 <= i < 40 else 0.1), {}), n=80)
    assert len(rs) == 1 and C.n == 1 and C.retratos[-1]['vezes'] == 2, ('mesmo culpado em < 10 s = soma', rs)
    C, rs = run(lambda i: (0.5 if i < 5 or 120 <= i < 125 else 0.05, 0.5, dict(base(), master=1 if i < 5 or 120 <= i < 125 else 0.1), {}), n=160)
    assert len(rs) == 2 and C.n == 2 and C.ultimo()['n'] == 2 and 'amostras' not in C.ultimo(), rs
    sem_cam = lambda: {k: v for k, v in base().items() if k != 'camada:cam'}
    # 10b) a cena trocou: 1o culpado = cena (as camadas da velha que sumiram nao viram culpadas)
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5, dict(sem_cam(), **({'camada:cam': 1.0} if i < 5 else {'camada:outra': 1.0})),
                           {'cena': 'A' if i < 5 else 'B'}))
    assert rs and rs[0]['culpados'][0]['id'] == 'cena' and '“A” → “B”' in rs[0]['resumo'] and len(rs[0]['culpados']) == 1, rs
    # 10c) mesma cena, a camada sumiu (a fonte foi desligada por evento) = foi a 0
    sem_cam = lambda: {k: v for k, v in base().items() if k != 'camada:cam'}
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5, dict(sem_cam(), **({'camada:cam': 1.0} if i < 5 else {})), {'cena': 'A'}))
    assert rs and rs[0]['culpados'][0]['id'] == 'camada:cam', rs
    # 10d) escureceu e FICOU escuro (ex.: o anti-estrobo segura a media): depois de 3 s rearma e o BLACKOUT seguinte acusa
    C, rs = run(lambda i: (0.5 if i < 5 else 0.2 if i < 60 else 0.0, 0.5, dict(base(), **{'camada:cam': 1.0 if i < 5 else 0.4},
                           master=1.0 if i < 60 else 0.0), {}), n=90)
    assert len(rs) == 2 and rs[1]['culpados'][0]['id'] == 'master', [r['resumo'] for r in rs]
    # 10e) empate: o BLACKOUT antes da camada; anti-estrobo entrando = culpado com as piscadas
    C, rs = run(lambda i: (0.5 if i < 5 else 0.0, 0.5, dict(base(), master=1 if i < 5 else 0, **{'camada:cam': 1 if i < 5 else 0}), {}))
    assert [c['id'] for c in rs[0]['culpados']] == ['master', 'camada:cam'], rs[0]['culpados']
    C, rs = run(lambda i: (0.6 if i < 5 else 0.2, 0.5, dict(base(), antiestrobo=1 if i < 5 else 0.5), {'piscadas': 5}))
    assert rs[0]['culpados'][0]['id'] == 'antiestrobo' and '5 piscadas/s' in rs[0]['resumo'], rs[0]['resumo']
    # 10f) troca com dip_black: a transicao vem antes de "a cena trocou"
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05, 0.5, dict(base(), transicao=1 if i < 5 else 0.1), {'cena': 'A' if i < 5 else 'B'}))
    assert [c['id'] for c in rs[0]['culpados']][:2] == ['transicao', 'cena'], rs[0]['culpados']
    # 10g) (2026-12-04) PULSO DO SHOW nao e' apagao: camada com movimento no kick (128 BPM), gerador piscando, escuro de 1,5 s que
    #      volta, dip_black normal (1 s no preto) -> nenhum retrato; o mesmo escuro que FICA 2 s -> retrato com o culpado da queda
    import math
    bt = 60 / 128
    duck = lambda i: math.exp(-(((i / HZ + 0.013) % bt) / 0.15))
    C, rs = run(lambda i: (0.05 + 0.55 * duck(i), 0.5, dict(base(), **{'camada:cam': round(duck(i), 3)}), {}), n=600)
    assert not rs, [r['resumo'] for r in rs]
    C, rs = run(lambda i: (0.05 + 0.55 * duck(i), 0.5, base(), {}), n=600)
    assert not rs, [r['resumo'] for r in rs]
    C, rs = run(lambda i: (0.5 if i < 5 or i >= 20 else 0.05, 0.5, dict(base(), master=1 if i < 5 or i >= 20 else 0.1), {}))
    assert not rs, ('1,5 s escuro e voltou = pulso', rs)
    C, rs = run(lambda i: (0.5 if i < 5 or i >= 15 else 0.05, 0.5, dict(base(), transicao=1 if i < 5 or i >= 15 else 0.1), {'transicao': 'dip_black.glsl'}))
    assert not rs, ('dip_black normal (1 s) nao acusa', rs)
    C, rs = run(lambda i: (0.5 if i < 5 else 0.05 if i < 8 else 0.04, 0.5, dict(base(), master=1 if i < 5 else 0.1, **{'camada:cam': 1 if i < 8 else 0.5}), {}))
    assert rs and rs[0]['culpados'][0]['id'] == 'master' and rs[0]['em_s'] <= 0.6, ('culpado = o da QUEDA (nao o que mudou depois)', rs)
    # 10h) ESTROBO (8/s amostrado a 10 Hz) e o anti-estrobo entrando: a media fica -> nada acusa (o motor de verdade acusava
    #      'o anti-estrobo segurou o flash' comparando 1 quadro branco com a media suavizada)
    C, rs = run(lambda i: ((0.92 if (i * 8 // 10) % 2 else 0.0) if i < 8 else 0.44, 0.5,
                           dict(base(), antiestrobo=1.0 if i < 8 else 0.5), {'piscadas': 8}), n=60)
    assert not rs, [r['resumo'] for r in rs]
    C, rs = run(lambda i: (0.92 if (i * 8 // 10) % 2 else 0.0, 0.5, base(), {}), n=100)
    assert not rs, ('estrobo sem protecao: media estavel, nao e apagao', [r['resumo'] for r in rs])
    # 11) anel: 30 s a 10 Hz = 300 amostras no maximo
    C, _ = run(lambda i: (0.5, 0.5, base(), {}), n=500)
    assert len(C.buf) == 300
    # 12) quer(): 10 Hz
    C = CaixaPreta()
    assert C.quer(0.0)
    C.push(0.0, 0.5)
    assert not C.quer(0.05) and C.quer(0.1)
    print('caixa_preta self-check ok')


if __name__ == '__main__':
    _selfcheck()
