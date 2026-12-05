# Trading Manager â€” Arquitetura

**Data de referÃªncia:** 05/12/2026
**SituaÃ§Ã£o:** arquitetura conhecida em nÃ­vel de componentes; inventÃ¡rio detalhado de arquivos ainda em consolidaÃ§Ã£o.

## 1. VisÃ£o geral

```text
Terminais MetaTrader 4 / MetaTrader 5
                 |
          Conectores locais
                 |
       API / Backend FastAPI
                 |
       ServiÃ§os de domÃ­nio
                 |
          PostgreSQL
                 |
       APIs de consulta do painel
                 |
       Interface web / JavaScript
```

## 2. Camadas conhecidas

### Interface
- Template principal conhecido: `app/templates/index.html`.
- JavaScript principal: `app/static/js/app.js`.
- Scripts especializados conhecidos:
  - `app/static/js/tabela_resultado_historico.js`
  - `app/static/js/conversor_relatorio_html.js`
  - `app/static/js/importacao_csv_generica.js`
- O inventÃ¡rio de todos os scripts carregados e suas dependÃªncias deve ser concluÃ­do antes da modularizaÃ§Ã£o.

### Backend
- InicializaÃ§Ã£o: `main.py`.
- Banco de dados: `app/database.py`.
- Rotas conhecidas:
  - `app/rotas/painel.py`
  - `app/rotas/resultado_financeiro.py`
  - `app/rotas/importacao_csv_generica.py`
- Outros mÃ³dulos de rotas registrados em `main.py`: cadastros, terminais, conectores, histÃ³rico financeiro, importaÃ§Ãµes e leitura de relatÃ³rios.
- ServiÃ§o financeiro conhecido: `app/servicos/consolidacao_financeira.py`.

### Banco de dados
- PostgreSQL 16.
- Banco `trading_manager`.
- Schema principal `forex`.
- Tabelas conhecidas incluem `contas`, `corretoras`, `terminais`, `operacoes`, `movimentacoes`, `snapshots_contas`, `negocios`, `ordens`, `posicoes_abertas`, `eventos_recebidos` e `historico_conexoes`.

## 3. Limites arquiteturais protegidos

- Conectores MT4/MT5 e seu protocolo de comunicaÃ§Ã£o.
- AutenticaÃ§Ã£o e identificaÃ§Ã£o de terminais.
- Rotas e processamento de eventos dos conectores.
- Regras financeiras, sinais dos valores e critÃ©rios de consolidaÃ§Ã£o.
- Dados histÃ³ricos e rastreabilidade de importaÃ§Ãµes.

Esses limites nÃ£o impedem melhorias futuras; exigem que mudanÃ§as sejam isoladas, mapeadas e testadas.

## 4. ModularizaÃ§Ã£o da interface

A divisÃ£o final dos mÃ³dulos JavaScript ainda nÃ£o estÃ¡ aprovada. A estrutura deverÃ¡ ser definida a partir do inventÃ¡rio real de `app.js`, do template e dos scripts jÃ¡ existentes. NÃ£o criar mÃ³dulos por suposiÃ§Ã£o nem duplicar funÃ§Ãµes jÃ¡ atendidas por scripts especializados.

## 5. PendÃªncias de arquitetura

- InventÃ¡rio integral das funÃ§Ãµes e eventos do `app.js` de referÃªncia.
- Mapa das dependÃªncias entre funÃ§Ãµes e variÃ¡veis globais.
- Mapa das chamadas HTTP e dos elementos HTML associados.
- Mapa de scripts e ordem de carregamento no template.
- DefiniÃ§Ã£o da divisÃ£o modular e do plano de migraÃ§Ã£o.
