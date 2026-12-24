#!/usr/bin/env bash
# Tempo do Pomar OS (o app Tempo do macOS, com dados do open-meteo.com). Idempotente.
#   /usr/local/bin/macbook-tempo                              o app
#   /usr/local/share/pomar/tempo/tempo_dados.py               provedor, cache e textos
#   /usr/local/share/pomar/tempo/amostras/*.json              respostas gravadas (só para os testes)
#   /usr/local/share/applications/macbook-tempo.desktop e o ícone em hicolor
# Cidades em ~/.local/share/pomar/tempo, cache em ~/.cache/pomar/tempo (não são apagados ao remover).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
LIB=/usr/local/share/pomar/tempo
if [ "${1:-}" = --remover ]; then
  rm -rf /usr/local/bin/macbook-tempo "$LIB" "$APPS/macbook-tempo.desktop" "$ICO/macbook-tempo.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "tempo: removido"; exit 0
fi
install -Dm755 "$AQUI/tempo.py" /usr/local/bin/macbook-tempo
install -Dm644 "$AQUI/tempo_dados.py" "$LIB/tempo_dados.py"
install -d "$LIB/amostras"
install -m644 "$AQUI"/amostras/*.json "$LIB/amostras/"
install -Dm644 "$AQUI/macbook-tempo.desktop" "$APPS/macbook-tempo.desktop"
install -Dm644 "$AQUI/macbook-tempo.svg" "$ICO/macbook-tempo.svg"
python3 -m py_compile /usr/local/bin/macbook-tempo "$LIB/tempo_dados.py"
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "tempo: instalado"
