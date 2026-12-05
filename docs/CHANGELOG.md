# Changelog â€” Trading Manager

## v0.3.0 â€” Agentes DistribuÃ­dos
**InÃ­cio do desenvolvimento:** 2026-11-29
**SituaÃ§Ã£o:** em desenvolvimento â€” diagnÃ³stico tÃ©cnico inicial.

### DiagnÃ³stico e preparaÃ§Ã£o
- Preservados os fontes originais dos conectores MT4 e MT5 dentro do projeto.
- Analisada a autenticaÃ§Ã£o individual dos terminais.
- Identificada a rota de heartbeat jÃ¡ existente no backend.
- Analisados os mecanismos atuais de fila local dos conectores.
- Identificada a necessidade de separar o estado de conexÃ£o da atualizaÃ§Ã£o dos snapshots financeiros.
- Identificada a necessidade de aprimorar a persistÃªncia e o reenvio de eventos durante indisponibilidades.

### SituaÃ§Ã£o identificada
- Os conectores MT4 v1.03 e MT5 v1.00 ainda nÃ£o enviam heartbeat.
- O backend jÃ¡ possui endpoint especÃ­fico para heartbeat.
- Os conectores possuem fila local simples para reenvio do Ãºltimo snapshot pendente.
- A fila atual nÃ£o representa um histÃ³rico persistente de todos os snapshots produzidos durante uma indisponibilidade.
- O dashboard utiliza a atualizaÃ§Ã£o dos snapshots como referÃªncia para identificar contas conectadas.

### PrÃ³ximas implementaÃ§Ãµes
- Implementar heartbeat nos conectores MT4 e MT5.
- Aprimorar o monitoramento de conexÃ£o.
- Separar comunicaÃ§Ã£o do terminal e atualizaÃ§Ã£o financeira.
- Desenvolver fila local persistente e reenvio controlado.
- Implementar tratamento de reconexÃ£o.
- Preparar comunicaÃ§Ã£o com mÃºltiplos computadores e servidor central.

**ObservaÃ§Ã£o:** nenhuma alteraÃ§Ã£o funcional foi realizada nos conectores durante o diagnÃ³stico inicial. As versÃµes originais permanecem preservadas.

## v0.2.0 â€” Cadastros, integraÃ§Ã£o MT4 e MT5 e dashboard
**Data:** 2026-11-28

### Cadastros
- Implementados os cadastros de corretoras, contas e terminais.
- Validada a associaÃ§Ã£o entre corretora, conta e terminal.
- Disponibilizado o cadastro de contas do tipo Micro.
- Disponibilizado o cadastro de moeda USC.

### API e conector MT4
- Implementada a API de recepÃ§Ã£o de dados do MetaTrader 4.
- Desenvolvido o EA conector MT4 versÃ£o 1.03.
- Implementada autenticaÃ§Ã£o do terminal.
- Implementado envio periÃ³dico de snapshots.
- Implementada fila local simples para reenvio do Ãºltimo snapshot pendente.
- Implementado controle de idempotÃªncia.
- Adicionado registro de atividades e erros em arquivo de log.
- Validada a comunicaÃ§Ã£o MT4 â†’ API â†’ PostgreSQL.
- Confirmadas respostas HTTP 200.

**Conta utilizada na validaÃ§Ã£o:**
- Corretora HFM.
- Login 1501537.
- Plataforma MT4.
- Moeda USD.
- Terminal PC Principal - HFM.

### API e conector MT5
- Desenvolvido o EA conector MT5 versÃ£o 1.00.
- Integrada a comunicaÃ§Ã£o com a mesma API utilizada pelo MT4.
- Implementada autenticaÃ§Ã£o individual do terminal.
- Implementado envio periÃ³dico de snapshots.
- Implementada fila local simples para reenvio do Ãºltimo snapshot pendente.
- Implementado controle de idempotÃªncia.
- Adicionada validaÃ§Ã£o do nÃºmero da conta.
- Confirmadas respostas HTTP 200.
- Validada a recepÃ§Ã£o simultÃ¢nea de dados dos conectores MT4 e MT5.

**Conta utilizada na validaÃ§Ã£o:**
- Corretora Hantec.
- Login 50385315.
- Plataforma MT5.
- Tipo Micro.
- Moeda original USC.
- Terminal PC Principal - Hantec MT5.

### ConversÃ£o e consolidaÃ§Ã£o financeira
- Implementada conversÃ£o de USC para USD no backend.
- Preservados os valores originais recebidos dos terminais.
- Implementada apresentaÃ§Ã£o dos valores originais e equivalentes em USD.
- Implementada consolidaÃ§Ã£o financeira entre contas em USD e USC.
- Mantida a centralizaÃ§Ã£o das regras de conversÃ£o no backend.

### Dashboard
- Criada a rota `/api/painel/resumo`.
- Integrados os dados de contas, terminais e snapshots.
- Implementados indicadores de contas cadastradas e conectadas.
- Implementada consolidaÃ§Ã£o financeira por moeda.
- Adicionada tabela de contas e informaÃ§Ãµes dos terminais.
- Implementado diagnÃ³stico da API e do banco de dados.
- Configurada atualizaÃ§Ã£o automÃ¡tica do painel a cada 3 segundos.

### ValidaÃ§Ã£o
- Ambiente Windows 11 e PostgreSQL 16.1.
- IntegraÃ§Ã£o MT4 HFM validada.
- IntegraÃ§Ã£o MT5 Hantec validada.
- ComunicaÃ§Ã£o simultÃ¢nea dos dois conectores confirmada.
- Snapshots recebidos e armazenados corretamente no banco.
- ConversÃ£o USC para USD validada.
- Dashboard consultando os dados reais da API.
- ConsolidaÃ§Ã£o financeira das contas confirmada visualmente.

### Fontes dos conectores preservadas

- `conectores/mt4/EA_TradingManager_Conector_v1_03.mq4`
- `conectores/mt5/EA_TradingManager_Conector_v1_00.mq5`

### ManutenÃ§Ã£o dos cadastros â€” 2026-11-30
- Implementada a ediÃ§Ã£o de contas existentes na tela de cadastros.
- Adicionado botÃ£o **Editar** na lista de contas e janela prÃ³pria para alteraÃ§Ã£o.
- Permitida a ediÃ§Ã£o somente dos campos: nome de exibiÃ§Ã£o, tipo de conta, moeda e alavancagem.
- Corretora, nÃºmero da conta/login, plataforma e UUID sÃ£o apresentados como dados de identificaÃ§Ã£o e nÃ£o sÃ£o enviados pela interface para alteraÃ§Ã£o.
- A rota `PATCH /api/cadastros/contas/{conta_id}` atualiza somente os quatro campos permitidos na tabela `forex.contas`.
- Mantidos o registro existente, o UUID da conta e a vinculaÃ§Ã£o do terminal.
- Testada a abertura da janela e o carregamento dos dados da conta.
- Testada a alteraÃ§Ã£o do nome de exibiÃ§Ã£o de uma conta RoboForex, seguida da restauraÃ§Ã£o do nome original. As duas gravaÃ§Ãµes foram confirmadas com sucesso.
- A implementaÃ§Ã£o foi realizada sem alteraÃ§Ãµes nos conectores MT4/MT5 ou nas rotas de comunicaÃ§Ã£o dos snapshots.

**Regra de cadastro Micro/USC:** tipo de conta e moeda sÃ£o campos distintos. Para uma conta Micro que apresenta valores em centavos de dÃ³lar, utilizar tipo `Micro` e moeda original `USC`. A conversÃ£o USC para USD continua sendo tratada separadamente pelo backend.

**ObservaÃ§Ã£o sobre versÃ£o:** a ediÃ§Ã£o de contas foi uma melhoria no mÃ³dulo de cadastros apÃ³s a entrega da v0.2.0. Ela nÃ£o altera, por si sÃ³, a identificaÃ§Ã£o da versÃ£o do dashboard, que permanece 0.2.0.

## v0.1.2 â€” ConsolidaÃ§Ã£o da fundaÃ§Ã£o

- Congelado o SQL da revisÃ£o inicial para impedir que futuras alteraÃ§Ãµes modifiquem o histÃ³rico da migraÃ§Ã£o 0001.
- Adicionada migraÃ§Ã£o 0002 para ordens, negÃ³cios, estratÃ©gias por conta/Magic Number e campos de origem/diagnÃ³stico.
- Removida a unicidade de snapshots por conta e timestamp exato; a idempotÃªncia permanece baseada em UUID do evento por terminal.
- Preparados campos de emissÃ£o/revogaÃ§Ã£o de credencial e Ã­ndice Ãºnico de hash do token.
- Respostas de saÃºde nÃ£o expÃµem detalhes internos de erro do PostgreSQL.
- Scripts de inicializaÃ§Ã£o passam a respeitar HOST e PORT do `.env`.
- Documentados o modelo de dados e o protocolo comum dos conectores.

### ValidaÃ§Ã£o da instalaÃ§Ã£o â€” 2026-11-27

- Backup PostgreSQL realizado antes da migraÃ§Ã£o.
- MigraÃ§Ã£o `0002_modelo_operacional` aplicada e confirmada como `(head)`.
- Confirmadas as 13 tabelas do schema `forex`.
- AplicaÃ§Ã£o iniciada com `python executar.py` e dashboard aberto normalmente.
- Endpoint `/api/health` confirmou aplicaÃ§Ã£o `online`, versÃ£o `0.1.2` e banco `conectado`.
- Escopo: ambiente local Windows 11 + PostgreSQL 16.1. NÃ£o foram validados Docker, Linux ou instalaÃ§Ã£o limpa.

## v0.1.1 â€” RevisÃ£o de portabilidade e manutenÃ§Ã£o

- Corrigidos caminhos de templates e arquivos estÃ¡ticos.
- Padronizados novos nomes internos em PortuguÃªs BR.
- Adicionado Dockerfile, Docker Compose e Alembic.

## v0.1.0 â€” FundaÃ§Ã£o inicial

- Estrutura inicial FastAPI, dashboard, endpoint de saÃºde e schema PostgreSQL.
