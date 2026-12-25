#!/usr/bin/env python3
"""Tempo: o app Tempo do macOS para o Pomar OS (PyQt5).

- Lateral com as cidades salvas (temperatura, condição, máx./mín. e a hora de lá), cada uma com o céu dela;
  a busca em cima acha cidades pelo nome (open-meteo, em português) e Enter adiciona.
- Painel com o céu do momento (degradê por condição e dia/noite, nuvens, chuva, neve ou estrelas com animação
  leve: só a faixa de cima, a 12 quadros/s, e só com a janela em foco), a temperatura grande, as próximas 24 horas
  (com nascer e pôr do sol), a previsão de 10 dias com as barras de mínima e máxima e os cartões: Índice UV,
  Nascer/Pôr do sol, Vento, Precipitação, Sensação, Umidade, Visibilidade e Pressão.
- Sem chave, sem conta e sem localização automática: só as cidades escolhidas. As respostas ficam em cache
  (15 min); sem rede, mostra o último dado e diz "Atualizado há X". °C, km/h, pt-BR.
Os dados ficam em tempo_dados.py. Claro/escuro (a lateral) seguem ~/.config/macbook-aparencia.
"""
import math
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
for _p in (AQUI, '/usr/local/share/pomar/tempo', os.path.join(AQUI, '..', 'comum')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import tempo_dados as T               # noqa: E402

try:
    import macmenu
except ImportError:
    macmenu = None

from PyQt5.QtCore import QEvent, QFileSystemWatcher, QObject, QPointF, QRect, QRectF, QTimer, QUrl, Qt, pyqtSignal  # noqa
from PyQt5.QtGui import (QColor, QFont, QFontMetricsF, QIcon, QKeySequence, QLinearGradient, QPainter,  # noqa: E402
                         QPainterPath, QPalette, QPen, QPolygonF, QRadialGradient)
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest   # noqa: E402
from PyQt5.QtWidgets import (QAction, QApplication, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,  # noqa
                             QMainWindow, QMenu, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

__version__ = '1.0.0'
NOME = 'Tempo'
CFG_DIR = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
APARENCIA = os.path.join(CFG_DIR, 'macbook-aparencia')
BRANCO = QColor(255, 255, 255)

CEUS = {   # (topo, base) de dia e de noite
    'limpo': (('#2a7fd4', '#79b8ec'), ('#0a1430', '#28385f')),
    'parcial': (('#4b86c3', '#93b9dd'), ('#111b36', '#36435f')),
    'nublado': (('#6b7d91', '#a6b3c1'), ('#232933', '#474f5c')),
    'chuva': (('#4a5869', '#7f8b99'), ('#1b2129', '#3a424e')),
    'tempestade': (('#2e343f', '#59616e'), ('#13161c', '#323842')),
    'neve': (('#8ba1b9', '#cbd5df'), ('#283145', '#545f78')),
    'neblina': (('#8c96a0', '#c1c7cd'), ('#32373e', '#5a6067')),
}


# ---------------------------------------------------------------- aparência
def tema_escuro():
    v = os.environ.get('MACBOOK_APARENCIA', '').strip()
    if v in ('claro', 'escuro'):
        return v == 'escuro'
    try:
        with open(APARENCIA) as f:
            return f.read().strip() == 'escuro'
    except OSError:
        app = QApplication.instance()
        return bool(app) and app.palette().color(QPalette.Window).lightness() < 128


class Cores:
    def __init__(self, escuro):
        self.escuro = escuro
        if escuro:
            self.lateral, self.texto, self.sub, self.linha = QColor('#232325'), QColor('#f5f5f7'), \
                QColor('#98989d'), QColor(255, 255, 255, 26)
        else:
            self.lateral, self.texto, self.sub, self.linha = QColor('#ececee'), QColor('#1c1c1e'), \
                QColor('#86868b'), QColor(0, 0, 0, 22)


def paleta(escuro):
    c = Cores(escuro)
    p = QPalette()
    for papel, cor in ((QPalette.Window, c.lateral), (QPalette.WindowText, c.texto), (QPalette.Text, c.texto),
                       (QPalette.Base, QColor('#2c2c2e') if escuro else QColor('#ffffff')),
                       (QPalette.Button, QColor('#3a3a3c') if escuro else QColor('#ffffff')),
                       (QPalette.ButtonText, c.texto), (QPalette.Highlight, QColor('#0a84ff')),
                       (QPalette.HighlightedText, BRANCO), (QPalette.PlaceholderText, c.sub)):
        p.setColor(papel, cor)
    return p


def _seta(cor):
    """Setinha ▾ das caixas de seleção, desenhada num SVG pequeno (o Qt não desenha triângulo só com CSS)."""
    import tempfile
    caminho = os.path.join(tempfile.gettempdir(), f'pomar-seta-{os.getuid()}-{cor.strip("#")}.svg')
    if not os.path.isfile(caminho):
        try:
            with open(caminho, 'w') as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="12" viewBox="0 0 10 12">'
                        f'<path d="M2 4.5 L5 1.5 L8 4.5 M2 7.5 L5 10.5 L8 7.5" fill="none" stroke="{cor}" '
                        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        except OSError:
            return ''
    return caminho


def css_formularios(escuro, destaque='#0a84ff'):
    """Folhas, campos, listas e botões dos diálogos no estilo do macOS (o Qt puro parece Linux)."""
    fundo, campo, borda = ('#2c2c2e', '#3a3a3c', 'rgba(255,255,255,0.10)') if escuro else \
        ('#f5f5f7', '#ffffff', 'rgba(0,0,0,0.14)')
    texto, sub, botao = ('#f5f5f7', '#98989d', '#4a4a4d') if escuro else ('#1c1c1e', '#86868b', '#ffffff')
    return f"""
        QDialog {{ background: {fundo}; }}
        QDialog QLabel {{ color: {sub}; font-size: 12px; }}
        QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QComboBox, QDialog QAbstractSpinBox {{
            background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 6px; padding: 4px 8px;
            selection-background-color: {destaque}; selection-color: white; }}
        QDialog QLineEdit:focus, QDialog QPlainTextEdit:focus {{ border: 2px solid {destaque}; padding: 3px 7px; }}
        QComboBox::drop-down, QAbstractSpinBox::drop-down {{ border: none; width: 18px; }}
        QComboBox::down-arrow, QDateTimeEdit::down-arrow {{ image: url({_seta(sub)}); width: 10px; height: 12px; }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 0; border: none; }}
        QComboBox QAbstractItemView {{ background: {campo}; color: {texto}; border: 1px solid {borda};
            selection-background-color: {destaque}; selection-color: white; outline: none; }}
        QDialog QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 16px; min-height: 18px; }}
        QDialog QPushButton:default {{ background: {destaque}; color: white; border: none; }}
        QDialog QPushButton:pressed {{ background: {sub}; }}
        QDialog QPushButton:disabled {{ color: {sub}; }}
        QDialog QCheckBox {{ color: {texto}; spacing: 6px; }}
        QDialog QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 4px; border: 1px solid {borda};
            background: {campo}; }}
        QDialog QCheckBox::indicator:checked {{ background: {destaque}; border: 1px solid {destaque}; }}
        QDialog QListWidget {{ background: {campo}; color: {texto}; border: 1px solid {borda}; border-radius: 8px;
            outline: none; padding: 2px; }}
        QDialog QListWidget::item {{ padding: 6px 8px; border-radius: 5px; }}
        QDialog QListWidget::item:selected {{ background: {destaque}; color: white; }}
        QMessageBox {{ background: {fundo}; }}
        QMessageBox QLabel {{ color: {texto}; font-size: 13px; }}
        QMessageBox QPushButton {{ background: {botao}; color: {texto}; border: 1px solid {borda}; border-radius: 6px;
            padding: 4px 14px; }}
        QMessageBox QPushButton:default {{ background: {destaque}; color: white; border: none; }}
    """

def fonte(px, peso=QFont.Normal):
    f = QFont()
    f.setPixelSize(max(1, int(px)))
    f.setWeight(peso)
    return f


def cores_ceu(ceu, dia, escuro=False):
    a, b = CEUS.get(ceu, CEUS['nublado'])[0 if dia else 1]
    a, b = QColor(a), QColor(b)
    if escuro:
        a, b = a.darker(118), b.darker(118)
    return a, b


def degrade(r, ceu, dia, escuro=False):
    a, b = cores_ceu(ceu, dia, escuro)
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, a)
    g.setColorAt(1, b)
    return g


# ---------------------------------------------------------------- ícones (desenhados, multicoloridos)
AMARELO = QColor('#ffd60a')
AZUL_CHUVA = QColor('#8fd3ff')


def _nuvem(p, x, y, e, cor):
    cam = QPainterPath()
    cam.setFillRule(Qt.WindingFill)
    cam.addRoundedRect(QRectF(x + 1 * e, y + 9 * e, 20 * e, 8 * e), 4 * e, 4 * e)
    cam.addEllipse(QRectF(x + 4 * e, y + 4.5 * e, 8.5 * e, 8.5 * e))
    cam.addEllipse(QRectF(x + 9 * e, y + 1.5 * e, 10.5 * e, 10.5 * e))
    p.setPen(Qt.NoPen)
    p.setBrush(cor)
    p.drawPath(cam.simplified())


def _sol(p, c, r, e):
    p.setPen(Qt.NoPen)
    p.setBrush(AMARELO)
    p.drawEllipse(c, r, r)
    p.setPen(QPen(AMARELO, 1.6 * e, Qt.SolidLine, Qt.RoundCap))
    for i in range(8):
        a = i * math.pi / 4
        p.drawLine(QPointF(c.x() + (r + 2.2 * e) * math.cos(a), c.y() + (r + 2.2 * e) * math.sin(a)),
                   QPointF(c.x() + (r + 4.2 * e) * math.cos(a), c.y() + (r + 4.2 * e) * math.sin(a)))


def _lua(p, c, r):
    a = QPainterPath()
    a.addEllipse(c, r, r)
    b = QPainterPath()
    b.addEllipse(QPointF(c.x() + r * 0.55, c.y() - r * 0.45), r * 0.85, r * 0.85)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor('#f2f2f7'))
    p.drawPath(a.subtracted(b))


def icone(p, nome, ret):
    """Ícone do tempo em `ret` (quadrado), no estilo multicolorido dos SF Symbols."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    s = min(ret.width(), ret.height())
    e = s / 24
    x, y = ret.center().x() - s / 2, ret.center().y() - s / 2
    branco = QColor(255, 255, 255, 245)
    if nome == 'sol':
        _sol(p, QPointF(x + 12 * e, y + 12 * e), 5 * e, e)
    elif nome == 'lua':
        _lua(p, QPointF(x + 12 * e, y + 12 * e), 7 * e)
    elif nome in ('sol_nuvem', 'lua_nuvem'):
        if nome == 'sol_nuvem':
            _sol(p, QPointF(x + 9 * e, y + 8 * e), 3.8 * e, e * 0.85)
        else:
            _lua(p, QPointF(x + 9 * e, y + 8 * e), 5.2 * e)
        _nuvem(p, x + 1.5 * e, y + 5 * e, e * 0.95, branco)
    elif nome in ('nuvem', 'chuva', 'garoa', 'neve', 'raio', 'neblina'):
        _nuvem(p, x + 1 * e, y + (0 if nome != 'nuvem' else 3) * e, e, branco)
        if nome in ('chuva', 'garoa'):
            p.setPen(QPen(AZUL_CHUVA, 1.8 * e, Qt.SolidLine, Qt.RoundCap))
            for k, xx in enumerate((7, 12, 17)):
                comp = 2.5 if nome == 'garoa' else 4
                p.drawLine(QPointF(x + xx * e, y + 19 * e), QPointF(x + (xx - 1.2) * e, y + (19 + comp) * e))
        elif nome == 'neve':
            p.setPen(Qt.NoPen)
            p.setBrush(branco)
            for xx, yy in ((7, 20), (12, 22), (17, 20)):
                p.drawEllipse(QPointF(x + xx * e, y + yy * e), 1.4 * e, 1.4 * e)
        elif nome == 'raio':
            p.setPen(Qt.NoPen)
            p.setBrush(AMARELO)
            p.drawPolygon(QPolygonF([QPointF(x + 13 * e, y + 15 * e), QPointF(x + 9 * e, y + 20.5 * e),
                                     QPointF(x + 11.8 * e, y + 20.5 * e), QPointF(x + 10.2 * e, y + 24 * e),
                                     QPointF(x + 15.2 * e, y + 18.3 * e), QPointF(x + 12.4 * e, y + 18.3 * e)]))
        elif nome == 'neblina':
            p.setPen(QPen(branco, 1.8 * e, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x + 3 * e, y + 20 * e), QPointF(x + 21 * e, y + 20 * e))
            p.drawLine(QPointF(x + 6 * e, y + 23 * e), QPointF(x + 18 * e, y + 23 * e))
    elif nome in ('nascer', 'por'):
        c = QPointF(x + 12 * e, y + 16 * e)
        cam = QPainterPath()
        cam.moveTo(c.x() - 5 * e, c.y())
        cam.arcTo(QRectF(c.x() - 5 * e, c.y() - 5 * e, 10 * e, 10 * e), 180, -180)
        cam.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(AMARELO)
        p.drawPath(cam)
        p.setPen(QPen(AMARELO, 1.6 * e, Qt.SolidLine, Qt.RoundCap))
        for a in (150, 120, 90, 60, 30):
            r = math.radians(a)
            p.drawLine(QPointF(c.x() + 7 * e * math.cos(r), c.y() - 7 * e * math.sin(r)),
                       QPointF(c.x() + 9 * e * math.cos(r), c.y() - 9 * e * math.sin(r)))
        p.setPen(QPen(branco, 1.6 * e, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x + 3 * e, c.y() + 1 * e), QPointF(x + 21 * e, c.y() + 1 * e))
        seta = -1 if nome == 'nascer' else 1
        p.drawLine(QPointF(c.x(), y + (4.5 if nome == 'nascer' else 2.5) * e),
                   QPointF(c.x(), y + (2.5 if nome == 'nascer' else 4.5) * e))
        p.drawPolyline(QPointF(c.x() - 1.6 * e, y + (3.5 - 1.6 * seta) * e + 1 * e * seta),
                       QPointF(c.x(), y + (3.5 + 1.0 * seta) * e),
                       QPointF(c.x() + 1.6 * e, y + (3.5 - 1.6 * seta) * e + 1 * e * seta))
    p.restore()


# ---------------------------------------------------------------- rede e dados
class Rede:
    """GET assíncrono; falhas viram None. Os testes trocam por uma falsa com respostas gravadas."""

    def __init__(self):
        self.nam = QNetworkAccessManager()
        self.pendentes = {}

    def get(self, url, pronto):
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b'User-Agent', b'pomar-tempo')
        try:
            req.setTransferTimeout(12000)
        except AttributeError:
            pass
        r = self.nam.get(req)
        self.pendentes[id(r)] = (r, pronto)
        r.finished.connect(lambda: self._fim(id(r)))

    def _fim(self, chave):
        r, pronto = self.pendentes.pop(chave, (None, None))
        if r is None:
            return
        dados = bytes(r.readAll()) if r.error() == r.NoError else None
        r.deleteLater()
        QTimer.singleShot(0, lambda: pronto(dados))


class Previsoes(QObject):
    """Dados de cada cidade: cache em disco, atualização quando vence e quando pedem."""
    mudou = pyqtSignal(str)

    def __init__(self, rede=None, relogio=None):
        super().__init__()
        self.rede = rede
        self.relogio = relogio or time.time
        self.dados = {}            # chave → (quando, bruto)
        self.buscando = set()
        self.falhou = set()

    def bruto(self, c):
        k = T.chave(c)
        if k not in self.dados:
            self.dados[k] = T.ler_cache(c)
        return self.dados[k]

    def resultado(self, c, utc=None):
        quando, bruto = self.bruto(c)
        if not bruto:
            return None
        return T.interpretar(bruto, T.hora_local(bruto, utc))

    def quando(self, c):
        return self.bruto(c)[0]

    def atualizar(self, c, forcar=False):
        k = T.chave(c)
        quando, bruto = self.bruto(c)
        if k in self.buscando or (bruto and not forcar and not T.vencido(quando, self.relogio())):
            return False
        self.rede = self.rede or Rede()
        self.buscando.add(k)
        self.rede.get(T.url_previsao(c['lat'], c['lon']), lambda d, c=c: self._chegou(c, d))
        return True

    def _chegou(self, c, d):
        k = T.chave(c)
        self.buscando.discard(k)
        if d and T.interpretar(d):
            agora = self.relogio()
            try:
                T.gravar_cache(c, d, agora)
            except (OSError, ValueError):
                pass
            import json
            self.dados[k] = (agora, json.loads(d))
            self.falhou.discard(k)
        else:
            self.falhou.add(k)
        self.mudou.emit(k)


# ---------------------------------------------------------------- lateral
class ListaCidades(QWidget):
    escolhida = pyqtSignal(int)
    menu = pyqtSignal(int, object)
    ALT = 92

    def __init__(self, prev, pai=None):
        super().__init__(pai)
        self.prev = prev
        self.cidades = []
        self.atual = 0
        self.cores = Cores(True)

    def ajustar(self):
        self.setMinimumHeight(12 + len(self.cidades) * (self.ALT + 8))
        self.update()

    def ret(self, i):
        return QRectF(10, 6 + i * (self.ALT + 8), self.width() - 20, self.ALT)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = self.cores
        if not self.cidades:
            p.setPen(c.sub)
            p.setFont(fonte(12))
            p.drawText(QRectF(self.rect()).adjusted(16, 10, -16, 0), Qt.AlignTop | Qt.AlignHCenter | Qt.TextWordWrap,
                       'Busque uma cidade acima para ver o tempo dela.')
            return
        for i, cid in enumerate(self.cidades):
            r = self.ret(i)
            res = self.prev.resultado(cid)
            cam = QPainterPath()
            cam.addRoundedRect(r, 12, 12)
            if res:
                p.fillPath(cam, degrade(r, res['ceu'], res['dia'], c.escuro))
            else:
                p.fillPath(cam, QColor('#5b6778'))
            if i == self.atual:
                p.setPen(QPen(QColor(255, 255, 255, 200) if c.escuro else QColor(0, 0, 0, 90), 2))
                p.setBrush(Qt.NoBrush)
                p.drawPath(cam)
            p.setPen(BRANCO)
            p.setFont(fonte(16, QFont.DemiBold))
            fm = QFontMetricsF(p.font())
            p.drawText(QRectF(r.left() + 12, r.top() + 8, r.width() - 90, 22), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(cid['nome'], Qt.ElideRight, r.width() - 90))
            p.setFont(fonte(11, QFont.Medium))
            if res:
                hora = T.hora_local(self.prev.bruto(cid)[1])
                p.drawText(QRectF(r.left() + 12, r.top() + 30, r.width() - 90, 16), Qt.AlignLeft | Qt.AlignVCenter,
                           f'{hora:%H:%M}')
                p.setFont(fonte(36, QFont.Light))
                p.drawText(QRectF(r.right() - 100, r.top() + 4, 90, 44), Qt.AlignRight | Qt.AlignVCenter,
                           f"{res['temp']}°")
                p.setFont(fonte(11, QFont.Medium))
                p.drawText(QRectF(r.left() + 12, r.bottom() - 24, r.width() - 24, 16), Qt.AlignLeft | Qt.AlignVCenter,
                           fm.elidedText(res['descricao'], Qt.ElideRight, r.width() - 120))
                p.drawText(QRectF(r.left() + 12, r.bottom() - 24, r.width() - 24, 16), Qt.AlignRight | Qt.AlignVCenter,
                           f"Máx.: {res['max']}°  Mín.: {res['min']}°")
            else:
                p.drawText(QRectF(r.left() + 12, r.bottom() - 24, r.width() - 24, 16), Qt.AlignLeft | Qt.AlignVCenter,
                           'Sem conexão' if T.chave(cid) in self.prev.falhou else 'Carregando…')

    def mousePressEvent(self, e):
        for i in range(len(self.cidades)):
            if self.ret(i).contains(QPointF(e.pos())):
                if e.button() == Qt.RightButton:
                    self.menu.emit(i, e.globalPos())
                else:
                    self.escolhida.emit(i)
                return


# ---------------------------------------------------------------- painel
class Painel(QWidget):
    """Tudo pintado aqui: céu, cabeçalho, horas, 10 dias e cartões."""
    COL = 700
    ALT_CAB = 290

    def __init__(self, prev, pai=None):
        super().__init__(pai)
        self.prev = prev
        self.cidade = None
        self.cores = Cores(True)
        self.fase = 0.0
        self.desl_horas = 0
        self.utc = None              # relógio falso (testes)
        self.anim = QTimer(self, interval=83)
        self.anim.timeout.connect(self._quadro)
        self.setMinimumWidth(420)

    def res(self):
        return self.prev.resultado(self.cidade, self.utc) if self.cidade else None

    # ---------- geometria
    def coluna(self):
        w = min(self.COL, self.width() - 40)
        return (self.width() - w) / 2, w

    def ret_horas(self):
        x, w = self.coluna()
        return QRectF(x, self.ALT_CAB, w, 150)

    def ret_dias(self):
        x, w = self.coluna()
        r = self.res()
        n = len(r['dias']) if r else 10
        return QRectF(x, self.ret_horas().bottom() + 14, w, 44 + n * 44)

    def rets_cartoes(self):
        x, w = self.coluna()
        n = 4 if w >= 640 else 2
        gap = 12
        cw = (w - gap * (n - 1)) / n
        y0 = self.ret_dias().bottom() + 14
        out = []
        for i, c in enumerate(T.cartoes(self.res())):
            lin, col = divmod(i, n)
            out.append((QRectF(x + col * (cw + gap), y0 + lin * (cw + gap), cw, cw), c))
        return out

    def ajustar(self):
        rc = self.rets_cartoes()
        fim = rc[-1][0].bottom() if rc else self.ret_dias().bottom()
        self.setMinimumHeight(int(fim + 60))
        self.update()

    def resizeEvent(self, e):
        self.ajustar()

    # ---------- animação
    def animar(self, ligar):
        if ligar and not os.environ.get('POMAR_TEMPO_SEM_ANIMACAO') and self.res():
            self.anim.start()
        else:
            self.anim.stop()

    def _quadro(self):
        self.fase += 0.083
        self.update(QRect(0, 0, self.width(), self.ALT_CAB - 10))

    # ---------- desenho
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.res()
        todo = QRectF(self.rect())
        if not r:
            p.fillRect(todo, degrade(todo, 'nublado', True, self.cores.escuro))
            p.setPen(BRANCO)
            p.setFont(fonte(17, QFont.Medium))
            msg = 'Busque e adicione uma cidade na lateral.' if not self.cidade else \
                ('Sem conexão e sem dados guardados para ' + self.cidade['nome'] + '.'
                 if T.chave(self.cidade) in self.prev.falhou else 'Carregando o tempo de ' + self.cidade['nome'] + '…')
            p.drawText(todo, Qt.AlignCenter, msg)
            return
        p.fillRect(todo, degrade(QRectF(0, 0, self.width(), max(self.height(), 900)), r['ceu'], r['dia'],
                                 self.cores.escuro))
        self._ceu_animado(p, r)
        if ev.rect().bottom() <= self.ALT_CAB:
            self._cabecalho(p, r)
            return
        self._cabecalho(p, r)
        self._horas(p, r)
        self._dias(p, r)
        for q, c in self.rets_cartoes():
            self._cartao(p, q, c, r)
        x, w = self.coluna()
        p.setPen(QColor(255, 255, 255, 170))
        p.setFont(fonte(11))
        quando = self.prev.quando(self.cidade)
        txt = T.texto_atualizado(quando)
        if T.chave(self.cidade) in self.prev.falhou:
            txt += ' · sem conexão'
        y = self.rets_cartoes()[-1][0].bottom() + 16 if self.rets_cartoes() else self.ret_dias().bottom() + 16
        p.drawText(QRectF(x, y, w, 18), Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.drawText(QRectF(x, y, w, 18), Qt.AlignRight | Qt.AlignVCenter, 'Dados: Open-Meteo.com (CC BY 4.0)')

    def _ceu_animado(self, p, r):
        w, h = self.width(), self.ALT_CAB
        t = self.fase
        ceu, dia = r['ceu'], r['dia']
        if ceu == 'limpo' and dia:
            g = QRadialGradient(QPointF(w * 0.82, 30), 260)
            g.setColorAt(0, QColor(255, 244, 200, 120))
            g.setColorAt(1, QColor(255, 244, 200, 0))
            p.fillRect(QRectF(0, 0, w, h), g)
        if not dia and ceu in ('limpo', 'parcial'):
            p.setPen(Qt.NoPen)
            for i in range(46):
                x = (i * 137.5) % w
                y = (i * 61.3) % (h - 40)
                a = 90 + 80 * math.sin(t * 1.3 + i)
                p.setBrush(QColor(255, 255, 255, int(max(20, a))))
                p.drawEllipse(QPointF(x, y), 1.1 + (i % 3) * 0.35, 1.1 + (i % 3) * 0.35)
        n = {'parcial': 3, 'nublado': 6, 'chuva': 6, 'tempestade': 7, 'neve': 5, 'neblina': 4}.get(ceu, 0)
        p.setPen(Qt.NoPen)
        for i in range(n):
            vel = 6 + (i % 3) * 3
            larg = 220 + (i * 53) % 160
            x = ((i * 233 + t * vel) % (w + larg * 2)) - larg
            y = -30 + (i * 47) % (h - 150)
            a = 26 if ceu != 'neblina' else 46
            p.setBrush(QColor(255, 255, 255, a) if dia else QColor(200, 210, 230, a - 12))
            p.drawEllipse(QRectF(x, y, larg, larg * 0.42))
            p.drawEllipse(QRectF(x + larg * 0.25, y - larg * 0.12, larg * 0.5, larg * 0.42))
        if ceu in ('chuva', 'tempestade'):
            p.setPen(QPen(QColor(220, 235, 255, 70), 1.2, Qt.SolidLine, Qt.RoundCap))
            for i in range(70):
                x = (i * 97.3 + t * 30) % w
                y = (i * 41.7 + t * 420) % h
                p.drawLine(QPointF(x, y), QPointF(x - 2.5, y + 12))
        elif ceu == 'neve':
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 170))
            for i in range(60):
                x = (i * 97.3 + 14 * math.sin(t + i)) % w
                y = (i * 41.7 + t * 40) % h
                p.drawEllipse(QPointF(x, y), 1.8, 1.8)

    def _cabecalho(self, p, r):
        x, w = self.coluna()
        p.setPen(BRANCO)
        p.setFont(fonte(32, QFont.Normal))
        p.drawText(QRectF(x, 40, w, 40), Qt.AlignCenter, self.cidade['nome'])
        p.setFont(fonte(96, QFont.ExtraLight))
        p.drawText(QRectF(x, 78, w + 28, 110), Qt.AlignCenter, f"{r['temp']}°")
        p.setFont(fonte(19, QFont.Medium))
        p.drawText(QRectF(x, 188, w, 26), Qt.AlignCenter, r['descricao'])
        p.drawText(QRectF(x, 214, w, 26), Qt.AlignCenter, f"Máx.: {r['max']}°  Mín.: {r['min']}°")

    def _caixa(self, p, q):
        cam = QPainterPath()
        cam.addRoundedRect(q, 14, 14)
        p.fillPath(cam, QColor(8, 28, 60, 48) if not self.cores.escuro else QColor(0, 0, 0, 62))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(cam)

    def _titulo_caixa(self, p, q, texto):
        p.setPen(QColor(255, 255, 255, 165))
        p.setFont(fonte(11, QFont.DemiBold))
        p.drawText(QRectF(q.left() + 14, q.top() + 8, q.width() - 28, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   texto.upper())
        p.setPen(QPen(QColor(255, 255, 255, 50), 1))
        p.drawLine(QPointF(q.left() + 14, q.top() + 30), QPointF(q.right() - 14, q.top() + 30))

    def larg_hora(self):
        return 58

    def max_desl_horas(self):
        q = self.ret_horas()
        return max(0, int(len(self.res()['horas']) * self.larg_hora() - (q.width() - 24)))

    def _horas(self, p, r):
        q = self.ret_horas()
        self._caixa(p, q)
        resumo = f"{r['descricao']}. Vento de até {T.fmt(r.get('rajadas'))} km/h."
        self._titulo_caixa(p, q, 'Próximas 24 horas')
        p.setPen(QColor(255, 255, 255, 130))
        p.setFont(fonte(11))
        p.drawText(QRectF(q.left() + 14, q.top() + 8, q.width() - 28, 18), Qt.AlignRight | Qt.AlignVCenter, resumo)
        p.save()
        p.setClipRect(q.adjusted(10, 32, -10, -4))
        lw = self.larg_hora()
        x0 = q.left() + 12 - self.desl_horas
        for i, h in enumerate(r['horas']):
            x = x0 + i * lw
            if x + lw < q.left() or x > q.right():
                continue
            cel = QRectF(x, q.top() + 34, lw, q.height() - 38)
            p.setPen(BRANCO)
            p.setFont(fonte(12, QFont.DemiBold if h['rotulo'] == 'Agora' else QFont.Medium))
            p.drawText(QRectF(cel.left(), cel.top() + 4, lw, 18), Qt.AlignCenter, h['rotulo'])
            icone(p, h['icone'], QRectF(cel.center().x() - 14, cel.top() + 28, 28, 28))
            if h.get('prob') and h['prob'] >= 20:
                p.setPen(AZUL_CHUVA)
                p.setFont(fonte(10, QFont.DemiBold))
                p.drawText(QRectF(cel.left(), cel.top() + 56, lw, 14), Qt.AlignCenter, f"{int(h['prob'])}%")
            p.setPen(BRANCO)
            if h['temp'] is not None:
                p.setFont(fonte(16, QFont.Medium))
                p.drawText(QRectF(cel.left(), cel.top() + 72, lw, 24), Qt.AlignCenter, f"{h['temp']}°")
            else:
                p.setFont(fonte(10, QFont.Medium))
                p.drawText(QRectF(cel.left() - 4, cel.top() + 70, lw + 8, 30), Qt.AlignCenter | Qt.TextWordWrap,
                           h.get('texto', ''))
        p.restore()
        for lado, vis in (('esq', self.desl_horas > 0), ('dir', self.desl_horas < self.max_desl_horas())):
            if vis:
                b = self.ret_seta_horas(lado)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 60))
                p.drawEllipse(b)
                p.setPen(QPen(BRANCO, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                s = -1 if lado == 'esq' else 1
                cx, cy = b.center().x(), b.center().y()
                p.drawPolyline(QPointF(cx - 2.5 * s, cy - 5), QPointF(cx + 2.5 * s, cy), QPointF(cx - 2.5 * s, cy + 5))

    def ret_seta_horas(self, lado):
        q = self.ret_horas()
        y = q.top() + 74
        return QRectF(q.left() + 6, y, 24, 24) if lado == 'esq' else QRectF(q.right() - 30, y, 24, 24)

    def _cor_temp(self, t):
        pontos = [(-10, QColor('#5ac8fa')), (5, QColor('#64d2ff')), (15, QColor('#30d158')),
                  (22, QColor('#ffd60a')), (28, QColor('#ff9f0a')), (35, QColor('#ff453a'))]
        if t <= pontos[0][0]:
            return pontos[0][1]
        for (a, ca), (b, cb) in zip(pontos, pontos[1:]):
            if t <= b:
                k = (t - a) / (b - a)
                return QColor(int(ca.red() + (cb.red() - ca.red()) * k), int(ca.green() + (cb.green() - ca.green()) * k),
                              int(ca.blue() + (cb.blue() - ca.blue()) * k))
        return pontos[-1][1]

    def _dias(self, p, r):
        q = self.ret_dias()
        self._caixa(p, q)
        self._titulo_caixa(p, q, f"Previsão para {len(r['dias'])} dias")
        lo, hi = r['faixa']
        hi = max(hi, lo + 1)
        for i, d in enumerate(r['dias']):
            y = q.top() + 34 + i * 44
            lin = QRectF(q.left() + 14, y, q.width() - 28, 44)
            if i:
                p.setPen(QPen(QColor(255, 255, 255, 40), 1))
                p.drawLine(QPointF(lin.left(), y), QPointF(lin.right(), y))
            p.setPen(BRANCO)
            p.setFont(fonte(16, QFont.Medium))
            p.drawText(QRectF(lin.left(), y, 70, 44), Qt.AlignLeft | Qt.AlignVCenter, d['nome'])
            chuva = d.get('chuva_prob') and d['chuva_prob'] >= 20
            icone(p, d['icone'], QRectF(lin.left() + 79, y + (4 if chuva else 9), 24, 24))
            if chuva:
                p.setPen(AZUL_CHUVA)
                p.setFont(fonte(10, QFont.DemiBold))
                p.drawText(QRectF(lin.left() + 66, y + 29, 50, 12), Qt.AlignCenter, f"{int(d['chuva_prob'])}%")
            bx0, bx1 = lin.left() + 190, lin.right() - 56
            p.setFont(fonte(16, QFont.Medium))
            p.setPen(QColor(255, 255, 255, 150))
            p.drawText(QRectF(bx0 - 56, y, 46, 44), Qt.AlignRight | Qt.AlignVCenter, f"{d['min']}°")
            p.setPen(BRANCO)
            p.drawText(QRectF(bx1 + 10, y, 46, 44), Qt.AlignLeft | Qt.AlignVCenter, f"{d['max']}°")
            trilho = QRectF(bx0, y + 19, bx1 - bx0, 5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawRoundedRect(trilho, 2.5, 2.5)
            a = bx0 + (d['min'] - lo) / (hi - lo) * trilho.width()
            b = bx0 + (d['max'] - lo) / (hi - lo) * trilho.width()
            barra = QRectF(a, trilho.top(), max(5, b - a), 5)
            g = QLinearGradient(barra.topLeft(), barra.topRight())
            g.setColorAt(0, self._cor_temp(d['min']))
            g.setColorAt(1, self._cor_temp(d['max']))
            p.setBrush(g)
            p.drawRoundedRect(barra, 2.5, 2.5)
            if i == 0:
                xt = bx0 + (min(max(r['temp'], lo), hi) - lo) / (hi - lo) * trilho.width()
                p.setPen(QPen(QColor(0, 0, 0, 90), 2))
                p.setBrush(BRANCO)
                p.drawEllipse(QPointF(xt, trilho.center().y()), 4, 4)

    def _cartao(self, p, q, c, r):
        k, titulo, valor, texto = c
        self._caixa(p, q)
        p.setPen(QColor(255, 255, 255, 165))
        p.setFont(fonte(11, QFont.DemiBold))
        p.drawText(QRectF(q.left() + 14, q.top() + 10, q.width() - 28, 16), Qt.AlignLeft | Qt.AlignVCenter,
                   titulo.upper())
        area = QRectF(q.left() + 14, q.top() + 32, q.width() - 28, q.height() - 44)
        p.setPen(BRANCO)
        if k == 'vento':
            self._bussola(p, area, r)
        elif k == 'pressao':
            self._manometro(p, area, r, valor)
        elif k == 'sol':
            p.setFont(fonte(min(30, q.width() / 6), QFont.Normal))
            p.drawText(QRectF(area.left(), area.top(), area.width(), 36), Qt.AlignLeft | Qt.AlignVCenter, valor)
            self._curva_sol(p, QRectF(area.left(), area.top() + 40, area.width(), area.height() - 66), r)
            p.setFont(fonte(11))
            p.drawText(QRectF(area.left(), area.bottom() - 22, area.width(), 20), Qt.AlignLeft | Qt.AlignVCenter, texto)
        else:
            p.setFont(fonte(min(30, q.width() / 6), QFont.Normal))
            p.drawText(QRectF(area.left(), area.top(), area.width(), 36), Qt.AlignLeft | Qt.AlignVCenter, valor)
            y = area.top() + 40
            if k == 'uv':
                p.setFont(fonte(16, QFont.DemiBold))
                p.drawText(QRectF(area.left(), y - 4, area.width(), 22), Qt.AlignLeft | Qt.AlignVCenter, texto)
                tr = QRectF(area.left(), y + 26, area.width(), 5)
                g = QLinearGradient(tr.topLeft(), tr.topRight())
                for pos, cor in ((0, '#30d158'), (0.3, '#ffd60a'), (0.55, '#ff9f0a'), (0.75, '#ff453a'),
                                 (1, '#bf5af2')):
                    g.setColorAt(pos, QColor(cor))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawRoundedRect(tr, 2.5, 2.5)
                uv = r.get('uv') or 0
                p.setPen(QPen(QColor(0, 0, 0, 90), 2))
                p.setBrush(BRANCO)
                p.drawEllipse(QPointF(tr.left() + min(1, uv / 11) * tr.width(), tr.center().y()), 4, 4)
                return
            p.setFont(fonte(12))
            p.drawText(QRectF(area.left(), area.bottom() - 60, area.width(), 60),
                       Qt.AlignLeft | Qt.AlignBottom | Qt.TextWordWrap, texto)

    def _bussola(self, p, area, r):
        rr = min(area.width(), area.height()) / 2 - 4
        c = QPointF(area.center().x(), area.center().y())
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        for i in range(72):
            a = math.radians(i * 5)
            r1 = rr - (6 if i % 18 == 0 else 3)
            p.drawLine(QPointF(c.x() + r1 * math.sin(a), c.y() - r1 * math.cos(a)),
                       QPointF(c.x() + rr * math.sin(a), c.y() - rr * math.cos(a)))
        p.setFont(fonte(10, QFont.DemiBold))
        p.setPen(QColor(255, 255, 255, 190))
        for nome, a in (('N', 0), ('L', 90), ('S', 180), ('O', 270)):
            q = QRectF(0, 0, 16, 14)
            rad = math.radians(a)
            q.moveCenter(QPointF(c.x() + (rr - 15) * math.sin(rad), c.y() - (rr - 15) * math.cos(rad)))
            p.drawText(q, Qt.AlignCenter, nome)
        d = r.get('direcao')
        if d is not None:
            a = math.radians((d + 180) % 360)          # para onde o vento vai
            p.setPen(QPen(BRANCO, 2.2, Qt.SolidLine, Qt.RoundCap))
            p1 = QPointF(c.x() - (rr - 6) * math.sin(a), c.y() + (rr - 6) * math.cos(a))
            p2 = QPointF(c.x() + (rr - 6) * math.sin(a), c.y() - (rr - 6) * math.cos(a))
            p.drawLine(p1, p2)
            p.setPen(Qt.NoPen)
            p.setBrush(BRANCO)
            ponta = QPolygonF([p2, QPointF(p2.x() - 6 * math.sin(a) + 4 * math.cos(a), p2.y() + 6 * math.cos(a) + 4 *
                                           math.sin(a)),
                               QPointF(p2.x() - 6 * math.sin(a) - 4 * math.cos(a), p2.y() + 6 * math.cos(a) - 4 *
                                       math.sin(a))])
            p.drawPolygon(ponta)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(40, 60, 90, 200))
        p.drawEllipse(c, rr * 0.42, rr * 0.42)
        p.setPen(BRANCO)
        p.setFont(fonte(max(12, rr * 0.3), QFont.DemiBold))
        p.drawText(QRectF(c.x() - rr * 0.4, c.y() - rr * 0.3, rr * 0.8, rr * 0.36), Qt.AlignCenter,
                   T.fmt(r.get('vento')))
        p.setFont(fonte(max(8, rr * 0.13)))
        p.drawText(QRectF(c.x() - rr * 0.4, c.y() + rr * 0.04, rr * 0.8, rr * 0.2), Qt.AlignCenter, 'km/h')

    def _manometro(self, p, area, r, valor):
        rr = min(area.width(), area.height()) / 2 - 4
        c = QPointF(area.center().x(), area.center().y() + 4)
        caixa = QRectF(c.x() - rr, c.y() - rr, 2 * rr, 2 * rr)
        p.setPen(QPen(QColor(255, 255, 255, 60), 6, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(caixa, -45 * 16, 270 * 16)
        pr = r.get('pressao') or 1013
        k = min(1, max(0, (pr - 970) / 70))
        a = math.radians(225 - 270 * k)
        p.setPen(QPen(BRANCO, 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(c.x() + (rr - 10) * math.cos(a), c.y() - (rr - 10) * math.sin(a)),
                   QPointF(c.x() + (rr + 2) * math.cos(a), c.y() - (rr + 2) * math.sin(a)))
        p.setFont(fonte(max(12, rr * 0.3), QFont.DemiBold))
        p.drawText(QRectF(c.x() - rr, c.y() - rr * 0.3, 2 * rr, rr * 0.4), Qt.AlignCenter, T.fmt(pr))
        p.setFont(fonte(max(8, rr * 0.14)))
        p.drawText(QRectF(c.x() - rr, c.y() + rr * 0.1, 2 * rr, rr * 0.25), Qt.AlignCenter, 'hPa')

    def _curva_sol(self, p, q, r):
        n, s = r.get('nascer'), r.get('por')
        if not (n and s) or q.height() < 10:
            return
        meio = q.center().y()
        cam = QPainterPath()
        for i in range(61):
            x = q.left() + q.width() * i / 60
            y = meio - math.sin((i / 60) * 2 * math.pi - math.pi / 2) * q.height() * 0.4
            cam.moveTo(x, y) if i == 0 else cam.lineTo(x, y)
        p.setPen(QPen(QColor(255, 255, 255, 120), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(cam)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawLine(QPointF(q.left(), meio), QPointF(q.right(), meio))
        ag = r['agora']
        dia0 = ag.replace(hour=0, minute=0)
        fr = ((ag - dia0).total_seconds() / 86400)
        x = q.left() + q.width() * fr
        y = meio - math.sin(fr * 2 * math.pi - math.pi / 2) * q.height() * 0.4
        p.setPen(Qt.NoPen)
        p.setBrush(BRANCO)
        p.drawEllipse(QPointF(x, y), 4.5, 4.5)

    # ---------- interação
    def wheelEvent(self, e):
        r = self.res()
        if r and self.ret_horas().contains(QPointF(e.pos())):
            d = e.angleDelta().x() or e.angleDelta().y()
            self.desl_horas = int(max(0, min(self.max_desl_horas(), self.desl_horas - d)))
            self.update()
            e.accept()
            return
        e.ignore()

    def mousePressEvent(self, e):
        if not self.res():
            return
        pt = QPointF(e.pos())
        passo = self.larg_hora() * 6
        if self.ret_seta_horas('esq').contains(pt) and self.desl_horas > 0:
            self.desl_horas = max(0, self.desl_horas - passo)
        elif self.ret_seta_horas('dir').contains(pt):
            self.desl_horas = min(self.max_desl_horas(), self.desl_horas + passo)
        self.update()


# ---------------------------------------------------------------- janela
class Tempo(QMainWindow):
    def __init__(self, rede=None):
        super().__init__()
        self.setWindowTitle(NOME)
        self.escuro = None
        self.rede = rede
        self.prev = Previsoes(rede)
        self.prev.mudou.connect(self._chegou)
        self.cidades = T.ler_cidades()
        self.atual = 0
        central = QWidget()
        central.setObjectName('central')
        self.setCentralWidget(central)
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.lateral = QWidget()
        self.lateral.setObjectName('lateral')
        self.lateral.setAttribute(Qt.WA_StyledBackground, True)
        self.lateral.setFixedWidth(280)
        lv = QVBoxLayout(self.lateral)
        lv.setContentsMargins(0, 10, 0, 0)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText('Buscar cidade')
        self.busca.setClearButtonEnabled(True)
        self.busca.returnPressed.connect(self.buscar)
        self.busca.textChanged.connect(lambda t: self.pilha_lat.setCurrentIndex(0) if not t.strip() else None)
        caixa = QHBoxLayout()
        caixa.setContentsMargins(10, 0, 10, 6)
        caixa.addWidget(self.busca)
        lv.addLayout(caixa)
        self.pilha_lat = QStackedWidget()
        self.lista = ListaCidades(self.prev)
        self.lista.escolhida.connect(self.escolher)
        self.lista.menu.connect(self._menu_cidade)
        rol = QScrollArea()
        rol.setWidgetResizable(True)
        rol.setFrameShape(QScrollArea.NoFrame)
        rol.setWidget(self.lista)
        self.pilha_lat.addWidget(rol)
        self.resultados = QListWidget()
        self.resultados.setObjectName('resultados')
        self.resultados.itemActivated.connect(self._adicionar_item)
        self.resultados.itemClicked.connect(self._adicionar_item)
        self.pilha_lat.addWidget(self.resultados)
        lv.addWidget(self.pilha_lat, 1)
        h.addWidget(self.lateral)
        self.painel = Painel(self.prev)
        self.rol = QScrollArea()
        self.rol.setWidgetResizable(True)
        self.rol.setFrameShape(QScrollArea.NoFrame)
        self.rol.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rol.setWidget(self.painel)
        h.addWidget(self.rol, 1)
        self.periodico = QTimer(self, interval=T.VALIDADE * 1000)
        self.periodico.timeout.connect(lambda: self.atualizar_todas())
        self.periodico.start()
        self.minuto = QTimer(self, interval=30000)        # horas locais e "Atualizado há"
        self.minuto.timeout.connect(lambda: (self.lista.update(), self.painel.update()))
        self.minuto.start()
        self._menus()
        self.resize(1080, 760)
        self.setMinimumSize(760, 520)
        self._aparencia()
        self._mostrar_lista()
        self.escolher(0)
        QTimer.singleShot(0, self.atualizar_todas)
        self.vigia = QFileSystemWatcher(self)
        self._vigiar()
        self.vigia.fileChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))
        self.vigia.directoryChanged.connect(lambda *_: (self._vigiar(), QTimer.singleShot(150, self._aparencia)))

    def _vigiar(self):
        for p in (APARENCIA, os.path.dirname(APARENCIA)):
            if os.path.exists(p) and p not in self.vigia.files() + self.vigia.directories():
                self.vigia.addPath(p)

    def _aparencia(self):
        escuro = tema_escuro()
        if escuro == self.escuro:
            return
        self.escuro = escuro
        c = Cores(escuro)
        QApplication.instance().setPalette(paleta(escuro))
        for w in (self.lista, self.painel):
            w.cores = c
            w.update()
        hx = lambda q: q.name()     # noqa: E731
        self.setStyleSheet(f"""
            QWidget#lateral, QWidget#lateral QScrollArea, QWidget#lateral QScrollArea > QWidget > QWidget
                {{ background: {hx(c.lateral)}; }}
            QWidget#lateral {{ border-right: 1px solid {'#000' if escuro else '#d0d0d4'}; }}
            QLineEdit {{ background: {'#3a3a3c' if escuro else '#ffffff'}; color: {hx(c.texto)}; border: 1px solid
                         {c.linha.name(QColor.HexArgb)}; border-radius: 7px; padding: 4px 8px; }}
            QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
            QScrollBar::handle:vertical {{ background: {'rgba(255,255,255,70)' if escuro else 'rgba(0,0,0,60)'};
                                           border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
                {{ background: none; height: 0; width: 0; }}
            QListWidget#resultados {{ background: {hx(c.lateral)}; color: {hx(c.texto)}; border: none; outline: none; }}
            QListWidget#resultados::item {{ padding: 8px 12px; border-bottom: 1px solid {c.linha.name(QColor.HexArgb)}; }}
            QListWidget#resultados::item:selected {{ background: #0a84ff; color: white; }}
        """ + css_formularios(escuro))

    def changeEvent(self, e):
        if e.type() == QEvent.ActivationChange:
            self.painel.animar(self.isActiveWindow())
        if e.type() == QEvent.ApplicationPaletteChange and not getattr(self, '_pintando', False):
            self._pintando = True
            esc, self.escuro = self.escuro, None
            self._aparencia() if tema_escuro() != esc else setattr(self, 'escuro', esc)
            self._pintando = False
        super().changeEvent(e)

    # ---------- cidades
    def _mostrar_lista(self):
        self.lista.cidades = self.cidades
        self.lista.atual = self.atual
        self.lista.ajustar()

    def escolher(self, i):
        if not self.cidades:
            self.painel.cidade = None
            self.painel.ajustar()
            return
        self.atual = max(0, min(i, len(self.cidades) - 1))
        self.lista.atual = self.atual
        self.lista.update()
        c = self.cidades[self.atual]
        self.painel.cidade = c
        self.painel.desl_horas = 0
        self.painel.ajustar()
        self.painel.animar(self.isActiveWindow())
        self.rol.verticalScrollBar().setValue(0)
        self.setWindowTitle(f'{NOME} — {c["nome"]}')
        self.prev.atualizar(c)

    def atualizar_todas(self, forcar=False):
        for c in self.cidades:
            self.prev.atualizar(c, forcar)

    def _chegou(self, k):
        self.lista.update()
        if self.painel.cidade and T.chave(self.painel.cidade) == k:
            self.painel.ajustar()
            self.painel.animar(self.isActiveWindow())

    def buscar(self, texto=None):
        t = (texto if texto is not None else self.busca.text()).strip()
        if not t:
            return
        self.resultados.clear()
        it = QListWidgetItem('Buscando…')
        it.setFlags(Qt.NoItemFlags)
        self.resultados.addItem(it)
        self.pilha_lat.setCurrentIndex(1)
        self.prev.rede = self.prev.rede or Rede()
        self.prev.rede.get(T.url_busca(t), self._achou)

    def _achou(self, dados):
        self.resultados.clear()
        rs = T.ler_busca(dados) if dados else []
        for c in rs:
            extra = ', '.join(x for x in (c['regiao'], c['pais']) if x)
            it = QListWidgetItem(f"{c['nome']}\n{extra}")
            it.setData(Qt.UserRole, c)
            self.resultados.addItem(it)
        if not rs:
            it = QListWidgetItem('Nenhuma cidade encontrada.' if dados else 'Sem conexão para buscar.')
            it.setFlags(Qt.NoItemFlags)
            self.resultados.addItem(it)
        return rs

    def _adicionar_item(self, it):
        c = it.data(Qt.UserRole)
        if c:
            self.adicionar(c)

    def adicionar(self, c):
        for i, x in enumerate(self.cidades):
            if T.chave(x) == T.chave(c):
                self.escolher(i)
                break
        else:
            self.cidades.append(dict(c))
            T.gravar_cidades(self.cidades)
            self._mostrar_lista()
            self.escolher(len(self.cidades) - 1)
        self.busca.clear()
        self.pilha_lat.setCurrentIndex(0)

    def remover(self, i):
        if 0 <= i < len(self.cidades):
            del self.cidades[i]
            T.gravar_cidades(self.cidades)
            self._mostrar_lista()
            self.escolher(min(self.atual, len(self.cidades) - 1))

    def mover(self, i, j):
        if 0 <= j < len(self.cidades):
            self.cidades.insert(j, self.cidades.pop(i))
            T.gravar_cidades(self.cidades)
            self._mostrar_lista()
            self.escolher(j)

    def _menu_cidade(self, i, pos):
        m = macmenu.Menu('', self) if macmenu else QMenu(self)
        if i > 0:
            m.addAction('Mover para Cima', lambda: self.mover(i, i - 1))
        if i < len(self.cidades) - 1:
            m.addAction('Mover para Baixo', lambda: self.mover(i, i + 1))
        m.addSeparator()
        m.addAction('Remover ' + self.cidades[i]['nome'], lambda: self.remover(i))
        m.exec_(pos)

    # ---------- menus
    def _menus(self):
        def acao(menu, nome, atalhos, f):
            a = QAction(nome, self)
            if atalhos:
                a.setShortcuts([QKeySequence(x) for x in (atalhos if isinstance(atalhos, (list, tuple)) else [atalhos])])
            a.triggered.connect(lambda *_: f())
            menu.addAction(a)
            self.addAction(a)
            return a
        b = self.menuBar()
        m = b.addMenu('Arquivo')
        acao(m, 'Nova Cidade…', 'Ctrl+N', lambda: (self.busca.setFocus(), self.busca.selectAll()))
        m.addSeparator()
        acao(m, 'Fechar', 'Ctrl+W', self.close)
        acao(m, 'Sair do Tempo', 'Ctrl+Q', self.close)
        m = b.addMenu('Editar')
        acao(m, 'Buscar', 'Ctrl+F', lambda: (self.busca.setFocus(), self.busca.selectAll()))
        acao(m, 'Remover Cidade', None, lambda: self.remover(self.atual))
        m = b.addMenu('Visualizar')
        acao(m, 'Atualizar', 'Ctrl+R', lambda: self.atualizar_todas(True))
        acao(m, 'Cidade Anterior', ['Ctrl+Up', 'Ctrl+Home', 'Ctrl+['], lambda: self.escolher(self.atual - 1))
        acao(m, 'Próxima Cidade', ['Ctrl+Down', 'Ctrl+End', 'Ctrl+]'], lambda: self.escolher(self.atual + 1))
        acao(m, 'Mostrar/Ocultar Lateral', 'Ctrl+Meta+S', lambda: self.lateral.setVisible(not self.lateral.isVisible()))
        m = b.addMenu('Janela')
        acao(m, 'Minimizar', 'Ctrl+M', self.showMinimized)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.busca.text():
            self.busca.clear()
            return
        super().keyPressEvent(e)


def main():
    if '--version' in sys.argv:
        print(f'macbook-tempo {__version__}')
        return
    for k, v in (('XDG_CURRENT_DESKTOP', 'KDE'), ('KDE_FULL_SESSION', 'true'), ('KDE_SESSION_VERSION', '5')):
        os.environ.setdefault(k, v)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)
    if macmenu:
        macmenu.instalar(app)
    app.setApplicationName(NOME)
    app.setDesktopFileName('macbook-tempo')
    app.setWindowIcon(QIcon.fromTheme('macbook-tempo', QIcon.fromTheme('weather-few-clouds')))
    j = Tempo()
    j.show()
    j.painel.setFocus()
    if os.environ.get('POMAR_TEMPO_ROLAR'):         # só para as capturas de tela das páginas do projeto
        QTimer.singleShot(1500, lambda: j.rol.verticalScrollBar().setValue(int(os.environ['POMAR_TEMPO_ROLAR'])))
    if shutil.which('wmctrl'):
        QTimer.singleShot(250, lambda: subprocess.call(['wmctrl', '-ia', hex(int(j.winId()))],
                                                       stderr=subprocess.DEVNULL))
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
