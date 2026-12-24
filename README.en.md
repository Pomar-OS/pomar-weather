[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Weather

The macOS Weather: animated sky, next 24 hours, 10 days and cards, only for the cities you choose.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Tempo**).

![Weather](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/tempo.webp)

## What it does

- Sidebar with your cities, each with its sky, local time, temperature and high/low
- A light animated sky that follows the condition and the city's day or night
- Next 24 hours with chance of rain, sunrise and sunset; 10-day forecast with low/high bars
- Cards: UV index, sunrise/sunset, wind with compass, precipitation, feels like, humidity, visibility and pressure
- Data from Open-Meteo, no API key and no automatic location; works offline with the last data
- °C, km/h and Portuguese texts

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘F / ⌘N | search and add a city |
| ⌘R | refresh |
| ⌘↑ / ⌘↓ | previous / next city |
| ⌃⌘S | show or hide the sidebar |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

