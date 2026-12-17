#!/usr/bin/env python3
"""RITMO e TOM da musica, a partir dos chunks de audio do native (audio_thread) — so' numpy.

Tempo: fluxo espectral em 3 faixas (quanto o espectro SOBE de um chunk pro outro = ataques de bateria,
baixo, acordes; o grave pesa mais) -> autocorrelacao dos ultimos 10 s -> BPM (70..180, preferencia suave
por ~120; pode sair o dobro ou a metade). Fase: a que melhor casa com todos os ataques da janela; o
relogio desliza ate' ela. TAP (botao/MIDI) fixa o BPM e a fase; 1o toque de uma sequencia = o "1" do
compasso. A posicao na batida/compasso e' calculada no RENDER a cada frame (phase()) — lisa.

Tom: cromagrama (energia por nota, 12 classes) com FFT longa (8192 = ~5 Hz de resolucao, preciso
pras notas graves), media longa (~8 s), comparado aos 24 perfis de Krumhansl-Kessler (correlacao):
tonica + maior/menor + confianca (vantagem sobre o 2o colocado).

Cor do tom (key_rgb): 'quintas' = posicao no circulo das quintas vira matiz (tons vizinhos = cores
vizinhas; o menor usa a cor do relativo maior) | 'scriabin' = a tabela do "clavier a lumieres".
"""
import collections
import colorsys
import math

import numpy as np

NOTES = ['Dó', 'Dó♯', 'Ré', 'Mi♭', 'Mi', 'Fá', 'Fá♯', 'Sol', 'Lá♭', 'Lá', 'Si♭', 'Si']
# perfis de Krumhansl-Kessler (1982): o quanto cada grau "pertence" ao tom, maior e menor
_KK_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_KK_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
# Scriabin (Prometheus, 1910) por tonica — aproximacoes em RGB comuns na literatura
_SCRIABIN = [(255, 0, 0), (143, 0, 255), (255, 255, 0), (183, 70, 139), (195, 242, 255), (171, 0, 52),
             (127, 139, 253), (255, 127, 0), (187, 117, 252), (51, 204, 51), (169, 103, 124), (142, 201, 255)]


class Tempo:
    """BPM + fase + o "1" do compasso. update() a cada chunk de audio; phase(t) no render. Tempos em segundos (monotonic).
    Uma conta por segundo, nos ultimos 10 s (2026-12-17; numeros em design/refatora/MEDIDAS.md; provas: tests/medir_tempo.py e
    tests/tempo_banco/): 1) a autocorrelacao dos ataques da' ate' 7 andamentos candidatos; 2) cada um dobra a musica no compasso
    dele e o MOLDE julga as 48 posicoes possiveis do "1" (bumbo, caixa, prato e troca de acorde caem onde costumam cair?): a mesma
    nota escolhe entre dobro/metade, batida/contratempo e o "1"; 3) as notas SOMAM ao longo da musica (prova), e o relogio so'
    muda com folga. A fase DESLIZA (no maximo 20% da velocidade) e nunca anda pra tras; batida inteira errada muda so' o p0.
    conf = a chance de a batida estar certa (medido: 0.95+ acerta 80-95%, abaixo de 0.6 uns 20%); conf1 = idem pro "1".
    tem = da' pra confiar no relogio (a conf com folga): o que espera a batida so' obedece a ele assim."""
    JANELA = 10.0               # segundos de ataques na conta
    MARGEM, VEZES = 1.5, 4      # trocar de BPM: a nota (log) passa a de agora nisso, em 4 contas seguidas
    VAZA, VIRA = 0.85, 3.0      # a prova velha perde 15% por segundo; mudar a batida/o "1" pede essa folga na soma
    SEGURA = 0.5                # depois de firmar (conf >= FIRME), janela pior que isso (pausa, chiado) nao mexe no relogio
    FIRME = 0.9
    PERDE, PERDE_VEZES = 0.6, 3   # tem: entra com conf >= FIRME, sai abaixo disso em 3 contas seguidas. Medido: aguenta 10 s sem som e
                                # 16 s de chiado; nas 3 musicas em que o relogio chuta (rock ao vivo, rap), "tem" em 8% do tempo ou menos
    TEMP = 0.5                  # nota -> chance (as janelas se repetem: cada uma vale menos que uma prova nova)
    ATAQUES = 8                 # menos que isso em 10 s nao firma nada: no zero digital (som do PC pausado) 1 bumbo sozinho dava conf 1.0
    DESLIZE = 0.2               # a correcao da fase gasta no maximo isso da velocidade do relogio
    FAIXAS = ((1, 4), (4, 24), (24, 100), (100, None))   # bins de 43 Hz: bumbo, corpo da caixa, estalo, prato
    HARM = 6                    # a troca de acorde = o espectro de 6 chunks contra o dos 6 de antes
    # quanto cada faixa (linhas; a 5a = troca de acorde) costuma cair em cada semicolcheia a partir do "1". Treinado em bateristas
    # de verdade (Groove MIDI Dataset) + ritmos eletronicos: tests/tempo_banco/. Mexeu nas FAIXAS ou no HARM = treinar de novo.
    MOLDE = np.array((
        (1.1, -0.9, -1.0, 0.7, 0.3, -0.3, 0.8, 0.7, 0.7, 0.5, 0.5, 0.6, 0.7, 0.4, 0.4, 0.6),
        (-0.2, 0.2, -0.1, 0.3, 0.2, 0.2, -0.4, 0.0, 0.1, 0.6, 0.2, 0.4, 0.7, 0.4, 0.6, 0.6),
        (-0.8, 0.4, 0.3, 0.3, 1.1, 0.4, -0.2, 0.1, 0.1, 0.5, -0.1, 0.5, 1.0, -0.1, -0.2, 0.6),
        (1.7, -0.2, 0.5, 0.3, 0.8, -0.3, 0.7, 0.5, 0.8, 0.1, 0.5, -0.3, 0.6, -0.7, 0.6, 0.1),
        (3.0, -1.0, -0.4, 0.1, 0.2, 0.0, -0.2, 0.3, -0.6, 0.3, -0.2, -0.3, 0.2, -0.4, 0.8, -1.2)))
    P_NOTA, P_BPM = 10.0, 2.8   # o peso da autocorrelacao e o de log2(bpm/120)^2 na mesma nota (treinados junto)

    def __init__(self, fps=44100 / 1024, lo=70.0, hi=180.0):
        self.fps, self.lo, self.hi = fps, lo, hi
        self.env = collections.deque(maxlen=int(fps * self.JANELA))   # por chunk: a forca do ataque em cada faixa + a troca de acorde
        self.meio = collections.deque(maxlen=2 * self.HARM)           # o espectro de 170 a 2600 Hz dos ultimos chunks
        self.prev = self.media = None
        self.bpm, self.conf, self.conf1 = 0.0, 0.0, 0.0
        self.t0 = None              # instante da batida 0 do relogio
        self.p0 = 0.0               # a batida do "1 da frase": o compasso e a frase (PHRASE_BARS compassos) contam a partir dela
        self.p0s = 0.0              # o p0 que os LFOs veem: desliza ate' o compasso certo (lfo_pos)
        self.manual = False         # TAP fixou o BPM (o automatico so' ajusta a fase)
        self.mao = False            # a fase foi posta a mao (TAP, '1'): o automatico so' faz o ajuste fino dela
        self.firme = False          # ja' houve tempo de verdade
        self.certo, self.fraca, self.basta = False, 0, False   # tem: a parte do automatico; contas seguidas com a conf baixa; ataques que cheguem
        self.taps = []
        self.n = 0
        self.rel = None             # relogio das AMOSTRAS: t - n/fps, em media (o chunk chega com atraso que varia)
        self.falta = 0.0            # correcao da fase ainda por fazer (batidas)
        self.cand = 0               # contas seguidas pedindo outro BPM
        self.prova = None           # [48] a soma das notas, no referencial do relogio: bin b = o "1" cai b/12 de batida depois do p0
        self.bpms = np.arange(lo, hi, 0.25)
        self.peso = np.exp(-0.5 * (np.log2(self.bpms / 120.0) / 0.8) ** 2)   # preferencia suave por ~120

    def update(self, t, spectrum):
        s = np.log1p(np.asarray(spectrum, np.float64) * 100.0)
        self.n += 1
        c = self.n / self.fps
        if self.rel is None or abs(t - c - self.rel) > 0.15:   # comecou, ou o som parou e voltou
            self.rel = t - c
        else:
            self.rel += (t - c - self.rel) * 0.02
        self.meio.append(s[4:60])
        if self.prev is not None and len(self.prev) == len(s):
            h = 0.0
            if len(self.meio) == 2 * self.HARM:
                q = np.asarray(self.meio)
                a, b = q[:self.HARM].mean(0), q[self.HARM:].mean(0)
                a, b = a - a.mean(), b - b.mean()
                h = 1.0 - float(a @ b) / (math.sqrt(float(a @ a) * float(b @ b)) + 1e-9)
            d = np.maximum(0.0, s - self.prev)
            v = np.array([d[i:j].mean() for i, j in self.FAIXAS] + [h])
            self.media = v if self.media is None else self.media * 0.996 + v * 0.004
            self.env.append(np.log1p(v / np.maximum(self.media, 1e-3)))   # log: um clique curto chega forte ou fraco conforme
            # onde cai no chunk (linear: 22% dos metronomos erravam o BPM)
        self.prev = s
        if self.bpm:
            m = self.DESLIZE * self.bpm / 60.0 / self.fps
            if self.falta:
                k = max(-m, min(m, self.falta))
                self.falta -= k
                self.t0 -= k * 60.0 / self.bpm
            d = (self.p0 - self.p0s + 2.0) % 4.0 - 2.0         # o "1" mudou: os LFOs vao ate' ele pelo lado mais curto
            self.p0s += max(-m, min(m, d))
        if self.n % int(self.fps) == 0 and len(self.env) >= self.fps * 4:
            self._estimate(t, c + self.rel)
            self.fraca = self.fraca + 1 if self.conf < self.PERDE else 0
            self.certo = (self.conf >= self.FIRME and self.basta) or (self.certo and self.fraca < self.PERDE_VEZES)

    @property
    def tem(self):
        """ha' tempo em que confiar? O posto a mao (TAP, x2, /2) vale sempre."""
        return bool(self.bpm) and self.t0 is not None and (self.manual or self.certo)

    def _perfil(self, E, bpm):
        """os ultimos 10 s dobrados num compasso deste andamento -> [5 faixas x 48 x 16]: [k, b, s] = quanto da faixa k cai na semicolcheia
        s do compasso, se o "1" cair daqui a b/12 de batida"""
        n = len(E)
        atras = (np.arange(n) - (n - 1)) / self.fps
        w = np.exp(atras / 6.0)                                # o recente pesa mais
        P = np.empty((5, 48))
        for ks, atraso in (((0, 1, 2, 3), 0.0), ((4,), self.HARM / self.fps)):   # (a troca de acorde so' aparece HARM chunks depois)
            p = ((atras - atraso) * bpm / 5.0) % 48            # 48 bins por compasso: bpm / 60 / 4 * 48
            i = p.astype(int)
            f = p - i
            i %= 48
            j = (i + 1) % 48
            den = np.bincount(i, w * (1 - f), 48) + np.bincount(j, w * f, 48) + 1e-6
            for k in ks:
                P[k] = (np.bincount(i, w * (1 - f) * E[:, k], 48) + np.bincount(j, w * f * E[:, k], 48)) / den
        P = (P + 0.5 * np.roll(P, 1, 1) + 0.5 * np.roll(P, -1, 1)) / 2
        P = P / (P.mean(1, keepdims=True) + 0.05) - 1.0        # em relacao 'a media da faixa no compasso
        return P[:, (np.arange(48)[:, None] + 3 * np.arange(16)) % 48]

    def _molde(self, E, bpm):
        """a nota (log) de cada posicao do "1" neste andamento -> [48]: bin b = ele cai daqui a b/12 de batida (mod 4)"""
        return np.einsum('kbs,ks->b', self._perfil(E, bpm), self.MOLDE)

    @staticmethod
    def _perto(v, b):
        """a soma de v em volta do bin b (+-1/6 de batida)"""
        return float(v[(b + np.arange(-2, 3)) % 48].sum())

    def _chance(self, z, b=None):
        """nota -> (chance de a BATIDA cair no bin b, de o "1" cair nele); b None = onde a nota e' maior"""
        q = np.exp((z - z.max()) * self.TEMP)
        q /= q.sum()
        b = int(z.argmax()) if b is None else b
        return sum(self._perto(q, b + k) for k in (0, 12, 24, 36)), self._perto(q, b)

    def _estimate(self, t, tc):
        """1 vez por segundo (~2 ms): BPM, fase e o "1". t = agora; tc = o instante do ultimo chunk no relogio das amostras."""
        E, k = np.asarray(self.env), int(self.fps * 0.6) | 1
        x = E @ (0.5, 0.15, 0.15, 0.2, 0.0)
        x = np.maximum(0.0, x - np.convolve(np.pad(x, k // 2, 'edge'), np.ones(k) / k, 'valid'))   # so' o que passa da media local
        n = len(x)
        self.basta = int(((x[1:-1] > x[:-2]) & (x[1:-1] >= x[2:]) & (x[1:-1] > x.max() * 0.25)).sum()) >= self.ATAQUES
        if not x.any():
            self.conf = self.conf1 = 0.0
            return
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, 4 * n)) ** 2)[:n] / np.maximum(np.arange(n, 0, -1), n * 0.3)   # autocorrelacao
        ac /= ac[0]
        L = 60.0 * self.fps / self.bpms
        pente = self.peso * sum(q * np.interp(m * L, np.arange(n), ac) for m, q in ((1, 1.0), (2, 0.7), (3, 0.5), (4, 0.7), (8, 0.3)))

        def julga(b):
            z = self._molde(E, b) + self.P_NOTA * np.interp(b, self.bpms, pente) + self.P_BPM * np.log2(b / 120.0) ** 2
            return float(np.log(np.exp(z - z.max()).sum()) + z.max()), b, z
        agora, melhor, novo = None, None, False
        if self.bpm:
            b = self.bpm
            if not self.manual:                                # acompanha de perto: o melhor a +-2 BPM
                j = max(0, int(np.abs(self.bpms - b).argmin()) - 8)
                b = b * 0.7 + float(self.bpms[j + int(np.argmax(pente[j:j + 17]))]) * 0.3
            agora = julga(b)
        if not self.manual:
            pico = np.where((pente[1:-1] >= pente[:-2]) & (pente[1:-1] > pente[2:]))[0] + 1
            for i in pico[np.argsort(-pente[pico])][:7]:
                if agora is None or abs(self.bpms[i] / agora[1] - 1) >= 0.03:
                    r = julga(float(self.bpms[i]))
                    melhor = r if melhor is None or r[0] > melhor[0] else melhor
            if agora and melhor and melhor[0] > agora[0] + self.MARGEM and (not self.firme or self._chance(melhor[2])[0] >= self.SEGURA):
                self.cand += 1
            else:
                self.cand = 0
            if melhor and (agora is None or self.cand >= self.VEZES):
                agora, novo = melhor, True
                self.cand, self.prova, self.falta, self.mao = 0, None, 0.0, False
        if agora is None:
            return
        _, bpm, z = agora
        segura = self.firme and not novo and self._chance(z)[0] < self.SEGURA   # pausa, chiado: o relogio segue no que estava
        if segura:
            bpm = self.bpm
        if self.t0 is None:
            self.t0 = tc
        self._set_bpm(bpm, t)
        T = 60.0 / bpm
        p = (tc - self.t0) / T + self.falta - self.p0          # onde o relogio esta' (ja' contando o que falta deslizar)
        z = np.interp((np.arange(48) - p * 12) % 48, np.arange(49), np.append(z, z[0]))   # de "daqui a b/12" pro referencial do relogio
        self.prova = z if self.prova is None else self.prova * self.VAZA + z
        self.conf, self.conf1 = self._chance(self.prova, 0)
        self.firme = self.firme or (self.conf >= self.FIRME and self.basta)
        if segura:
            return
        b = int(np.argmax(self.prova))
        if not self.mao and (novo or self.prova[b] > self.prova[np.arange(-2, 3)].max() + self.VIRA):
            f = (b / 12.0 + 0.5) % 1.0 - 0.5                   # o pedaco de batida desliza; as batidas inteiras mudam so' o p0
            k = round(b / 12.0 - f) % 4                        # (sempre pra frente: o contador de compasso nao sobe por causa disto)
            self.falta -= f
            self.p0 += k
            self.prova = np.roll(self.prova, -b)
            p -= f + k
            self.conf, self.conf1 = self._chance(self.prova, 0)
        onde = (np.arange(n) - (n - 1)) / self.fps / T + p     # ajuste fino: ate' 0,2 batida em volta, pelos ataques
        fs = np.arange(-10, 11) / 50.0
        e = (onde - fs[:, None] + 0.5) % 1.0 - 0.5
        g = float(fs[int(np.argmax((x * np.exp((np.arange(n) - n) / self.fps / 5.0) * np.exp(-0.5 * (e * T / 0.03) ** 2)).sum(1)))])
        if abs(g) < 0.2:
            self.falta -= g * 0.6

    def _set_bpm(self, bpm, t=None):
        """Troca o BPM SEM SALTO no relogio (2026-12-06, "pq o lfo buga tanto?"): pos = (t - t0) x bpm / 60, entao um ajuste
        de 0,1 BPM depois de 10 min pulava 1 batida inteira (LFO, contadores de batida/compasso). Reancora t0 pra que a
        posicao AGORA continue a mesma; so' a velocidade daqui pra frente muda."""
        if t is not None and self.bpm and self.t0 is not None and bpm > 0 and bpm != self.bpm:
            p = (t - self.t0) * self.bpm / 60.0
            self.t0 = t - p * 60.0 / bpm
        self.bpm = bpm

    def tap(self, t):
        """Toque do TAP. Pausa > 2 s comeca sequencia nova e esse toque vira o '1' do compasso."""
        if self.taps and t - self.taps[-1] > 2.0:
            self.taps = []
        self.taps = (self.taps + [t])[-8:]
        self.mao, self.falta, self.p0, self.p0s, self.prova = True, 0.0, 0.0, 0.0, None
        if len(self.taps) == 1:
            self.t0 = t
        else:
            iv = np.diff(self.taps)
            self.bpm, self.manual, self.conf = 60.0 / float(np.median(iv)), True, 1.0
            self.t0 = self.taps[0]                            # o 1o toque da sequencia = o '1'

    def auto(self):
        self.manual, self.mao, self.firme, self.certo, self.taps, self.prova = False, False, False, False, [], None

    def scale(self, k):
        """x2 / /2 (erro de oitava): o BPM muda, o '1' de agora continua o '1'. Trava como o TAP."""
        if self.bpm:
            self.t0, self.p0, self.p0s, self.prova = (self.t0 or 0.0) + self.p0 * 60.0 / self.bpm, 0.0, 0.0, None   # conta a partir do '1'
            self.bpm, self.manual, self.falta = max(self.lo / 2, min(self.hi * 2, self.bpm * k)), True, 0.0

    def one(self, t):
        """'1': este instante passa a ser o '1' do compasso (o BPM fica)."""
        self.t0, self.mao, self.falta, self.p0, self.p0s, self.prova = t, True, 0.0, 0.0, 0.0, None

    def nudge(self, sec):
        """Empurra a fase (+ = as batidas caem mais tarde)."""
        if self.t0 is not None:
            self.t0 += sec

    def phrase_one(self, t):
        """'1 da frase': o compasso mais perto de t vira o comeco da frase."""
        p = self.pos(t)
        if p is not None:
            self.p0 += round((p - self.p0) / 4.0) * 4.0

    def phase(self, t, beats_per_bar=4):
        """(posicao na batida 0..1, posicao no compasso 0..1). (0, 0) sem tempo."""
        if not self.bpm or self.t0 is None:
            return 0.0, 0.0
        b = (t - self.t0) * self.bpm / 60.0
        return b % 1.0, ((b - self.p0) % beats_per_bar) / beats_per_bar

    def pos(self, t):
        """Batidas desde o '1' de referencia, CONTINUO (None sem tempo): o relogio dos LFOs (dash v4)."""
        if not self.bpm or self.t0 is None:
            return None
        return (t - self.t0) * self.bpm / 60.0

    def lfo_pos(self, t):
        """pos() contada do '1' do compasso: o relogio dos movimentos mais longos que 1 batida (o '1' corrigido nao os faz saltar)."""
        p = self.pos(t)
        return None if p is None else p - self.p0s

    def next_boundary(self, t, unit, bars=8):
        """Instante da proxima batida ('beat'), do proximo '1' ('bar') ou do proximo '1 da frase' ('phrase', frase de
        `bars` compassos a partir de p0) a partir de t (None sem tempo)."""
        if not self.bpm or self.t0 is None or unit not in ('beat', 'bar', 'phrase'):
            return None
        T = 60.0 / self.bpm * {'beat': 1, 'bar': 4, 'phrase': 4 * max(1, int(bars))}[unit]
        o = self.t0 + (self.p0 * 60.0 / self.bpm if unit != 'beat' else 0.0)
        return o + math.ceil((t - o) / T + 1e-6) * T


def clock(bpos, p0=0.0, bars=8, beats_per_bar=4):
    """Contadores do RELOGIO em batidas continuas: {batida, compasso, frase} (inteiros que sobem) + fase da frase 0..1.
    Um evento do relogio = o contador mudou de um quadro pro outro."""
    L = beats_per_bar * max(1, int(bars))
    f = (bpos - p0) / L
    return {'batida': math.floor(bpos), 'compasso': math.floor((bpos - p0) / beats_per_bar), 'frase': math.floor(f)}, f % 1.0


class Ataque:
    """ATAQUE numa faixa de Hz (onset por faixa, 2026-11-19: caixa, chimbal, golpe): o fluxo espectral (o quanto o espectro
    SOBE de um chunk pro outro) so' dos bins de lo..hi Hz -> evento (n sobe). Criterio: fluxo maior que a media (fluxo >
    k x a media movel, refratario) + PISO, como o do kick: so' com som (ok) e fluxo >= piso x o pico de LONGO prazo do
    fluxo da faixa (~5 min de memoria) — a musica parou = o chiado fica muito abaixo do ataque que ela tinha. Fluxo LINEAR:
    o chiado fica em ~0.2% do pico, um chimbal mais baixo que a caixa (que tambem soa no agudo) em ~15% -> piso 0.05."""

    def __init__(self, lo, hi, refr=0.08, k=1.6, piso=0.05, long_decay=0.99995):
        self.lo, self.hi, self.refr, self.k, self.piso, self.long_decay = lo, hi, refr, k, piso, long_decay
        self.prev, self.thr, self.long, self.n, self._t = None, 0.0, 1e-6, 0, -1e9
        self.flux = 0.0             # o fluxo do ultimo chunk (o CALIBRAR SILENCIO mede o do chiado)
        self.ruido = 0.0            # piso ABSOLUTO do calibrar silencio (fluxo do chiado x margem): abaixo disso nunca e' ataque
        self.ja = False             # a espiada ja' contou no lugar do bloco que vem
        self._mask = None

    def faixa(self, lo, hi):
        """muda os Hz (o dash mexeu nos cortes das faixas); o resto continua."""
        if (lo, hi) != (self.lo, self.hi):
            self.lo, self.hi, self._mask, self.prev = lo, hi, None, None

    def _fluxo(self, spectrum, freqs):
        """o quanto a faixa SUBIU do ultimo bloco pra este espectro -> (fluxo, os bins dela)"""
        if self._mask is None or len(self._mask) != len(freqs):
            self._mask = (freqs >= self.lo) & (freqs < self.hi)
            if not self._mask.any():
                self._mask = np.abs(freqs - (self.lo + min(self.hi, freqs[-1])) / 2) == np.abs(freqs - (self.lo + min(self.hi, freqs[-1])) / 2).min()
        s = np.asarray(spectrum, np.float64)[self._mask]   # LINEAR (nao log como o Tempo): o log fazia o resto de energia de
        # um ataque de OUTRA faixa contar (chimbal virava caixa); linear = quem manda na faixa e' quem e' forte nela
        flux = float(np.maximum(0.0, s - self.prev).sum()) if self.prev is not None and len(self.prev) == len(s) else 0.0
        return flux, s

    def _passa(self, t, flux, longo, ok, k=1.0):
        return (ok and flux > self.thr * self.k * k and flux > max(1e-3, self.ruido) and flux >= self.piso * longo and t - self._t > self.refr)

    def update(self, t, spectrum, freqs, ok=True):
        """um chunk: True se houve ataque agora (e n sobe)."""
        flux, self.prev = self._fluxo(spectrum, freqs)
        self.flux, ja, self.ja = flux, self.ja, False
        self.long = max(flux, self.long * self.long_decay, 1e-6)
        hit = not ja and self._passa(t, flux, self.long, ok)
        self.thr = self.thr * 0.97 + flux * 0.03
        self.n += hit
        if hit or ja:               # (a espiada contou por este bloco: a hora do ataque e' a dele, o refratario segue igual)
            self._t = t
        return hit

    def espia(self, t, spectrum, freqs, ok=True):
        """a janela que termina na amostra MAIS NOVA, no meio do bloco que vem (2026-12-17, como Kick.espia): contra o ultimo
        bloco, com a media e o pico CONGELADOS. So' ADIANTA: o bloco que vem nao conta o mesmo ataque."""
        if self.ja:
            return False
        flux, _ = self._fluxo(spectrum, freqs)
        if not self._passa(t, flux, max(flux, self.long), ok, ESPIA_ATAQUE):
            return False
        self.n, self.ja = self.n + 1, True
        return True


ESPIA_MARGEM = 1.1   # a espiada do Kick exige 10% a mais que o bloco (medido em 6 musicas: com 1.0 a contagem subia 3-25%; com 1.1, ate 4%)
ESPIA_ATAQUE = 1.75  # a do Ataque, 75% a mais (medido em bateristas: com 1.0 a caixa repetia 22% mais a mesma pancada; com 1.75, 3%)
KICK_REFRATARIO = 4  # UM BUMBO = 1 batida (2026-12-17): blocos (93 ms = semicolcheia a 160 BPM) ate' poder contar outro...
KICK_REPIQUE = 1.5   # ...e o grave precisa ter caido e voltado a subir 50% (medido: tests/leitor.py e DECISOES.md)


class Kick:
    """KICK (batida no grave): o grave CRU do bloco passa de KICK_THRESHOLD x a media recente dele -> envelope 1.0 que decai no
    tempo da musica. update() = um BLOCO de 1024 amostras (a media, o pico longo e o decaimento so' andam aqui).
    espia() (2026-12-16) = o grave da janela que termina na amostra MAIS NOVA, entre um bloco e outro, contra a media CONGELADA:
    o som chega em pedacos de ~941 amostras e o bloco so' fecha com 1024, entao o ataque esperava ate' a chegada seguinte (21 ms).
    Ela so' ADIANTA a batida: o bloco que vem nao conta a mesma de novo. T = tuning (KICK_*).
    DUAS coisas: BATEU (o grave esta' alto: segura o envelope em 1.0, vale pra secao) e NOVA (o ATAQUE: sobe o contador `beats` uma
    vez por bumbo). Antes a nova era todo bloco alto: um bumbo contava ~4."""

    def __init__(self, decay=0.9):
        self.base, self.long = 0.0, 1e-6    # media recente; PICO de longo prazo (o piso: KICK_FLOOR x isso)
        self.env, self.decay = 0.0, decay   # decay: ate' a 1a batida ter intervalo medido, o fixo
        self.n = self.last = 0
        self.hit = False                    # o ultimo bloco bateu
        self.ja = False                     # a espiada ja' bateu no lugar do bloco que vem
        self.nova_n = -KICK_REFRATARIO      # o bloco da ultima batida CONTADA
        self.pico = self.vale = 0.0         # dela pra ca': o grave mais alto do ataque e o mais baixo depois dele

    def reset(self):
        """fonte de som nova: a media e o pico da velha nao valem"""
        self.base, self.long, self.ja, self.vale = 0.0, 1e-6, False, 0.0

    def _passa(self, raw, base, longo, T, ok, piso, ruido, k=1.0):
        # aquecimento (KICK_WARMUP_CHUNKS): no comeco do programa a media ainda nao representa o "chao" da musica
        return self.n > T.KICK_WARMUP_CHUNKS and ok and raw >= piso * longo and raw > ruido and raw > base * T.KICK_THRESHOLD * k

    def _bateu(self, n, T):
        # decay adaptativo: quantos blocos desde a ULTIMA batida -> o envelope cai ate' KICK_FADE_FLOOR nesse intervalo
        # (musica rapida decai rapido, lenta devagar); a 1a batida nao tem intervalo pra medir
        gap, self.last = n - self.last, n
        if gap > 1:
            d = T.KICK_FADE_FLOOR ** (1.0 / max(gap * T.KICK_DECAY_FRACTION, 1.0))
            self.decay = min(T.KICK_DECAY_MAX, max(T.KICK_DECAY_MIN, d))
        self.env = 1.0

    def _nova(self, raw, n):
        """e' um ataque novo, ou o mesmo bumbo ainda soando?"""
        if n - self.nova_n < KICK_REFRATARIO or raw < self.vale * KICK_REPIQUE:
            return False
        self.nova_n, self.pico, self.vale = n, raw, raw
        return True

    def update(self, raw, ok, T, piso, ruido=0.0, long_decay=0.99995):
        """um bloco -> (bateu neste bloco, batida NOVA: conta 1)"""
        self.n += 1
        self.base = self.base * 0.95 + raw * 0.05
        self.long = max(raw, self.long * long_decay, 1e-6)
        self.hit, ja, self.ja = self._passa(raw, self.base, self.long, T, ok, piso, ruido), self.ja, False
        if self.hit and not ja:
            self._bateu(self.n, T)
        elif not self.hit:
            self.env *= self.decay
        nova = self.hit and self._nova(raw, self.n)
        if raw > self.pico and self.n - self.nova_n < KICK_REFRATARIO:
            self.pico = self.vale = raw     # o ataque ainda subindo
        else:
            self.vale = min(self.vale, raw)
        return self.hit or ja, nova

    def espia(self, raw, ok, T, piso, ruido=0.0):
        """a janela mais nova, no meio do bloco que vem -> (bateu, batida NOVA), como no update"""
        if self.hit or self.ja or not self._passa(raw, self.base * 0.95 + raw * 0.05, max(raw, self.long), T, ok, piso, ruido, ESPIA_MARGEM):
            return False, False
        self.ja = True
        self._bateu(self.n + 1, T)
        return True, self._nova(raw, self.n + 1)


SECOES = ('intro', 'sobe', 'drop', 'pausa')


class Secao:
    """SECAO da musica por REGRA (sem rede neural; rekordbox: Intro/Up/Chorus/Down): energia curta (~2 s) contra a
    longa (~30 s) + kicks por compasso, decidida no '1' de cada compasso.
      pausa: 2 compassos sem kick e a musica abaixo da media longa; sobe: sem kick mas subindo (build > 0.5 ou
      energia curta >= longa); drop: o kick volta depois de pausa/sobe com energia curta >= 0.9 x longa;
      intro: o resto (o comeco, ou kick com pouca energia).
    force(nome, compasso) segura o nome ate' o fim da frase. n[nome] = quantas vezes entrou (evento 'secao:<nome>').
    energia = curta / (2 x longa), 0..1 (0.5 = na media da musica)."""

    def __init__(self, fps=44100 / 1024):
        self.ks, self.kl = 1 - math.exp(-1 / (fps * 2.0)), 1 - math.exp(-1 / (fps * 30.0))
        self.es = self.el = 0.0
        self.nome, self.n = 'intro', {k: 0 for k in SECOES}
        self.bar, self.kicks, self.nok = None, 0, 0
        self.forced = None          # (nome, ate' o compasso)
        self.energia = 0.0

    def update(self, amp, kick_hit, build, bar):
        self.es += (amp - self.es) * self.ks
        self.el += (amp - self.el) * (self.kl if self.el else 1.0)
        self.energia = max(0.0, min(1.0, self.es / (2 * self.el))) if self.el > 1e-6 else 0.0
        if kick_hit:
            self.kicks += 1
        if self.bar is None:
            self.bar = bar
        if bar == self.bar:
            return
        self.bar = bar                                   # virou o compasso: decide
        self.nok = 0 if self.kicks else self.nok + 1
        self.kicks = 0
        if self.forced and bar < self.forced[1]:
            return self._set(self.forced[0])
        self.forced = None
        hi = self.es >= self.el * 0.9
        if self.nok >= 2:
            subindo = self.el > 1e-4 and self.es >= self.el    # silencio (tudo ~0) NAO e' subida: e' pausa
            nome = 'sobe' if (build > 0.5 or subindo) else 'pausa'
        elif self.nok == 0 and self.nome in ('pausa', 'sobe'):
            nome = 'drop' if hi else 'intro'
        elif self.nok == 0 and self.nome == 'drop' and self.es < self.el * 0.6:
            nome = 'intro'
        else:
            nome = self.nome
        self._set(nome)

    def force(self, nome, bar, bars=8):
        if nome in SECOES:
            self.forced = (nome, (math.floor(bar / bars) + 1) * bars)
            self._set(nome)

    def _set(self, nome):
        if nome != self.nome:
            self.nome = nome
            self.n[nome] += 1


class Key:
    """Tom por cromagrama. push(samples) a cada chunk; resultado em .tonic/.minor/.conf."""

    def __init__(self, rate=44100, size=8192, tau_s=8.0, every=4):
        self.rate, self.size, self.every = rate, size, every
        self.buf = np.zeros(size, np.float32)
        self.win = np.hanning(size).astype(np.float32)
        f = np.fft.rfftfreq(size, 1.0 / rate)
        band = (f >= 55) & (f <= 2000)                      # La1..Si6: onde mora a harmonia
        self.bins = np.nonzero(band)[0]
        self.pc = (np.round(12 * np.log2(f[self.bins] / 440.0) + 69).astype(int)) % 12
        self.acc = np.zeros(12)
        self.k = 1.0 - math.exp(-(every * 1024 / rate) / tau_s)   # media exponencial de ~tau_s
        self.n = 0
        self.tonic, self.minor, self.conf = -1, 0, 0.0

    def push(self, samples):
        s = np.asarray(samples, np.float32)
        self.buf = np.roll(self.buf, -len(s))
        self.buf[-len(s):] = s
        self.n += 1
        if self.n % self.every:
            return
        if float(np.mean(self.buf[-4096:] ** 2)) < 1e-6:   # silencio: nao aprende ruido
            return
        mag = np.abs(np.fft.rfft(self.buf * self.win))[self.bins]
        chroma = np.bincount(self.pc, weights=mag, minlength=12)
        if chroma.sum() <= 0:
            return
        self.acc += (chroma / chroma.sum() - self.acc) * self.k
        self.estimate()

    def estimate(self):
        c = self.acc - self.acc.mean()
        if not np.any(c):
            return
        scores = []
        for minor, prof in ((0, _KK_MAJ), (1, _KK_MIN)):
            p0 = prof - prof.mean()
            for t in range(12):
                p = np.roll(p0, t)
                scores.append((float(np.dot(c, p) / (np.linalg.norm(c) * np.linalg.norm(p))), t, minor))
        scores.sort(reverse=True)
        (r1, t1, m1), (r2, _, _) = scores[0], scores[1]
        self.tonic, self.minor = t1, m1
        self.conf = float(max(0.0, min(1.0, (r1 - r2) * 5 + max(0.0, r1) * 0.5)))

    def name(self):
        return '' if self.tonic < 0 else NOTES[self.tonic] + (' menor' if self.minor else ' maior')


def key_rgb(tonic, minor, mode='quintas'):
    """Cor (r, g, b 0..255) do tom. quintas: matiz = posicao no circulo das quintas (relativo menor =
    mesma cor do maior, mais escura); scriabin: tabela do Scriabin (menor = a do relativo, mais escura)."""
    if tonic < 0:
        return (128, 128, 128)
    major = (tonic + 3) % 12 if minor else tonic          # relativo maior: La menor -> Do maior
    if mode == 'scriabin':
        r, g, b = _SCRIABIN[major]
        k = 0.6 if minor else 1.0
        return (int(r * k), int(g * k), int(b * k))
    hue = ((major * 7) % 12) / 12.0                        # Do=0, Sol=1/12, Re=2/12... (quintas)
    r, g, b = colorsys.hsv_to_rgb(hue, 0.85 if not minor else 0.7, 1.0 if not minor else 0.6)
    return (int(r * 255), int(g * 255), int(b * 255))


def key_hue(tonic, minor, mode='quintas'):
    """matiz 0..1 da cor do tom (pro shader: u_key_hue)."""
    r, g, b = key_rgb(tonic, minor, mode)
    return colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0] if tonic >= 0 else 0.0


if __name__ == '__main__':   # self-check: python src/ritmo.py
    _t = Tempo(43.0); _t.bpm, _t.t0 = 160.0, 0.0
    _p = _t.pos(600.0); _t._set_bpm(160.3, 600.0)
    assert abs(_t.pos(600.0) - _p) < 1e-9 and abs(_t.pos(601.0) - _p - 160.3 / 60) < 1e-9, 'BPM ajustado: o relogio nao salta'
    rate, hop = 44100, 1024
    fps = rate / hop
    rng = np.random.default_rng(3)
    # METRONOMO a 128 BPM: ataque de ruido largo no inicio de cada batida, depois silencio
    tp = Tempo(fps)
    period = 60.0 / 128 * rate
    win = np.hanning(hop)
    for i in range(int(fps * 12)):
        start = i * hop
        x = rng.normal(0, 0.003, hop)
        k = math.ceil(start / period) * period
        if k < start + hop:                                    # uma batida cai neste chunk
            j = int(k - start)
            x[j:] += rng.normal(0, 0.5, hop - j) * np.exp(-np.arange(hop - j) / 300)
        tp.update(start / rate, np.abs(np.fft.rfft(x * win)))
    assert abs(tp.bpm - 128) < 2.5, tp.bpm
    b, _ = tp.phase(12 * 60 / 128 * 30 / 30 + 0.0)            # numa batida exata, a fase ~0 (ou ~1)
    assert min(b, 1 - b) < 0.12, ('fase', b)
    assert tp.next_boundary(10.0, 'bar') > 10.0 and tp.next_boundary(10.0, 'beat') <= tp.next_boundary(10.0, 'bar')
    # TAP: 4 toques a 100 BPM fixam o tempo; o 1o toque e' o "1"
    tt = Tempo(fps)
    for i in range(4):
        tt.tap(50.0 + i * 0.6)
    assert abs(tt.bpm - 100) < 0.01 and tt.manual and abs(tt.phase(50.0)[1]) < 1e-6 and abs(tt.phase(50.6)[1] - 0.25) < 1e-6
    assert abs(tt.pos(50.6) - 1.0) < 1e-6 and abs(tt.pos(53.0) - 5.0) < 1e-6 and Tempo(fps).pos(1.0) is None, 'pos = batidas continuas'
    tt.tap(60.0)                                               # pausa > 2 s: sequencia nova
    assert tt.taps == [60.0]
    # RITMOS de bumbo (os de tests/medir_tempo.py), o som chegando com ate' 20 ms de atraso variavel: BPM certo (ou dobro/metade), sem
    # trocar depois que firmou; na troca de musica firma em 12 s; no silencio o BPM fica; o relogio nunca anda pra tras
    def ritmo_(bpm, padrao, seg):
        x_, tb = rng.normal(0, 0.002, int(seg * rate)), np.arange(int(rate * 0.4)) / rate
        for i_ in range(int(seg * bpm / 15)):
            j_ = int(i_ * rate * 15 / bpm)
            if padrao[i_ % len(padrao)] == 'x' and j_ < len(x_):
                g_ = 0.8 * np.sin(2 * np.pi * (55 * tb + 3 * (1 - np.exp(-tb * 30)))) * np.exp(-tb / 0.08)
                x_[j_:j_ + len(tb)] += g_[:len(x_) - j_]
        return x_
    def ouve(x_):
        tr, o_ = Tempo(fps), []
        for i_ in range(1, len(x_) // hop):
            t_ = i_ * hop / rate + float(rng.uniform(0, 0.02))
            tr.update(t_, np.abs(np.fft.rfft(x_[(i_ - 1) * hop:i_ * hop] * win)))
            o_.append((i_ * hop / rate, tr.bpm, tr.pos(i_ * hop / rate + 0.03) or 0.0, tr.tem))
        o_ = np.array(o_)
        assert np.diff(o_[o_[:, 1] > 0][:, 2]).min() > 0, 'o relogio andou pra tras'
        return tr, o_
    oit = lambda v, b_: min(abs(v / (b_ * m_) - 1) for m_ in (0.5, 1, 2)) < 0.015
    for b_, pd_ in ((125, 'x...'), (130, 'x..x..x...x.x...'), (78, 'x.....x.x.......'), (170, 'x.xx.x..xx......')):
        _, o_ = ouve(ritmo_(b_, pd_, 20))
        fim_ = o_[o_[:, 0] > 10][:, 1]
        assert all(oit(v, b_) for v in fim_), ('BPM', b_, fim_.min(), fim_.max())
    tr, o_ = ouve(np.concatenate([ritmo_(125, 'x...', 20), rng.normal(0, 0.002, 20 * rate), ritmo_(98, 'x...', 16)]))
    tem_ = lambda a, b: o_[(o_[:, 0] > a) & (o_[:, 0] < b)][:, 3]
    assert np.abs(o_[(o_[:, 0] > 10) & (o_[:, 0] < 40)][:, 1] - 125).max() < 3, 'silencio: o BPM fica'
    assert all(oit(v, 98) for v in o_[o_[:, 0] > 52][:, 1]), ('troca de musica', tr.bpm)
    assert tem_(12, 28).all(), 'tem tempo: aguenta uma pausa de 8 s'
    tr, o_ = ouve(np.concatenate([ritmo_(125, 'x...', 20), rng.normal(0, 0.002, 45 * rate)]))
    assert not tem_(60, 65).any() and abs(tr.bpm - 125) < 3, ('40 s sem ritmo: nao ha tempo em que confiar (o relogio segue)', tr.conf)
    tr.scale(2.0); assert tr.tem; tr.auto(); assert not tr.tem, 'posto a mao vale sempre; de volta ao automatico, so quando ele tiver certeza'
    assert not ouve(rng.normal(0, 0.002, 40 * rate))[1][:, 3].any(), 'so chiado: nunca ha tempo'
    x_ = np.zeros(30 * rate)                                   # zero digital com 3 bumbos soltos
    for s_ in (8.0, 11.3, 14.1):
        x_[int(s_ * rate):int(s_ * rate) + rate // 4] += 0.8 * np.sin(2 * np.pi * 60 * np.arange(rate // 4) / rate) * np.exp(-np.arange(rate // 4) / rate * 18)
    assert not ouve(x_)[1][:, 3].any(), '3 bumbos soltos no silencio nao sao um tempo'
    # o "1": bumbo no 1 e no 3, caixa no 2 e no 4, acorde novo a cada compasso; a musica comeca fora do lugar (0,9 s). O relogio acha a
    # batida E o "1" em 25 s, e o relogio dos LFOs chega nele sem saltar nem andar pra tras
    tr, be, ini, tb = Tempo(fps), 60.0 / 112, 0.9, np.arange(rate // 4) / rate
    x_ = rng.normal(0, 0.002, 34 * rate)
    for i_ in range(int(33 / be)):
        j_ = int((ini + i_ * be) * rate)
        g_ = 0.8 * np.sin(2 * np.pi * 55 * tb) * np.exp(-tb / 0.08) if i_ % 2 == 0 else 0.5 * rng.normal(0, 1, len(tb)) * np.exp(-tb / 0.07)
        x_[j_:j_ + len(tb)] += g_[:len(x_) - j_]
        ac_ = 0.04 * sum(np.sin(2 * np.pi * 220 * 2 ** (((0, 5, 7, 3)[i_ // 4 % 4] + q_) / 12) * np.arange(int(be * rate)) / rate) for q_ in (0, 4, 7))
        x_[j_:j_ + len(ac_)] += ac_[:len(x_) - j_]
    lf_ = []
    for i_ in range(1, len(x_) // hop):
        tr.update(i_ * hop / rate, np.abs(np.fft.rfft(x_[(i_ - 1) * hop:i_ * hop] * win)))
        lf_.append(tr.lfo_pos(i_ * hop / rate))
    um_ = ini + 4 * be * math.ceil((30 - ini) / (4 * be))
    assert abs(tr.bpm - 112) < 1.5 and min(tr.phase(um_)[1], 1 - tr.phase(um_)[1]) < 0.06 and tr.conf > 0.9, ("o '1'", tr.bpm, tr.phase(um_), tr.conf)
    d_ = np.diff([v for v in lf_ if v is not None])
    assert d_.min() > 0 and d_.max() < 0.1 and abs((tr.lfo_pos(um_) + 2) % 4 - 2) < 0.25, ('LFO', d_.min(), d_.max(), tr.lfo_pos(um_))
    nb = tr.next_boundary(um_ - 0.5, 'bar'); assert abs(nb - um_) < 0.12, ("troca no '1'", nb, um_)
    # o '1' posto a mao no contratempo FICA (o automatico so' faz o ajuste fino); no auto, ele volta pra batida
    ctr = lambda t_: abs((tr.pos(t_) + 0.5) % 1 - 0.5)
    tr, x_ = Tempo(fps), ritmo_(120, 'x...', 40)
    for i_ in range(1, len(x_) // hop):
        t_ = i_ * hop / rate
        if i_ == int(15 * fps):
            assert ctr(15.0) < 0.1; tr.one(15.25)
        if i_ == int(25 * fps):
            assert ctr(25.0) > 0.4, ("o '1' a mao fica", tr.pos(25.0)); tr.auto()
        tr.update(t_, np.abs(np.fft.rfft(x_[(i_ - 1) * hop:i_ * hop] * win)))
    assert ctr(39.0) < 0.1, ('auto volta pra batida', tr.pos(39.0))
    # ATAQUE por faixa: a musica (kick + chimbal) passa primeiro (o pico LONGO de cada faixa = o ataque de verdade); depois so'
    # o chimbal: conta no agudo e NAO no grave; depois so' o chiado: nao conta; sem som (ok=False) nao conta.
    # (limite: uma faixa que so' ouviu chiado desde o comeco nao tem pico de verdade -> o chiado dela pode contar)
    fq = np.fft.rfftfreq(hop, 1 / rate)
    ag, gr, cx = Ataque(7000, 20000, refr=0.05), Ataque(20, 300), Ataque(321, 4815)
    hp = np.diff(np.r_[0.0, rng.normal(0, 1, hop * 2)])        # ruido "branco puxado pro agudo" (chimbal)
    tt_ = np.arange(hop) / rate
    def toca(t0, secs, kick, hat, cai=False):
        for i in range(int(fps * secs)):
            x = rng.normal(0, 0.0005, hop)
            if i % int(fps / 2) == 0:
                if hat:
                    x += hp[:hop] * 0.3 * np.exp(-np.arange(hop) / 120)
                if kick:
                    x += 0.8 * np.sin(2 * np.pi * 60 * tt_) * np.exp(-tt_ / 0.05)
            if cai and i % int(fps / 2) == int(fps / 4):          # caixa no contratempo: ruido largo
                x += rng.normal(0, 0.2, hop) * np.exp(-tt_ / 0.03)
            sp = np.abs(np.fft.rfft(x * win))
            for a in (ag, gr, cx):
                a.update(t0 + i / fps, sp, fq)
    toca(0.0, 4, True, True, True)
    assert ag.n >= 6 and gr.n >= 6 and cx.n >= 6, ('kick, caixa e chimbal: os tres contam', ag.n, gr.n, cx.n)
    a0, g0, c0 = ag.n, gr.n, cx.n
    toca(10.0, 6, False, True)
    assert ag.n - a0 >= 10 and gr.n - g0 <= 1 and cx.n - c0 <= 1, ('so\' chimbal: no agudo, nao no grave nem na caixa', ag.n - a0, gr.n - g0, cx.n - c0)
    a0, g0 = ag.n, gr.n
    toca(100.0, 4, False, False)                               # chiado sozinho (a musica parou)
    assert ag.n == a0 and gr.n == g0, ('chiado nao e\' ataque', ag.n - a0, gr.n - g0)
    ag.update(200.0, np.abs(np.fft.rfft(hp[:hop] * win)), fq, ok=False)
    assert ag.n == a0, 'sem som (ok=False) nao conta'
    so = Ataque(7000, 20000)                                   # CALIBRADO: chiado medido -> piso absoluto (vale desde o 1o chunk)
    for i in range(int(fps * 3)):
        so.update(300 + i / fps, np.abs(np.fft.rfft(rng.normal(0, 0.0005, hop) * win)), fq)
    assert so.n > 0, 'sem calibrar, uma faixa que so ouviu chiado conta o chiado (o limite que o calibrar resolve)'
    so.ruido, n1 = so.flux * 3.0, so.n
    for i in range(int(fps * 3)):
        so.update(400 + i / fps, np.abs(np.fft.rfft(rng.normal(0, 0.0005, hop) * win)), fq)
    assert so.n == n1, 'calibrado: o chiado nao conta'
    # ESPIADA do ataque: caixas chegando em pedacos de 941. So' ADIANTA, conta cada uma UMA vez, e o que acumula por bloco (media, pico,
    # ultimo espectro) sai identico ao de sem espiada; chiado e sem som (ok=False) nao disparam
    xc = rng.normal(0, 0.0005, rate * 40)
    onc = [int(rate * (2 + i * 0.5137)) for i in range(70)]
    for a in onc:
        xc[a:a + rate // 8] += rng.normal(0, 0.2, rate // 8) * np.exp(-np.arange(rate // 8) / rate * 28)
    esp = lambda e: np.abs(np.fft.rfft(xc[e - hop:e] * win))
    def caixas(espia):
        a_, nb, out = Ataque(321, 4815), 0, []
        for c in range(1, len(xc) // 941):
            e, t_ = c * 941, c * 941 / rate
            while (nb + 1) * hop <= e:
                nb += 1
                if a_.update(t_, esp(nb * hop), fq, e > onc[0]):
                    out.append(c)
            if espia and e > nb * hop > 0:
                antes = a_.thr, a_.long, a_.flux, a_.prev
                if a_.espia(t_, esp(e), fq, e > onc[0]):
                    out.append(c)
                assert antes[:3] == (a_.thr, a_.long, a_.flux) and antes[3] is a_.prev, 'a espiada nao mexe no que acumula por bloco'
        return out, a_
    (c0, a0_), (c1, a1_) = caixas(False), caixas(True)
    ad = [next(c for c in c0 if c * 941 > a) - next(c for c in c1 if c * 941 > a) for a in onc]
    assert min(ad) >= 0 and sum(ad) >= 0.25 * len(ad), ('a espiada do ataque adianta, nunca atrasa', ad)
    assert len(c0) == len(c1) == a1_.n == len(onc), ('cada caixa conta uma vez', len(onc), len(c0), len(c1))
    assert (a0_.thr, a0_.long) == (a1_.thr, a1_.long), 'a media e o pico seguem os de sempre'
    assert not a1_.espia(99.0, esp(hop), fq) and not a1_.espia(99.0, 1e3 * esp(onc[0] + 600), fq, False) and a1_.espia(99.0, esp(onc[0] + 600), fq), 'chiado / sem som nao disparam'
    # KICK: bumbos de 60 Hz chegando em pedacos de 941 amostras. A espiada ADIANTA (nunca atrasa), conta a mesma batida UMA vez e,
    # desligada, e' bloco a bloco o detector de sempre; silencio nao espia nada
    class KT: KICK_THRESHOLD, KICK_WARMUP_CHUNKS, KICK_FADE_FLOOR, KICK_DECAY_FRACTION, KICK_DECAY_MIN, KICK_DECAY_MAX = 2.1, 38, 0.15, 0.6, 0.54, 0.95
    xk = rng.normal(0, 0.0005, rate * 40)
    ons = [int(rate * (2 + i * 0.5137)) for i in range(70)]
    tk = np.arange(int(rate * 0.12)) / rate
    for a in ons:
        xk[a:a + len(tk)] += 0.85 * np.sin(2 * np.pi * 60 * tk + 0.6) * np.exp(-tk * 18)
    grv = lambda e: float(np.abs(np.fft.rfft(xk[e - hop:e] * win))[fq < 150].mean())
    def kicks(espia):
        k_, nb, out = Kick(), 0, []
        for c in range(1, len(xk) // 941):
            while (nb + 1) * hop <= c * 941:
                nb += 1
                if k_.update(grv(nb * hop), True, KT, 0.15)[1]:
                    out.append(c)
            if espia and c * 941 > nb * hop > 0 and k_.espia(grv(c * 941), True, KT, 0.15)[1]:
                out.append(c)
        return out, k_
    (k0, _), (k1, kk) = kicks(False), kicks(True)
    ini = lambda ks: [next(c for c in ks if c * 941 > a) for a in ons]     # a chegada que contou cada bumbo
    ad = [a - b for a, b in zip(ini(k0), ini(k1))]
    assert min(ad) >= 0 and sum(ad) >= 0.25 * len(ad), ('a espiada adianta, nunca atrasa', ad)
    assert abs(len(k1) - len(k0)) <= 0.03 * len(k0), ('a mesma batida nao conta duas vezes', len(k0), len(k1))
    # UM BUMBO = 1 batida: cauda longa, dois colados (semicolcheia a 140 BPM) e um baixo continuo por baixo
    def conta(inicios, tau, baixo=0.0):
        x_, t_ = rng.normal(0, 0.0005, rate * 24) + baixo * np.sin(2 * np.pi * 45 * np.arange(rate * 24) / rate), np.arange(rate) / rate
        for a in inicios:
            x_[a:a + rate] += 0.8 * np.sin(2 * np.pi * 60 * t_ + 0.6) * np.exp(-t_ / tau)
        k_, n_, bate = Kick(), 0, 0
        for e in range(hop, len(x_), hop):
            b_, nova = k_.update(float(np.abs(np.fft.rfft(x_[e - hop:e] * win))[fq < 150].mean()), e > inicios[0], KT, 0.15)
            n_, bate = n_ + nova, bate + b_
        return n_, bate
    um = [rate * 2 + int(i * rate * 0.96) for i in range(20)]
    for nome, ini_, tau, baixo in (('cauda longa', um, 0.25, 0.0), ('colados', sorted(um + [a + int(rate * 0.107) for a in um]), 0.04, 0.0),
                                   ('baixo continuo', um, 0.06, 0.12)):
        n_, bate = conta(ini_, tau, baixo)
        assert n_ == len(ini_) < bate, ('um bumbo = 1 batida', nome, len(ini_), n_, bate)
    kk.hit = kk.ja = False
    assert not kk.espia(grv(hop), True, KT, 0.15)[0] and not kk.espia(1e9, False, KT, 0.15)[0], 'chiado / sem som: a espiada nao dispara'
    t2 = Tempo(fps); [t2.tap(10.0 + i * 0.5) for i in range(4)]   # 120 BPM
    t2.scale(0.5); assert abs(t2.bpm - 60) < 1e-6 and t2.manual, 'x2 / /2'
    t2.one(20.0); assert abs(t2.phase(20.0)[1]) < 1e-9, "'1' = comeco do compasso"
    t2.nudge(0.1); assert abs(t2.phase(20.1)[1]) < 1e-9, 'empurrar'
    t2.phrase_one(20.1 + 4 * 4 * 1.0 + 0.2); assert t2.p0 == 16.0, ('1 da frase no compasso mais perto', t2.p0)
    nb = t2.next_boundary(36.2, 'phrase', 8); assert abs(nb - (20.1 + 16 + 32)) < 1e-9, ('proxima frase', nb)
    c, f = clock(16.0 + 32 * 1.5, t2.p0, 8)
    assert c == {'batida': 64, 'compasso': 12, 'frase': 1} and abs(f - 0.5) < 1e-9, (c, f)
    # SECAO: 8 compassos com kick (intro), 2+ sem kick subindo (sobe), kick volta forte (drop), 2 sem kick quieto (pausa)
    sc, bar = Secao(fps), 0
    def run(bars, amp, kick, build=0.0):
        global bar
        for _ in range(bars):
            for i in range(int(fps * 2)):                       # ~2 s por compasso (120 BPM)
                sc.update(amp, kick and i % int(fps / 2) == 0, build, bar)
            bar += 1
    run(8, 0.3, True); assert sc.nome == 'intro', sc.nome
    run(4, 0.35, False, 0.8); assert sc.nome == 'sobe', sc.nome
    run(2, 0.5, True); assert sc.nome == 'drop' and sc.n['drop'] == 1, sc.nome
    run(4, 0.05, False); assert sc.nome == 'pausa', sc.nome
    s0 = Secao(fps); bar = 0
    sc_, sc = sc, s0; run(4, 0.0, False); assert s0.nome == 'pausa', ('silencio = pausa', s0.nome); sc = sc_
    sc.force('drop', bar); assert sc.nome == 'drop'
    run(1, 0.05, False); assert sc.nome == 'drop', 'forcado vale ate o fim da frase'
    # TOM: progressao I-IV-V-I em Sol maior / i-iv-v-i em Mi menor (notas puras somadas)
    def chords(roots_minor, secs=10):
        ky = Key(rate)
        t = np.arange(hop) / rate
        for i in range(int(fps * secs)):
            notes = roots_minor[(i // int(fps * 1.0)) % len(roots_minor)]
            x = sum(np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * (t + i * hop / rate)) for n in notes) * 0.1
            ky.push(x)
        return ky
    G = chords([(55, 59, 62, 67), (60, 64, 67, 72), (62, 66, 69, 74), (55, 59, 62, 67)])     # G C D G
    assert (G.tonic, G.minor) == (7, 0), (G.name(), G.conf)
    E = chords([(52, 55, 59, 64), (57, 60, 64, 69), (59, 62, 66, 71), (52, 55, 59, 64)])     # Em Am Bm Em
    assert (E.tonic, E.minor) == (4, 1), (E.name(), E.conf)
    assert key_rgb(9, 1) != key_rgb(0, 0) and key_hue(9, 1) == key_hue(0, 0), 'La menor = cor do Do maior, mais escura'
    assert abs(key_hue(7, 0) - key_hue(0, 0) - 1 / 12) < 0.02, 'Sol = vizinho do Do no circulo das quintas'
    print('ritmo self-check ok ·', round(tp.bpm, 1), 'BPM ·', G.name(), '·', E.name())
