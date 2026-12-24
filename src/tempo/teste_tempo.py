#!/usr/bin/env python3
"""Testes do Tempo, sem tela (offscreen) e SEM rede: respostas gravadas do open-meteo em amostras/.
Uso: python3 teste_tempo.py [caminho/do/tempo]     SO=trecho filtra os casos."""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta, timezone
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['MACBOOK_APARENCIA'] = 'escuro'
os.environ['POMAR_TEMPO_SEM_ANIMACAO'] = '1'
BASE = Path(tempfile.mkdtemp(prefix='teste-tempo-'))
os.environ['HOME'] = str(BASE)
os.environ['XDG_CONFIG_HOME'] = str(BASE / 'config')
os.environ['XDG_DATA_HOME'] = str(BASE / 'dados')
os.environ['XDG_CACHE_HOME'] = str(BASE / 'cache')
os.environ['POMAR_TEMPO_DADOS'] = str(BASE / 'tempo')
os.environ['POMAR_TEMPO_CACHE'] = str(BASE / 'cache-tempo')
os.environ['MACBOOK_NOTIF_CONFIG'] = str(BASE / 'notif')
AQUI = Path(__file__).resolve().parent
APP = Path(sys.argv[1] if len(sys.argv) > 1 else AQUI / 'tempo.py')
AMOSTRAS = next(p for p in (AQUI / 'amostras', Path('/usr/local/share/pomar/tempo/amostras')) if p.is_dir())
for p in (str(AQUI), '/usr/local/share/pomar/tempo'):
    if os.path.isfile(os.path.join(p, 'tempo_dados.py')):
        sys.path.insert(0, p)
        break
import tempo_dados as T     # noqa: E402

SP = (AMOSTRAS / 'sao_paulo.json').read_bytes()
RK = (AMOSTRAS / 'reykjavik.json').read_bytes()
BUSCA = (AMOSTRAS / 'busca_lisboa.json').read_bytes()
CID_SP = {'nome': 'São Paulo', 'regiao': 'São Paulo', 'pais': 'Brasil', 'lat': -23.5475, 'lon': -46.6361}
CID_RK = {'nome': 'Reykjavík', 'regiao': '', 'pais': 'Islândia', 'lat': 64.1355, 'lon': -21.8954}
casos = []


def caso(f):
    casos.append(f)
    return f


def igual(a, b, msg=''):
    assert a == b, f'{msg} esperado {b!r}, veio {a!r}'


class RedeFalsa:
    """Responde pela URL; nunca toca a rede. `offline` = tudo falha."""

    def __init__(self, offline=False):
        self.offline = offline
        self.pedidos = []

    def get(self, url, pronto):
        self.pedidos.append(url)
        if self.offline:
            return pronto(None)
        if 'geocoding' in url:
            return pronto(BUSCA)
        if 'latitude=64.' in url:
            return pronto(RK)
        if 'latitude=-23.' in url:
            return pronto(SP)
        pronto(None)


def limpar():
    for d in ('tempo', 'cache-tempo', 'notif'):
        shutil.rmtree(BASE / d, ignore_errors=True)


_app = None


def janela():
    global _app
    from PyQt5.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    loader = SourceFileLoader('tempo_app', str(APP))
    m = module_from_spec(spec_from_loader('tempo_app', loader))
    loader.exec_module(m)
    return _app, m


@caso
def interpreta_resposta_gravada():
    r = T.interpretar(SP)
    assert r and isinstance(r['temp'], int)
    igual(len(r['dias']), 10)
    igual(r['dias'][0]['nome'], 'Hoje')
    assert r['dias'][0]['data'] == r['agora'].date(), 'ontem (past_days) fica de fora'
    horas = [h for h in r['horas'] if h['tipo'] == 'hora']
    igual(len(horas), 24)
    igual(horas[0]['rotulo'], 'Agora')
    assert all(a['hora'] <= b['hora'] for a, b in zip(r['horas'], r['horas'][1:]))
    igual(r['max'], r['dias'][0]['max'])
    lo, hi = r['faixa']
    assert lo <= min(d['min'] for d in r['dias']) and hi >= max(d['max'] for d in r['dias'])
    cs = T.cartoes(r)
    igual([c[0] for c in cs], ['uv', 'sol', 'vento', 'chuva', 'sensacao', 'umidade', 'visibilidade', 'pressao'])
    assert cs[2][2].endswith('km/h') and cs[7][2].endswith('hPa') and cs[5][2].endswith('%')
    k = T.interpretar(RK)
    assert k['temp'] < r['temp'], 'Reykjavík mais fria que São Paulo em dezembro'
    assert any(h['tipo'] in ('nascer', 'por') for h in k['horas']), 'nascer/pôr do sol entram nas 24 horas'
    igual(T.interpretar(b'{"erro": true}'), None)
    igual(T.interpretar(b'lixo'), None)


@caso
def resposta_sintetica_e_textos():
    base = json.loads(SP)
    base['current'].update(time='2026-07-01T03:00', is_day=0, weather_code=0, temperature_2m=12.6,
                           apparent_temperature=9.4, uv_index=None, visibility=8000, pressure_msl=1024,
                           wind_direction_10m=200)
    r = T.interpretar(base, datetime(2026, 7, 1, 3, 30))
    igual((r['icone'], r['ceu'], r['dia'], r['temp']), ('lua', 'limpo', False, 13))
    cs = dict((c[0], c) for c in T.cartoes(r))
    igual(cs['sensacao'][3], 'O vento deixa a sensação mais fria.')
    igual(cs['visibilidade'][2], '8,0 km')
    igual(cs['pressao'][3], 'Pressão alta.')
    igual(T.rumo(200), 'SSO')
    igual(T.rumo(0), 'N')
    igual(T.rumo(350), 'N')
    igual(T.nivel_uv(7.2), 'Alto')
    igual(T.descrever(95)[0], 'Trovoada')
    igual(T.descrever(2, dia=False)[1], 'lua_nuvem')
    igual(T.texto_atualizado(1000, 1030), 'Atualizado agora')
    igual(T.texto_atualizado(1000, 1000 + 7 * 60), 'Atualizado há 7 min')
    igual(T.texto_atualizado(1000, 1000 + 3 * 3600), 'Atualizado há 3 horas')
    igual(T.texto_atualizado(1000, 1000 + 3600), 'Atualizado há 1 hora')
    igual(T.texto_atualizado(1000, 1000 + 2 * 86400), 'Atualizado há 2 dias')
    igual(T.texto_atualizado(0), 'Sem dados')
    igual(T.fmt(3.14159, 1), '3,1')


@caso
def dados_antigos_comecam_na_hora_de_agora():
    j = json.loads(SP)
    t = datetime.strptime(j['current']['time'], '%Y-%m-%dT%H:%M')
    r = T.interpretar(SP, t + timedelta(hours=5, minutes=20))
    igual(r['horas'][0]['hora'], (t + timedelta(hours=5, minutes=20)).replace(minute=0))
    utc = datetime(2026, 12, 24, 15, 0, tzinfo=timezone.utc)
    igual(T.hora_local(SP, utc), datetime(2026, 12, 24, 12, 0), 'UTC−3')


@caso
def busca_e_cidades_salvas():
    limpar()
    rs = T.ler_busca(BUSCA)
    igual(rs[0]['nome'], 'Lisboa')
    igual(rs[0]['pais'], 'Portugal')
    igual(T.ler_busca(b'{}'), [])
    assert 'name=S%C3%A3o%20Paulo' in T.url_busca('São Paulo')
    u = T.url_previsao(-23.5, -46.6)
    for p in ('current=', 'hourly=', 'daily=', 'forecast_days=10', 'wind_speed_unit=kmh', 'timezone=auto'):
        assert p in u, p
    assert 'apikey' not in u.lower()
    igual(T.ler_cidades(), [])
    (BASE / 'notif').mkdir()
    (BASE / 'notif' / 'config.json').write_text(json.dumps({'clima_local': {'nome': 'Curitiba', 'lat': -25.4,
                                                                            'lon': -49.3}}))
    igual([c['nome'] for c in T.ler_cidades()], ['Curitiba'], 'começa com a cidade do widget Clima')
    T.gravar_cidades([CID_SP, CID_RK])
    igual([c['nome'] for c in T.ler_cidades()], ['São Paulo', 'Reykjavík'])


@caso
def cache_e_offline():
    limpar()
    app, M = janela()
    rel = [1_000_000.0]
    rede = RedeFalsa()
    pv = M.Previsoes(rede, relogio=lambda: rel[0])
    assert pv.atualizar(CID_SP)
    igual(len(rede.pedidos), 1)
    assert pv.resultado(CID_SP)
    igual(T.ler_cache(CID_SP)[0], 1_000_000.0, 'grava o cache')
    assert not pv.atualizar(CID_SP), 'dentro da validade não pede de novo'
    rel[0] += T.VALIDADE + 1
    assert pv.atualizar(CID_SP)
    igual(len(rede.pedidos), 2)
    # sem rede: guarda o último dado e marca a falha
    rede.offline = True
    pv2 = M.Previsoes(rede, relogio=lambda: rel[0] + 10 * T.VALIDADE)
    assert pv2.resultado(CID_SP), 'lê do cache em disco'
    pv2.atualizar(CID_SP)
    assert T.chave(CID_SP) in pv2.falhou
    assert pv2.resultado(CID_SP), 'continua com o dado antigo'
    pv2.atualizar(CID_RK)
    igual(pv2.resultado(CID_RK), None)


@caso
def janela_cidades_painel_e_busca():
    limpar()
    T.gravar_cidades([CID_SP])
    app, M = janela()
    rede = RedeFalsa()
    j = M.Tempo(rede)
    j.resize(1100, 800)
    j.show()
    app.processEvents()
    assert j.painel.res(), 'São Paulo carregou'
    assert any('latitude=-23.' in u for u in rede.pedidos)
    # geometria: horas, dias e cartões sem se cruzar
    h, d = j.painel.ret_horas(), j.painel.ret_dias()
    assert h.bottom() < d.top()
    cs = [q for q, _c in j.painel.rets_cartoes()]
    igual(len(cs), 8)
    assert d.bottom() < cs[0].top()
    for a in range(len(cs)):
        for b in range(a + 1, len(cs)):
            assert cs[a].intersected(cs[b]).isEmpty(), (a, b)
    assert j.painel.minimumHeight() > cs[-1].bottom()
    # rolagem das 24 horas
    m = j.painel.max_desl_horas()
    assert m > 0
    from PyQt5.QtCore import QPoint, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    pt = j.painel.ret_seta_horas('dir').center()
    j.painel.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, pt, Qt.LeftButton, Qt.LeftButton,
                                         Qt.NoModifier))
    assert j.painel.desl_horas > 0
    j.grab()
    # busca e adicionar
    j.busca.setText('Lisboa')
    j.buscar()
    assert j.resultados.count() >= 2 and j.pilha_lat.currentIndex() == 1
    lis = j.resultados.item(0).data(Qt.UserRole)
    igual(lis['nome'], 'Lisboa')
    j.adicionar(CID_RK)
    igual(j.atual, 1)
    igual([c['nome'] for c in T.ler_cidades()], ['São Paulo', 'Reykjavík'])
    j.adicionar(CID_RK)
    igual(len(j.cidades), 2, 'sem repetir')
    j.mover(1, 0)
    igual(T.ler_cidades()[0]['nome'], 'Reykjavík')
    j.grab()
    j.remover(0)
    igual([c['nome'] for c in T.ler_cidades()], ['São Paulo'])
    j.close()


@caso
def janela_sem_rede_mostra_dado_antigo():
    limpar()
    T.gravar_cidades([CID_SP])
    T.gravar_cache(CID_SP, SP, time.time() - 3 * 3600)
    app, M = janela()
    rede = RedeFalsa(offline=True)
    j = M.Tempo(rede)
    j.show()
    app.processEvents()
    assert j.painel.res(), 'mostra o cache'
    assert T.chave(CID_SP) in j.prev.falhou
    igual(T.texto_atualizado(j.prev.quando(CID_SP)), 'Atualizado há 3 horas')
    j.grab()
    j.buscar('Lisboa')
    igual(j.resultados.item(0).text(), 'Sem conexão para buscar.')
    j.close()


@caso
def aparencia_e_ceus():
    app, M = janela()
    limpar()
    os.environ['MACBOOK_APARENCIA'] = 'claro'
    j = M.Tempo(RedeFalsa())
    assert not j.escuro and j.lista.cores.lateral.lightness() > 200
    j.grab()
    j.close()
    os.environ['MACBOOK_APARENCIA'] = 'escuro'
    j = M.Tempo(RedeFalsa())
    assert j.escuro
    j.close()
    for ceu in M.CEUS:
        a, b = M.cores_ceu(ceu, True)
        n, _ = M.cores_ceu(ceu, False)
        assert n.lightness() < a.lightness(), f'noite mais escura ({ceu})'
    from PyQt5.QtGui import QImage, QPainter
    from PyQt5.QtCore import QRectF
    img = QImage(64, 64, QImage.Format_ARGB32)
    for nome in ('sol', 'lua', 'sol_nuvem', 'lua_nuvem', 'nuvem', 'chuva', 'garoa', 'neve', 'raio', 'neblina',
                 'nascer', 'por'):
        img.fill(0)
        p = QPainter(img)
        M.icone(p, nome, QRectF(4, 4, 56, 56))
        p.end()
        assert any(img.pixelColor(x, y).alpha() for x in range(0, 64, 4) for y in range(0, 64, 4)), nome


def main():
    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    tempo: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA tempo: {c.__name__.replace("_", " ")}\n        → {e}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Tempo: {ok}/{len(sel)} OK')
    shutil.rmtree(BASE, ignore_errors=True)
    return 0 if ok == len(sel) else 1


if __name__ == '__main__':
    sys.exit(main())
