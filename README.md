🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Tempo

O Tempo do macOS: céu animado, próximas 24 horas, 10 dias e cartões, só para as cidades que você escolher.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Tempo](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/tempo.webp)

## O que faz

- Lateral com as suas cidades, cada uma com o céu, a hora local, a temperatura e máx./mín.
- Céu animado e leve, conforme a condição e o dia ou a noite da cidade
- Próximas 24 horas com chance de chuva, nascer e pôr do sol; previsão para 10 dias com barras de mínima e máxima
- Cartões: índice UV, nascer/pôr do sol, vento com bússola, precipitação, sensação, umidade, visibilidade e pressão
- Dados do Open-Meteo, sem chave e sem localização automática; funciona offline com o último dado
- °C, km/h e textos em português

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘F / ⌘N | buscar e adicionar cidade |
| ⌘R | atualizar |
| ⌘↑ / ⌘↓ | cidade anterior / seguinte |
| ⌃⌘S | mostrar ou ocultar a lateral |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

