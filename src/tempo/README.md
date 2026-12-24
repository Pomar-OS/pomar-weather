# Tempo

O app Tempo do macOS, feito para o Pomar OS (PyQt5). Binário: `macbook-tempo`.

## O que tem
- **Lateral** com as cidades salvas: cada cartão com o céu da cidade, a hora de lá, a temperatura, a condição e
  máx./mín. A busca em cima (⌘F ou ⌘N) acha cidades pelo nome em português; clicar adiciona. Botão direito move e
  remove. ⌘↑/⌘↓ trocam de cidade.
- **Painel**: o céu do momento (degradê por condição e dia/noite; nuvens que passam, chuva, neve ou estrelas),
  cidade, temperatura grande, condição e máx./mín.; **Próximas 24 horas** (com "Agora", chance de chuva e o nascer
  e o pôr do sol no meio; roda do mouse ou setas para rolar); **Previsão para 10 dias** com a barra de mínima e
  máxima no degradê de temperatura e o ponto da temperatura atual; cartões **Índice UV**, **Nascer/Pôr do sol**
  (curva do sol), **Vento** (bússola, rajadas e direção), **Precipitação** (últimas e próximas 24 h), **Sensação**,
  **Umidade** (ponto de orvalho), **Visibilidade** e **Pressão** (manômetro).
- **Leve**: a animação redesenha só a faixa de cima, a 12 quadros/s, e só com a janela em foco
  (`POMAR_TEMPO_SEM_ANIMACAO=1` desliga).
- **Privacidade**: o mesmo provedor do widget Clima, open-meteo.com — sem chave, sem conta e só para as cidades
  escolhidas (nada de localização automática). Atribuição "Dados: Open-Meteo.com (CC BY 4.0)" no rodapé.
- **Sem rede**: cache de cada cidade (válido por 15 min, atualiza sozinho a cada 15 min com o app aberto, ⌘R
  força); offline mostra o último dado, as 24 horas a partir da hora atual e "Atualizado há 3 horas · sem conexão".
- °C, km/h, hPa, mm; textos em pt-BR. Sem cidade salva, começa com a do widget Clima da Central (se houver).
- A lateral segue o claro/escuro do sistema (`~/.config/macbook-aparencia`); o céu segue o dia e a noite da cidade.

## Dados
Cidades em `~/.local/share/pomar/tempo/cidades.json`; cache em `~/.cache/pomar/tempo/<lat>_<lon>.json`.

## Arquivos
- `tempo.py` → `/usr/local/bin/macbook-tempo` (janela, céu, ícones e cartões desenhados)
- `tempo_dados.py` → `/usr/local/share/pomar/tempo/` (URLs, leitura da resposta, cache, textos dos cartões)
- `amostras/*.json`: respostas reais gravadas do open-meteo (São Paulo, Reykjavík, busca "Lisboa") para os testes
- `macbook-tempo.desktop`, `macbook-tempo.svg`, `instalar.sh` (root: `instalar.sh [usuário]`, `--remover`)
- `teste_tempo.py`: `python3 teste_tempo.py [/usr/local/bin/macbook-tempo]` (offscreen, nunca usa a rede)

Opções: `--version`. `POMAR_TEMPO_ROLAR=<px>` rola o painel (só para as capturas).
