"""Miniaturas da rodada 3: os EFEITOS REAIS (shaders/presets/atomos) sobre os dois quadros reais de ../img, pelo renderizador offline
da matriz (src/matriz.py). Nada de filtro CSS imitando. Rodar da raiz: .venv/bin/python design/prototipos-painel/rodada3/quadros.py"""
import os
import sys

import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', '..', '..', 'src'))
import dash_data  # noqa: E402
import matriz  # noqa: E402

W, H = 640, 360
M = matriz.Matriz(matriz.Ctx())


def le(n):
    a = cv2.cvtColor(cv2.resize(cv2.imread(os.path.join(AQUI, '..', 'img', n + '.jpg')), (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
    return np.dstack([a.astype(np.float32) / 255, np.ones((H, W), np.float32)])


def fx(nome, a, b=None, op=1.0, passos=60, **k):
    lay = M.render(nome, a, b, fx=k, steps=passos)
    return matriz.comp(a, lay, op, dash_data.atom_replaces(M.at[nome][0], M.at[nome][1]))


def soma(cima, baixo, op=1.0):   # modo de mistura "soma"
    o = baixo.copy()
    o[..., :3] = np.clip(baixo[..., :3] + cima[..., :3] * cima[..., 3:4] * op, 0, 1)
    return o


def tela(cima, baixo, op=1.0):
    o = baixo.copy()
    o[..., :3] = 1 - (1 - baixo[..., :3]) * (1 - cima[..., :3] * cima[..., 3:4] * op)
    return o


def grava(nome, img):
    p = cv2.cvtColor((np.clip(img[..., :3] * img[..., 3:4], 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    cv2.imwrite(os.path.join(AQUI, 'img', nome + '.jpg'), p, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return img


cam, vid = grava('cam', le('cam')), grava('vid', le('vid'))
# cena de teste: camera > limiar > neon ┐
#                video  > virar         ┴ mix > grao > saida
lim = grava('limiar', fx('Limiar', cam, corte=.44, borda=.10))
neon = grava('neon', fx('Neon', lim, forca=.80, espessura=.62, limiar=.30, cor=0))
virar = grava('virar', fx('Virar', vid, giro=.06, angulo=0, fundo=0))
mix = grava('mix', soma(neon, virar))
grao = grava('grao', fx('Grao', mix, forca=.12, tamanho=.30))
flash = grava('flash', fx('Grao', mix, forca=.63, tamanho=.41))   # a mesma etapa com o ADSR tocando (forca no nivel)
# CENA GRANDE: os efeitos, valores e movimentos das 28 pilhas da `default` do src/tuning.py (12-21). Só 5 itens seguem ligados nela hoje; as
# ligações que se perderam foram refeitas aqui pra caber todo caso difícil (fonte em 2 caminhos, mixer no mixer, marca, laço, 2 saídas).
g = {}
g['A2'] = grava('gA2', fx('Contornar', cam, limiar=.12, espessura=.10, borda=.245, fundo=.75))
g['A3'] = grava('gA3', fx('Paleta', g['A2'], forca=.9, matiz=.0, paleta=.625))
g['A4'] = grava('gA4', fx('Brilhar', g['A3'], forca=.6, limiar=.55, tamanho=.27))
g['B2'] = grava('gB2', fx('Paleta', cam, forca=1, matiz=.68, paleta=.125))
g['B3'] = grava('gB3', fx('Onda', g['B2'], forca=.445, tamanho=.595, velocidade=1))
g['B4'] = grava('gB4', fx('Desfocar', g['B3'], tamanho=.25))
g['C3'] = grava('gC3', fx('Contornar', g['B2'], limiar=.05, espessura=.05, borda=.435, fundo=.75))
g['C4'] = grava('gC4', fx('Lente', g['C3'], dobra=1, onde=.5, modo=.75))
g['M1'] = grava('gM1', tela(g['A4'], tela(g['B4'], g['C4'], .8), .9))
g['N2'] = grava('gN2', fx('Polar', g['M1'], giro=.315, sentido=.75, forca=.25))
g['D2'] = grava('gD2', fx('Niveis', vid, forca=.7))
g['D3'] = grava('gD3', fx('Onda', g['D2'], forca=.55, tamanho=.3, velocidade=1))
g['D4'] = grava('gD4', fx('Feedback', g['D3'], rastro=.8, junta=0))
g['E2'] = grava('gE2', fx('Fatias', cam, quantos=.8, giro=.5))
g['E3'] = grava('gE3', fx('Matiz', fx('Tingir', g['E2']) if 'Tingir' in M.at else g['E2'], giro=.985))
preto = np.dstack([np.zeros((H, W, 3), np.float32), np.ones((H, W), np.float32)])
g['F1'] = grava('gF1', fx('Rampa', preto, forma=.833, quantos=.12, angulo=1))
g['F2'] = grava('gF2', fx('Paleta', g['F1'], forca=1, paleta=.375, matiz=.1))
g['G2'] = grava('gG2', fx('Matiz', vid, giro=.4))
g['M2'] = grava('gM2', tela(g['N2'], tela(g['D4'], tela(g['E3'], g['G2'], .5), .5), .9))
g['P1'] = grava('gP1', fx('Vinheta', g['M2'], forca=.6))
g['P2'] = grava('gP2', fx('Grao', g['P1'], forca=.12, tamanho=.3))
g['S2'] = g['N2']
if __name__ == '__main__':
    print('ok', len(os.listdir(os.path.join(AQUI, 'img'))))
