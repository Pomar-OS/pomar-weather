"""Tempo do Pomar OS: os dados, sem interface.

- Provedor: open-meteo.com (o mesmo do widget Clima da Central de Notificações): sem chave, sem conta e só para
  as cidades que o usuário escolhe (nada de localização automática).
- Cidades salvas: ~/.local/share/pomar/tempo/cidades.json ({nome, regiao, pais, lat, lon}). Sem arquivo, começa
  com a cidade do widget Clima, se houver.
- Cache das respostas: ~/.cache/pomar/tempo/<lat>_<lon>.json ({quando, dados}); sem rede, mostra o último dado
  com "Atualizado há X". Validade de 15 min.
- `interpretar(json)`: a resposta do open-meteo → atual, 24 horas, 10 dias e os cartões (UV, vento, umidade,
  sensação, visibilidade, pressão, nascer/pôr do sol, precipitação). °C, km/h, pt-BR.

Ambiente: POMAR_TEMPO_DADOS e POMAR_TEMPO_CACHE (pastas), MACBOOK_NOTIF_CONFIG (config da Central).
"""
import json
import os
import time
from datetime import datetime, timedelta
from urllib.parse import quote

__version__ = '1.0'
VALIDADE = 900
DIAS_SEMANA = ['seg.', 'ter.', 'qua.', 'qui.', 'sex.', 'sáb.', 'dom.']

# código WMO → (descrição, ícone, céu): céu escolhe o degradê do fundo
CODIGOS = [((0,), 'Céu limpo', 'sol', 'limpo'), ((1,), 'Predomínio de sol', 'sol_nuvem', 'limpo'),
           ((2,), 'Parcialmente nublado', 'sol_nuvem', 'parcial'), ((3,), 'Nublado', 'nuvem', 'nublado'),
           ((45, 48), 'Neblina', 'neblina', 'neblina'), ((51, 53, 55), 'Garoa', 'garoa', 'chuva'),
           ((56, 57), 'Garoa congelante', 'garoa', 'chuva'), ((61, 63), 'Chuva', 'chuva', 'chuva'),
           ((65,), 'Chuva forte', 'chuva', 'chuva'), ((66, 67), 'Chuva congelante', 'chuva', 'chuva'),
           ((71, 73, 75, 77), 'Neve', 'neve', 'neve'), ((80, 81), 'Pancadas de chuva', 'chuva', 'chuva'),
           ((82,), 'Pancadas fortes', 'chuva', 'chuva'), ((85, 86), 'Pancadas de neve', 'neve', 'neve'),
           ((95,), 'Trovoada', 'raio', 'tempestade'), ((96, 99), 'Trovoada com granizo', 'raio', 'tempestade')]
RUMOS = ['N', 'NNE', 'NE', 'ENE', 'L', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO']


def _pasta(env, padrao):
    d = os.environ.get(env)
    if not d:
        base = os.environ.get(padrao[0]) or os.path.expanduser(padrao[1])
        d = os.path.join(base, 'pomar', 'tempo')
    os.makedirs(d, exist_ok=True)
    return d


def dir_dados():
    return _pasta('POMAR_TEMPO_DADOS', ('XDG_DATA_HOME', '~/.local/share'))


def dir_cache():
    return _pasta('POMAR_TEMPO_CACHE', ('XDG_CACHE_HOME', '~/.cache'))


def _gravar(c, dados):
    with open(c + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False)
    os.replace(c + '.tmp', c)


def descrever(codigo, dia=True):
    for cods, txt, ic, ceu in CODIGOS:
        if codigo in cods:
            if not dia and ic in ('sol', 'sol_nuvem'):
                ic = 'lua' if ic == 'sol' else 'lua_nuvem'
            return txt, ic, ceu
    return '—', 'nuvem', 'nublado'


# ---------------------------------------------------------------- cidades
def ler_cidades():
    try:
        with open(os.path.join(dir_dados(), 'cidades.json'), encoding='utf-8') as f:
            c = json.load(f)
        if isinstance(c, list):
            return [x for x in c if isinstance(x, dict) and 'lat' in x and 'lon' in x]
    except (OSError, ValueError):
        pass
    base = os.environ.get('MACBOOK_NOTIF_CONFIG') or os.path.expanduser('~/.config/macbook-notificacoes')
    try:
        with open(os.path.join(base, 'config.json'), encoding='utf-8') as f:
            loc = json.load(f).get('clima_local')
        if isinstance(loc, dict) and 'lat' in loc:
            return [{'nome': loc.get('nome', ''), 'regiao': '', 'pais': '', 'lat': loc['lat'], 'lon': loc['lon']}]
    except (OSError, ValueError, AttributeError):
        pass
    return []


def gravar_cidades(lista):
    _gravar(os.path.join(dir_dados(), 'cidades.json'),
            [{k: c.get(k) for k in ('nome', 'regiao', 'pais', 'lat', 'lon')} for c in lista])


def chave(c):
    return f"{float(c['lat']):.3f}_{float(c['lon']):.3f}"


# ---------------------------------------------------------------- provedor
def url_busca(texto):
    return ('https://geocoding-api.open-meteo.com/v1/search?count=8&language=pt&format=json&name='
            + quote(texto.strip()))


def ler_busca(dados):
    try:
        r = json.loads(dados).get('results') or []
    except (ValueError, AttributeError, TypeError):
        return []
    out = []
    for x in r:
        try:
            out.append({'nome': x['name'], 'regiao': x.get('admin1') or '', 'pais': x.get('country') or '',
                        'lat': float(x['latitude']), 'lon': float(x['longitude'])})
        except (KeyError, TypeError, ValueError):
            continue
    return out


def url_previsao(lat, lon):
    return ('https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f' % (lat, lon) +
            '&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,'
            'pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m,visibility,dew_point_2m,uv_index'
            '&hourly=temperature_2m,weather_code,is_day,precipitation_probability,precipitation'
            '&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,uv_index_max,'
            'precipitation_sum,precipitation_probability_max'
            '&timezone=auto&past_days=1&forecast_days=10&wind_speed_unit=kmh&temperature_unit=celsius')


def _h(s):
    return datetime.strptime(s[:16], '%Y-%m-%dT%H:%M')


def _num(v, padrao=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return padrao


def nivel_uv(uv):
    if uv is None:
        return '—'
    return 'Baixo' if uv < 3 else 'Moderado' if uv < 6 else 'Alto' if uv < 8 else 'Muito alto' if uv < 11 \
        else 'Extremo'


def rumo(graus):
    if graus is None:
        return '—'
    return RUMOS[int((graus % 360) / 22.5 + 0.5) % 16]


def hora_local(dados, utc=None):
    """Hora de agora no fuso da cidade (ingênua), pelo utc_offset_seconds da resposta."""
    from datetime import timezone
    try:
        j = dados if isinstance(dados, dict) else json.loads(dados)
        off = int(j.get('utc_offset_seconds', 0))
    except (ValueError, TypeError, AttributeError):
        off = 0
    utc = utc or datetime.now(timezone.utc)
    return (utc + timedelta(seconds=off)).replace(tzinfo=None)


def interpretar(dados, agora=None):
    """JSON (bytes/str/dict) do open-meteo → dict pronto para a tela, ou None se não der para ler.
    `agora` (hora local da cidade): com dados antigos do cache, as 24 horas começam na hora de agora."""
    try:
        j = dados if isinstance(dados, dict) else json.loads(dados)
        c, h, d = j['current'], j['hourly'], j['daily']
        t_dados = _h(c['time'])
        agora = max(t_dados, agora) if agora else t_dados
        dia = bool(c.get('is_day', 1))
        cod = int(c['weather_code'])
        txt, ic, ceu = descrever(cod, dia)
        r = {'agora': agora, 'fuso': j.get('timezone', ''), 'deslocamento': int(j.get('utc_offset_seconds', 0)),
             'temp': round(_num(c['temperature_2m'])), 'descricao': txt, 'icone': ic, 'ceu': ceu, 'dia': dia,
             'codigo': cod, 'sensacao': round(_num(c.get('apparent_temperature'), _num(c['temperature_2m']))),
             'umidade': _num(c.get('relative_humidity_2m')), 'orvalho': _num(c.get('dew_point_2m')),
             'pressao': _num(c.get('pressure_msl')), 'vento': _num(c.get('wind_speed_10m')),
             'rajadas': _num(c.get('wind_gusts_10m')), 'direcao': _num(c.get('wind_direction_10m')),
             'visibilidade': _num(c.get('visibility')), 'uv': _num(c.get('uv_index')),
             'precip_agora': _num(c.get('precipitation'), 0.0)}
        # 10 dias
        dias = []
        for i, t in enumerate(d['time']):
            dd = datetime.strptime(t, '%Y-%m-%d').date()
            if dd < agora.date():          # past_days=1 traz ontem (só para a chuva das últimas 24 h)
                continue
            dtxt, dic, _ceu = descrever(int(d['weather_code'][i]), True)
            dias.append({'data': dd, 'nome': 'Hoje' if dd == agora.date() else DIAS_SEMANA[dd.weekday()],
                         'icone': dic, 'descricao': dtxt, 'max': round(_num(d['temperature_2m_max'][i], 0)),
                         'min': round(_num(d['temperature_2m_min'][i], 0)),
                         'chuva_prob': _num((d.get('precipitation_probability_max') or [None] * 99)[i]),
                         'chuva': _num((d.get('precipitation_sum') or [None] * 99)[i], 0.0),
                         'nascer': _h(d['sunrise'][i]) if d.get('sunrise') else None,
                         'por': _h(d['sunset'][i]) if d.get('sunset') else None,
                         'uv_max': _num((d.get('uv_index_max') or [None] * 99)[i])})
        r['dias'] = dias[:10]
        hoje = dias[0] if dias else {}
        r['max'], r['min'] = hoje.get('max'), hoje.get('min')
        r['nascer'], r['por'] = hoje.get('nascer'), hoje.get('por')
        if r['uv'] is None:
            r['uv'] = hoje.get('uv_max')
        # 24 horas a partir da hora cheia atual, com "Agora" e o nascer/pôr do sol no meio
        horas = []
        base = agora.replace(minute=0, second=0, microsecond=0)
        for i, t in enumerate(h['time']):
            ht = _h(t)
            if ht < base or len([x for x in horas if x['tipo'] == 'hora']) >= 24:
                continue
            htxt, hic, _c = descrever(int(h['weather_code'][i]), bool(h.get('is_day', [1] * 999)[i]))
            horas.append({'tipo': 'hora', 'hora': ht, 'rotulo': 'Agora' if ht == base else f'{ht.hour:02d}',
                          'icone': hic, 'temp': round(_num(h['temperature_2m'][i], 0)),
                          'prob': _num((h.get('precipitation_probability') or [None] * 999)[i])})
        if horas:
            fim = horas[-1]['hora'] + timedelta(hours=1)
            for dd in dias[:2]:
                for k, rot, ic in (('nascer', 'Nascer do sol', 'nascer'), ('por', 'Pôr do sol', 'por')):
                    t = dd.get(k)
                    if t and base < t < fim:
                        horas.append({'tipo': k, 'hora': t, 'rotulo': f'{t.hour:02d}:{t.minute:02d}', 'icone': ic,
                                      'temp': None, 'texto': rot, 'prob': None})
            horas.sort(key=lambda x: x['hora'])
        r['horas'] = horas
        # chuva: o que caiu nas últimas 24 h e o previsto para as próximas 24 h
        ant = prox = 0.0
        for i, t in enumerate(h['time']):
            ht = _h(t)
            v = _num((h.get('precipitation') or [0] * 999)[i], 0.0)
            if agora - timedelta(hours=24) < ht <= agora:
                ant += v
            elif agora < ht <= agora + timedelta(hours=24):
                prox += v
        r['chuva_24h'], r['chuva_prox_24h'] = round(ant, 1), round(prox, 1)
        r['faixa'] = (min((x['min'] for x in r['dias']), default=0), max((x['max'] for x in r['dias']), default=0))
        return r
    except (ValueError, KeyError, IndexError, TypeError):
        return None


# ---------------------------------------------------------------- cache
def ler_cache(c):
    try:
        with open(os.path.join(dir_cache(), chave(c) + '.json'), encoding='utf-8') as f:
            x = json.load(f)
        return x.get('quando', 0), x.get('dados')
    except (OSError, ValueError, AttributeError):
        return 0, None


def gravar_cache(c, dados, quando=None):
    if isinstance(dados, (bytes, bytearray)):
        dados = json.loads(dados)
    _gravar(os.path.join(dir_cache(), chave(c) + '.json'), {'quando': quando or time.time(), 'dados': dados})


def vencido(quando, agora=None):
    return (agora or time.time()) - quando > VALIDADE


def texto_atualizado(quando, agora=None):
    if not quando:
        return 'Sem dados'
    s = max(0, int((agora or time.time()) - quando))
    if s < 90:
        return 'Atualizado agora'
    if s < 3600:
        return f'Atualizado há {s // 60} min'
    if s < 86400:
        h = s // 3600
        return f'Atualizado há {h} hora' + ('s' if h > 1 else '')
    d = s // 86400
    return f'Atualizado há {d} dia' + ('s' if d > 1 else '')


# ---------------------------------------------------------------- textos dos cartões
def fmt(v, casas=0):
    if v is None:
        return '—'
    s = f'{v:.{casas}f}'
    return s.replace('.', ',')


def cartoes(r):
    """[(chave, título, valor grande, texto embaixo)] na ordem do app Tempo do Mac."""
    if not r:
        return []
    vis = r.get('visibilidade')
    vis_km = None if vis is None else vis / 1000
    sens = r['sensacao']
    t = r['temp']
    sens_txt = 'Parecida com a temperatura real.' if abs(sens - t) <= 1 else \
        ('O vento deixa a sensação mais fria.' if sens < t else 'A umidade deixa a sensação mais quente.')
    um = r.get('umidade')
    orv = r.get('orvalho')
    nascer, por = r.get('nascer'), r.get('por')
    sol_val = '—'
    sol_txt = ''
    if nascer and por:
        if r['agora'] < nascer:
            sol_val, sol_txt = f'{nascer:%H:%M}', f'Pôr do sol: {por:%H:%M}'
        elif r['agora'] < por:
            sol_val, sol_txt = f'{por:%H:%M}', f'Nascer do sol: {nascer:%H:%M}'
        else:
            am = r['dias'][1]['nascer'] if len(r['dias']) > 1 and r['dias'][1].get('nascer') else nascer
            sol_val, sol_txt = f'{am:%H:%M}', f'Pôr do sol: {por:%H:%M}'
    sol_tit = 'Nascer do sol' if not (nascer and por) or not (nascer <= r['agora'] < por) else 'Pôr do sol'
    pr = r.get('pressao')
    return [
        ('uv', 'Índice UV', fmt(r.get('uv')), nivel_uv(r.get('uv'))),
        ('sol', sol_tit, sol_val, sol_txt),
        ('vento', 'Vento', f"{fmt(r.get('vento'))} km/h",
         f"Rajadas de {fmt(r.get('rajadas'))} km/h · {rumo(r.get('direcao'))}"),
        ('chuva', 'Precipitação', f"{fmt(r.get('chuva_24h'), 1)} mm",
         'nas últimas 24 h. ' + (f"Previsão de {fmt(r.get('chuva_prox_24h'), 1)} mm nas próximas 24 h."
                                 if r.get('chuva_prox_24h') else 'Sem chuva prevista para as próximas 24 h.')),
        ('sensacao', 'Sensação', f'{sens}°', sens_txt),
        ('umidade', 'Umidade', f'{fmt(um)}%', f'O ponto de orvalho está em {fmt(orv)}° agora.'),
        ('visibilidade', 'Visibilidade', f'{fmt(vis_km, 0 if (vis_km or 0) >= 10 else 1)} km',
         'Visibilidade perfeita.' if (vis_km or 0) >= 20 else 'Boa visibilidade.' if (vis_km or 0) >= 10
         else 'Visibilidade reduzida.'),
        ('pressao', 'Pressão', f'{fmt(pr)} hPa', 'Pressão alta.' if (pr or 1013) > 1020 else
         'Pressão baixa.' if (pr or 1013) < 1005 else 'Pressão normal.'),
    ]
