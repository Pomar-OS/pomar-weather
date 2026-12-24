# Integrar: Tempo

Tudo está em `scripts/remote/arquivos/tempo/`. Fora desta pasta nada foi alterado. "Tempo" é o nome do próprio
macOS em português: vale para as duas marcas, sem chave no pacote de marca.

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Tempo (estilo macOS): previsão do open-meteo (sem chave, só das cidades escolhidas), com cache para usar offline
bash "$ARQ/tempo/instalar.sh" "$DESKTOP_USER" || aviso "Tempo não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/tempo/instalar.sh" --remover || true
```

Sem pacote novo (rede pelo `QtNetwork` do PyQt5). As amostras gravadas vão para
`/usr/local/share/pomar/tempo/amostras` (o teste instalado usa).

## 2. Ligação com a Central (nada mudado)

Sem cidades salvas, o Tempo começa com a cidade do widget Clima (`~/.config/macbook-notificacoes/config.json` →
`clima_local`). O provedor e os códigos de condição são os mesmos do widget. Proposta futura (não feita): o
clique no widget Clima abrir `macbook-tempo`.

## 3. Dock e Colheita (fora desta pasta; não editei)

No Mac o Tempo não fica na Dock. Proposta: só na Colheita, `macos/launchpad.py`, lista `PRIMEIRA`:
`'macbook-tempo.desktop'` depois de `'macbook-relogio.desktop'`.

## 4. Testes (85-testes.sh)

```bash
teste_app "Tempo"                tempo/teste_tempo.py /usr/local/bin/macbook-tempo
```

(O teste nunca usa a rede: lê `amostras/*.json`.) Captura (precisa de rede ou do cache):

```bash
  app 49-tempo                   macbook-tempo
```

## 5. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Tempo próprio (`macbook-tempo`, PyQt5) com o open-meteo, o mesmo provedor do widget Clima | Sem chave, sem conta e sem rastrear a localização: só as cidades que a pessoa escolhe. O KWeather é Kirigami e destoa. Atribuição CC BY 4.0 no rodapé |
| 2026-12-24 | Painel todo desenhado (céu em degradê por condição e dia/noite, 24 horas, 10 dias, 8 cartões); a animação só na faixa de cima, a 12 q/s e só com a janela em foco | Visual do Mac sem pesar na HD 3000 |
| 2026-12-24 | Cache de cada cidade (15 min) e uso offline com "Atualizado há X" | Funciona sem rede com o último dado; as 24 horas andam com o relógio |

## 6. scripts/publicar/apps.py

```python
    dict(repo='pomar-weather', nome='Tempo', en='Weather', pagina='tempo',
         papel='Tempo', papel_en='Weather',
         fontes=['tempo'], bin='macbook-tempo',
         imagens=['tempo', 'tempo-cartoes'],
         resumo='O Tempo do macOS: céu animado, próximas 24 horas, 10 dias e cartões, só para as cidades que você escolher.',
         resumo_en='The macOS Weather: animated sky, next 24 hours, 10 days and cards, only for the cities you choose.',
         itens=['Lateral com as suas cidades, cada uma com o céu, a hora local, a temperatura e máx./mín.',
                'Céu animado e leve, conforme a condição e o dia ou a noite da cidade',
                'Próximas 24 horas com chance de chuva, nascer e pôr do sol; previsão para 10 dias com barras de mínima e máxima',
                'Cartões: índice UV, nascer/pôr do sol, vento com bússola, precipitação, sensação, umidade, visibilidade e pressão',
                'Dados do Open-Meteo, sem chave e sem localização automática; funciona offline com o último dado',
                '°C, km/h e textos em português'],
         itens_en=['Sidebar with your cities, each with its sky, local time, temperature and high/low',
                   'A light animated sky that follows the condition and the city\'s day or night',
                   'Next 24 hours with chance of rain, sunrise and sunset; 10-day forecast with low/high bars',
                   'Cards: UV index, sunrise/sunset, wind with compass, precipitation, feels like, humidity, visibility and pressure',
                   'Data from Open-Meteo, no API key and no automatic location; works offline with the last data',
                   '°C, km/h and Portuguese texts'],
         atalhos=[('⌘F / ⌘N', 'buscar e adicionar cidade', 'search and add a city'), ('⌘R', 'atualizar', 'refresh'),
                  ('⌘↑ / ⌘↓', 'cidade anterior / seguinte', 'previous / next city'),
                  ('⌃⌘S', 'mostrar ou ocultar a lateral', 'show or hide the sidebar')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Tempo → Tempo (`macbook-tempo`) | Weather → Tempo (`macbook-tempo`) |
| Tempo ▸ Minha Localização → não há (escolha a cidade; sem rastrear) | Weather ▸ My Location → none (pick a city; no tracking) |
| Tempo ▸ mapas e alertas severos → não há | Weather ▸ maps and severe alerts → none |
| Central de Notificações ▸ widget Tempo → widget Clima (mesmo provedor) | Notification Center ▸ Weather widget → Clima widget (same provider) |
