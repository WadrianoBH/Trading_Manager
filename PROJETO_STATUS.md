# Trading Manager â€” Status do Projeto

**VersÃ£o atual do dashboard:** 0.2.0
**PrÃ³xima versÃ£o em desenvolvimento:** 0.3.0
**Data da atualizaÃ§Ã£o:** 2026-12-01
**Fase:** evoluÃ§Ã£o do dashboard financeiro e preparaÃ§Ã£o das prÃ³ximas funcionalidades
**Ambiente:** Windows 11 + Python + FastAPI + PostgreSQL 16.1
**Banco:** `trading_manager`
**Schema principal:** `forex`

## 1. Objetivo do projeto

Desenvolver uma plataforma centralizada para acompanhamento financeiro e operacional de mÃºltiplas contas de Forex, inicialmente com suporte a MetaTrader 4 e MetaTrader 5.

A arquitetura prevÃª conectores distribuÃ­dos, comunicaÃ§Ã£o com uma API central e armazenamento histÃ³rico no PostgreSQL.

O projeto tambÃ©m prevÃª expansÃ£o futura para operaÃ§Ãµes da B3 e apuraÃ§Ã£o fiscal.

## 2. Arquitetura definida

- Backend em Python com FastAPI.
- Banco de dados PostgreSQL.
- Dashboard web.
- Conectores independentes para MT4 e MT5.
- Protocolo comum de comunicaÃ§Ã£o.
- Identidade individual por terminal.
- Conectores somente leitura.
- AtualizaÃ§Ã£o de snapshots com intervalo-alvo de aproximadamente 3 segundos.
- Possibilidade futura de centralizaÃ§Ã£o em servidor Linux ou VPS Windows.
- ConversÃ£o financeira centralizada no backend.
- PreservaÃ§Ã£o dos valores e moedas originais recebidos dos terminais.
- ConsolidaÃ§Ã£o financeira em USD, utilizando somente as conversÃµes implementadas.
- PreparaÃ§Ã£o para comunicaÃ§Ã£o distribuÃ­da entre computadores e servidores.

**DecisÃ£o financeira atual:** nÃ£o implementar conversÃ£o para BRL nesta fase. A conversÃ£o cambial para reais serÃ¡ planejada posteriormente, prÃ³xima ao desenvolvimento da apuraÃ§Ã£o fiscal, com definiÃ§Ã£o de fonte, data e critÃ©rios de cÃ¢mbio.

## 3. Ambiente operacional atual

- Sistema operacional: Windows 11.
- Python em ambiente virtual `.venv`.
- PostgreSQL 16.1.
- Banco de dados: `trading_manager`.
- Projeto: `D:\Adriano\Programacao\Python\Trading_Manager`.
- AplicaÃ§Ã£o local: `http://127.0.0.1:8000`.
- DocumentaÃ§Ã£o da API: `/docs`.
- Dashboard: versÃ£o 0.2.0.

ExecuÃ§Ã£o habitual:

```powershell
cd D:\Adriano\Programacao\Python\Trading_Manager
.\.venv\Scripts\Activate.ps1
python executar.py
```

## 4. Funcionalidades concluÃ­das

### 4.1 FundaÃ§Ã£o do sistema â€” v0.1.2

- Estrutura inicial do banco de dados.
- Schema `forex`.
- Cadastro de corretoras, contas e terminais.
- Estrutura de operaÃ§Ãµes, ordens, negÃ³cios e posiÃ§Ãµes.
- HistÃ³rico de conexÃµes e snapshots.
- Controle de identidade dos terminais.
- MigraÃ§Ãµes Alembic validadas.

### 4.2 Cadastros â€” v0.2.0

- Cadastro de corretoras.
- Cadastro de contas.
- Cadastro de terminais.
- AssociaÃ§Ã£o entre contas e terminais.
- IdentificaÃ§Ã£o individual dos terminais.
- Tipo de conta Micro disponÃ­vel.
- Moeda USC disponÃ­vel no cadastro.
- EdiÃ§Ã£o de contas existente, com alteraÃ§Ã£o controlada dos campos permitidos.

### 4.3 Conector MetaTrader 4

IntegraÃ§Ã£o ponta a ponta validada em 28/11/2026.

- EA conector MT4 versÃ£o 1.03.
- ComunicaÃ§Ã£o com a API local.
- AutenticaÃ§Ã£o do terminal.
- Envio automÃ¡tico de snapshots.
- Intervalo de envio de aproximadamente 3 segundos.
- Fila local simples para reenvio do Ãºltimo snapshot pendente.
- Tratamento de eventos e idempotÃªncia no backend.
- Registro operacional em arquivo de log.
- Respostas HTTP 200 confirmadas.
- Armazenamento dos snapshots no PostgreSQL.

**Conta utilizada na validaÃ§Ã£o histÃ³rica:**
- Corretora: HFM.
- Plataforma: MT4.
- Login: 1501537.
- Terminal: PC Principal - HFM.
- Moeda: USD.

**SeguranÃ§a:** o conector Ã© somente leitura e nÃ£o necessita de senha de negociaÃ§Ã£o.

**Fonte preservada no projeto:**

`conectores\mt4\EA_TradingManager_Conector_v1_03.mq4`

### 4.4 Conector MetaTrader 5

IntegraÃ§Ã£o ponta a ponta validada em 28/11/2026.

- EA conector MT5 versÃ£o 1.00.
- ComunicaÃ§Ã£o com a mesma API utilizada pelo MT4.
- AutenticaÃ§Ã£o individual do terminal.
- Envio periÃ³dico de snapshots.
- Fila local simples para reenvio do Ãºltimo snapshot pendente.
- Respostas HTTP 200 confirmadas.
- Armazenamento dos dados no PostgreSQL.
- ComunicaÃ§Ã£o simultÃ¢nea com o conector MT4 validada.
- ValidaÃ§Ã£o do nÃºmero da conta antes de iniciar a comunicaÃ§Ã£o.

**Conta utilizada na validaÃ§Ã£o histÃ³rica:**
- Corretora: Hantec.
- Plataforma: MT5.
- Login: 50385315.
- Terminal: PC Principal - Hantec MT5.
- Tipo: Micro.
- Moeda original: USC.
- Alavancagem: 1:500.

**SeguranÃ§a:** o conector Ã© somente leitura e nÃ£o necessita de senha de negociaÃ§Ã£o.

**Fonte preservada no projeto:**

`conectores\mt5\EA_TradingManager_Conector_v1_00.mq5`

### 4.5 API de recepÃ§Ã£o e consulta

Rotas principais:

- `/api/health`
- `/api/v1/snapshots/conta`
- `/api/v1/eventos`
- `/api/v1/terminais/{identificador_terminal}/heartbeat`
- `/api/painel/resumo`
- `/api/painel/evolucao`

A rota `/api/painel/resumo` consulta os dados financeiros armazenados e apresenta:

- Indicadores de contas cadastradas e conectadas.
- Terminais online.
- PatrimÃ´nio por moeda.
- Lucro ou prejuÃ­zo flutuante.
- Saldo das contas.
- Margem e margem livre.
- Ãšltimo recebimento de dados.
- Estado da conexÃ£o.
- Equivalentes financeiros em USD quando a moeda possui conversÃ£o implementada.

A rota `/api/painel/evolucao` fornece os dados histÃ³ricos agrupados para o grÃ¡fico de evoluÃ§Ã£o patrimonial.

### 4.6 ConversÃ£o e consolidaÃ§Ã£o financeira

ImplementaÃ§Ã£o validada em 28/11/2026.

ConversÃµes implementadas:

| Moeda original | EquivalÃªncia em USD |
|---|---:|
| USD | 1,00 |
| USC | 0,01 |

Regras:

- USD permanece inalterado.
- USC Ã© dividido por 100 para apresentaÃ§Ã£o do equivalente em USD.
- Valores originais sÃ£o preservados no banco.
- Valores equivalentes em USD sÃ£o calculados separadamente.
- Moedas sem fator de conversÃ£o implementado nÃ£o sÃ£o convertidas automaticamente.
- O nÃ­vel de margem permanece como percentual e nÃ£o sofre conversÃ£o.
- A moeda informada pelo snapshot Ã© utilizada como referÃªncia para identificar a moeda de origem.
- DivergÃªncias entre a moeda cadastrada e a recebida sÃ£o identificadas pelo backend.
- O fator de escala individual da conta Ã© respeitado quando aplicÃ¡vel.
- Alterar a moeda cadastral nÃ£o converte nem reinterpreta automaticamente os registros histÃ³ricos.

**ConsolidaÃ§Ã£o atual:** valores em USD e equivalentes de USC sÃ£o consolidados em USD. Outras moedas permanecem separadas enquanto nÃ£o houver conversÃ£o definida.

**BRL:** conversÃ£o para reais adiada para uma etapa futura, prÃ³xima da apuraÃ§Ã£o fiscal.

### 4.7 Dashboard financeiro

- Tema escuro preservado.
- Indicadores financeiros.
- Tabela de contas monitoradas.
- IdentificaÃ§Ã£o da corretora e plataforma.
- Saldo, patrimÃ´nio e resultado flutuante.
- Valores originais e equivalentes em USD.
- Status de conexÃ£o.
- DiagnÃ³stico da aplicaÃ§Ã£o e banco de dados.
- AtualizaÃ§Ã£o automÃ¡tica a cada 3 segundos.
- ConsolidaÃ§Ã£o financeira das contas em USD.
- SeparaÃ§Ã£o dos valores por moedas sem conversÃ£o implementada.

### 4.8 EdiÃ§Ã£o de contas â€” implementada e testada em 30/11/2026

Foi implementada a ediÃ§Ã£o de contas existentes no mÃ³dulo de cadastros.

**Campos que podem ser alterados:**
- Nome de exibiÃ§Ã£o.
- Tipo de conta.
- Moeda.
- Alavancagem.

**Campos protegidos contra alteraÃ§Ã£o por essa funÃ§Ã£o:**
- Corretora vinculada.
- NÃºmero da conta/login.
- Plataforma.
- UUID da conta.
- Identificador e vÃ­nculo do terminal.

A atualizaÃ§Ã£o Ã© realizada pela rota:

`PATCH /api/cadastros/contas/{conta_id}`

A operaÃ§Ã£o atualiza somente os quatro campos permitidos na tabela `forex.contas`, mantendo o registro existente e seus identificadores.

**Interface:**
- BotÃ£o Editar na lista de contas.
- Janela prÃ³pria para ediÃ§Ã£o.
- Dados de identificaÃ§Ã£o apresentados somente para consulta.
- Campos editÃ¡veis preenchidos com os valores atuais.
- AtualizaÃ§Ã£o da lista apÃ³s a gravaÃ§Ã£o.

**ValidaÃ§Ã£o realizada:**
- O botÃ£o Editar foi exibido corretamente.
- A janela abriu e apresentou os dados da conta.
- O nome de exibiÃ§Ã£o de uma conta RoboForex foi alterado com o sufixo ` - TESTE`.
- A gravaÃ§Ã£o foi confirmada na interface.
- O nome original foi restaurado e a restauraÃ§Ã£o tambÃ©m funcionou.
- Nenhuma alteraÃ§Ã£o foi realizada nos conectores MT4/MT5 ou nas rotas de comunicaÃ§Ã£o dos snapshots durante essa implementaÃ§Ã£o.

**Regra para contas Micro:** o tipo da conta e a moeda sÃ£o informaÃ§Ãµes distintas. Quando a conta utiliza centavos de dÃ³lar, cadastrar `Micro` como tipo e `USC` como moeda original.

### 4.9 GrÃ¡fico de evoluÃ§Ã£o patrimonial â€” implementado e testado em 01/12/2026

Foi concluÃ­da a primeira versÃ£o do painel de evoluÃ§Ã£o patrimonial.

**PerÃ­odos disponÃ­veis:**
- 24 horas.
- 7 dias.
- 30 dias.
- 90 dias.

**InformaÃ§Ãµes apresentadas:**
- EvoluÃ§Ã£o do saldo.
- EvoluÃ§Ã£o do patrimÃ´nio.
- Lucro ou prejuÃ­zo flutuante.

**Recursos da interface:**
- SeleÃ§Ã£o de perÃ­odo.
- SeleÃ§Ã£o de moeda.
- Legenda das trÃªs sÃ©ries financeiras.
- GrÃ¡fico em canvas.
- Grade e eixos de valores.
- Indicador de carregamento.
- InformaÃ§Ã£o de atualizaÃ§Ã£o.
- Mensagens para situaÃ§Ãµes sem dados.
- Layout responsivo.

**API:**

`GET /api/painel/evolucao?periodo=7d`

**Agrupamentos utilizados:**

| PerÃ­odo | Intervalo |
|---|---|
| 24h | 5 minutos |
| 7d | 30 minutos |
| 30d | 2 horas |
| 90d | 6 horas |

**ValidaÃ§Ã£o realizada:**
- API respondeu com sucesso para o perÃ­odo de 7 dias.
- Retorno de dados para as moedas USD e USC.
- Consulta de 151 pontos histÃ³ricos na validaÃ§Ã£o realizada.
- AtualizaÃ§Ã£o automÃ¡tica do grÃ¡fico a cada 15 segundos.
- AtualizaÃ§Ã£o dos demais dados do dashboard mantida a cada 3 segundos.
- Seletor de perÃ­odo e moeda funcionando.
- Interface conferida pelo usuÃ¡rio apÃ³s atualizaÃ§Ã£o do navegador.

**Regras importantes:**
- USD e USC permanecem separados no grÃ¡fico.
- NÃ£o converter USC para USD dentro das sÃ©ries histÃ³ricas do grÃ¡fico.
- NÃ£o converter valores para BRL nesta fase.
- A quantidade de contas pode variar entre pontos histÃ³ricos.
- A ausÃªncia de snapshots de uma conta em determinado intervalo nÃ£o deve bloquear a apresentaÃ§Ã£o do grÃ¡fico.

**Estado:** funcionalidade concluÃ­da e aceita pelo usuÃ¡rio. NÃ£o realizar alteraÃ§Ãµes estÃ©ticas ou funcionais sem necessidade identificada.

## 5. Contas monitoradas atualmente

O ambiente operacional evoluiu desde a validaÃ§Ã£o inicial com duas contas.

Atualmente, existem seis contas ativas conectadas, com snapshots recebidos em intervalo aproximado de 3 segundos.

| Corretora | Plataforma | IdentificaÃ§Ã£o | Moeda |
|---|---|---|---|
| HFM | MT4 | Real | USD |
| Hantec | MT5 | Principal | USC |
| Exness | MT5 | Principal | USC |
| RoboForex | MT5 | Principal | USD |
| HFM | MT5 | Principal | USC |
| XM | MT5 | Principal | USD |

**ObservaÃ§Ãµes:**
- A conta RoboForex utiliza fator de escala individual de 0,01.
- A moeda USC Ã© armazenada em seu valor bruto, sem divisÃ£o por 100 no armazenamento.
- A equivalÃªncia para USD Ã© calculada separadamente.
- As informaÃ§Ãµes histÃ³ricas de validaÃ§Ã£o das duas primeiras contas nÃ£o representam os valores financeiros atuais.
- O estado atual deve ser consultado no dashboard e na API, sem utilizar nÃºmeros antigos como referÃªncia de saldo ou patrimÃ´nio.

## 6. DiagnÃ³stico tÃ©cnico â€” v0.3.0

Em 29/11/2026 foi iniciado o diagnÃ³stico da comunicaÃ§Ã£o entre os conectores, a API e o banco de dados, antes de qualquer alteraÃ§Ã£o nos conectores.

### 6.1 Estrutura de comunicaÃ§Ã£o identificada

O backend possui:

- AutenticaÃ§Ã£o individual dos terminais por token Bearer.
- ValidaÃ§Ã£o dos identificadores UUID.
- VerificaÃ§Ã£o de terminal e conta ativos.
- Controle de eventos recebidos.
- IdentificaÃ§Ã£o de eventos duplicados.
- Registro de snapshots financeiros.
- Registro de histÃ³rico de conexÃµes.
- Rota especÃ­fica para heartbeat.

### 6.2 Filas locais dos conectores

Os dois conectores possuem mecanismos bÃ¡sicos de reenvio:

- MT4: `TradingManager_snapshot_pendente.json`.
- MT5: `TradingManager_snapshot_pendente_MT5.json`.

O mecanismo preserva o Ãºltimo snapshot pendente e tenta reenviÃ¡-lo quando a comunicaÃ§Ã£o Ã© restabelecida.

**LimitaÃ§Ã£o identificada:** essa implementaÃ§Ã£o nÃ£o representa uma fila histÃ³rica completa. Durante uma indisponibilidade prolongada, nÃ£o existe garantia de armazenamento individual de todos os snapshots produzidos.

Uma fila persistente e mais robusta poderÃ¡ ser avaliada na evoluÃ§Ã£o dos agentes distribuÃ­dos, mediante autorizaÃ§Ã£o expressa para alteraÃ§Ãµes nos conectores.

### 6.3 DiagnÃ³stico do heartbeat

O backend possui a rota:

`POST /api/v1/terminais/{identificador_terminal}/heartbeat`

A rota atualiza os campos de Ãºltima comunicaÃ§Ã£o e Ãºltimo heartbeat do terminal, alÃ©m de registrar o evento no histÃ³rico de conexÃµes.

Entretanto, na anÃ¡lise dos cÃ³digos-fonte:

- O conector MT4 v1.03 nÃ£o possui chamada ao endpoint de heartbeat.
- O conector MT5 v1.00 nÃ£o possui chamada ao endpoint de heartbeat.

Portanto, a existÃªncia da rota no backend nÃ£o significa que os conectores jÃ¡ estejam utilizando esse mecanismo.

**RestriÃ§Ã£o de desenvolvimento:** os conectores MT4 e MT5, seus protocolos, endereÃ§os, portas, autenticaÃ§Ã£o e comunicaÃ§Ã£o devem permanecer intactos. Qualquer alteraÃ§Ã£o nessa camada exige autorizaÃ§Ã£o expressa e prÃ©via do usuÃ¡rio.

### 6.4 DiagnÃ³stico do banco de dados

Foram identificadas estruturas para:

- Eventos recebidos.
- HistÃ³rico de conexÃµes.
- Snapshots de contas.
- Ãšltimo heartbeat.
- Ãšltima comunicaÃ§Ã£o.
- Tentativas de processamento.
- Erros de processamento.

Essas estruturas oferecem uma base para implementar o monitoramento e o processamento distribuÃ­do.

### 6.5 Resultado da consulta de diagnÃ³stico

Na consulta realizada em 29/11/2026:

- Os dois terminais estavam cadastrados e ativos no banco.
- O Ãºltimo heartbeat registrado para o HFM estava desatualizado em aproximadamente 21 horas e 51 minutos.
- O terminal Hantec ainda nÃ£o apresentava heartbeat registrado.
- Os Ãºltimos snapshots das duas contas estavam aproximadamente 9 minutos e 37 segundos atrasados no momento da consulta.
- O histÃ³rico de conexÃµes apresentava apenas um registro de heartbeat, referente ao HFM.

**InterpretaÃ§Ã£o:** terminal ativo no cadastro nÃ£o significa terminal conectado em tempo real.

TambÃ©m foi identificado que o painel utiliza a atualizaÃ§Ã£o dos snapshots, com limite de 15 segundos, como referÃªncia para considerar uma conta conectada. A evoluÃ§Ã£o deverÃ¡ separar claramente a comunicaÃ§Ã£o do terminal da atualizaÃ§Ã£o dos dados financeiros.

Esses resultados representam o momento da consulta e nÃ£o devem ser interpretados como uma mediÃ§Ã£o permanente do funcionamento dos terminais.

### 6.6 PreservaÃ§Ã£o dos conectores

Os fontes originais foram copiados para dentro do projeto, sem substituir os EAs instalados nos MetaTraders.

Estrutura:

```text
Trading_Manager/
â””â”€â”€ conectores/
    â”œâ”€â”€ mt4/
    â”‚   â””â”€â”€ EA_TradingManager_Conector_v1_03.mq4
    â””â”€â”€ mt5/
        â””â”€â”€ EA_TradingManager_Conector_v1_00.mq5
```

Arquivos conferidos no Windows:

| Arquivo | Tamanho |
|---|---:|
| MT4 v1.03 | 18.091 bytes |
| MT5 v1.00 | 18.368 bytes |

Esses arquivos sÃ£o as cÃ³pias-fonte de referÃªncia para as prÃ³ximas evoluÃ§Ãµes.

Nenhuma alteraÃ§Ã£o funcional foi realizada nos conectores durante o diagnÃ³stico.

## 7. Estado atual dos componentes

| Componente | SituaÃ§Ã£o |
|---|---|
| PostgreSQL | Validado |
| FastAPI | Validado |
| Cadastros | Operacional |
| EdiÃ§Ã£o de contas | Implementada e testada |
| AutenticaÃ§Ã£o do terminal MT4 | Validada |
| Conector MT4 v1.03 | Validado anteriormente |
| AutenticaÃ§Ã£o do terminal MT5 | Validada |
| Conector MT5 v1.00 | Validado anteriormente |
| RecepÃ§Ã£o simultÃ¢nea de snapshots | Validada anteriormente |
| Seis contas ativas conectadas | Estado operacional informado |
| Armazenamento histÃ³rico | Operacional |
| API de consulta do painel | Validada |
| ConversÃ£o USC para USD | Validada |
| ConsolidaÃ§Ã£o financeira em USD | Validada |
| Dashboard financeiro | Operacional |
| GrÃ¡fico de evoluÃ§Ã£o patrimonial | Implementado e testado |
| SeleÃ§Ã£o de perÃ­odos e moedas | Operacional |
| Endpoint de heartbeat no backend | Identificado |
| Envio de heartbeat pelos EAs | Ainda nÃ£o implementado |
| Fila persistente histÃ³rica | Ainda nÃ£o implementada |
| Monitoramento independente por heartbeat | Pendente |
| ConversÃ£o cambial para BRL | Adiada |
| MÃ³dulo de apuraÃ§Ã£o fiscal | Futuro |

## 8. Backup e recuperaÃ§Ã£o

Em 01/12/2026 foi realizado um backup completo do projeto e do banco de dados PostgreSQL.

**DiretÃ³rio de backup:**

`D:\Adriano\Programacao\Python\Backups\Trading_Manager_backup_2026-12-01_100641`

**CÃ³pia do projeto:**
- 569 diretÃ³rios copiados.
- 4.090 arquivos copiados.
- Aproximadamente 90,69 MB.
- Zero falhas informadas pelo Robocopy.

**Banco de dados:**
- Dump PostgreSQL no formato custom.
- Arquivo: `trading_manager.backup`.
- Banco de origem: `trading_manager`.
- Backup concluÃ­do sem erro informado.

**Importante:** preservar essa cÃ³pia como ponto de restauraÃ§Ã£o. NÃ£o modificar, apagar ou sobrescrever esse backup. Novos backups deverÃ£o utilizar novos diretÃ³rios com data e hora.

O backup do projeto contÃ©m arquivos de configuraÃ§Ã£o que podem incluir credenciais. Manter o diretÃ³rio protegido e nÃ£o compartilhar publicamente.

## 9. PrÃ³ximas etapas

### v0.3.0 â€” EvoluÃ§Ã£o operacional e preparaÃ§Ã£o dos agentes distribuÃ­dos

A prÃ³xima etapa deverÃ¡ avanÃ§ar sem comprometer as funcionalidades jÃ¡ validadas.

1. Consolidar a documentaÃ§Ã£o tÃ©cnica e o estado atual do projeto.
2. Revisar o funcionamento do monitoramento de conexÃµes no backend.
3. Avaliar a separaÃ§Ã£o entre estado de conexÃ£o e atualizaÃ§Ã£o dos snapshots.
4. Avaliar a robustez do processamento e da recuperaÃ§Ã£o de eventos.
5. Planejar o mecanismo de fila persistente.
6. Planejar a arquitetura de agentes distribuÃ­dos.
7. Preparar a compatibilidade com mÃºltiplos computadores e terminais.
8. Avaliar a futura centralizaÃ§Ã£o em servidor Windows ou Linux.

**Regra para os conectores:** nenhuma alteraÃ§Ã£o nos EAs MT4/MT5 serÃ¡ realizada sem autorizaÃ§Ã£o expressa e prÃ©via. O planejamento poderÃ¡ ser feito, mas a implementaÃ§Ã£o deverÃ¡ aguardar essa autorizaÃ§Ã£o.

### EvoluÃ§Ãµes posteriores

- v0.4.0 â€” HistÃ³rico financeiro, relatÃ³rios e aprimoramento da evoluÃ§Ã£o patrimonial.
- v0.5.0 â€” ConsolidaÃ§Ã£o de mÃºltiplas moedas e taxas cambiais histÃ³ricas, incluindo planejamento da conversÃ£o para BRL.
- v0.6.0 â€” Indicadores de performance e gestÃ£o de risco.
- v0.7.0 â€” ApuraÃ§Ã£o fiscal para Forex.
- v0.8.0 â€” IntegraÃ§Ã£o com operaÃ§Ãµes da B3.
- v0.9.0 â€” ApuraÃ§Ã£o fiscal para B3.
- v1.0.0 â€” ConsolidaÃ§Ã£o anual e relatÃ³rios financeiros e fiscais.

As versÃµes representam o planejamento evolutivo e poderÃ£o ser ajustadas conforme as entregas efetivamente concluÃ­das.

## 10. Cuidados e decisÃµes permanentes

- Preservar `.env` e `.venv`.
- Nunca compartilhar tokens ou credenciais.
- NÃ£o armazenar senhas de negociaÃ§Ã£o.
- NÃ£o alterar os conectores sem autorizaÃ§Ã£o expressa.
- NÃ£o alterar protocolo, endpoints, endereÃ§os, portas ou autenticaÃ§Ã£o sem autorizaÃ§Ã£o.
- Preservar o funcionamento dos snapshots.
- Fazer backup antes de alteraÃ§Ãµes estruturais.
- NÃ£o modificar backups existentes.
- Conferir tabelas e relacionamentos antes de executar SQL.
- NÃ£o executar migraÃ§Ãµes ou exclusÃµes sem validaÃ§Ã£o prÃ©via.
- NÃ£o expor a API Ã  internet sem planejamento e validaÃ§Ã£o de seguranÃ§a.
- Preservar a compatibilidade do protocolo entre MT4 e MT5.
- Manter a conversÃ£o financeira centralizada no backend.
- Preservar os valores e moedas originais recebidos dos terminais.
- NÃ£o antecipar a conversÃ£o para BRL.
- Evitar dupla contagem entre operaÃ§Ãµes e negÃ³cios.
- Manter importaÃ§Ãµes financeiras identificadas por UUID Ãºnico e com histÃ³rico auditÃ¡vel.
- Entregar sempre arquivos completos para substituiÃ§Ã£o, nunca alteraÃ§Ãµes fragmentadas.
- Realizar uma etapa por vez, conferindo os resultados antes de prosseguir.
- Preservar os arquivos-fonte originais e manter versÃµes anteriores dos conectores.
- NÃ£o solicitar o envio de tokens, senhas ou arquivos de configuraÃ§Ã£o sensÃ­veis.
- Priorizar soluÃ§Ãµes no backend e frontend quando nÃ£o houver necessidade de alterar conectores.
- Evitar verificaÃ§Ãµes repetitivas que nÃ£o agreguem seguranÃ§a ou qualidade Ã  etapa atual.

## 11. Ponto de continuidade

Em 01/12/2026, o projeto mantÃ©m a versÃ£o 0.2.0 do dashboard como Ãºltima versÃ£o funcional.

Os conectores MT4 HFM v1.03 e MT5 Hantec v1.00 permanecem preservados no diretÃ³rio `conectores`.

O ambiente operacional evoluiu para seis contas ativas conectadas, com recepÃ§Ã£o periÃ³dica de snapshots.

A ediÃ§Ã£o de contas foi implementada e testada.

O grÃ¡fico de evoluÃ§Ã£o patrimonial foi implementado e validado, com perÃ­odos de 24 horas, 7 dias, 30 dias e 90 dias, seleÃ§Ã£o de moeda e apresentaÃ§Ã£o de saldo, patrimÃ´nio e resultado flutuante.

A API de evoluÃ§Ã£o estÃ¡ operacional e utiliza os snapshots histÃ³ricos armazenados no PostgreSQL.

Foi realizado um backup completo do projeto e do banco de dados em 01/12/2026, criando um ponto de restauraÃ§Ã£o.

O diagnÃ³stico anterior da v0.3.0 identificou que o backend jÃ¡ possui suporte a heartbeat, mas os conectores ainda nÃ£o utilizam essa rota. TambÃ©m foi identificada a necessidade de aprimorar a fila local de snapshots e separar o monitoramento da conexÃ£o da atualizaÃ§Ã£o dos dados financeiros.

**PrÃ³xima atividade:** concluir a atualizaÃ§Ã£o da documentaÃ§Ã£o do projeto e, em seguida, escolher a prÃ³xima evoluÃ§Ã£o funcional do dashboard ou do backend, preservando os componentes que jÃ¡ estÃ£o funcionando.

A versÃ£o atual do dashboard permanece 0.2.0 atÃ© que as novas funcionalidades sejam implementadas, testadas e validadas.
