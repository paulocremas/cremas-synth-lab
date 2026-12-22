"""Teste de gestos do clicável: aperta CADA tecla de verdade (CDP, eventos de teclado e mouse do Chrome) e confere o efeito no estado.
python gestos.py  → ~1 min. Termina com erro se algum falhar."""
import sys
import time

from cdp import abre, chrome, tecla

ok = falhou = 0


def confere(nome, cond, extra=''):
    global ok, falhou
    if cond:
        ok += 1
        print(f'  ✓ {nome}')
    else:
        falhou += 1
        print(f'  ✗ {nome}  {extra}')


def main():
    t0 = time.time()
    with chrome() as c:
        E = lambda: c.js('return T.estado()')  # noqa: E731
        J = lambda s: c.js('return ' + s)  # noqa: E731
        k = lambda x, m=0: (tecla(c, x, m), time.sleep(.03))  # noqa: E731

        def segura(x, s=.6):
            tecla(c, x, tipo=('keyDown',))
            time.sleep(s)
            tecla(c, x, tipo=('keyUp',))
            time.sleep(.05)

        def centro(sel):
            r = J(f'(() => {{ const e = document.querySelector({sel!r}); if (!e) return null; const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2, r.x, r.width]; }})()')
            return r

        abre(c, 1280, 720)
        print('andar')
        e = E()
        confere('começa em A3 › espessura', e['foco'] == {'id': 'A3', 'ci': 1}, e['foco'])
        k('ArrowDown'); confere('↓ = próximo controle', E()['foco']['ci'] == 2)
        k('ArrowUp'); confere('↑ = controle de cima', E()['foco']['ci'] == 1)
        k('ArrowRight'); confere('→ = etapa seguinte (o MIX)', E()['foco']['id'] == 'M', E()['foco'])
        k('ArrowLeft'); confere('← volta pela imagem', E()['foco']['id'] == 'A3', E()['foco'])
        for n, ids in (('1', ('A1', 'B1')), ('3', ('M',)), ('4', ('G1',)), ('5', ('S1',)), ('2', ('A2', 'A3', 'B2'))):
            k(n); confere(f'{n} pula pro nível {n}', E()['foco']['id'] in ids, E()['foco'])
        J('(T.S.foco = {id: "A3", ci: 1}, T.pinta(), 1)')

        print('valor e pegada (F7 de mentira)')
        k('='); e = E(); confere('= sobe 1 (e a pegada continua esperando)', e['k']['v'] == 63 and not e['k'].get('p'), e['k'])
        k('-'); confere('− desce 1', E()['k']['v'] == 62)
        k('+', 8); confere('Shift + = passo de 10', E()['k']['v'] == 72)
        k('-', 8); confere('Shift − = passo de 10', E()['k']['v'] == 62)
        for _ in range(3):
            k(']', 8)
        e = E(); confere('fader em 61: ainda não pegou (seta ↑)', e['f7'] == 61 and not e['k'].get('p'), (e['f7'], e['k']))
        k(']'); e = E(); confere('cruzou 62: pegou ●', e['k'].get('p') == 1 and e['k']['v'] == 62, e['k'])
        k(']'); confere('pegou: o fader manda (63)', E()['k']['v'] == 63)
        k('['); confere('[ desce o fader', E()['k']['v'] == 62)

        print('lente e quem mexe')
        k('z'); confere('Z abre a lente', E()['painel'] == 'lente')
        k('ArrowDown'); confere('na lente ↓ anda pelos controles', E()['foco']['ci'] == 2)
        k('z'); confere('Z fecha a lente', E()['painel'] is None)
        k('q'); e = E(); confere('Q abre quem mexe, no movimento do controle em foco (LFO1)', e['painel'] == 'qm' and J('T.movers(T.mesa())[T.S.qmSel].r') == 'LFO1', e)
        k('ArrowRight'); confere('→ no Q escolhe o próximo movimento', J('T.movers(T.mesa())[T.S.qmSel].r') == 'LFO2')
        k('ArrowLeft')
        k('Enter'); e = E(); confere('Enter vai até o alvo 1', e['foco'] == {'id': 'A3', 'ci': 2}, e['foco'])
        k('Enter'); e = E(); confere('Enter de novo vai até o alvo 2', e['foco'] == {'id': 'G1', 'ci': 1}, e['foco'])
        k('x'); confere('X pausa o movimento (os dois alvos)', J('T.movers(T.mesa())[T.S.qmSel].alvos.every(a => a.k.off)'))
        k('x'); confere('X de novo solta a pausa', J('!T.movers(T.mesa())[T.S.qmSel].alvos.some(a => a.k.off)'))
        n0 = J('T.movers(T.mesa()).length')
        k('Delete'); confere('Del solta o movimento', J('T.movers(T.mesa()).length') == n0 - 1)
        k('z', 2); confere('Ctrl+Z desfaz', J('T.movers(T.mesa()).length') == n0)
        k('q'); confere('Q fecha', E()['painel'] is None)

        print('botão com ADSR (J)')
        tecla(c, 'j', tipo=('keyDown',)); time.sleep(.5)
        e = E(); forca = J('T.vivo(T.ctl(T.mesa(), "G1", 0))')
        confere('J segurado: a força sobe e assenta no nível', e['bt']['on'] and .6 < e['bt']['y'] < .75 and 55 < forca < 70, (e['bt'], forca))
        tecla(c, 'j', tipo=('keyUp',)); time.sleep(.2)
        y1 = E()['bt']['y']; time.sleep(.6); y2 = E()['bt']['y']
        confere('soltou: cai', y1 < .7 and y2 < .05, (y1, y2))
        J('(T.S.foco = {id: "J", ci: 2}, T.pinta(), 1)')
        k('='); confere('knob do ADSR editável (sobe)', J('T.ctl(T.mesa(), "J", 2).v') == 16)

        print('learn')
        J('(T.S.foco = {id: "A2", ci: 0}, T.pinta(), 1)')
        k('m'); confere('M arma o learn de um tiro', (E()['learn'] or {}).get('modo') == 'tiro')
        k(']'); e = E(); confere('mexeu no aparelho: F7 → A2 força, e o learn acaba', e['f7alvo'] and e['f7alvo'].startswith('A2:0') and e['learn'] is None, e)
        k('m'); k('m'); confere('M de novo desiste', E()['learn'] is None)
        k('M', 8); confere('Shift+M abre a sessão de learn', (E()['learn'] or {}).get('modo') == 'sessao')
        k('Escape'); confere('Esc sai da sessão', E()['learn'] is None)

        print('PRÉ, GO, cenas e blackout')
        k('p'); e = E(); confere('P tocado: PRÉ, o mapa mostra a próxima (drop 1) e o ar segue em intro', e['pre'] and e['mesa'] == 'drop 1' and e['noAr'] == 'intro', e)
        confere('a SAÍDA no PRÉ mostra a do ar', J('document.querySelector(".bx.sai img").style.filter') == 'hue-rotate(0deg)')
        k(' '); e = E(); confere('Espaço = GO: drop 1 no ar, PRÉ desliga', e['noAr'] == 'drop 1' and not e['pre'] and e['proxima'] is None, e)
        k('t'); confere('T tocado não troca a cena', E()['noAr'] == 'drop 1')
        segura('t'); confere('T segurado: abertura no ar', E()['noAr'] == 'abertura')
        segura('p'); e = E(); confere('P segurado: a cena com a letra P (respiro) vai pro ar, sem PRÉ', e['noAr'] == 'respiro' and not e['pre'], e)
        k('p'); k('p'); confere('P, P: entra e sai do PRÉ', not E()['pre'])
        k('.'); confere('ponto = blackout', E()['blk'])
        k('.'); confere('ponto de novo volta', not E()['blk'])

        print('paleta, ligar, teclas')
        k('k', 2); confere('Ctrl+K abre a paleta', E()['pal'])
        c.send('Input.insertText', text='quem mexe'); time.sleep(.05)
        k('Enter'); e = E(); confere('digitar filtra e Enter executa', not e['pal'] and e['painel'] == 'qm', e)
        k('Escape'); confere('Esc fecha o painel', E()['painel'] is None)
        J('(T.S.foco = {id: "A2", ci: 0}, T.pinta(), 1)'); n0 = E()['nos']
        k('Enter'); confere('Enter abre "ligar aqui"', E()['pal'])
        c.send('Input.insertText', text='virar'); time.sleep(.05)
        k('Enter'); e = E(); confere('liga um efeito depois do foco', e['nos'] == n0 + 1 and e['foco']['id'] == 'A4', e)
        k('?'); confere('? mostra as teclas', E()['aj'])
        confere('nenhuma tecla com dois donos', 'tecla com dois donos' not in ' '.join(J('T.confere()')))
        k('Escape'); confere('Esc fecha a lista', not E()['aj'])
        J('(T.S.foco = {id: "A3", ci: 2}, T.pinta(), 1)')
        k('Delete'); confere('Del fora do Q solta quem mexe no controle', E()['k']['q'] == 'mao')
        k('z', 2); confere('Ctrl+Z traz de volta', E()['k']['q'] == 'alt')

        print('mouse')
        x, y, *_ = centro('[data-id="B2"] h3'); c.click(x, y); time.sleep(.05)
        confere('clique na caixa = foco', E()['foco']['id'] == 'B2')
        x, y, bx, bw = centro('[data-k="A2:1"] .bar'); c.drag([(bx + 2, y), (bx + bw * .8, y)]); time.sleep(.05)
        v = J('T.ctl(T.mesa(), "A2", 1).v'); confere('arrastar a barra muda o valor', 75 <= v <= 85, v)
        x, y, *_ = centro('[data-k="A2:2"] .pl .tg'); c.click(x, y); time.sleep(.05)
        confere('clique no plugue abre quem mexe nele (KICK)', E()['painel'] == 'qm' and J('T.movers(T.mesa())[T.S.qmSel].r') == 'KICK')
        x, y, *_ = centro('.tk [data-a="qm"]'); c.click(x, y); time.sleep(.05)
        confere('clique na linha de teclas = a tecla (Q fecha)', E()['painel'] is None)
        x, y, *_ = centro('#f7'); c.click(x - 60, y); time.sleep(.05)
        confere('o fader de mentira na tela', E()['f7'] < 30, E()['f7'])
        x, y, *_ = centro('[data-niv="5"]'); c.click(x, y); time.sleep(.05)
        confere('clique na zona pula o nível', E()['foco']['id'] == 'S1')

        print('cena grande e lotada: o que não cabe dobra e avisa')
        J('(T.A.tipo("grande"), 1)')
        e = E(); confere('grande em 1280×720: uma faixa dobrada, com aviso', any('dobrada' in a for a in e['avisos']), e['avisos'])
        confere('a faixa F é a dobrada (tira embaixo)', J('T.L().tiras.some(t => t.lado == "baixo" && t.faixas.includes("F"))'))
        for _ in range(12):
            if E()['foco']['id'].startswith('F'):
                break
            k('ArrowDown')
        e = E(); confere('↓ ↓ … chega na tira e abre a faixa F', e['foco']['id'].startswith('F') and J('!!T.L().caixas.F2'), e['foco'])
        confere('a F saiu da tira (se outra não cabe, é ela que dobra)', J('!T.L().tiras.some(t => t.faixas.includes("F"))'))
        J('(T.S.foco = {id: "B3", ci: 1}, T.pinta(), 1)')
        x, y, *_ = centro('[data-tira="baixo"]'); c.click(x, y); time.sleep(.05)
        confere('clique na tira também abre a faixa', E()['foco']['id'].startswith('F') and J('!!T.L().caixas.F2'), E()['foco'])
        J('(T.A.tipo("lotada"), T.S.foco = {id: "B3", ci: 2}, T.pinta(), 1)')
        k('ArrowRight'); e = E(); confere('→ entra na caixa "+N dobradas" (B4)', e['foco']['id'] == 'B4', e['foco'])
        confere('e ela abre: B4 à vista', J('!!T.L().caixas.B4'))
        confere('conferidor limpo depois de tudo', J('T.confere()') == [], J('T.confere()'))
        # todas as vistas (3 mesas × sem painel/lente/Q × cada etapa em foco): fio de origens diferentes não cruza nem deita em outro.
        # TRAVA: 1280×720 tinha 5 (a lotada com a lente, mapa de ~280 px); não afrouxar sem dizer por quê.
        varre = '''const r = []; for (const t of ['pequena', 'grande', 'lotada']){ T.A.tipo(t); for (const pn of [null, 'lente', 'qm'])
          for (const id of Object.keys(T.mesa().nos)){ T.S.foco = {id, ci: 0}; T.S.painel = pn; T.pinta(); const L = T.L();
            if (!L) r.push(t + ' ' + pn + ' ' + id + ': não montou'); else if (LY.cruzes(L.fios).length) r.push(t + ' ' + pn + ' ' + id); } }
          T.S.painel = null; T.A.tipo('pequena'); return r'''
        r = c.js(varre); confere('1280×720: as 198 vistas montam e no máximo 5 têm fio cruzando fio', len(r) <= 5 and not any('montou' in x for x in r), r)
        abre(c, 1920, 1080)
        r = c.js(varre); confere('1920×1080: nenhuma das 198 vistas tem fio cruzando fio', r == [], r)
    print(f'\n{ok} ok, {falhou} falharam · {time.time() - t0:.0f} s')
    return falhou


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
