# Roadmap â€” Trading Manager

**Ãšltima atualizaÃ§Ã£o:** 2026-11-30
**VersÃ£o atual do dashboard:** 0.2.0
**PrÃ³xima versÃ£o em desenvolvimento:** 0.3.0

## 1. VisÃ£o geral

O Trading Manager estÃ¡ sendo desenvolvido para centralizar o acompanhamento financeiro e operacional de mÃºltiplas contas de Forex, inicialmente com suporte a MetaTrader 4 e MetaTrader 5.

A arquitetura prevÃª conectores independentes, comunicaÃ§Ã£o por protocolo comum, agentes distribuÃ­dos e armazenamento centralizado no PostgreSQL.

A evoluÃ§Ã£o futura contempla histÃ³rico financeiro, indicadores de desempenho, gestÃ£o de risco, apuraÃ§Ã£o fiscal e integraÃ§Ã£o com operaÃ§Ãµes da B3.

## 2. Etapas concluÃ­das

- [x] **v0.1.0 â€” FundaÃ§Ã£o inicial**
  - Estrutura inicial do projeto.
  - ConfiguraÃ§Ã£o do ambiente Python.
  - PreparaÃ§Ã£o da conexÃ£o com PostgreSQL.

- [x] **v0.1.1 â€” Robustez e infraestrutura**
  - OrganizaÃ§Ã£o dos caminhos do projeto.
  - PreparaÃ§Ã£o para Windows e Linux.
  - Estrutura inicial para Docker.
  - ConfiguraÃ§Ã£o do Alembic.

- [x] **v0.1.2 â€” Modelo operacional**
  - ConsolidaÃ§Ã£o do modelo de ordens, negÃ³cios e posiÃ§Ãµes.
  - VÃ­nculo entre conta, estratÃ©gia e Magic Number.
  - Estrutura de eventos e snapshots.
  - HistÃ³rico de conexÃµes.
  - EspecificaÃ§Ã£o do protocolo comum.
  - InstalaÃ§Ã£o local validada em Windows 11 + PostgreSQL 16.1.

- [x] **v0.2.0 â€” Cadastros, integraÃ§Ã£o MT4 e MT5 e dashboard**
  - Cadastros de corretoras, contas e terminais.
  - API de recepÃ§Ã£o de dados.
  - AutenticaÃ§Ã£o individual dos terminais.
  - Conector MT4 v1.03.
  - Conector MT5 v1.00.
  - ComunicaÃ§Ã£o dos dois conectores com a mesma API.
  - Envio periÃ³dico de snapshots.
  - Fila local simples para reenvio do Ãºltimo snapshot pendente.
  - Controle de idempotÃªncia.
  - Registro de logs dos conectores.
  - ComunicaÃ§Ã£o MT4 e MT5 â†’ API â†’ PostgreSQL validada.
  - Dashboard com atualizaÃ§Ã£o automÃ¡tica.
  - ConsolidaÃ§Ã£o financeira entre USD e USC.
  - ConversÃ£o USC para USD.
  - DiagnÃ³stico da aplicaÃ§Ã£o e do banco de dados.
  - ExibiÃ§Ã£o do UUID da conta na lista de cadastros.
  - EdiÃ§Ã£o controlada de contas: alteraÃ§Ã£o de nome de exibiÃ§Ã£o, tipo, moeda e alavancagem.
  - ProteÃ§Ã£o dos dados de identificaÃ§Ã£o da conta na interface de ediÃ§Ã£o: corretora, login, plataforma e UUID.
  - Teste de ediÃ§Ã£o e restauraÃ§Ã£o do nome de exibiÃ§Ã£o de uma conta RoboForex concluÃ­do com sucesso.

**ObservaÃ§Ã£o sobre a ediÃ§Ã£o de contas:** a implementaÃ§Ã£o e a validaÃ§Ã£o foram concluÃ­das em 30/11/2026 como melhoria do mÃ³dulo de cadastros. A versÃ£o identificada do dashboard permanece 0.2.0.

## 3. VersÃ£o atual em desenvolvimento

### v0.3.0 â€” Agentes DistribuÃ­dos

Objetivo: preparar o Trading Manager para funcionar com mÃºltiplos terminais, computadores e futuramente um servidor central, com maior confiabilidade na comunicaÃ§Ã£o e recuperaÃ§Ã£o automÃ¡tica de falhas.

**Etapa 1 â€” DiagnÃ³stico e preparaÃ§Ã£o**

- [x] Preservar os fontes originais dos conectores MT4 e MT5 no projeto.
- [x] Analisar a estrutura de autenticaÃ§Ã£o da API.
- [x] Identificar a rota de heartbeat existente no backend.
- [x] Analisar o mecanismo atual de fila local dos dois conectores.
- [x] Identificar a diferenÃ§a entre terminal cadastrado como ativo e terminal efetivamente conectado.
- [ ] Concluir a anÃ¡lise detalhada do endpoint de heartbeat.
- [ ] Conferir o comportamento das rotas e respostas da API.

**Etapa 2 â€” Monitoramento de conexÃ£o**

- [ ] Implementar envio periÃ³dico de heartbeat no MT4.
- [ ] Implementar envio periÃ³dico de heartbeat no MT5.
- [ ] Registrar corretamente os eventos de conexÃ£o.
- [ ] Separar o estado de comunicaÃ§Ã£o do terminal da atualizaÃ§Ã£o dos snapshots financeiros.
- [ ] Identificar terminais sem comunicaÃ§Ã£o.
- [ ] Exibir informaÃ§Ãµes de Ãºltima comunicaÃ§Ã£o no dashboard.

**Etapa 3 â€” Confiabilidade da comunicaÃ§Ã£o**

- [ ] Aprimorar a fila local dos conectores.
- [ ] Preservar eventos pendentes durante indisponibilidades.
- [ ] Implementar reenvio controlado.
- [ ] Evitar duplicaÃ§Ã£o de eventos.
- [ ] Implementar tratamento de reconexÃ£o.
- [ ] Registrar falhas e tentativas de comunicaÃ§Ã£o.

**Etapa 4 â€” Arquitetura distribuÃ­da**

- [ ] Preparar comunicaÃ§Ã£o com mÃºltiplos computadores.
- [ ] Permitir a administraÃ§Ã£o de vÃ¡rios terminais por conta.
- [ ] Preparar conexÃ£o com servidor central.
- [ ] Planejar suporte a VPS Windows.
- [ ] Planejar suporte a Linux com Wine.
- [ ] Validar comunicaÃ§Ã£o simultÃ¢nea de mÃºltiplos terminais.

**CritÃ©rio de conclusÃ£o da v0.3.0:** os conectores deverÃ£o conseguir identificar a situaÃ§Ã£o de comunicaÃ§Ã£o, recuperar-se de falhas e transmitir os dados pendentes de forma controlada, sem comprometer a integridade das informaÃ§Ãµes.

## 4. PrÃ³ximas versÃµes planejadas

### v0.4.0 â€” HistÃ³rico financeiro e grÃ¡ficos

- [ ] Organizar histÃ³rico de snapshots.
- [ ] Criar evoluÃ§Ã£o patrimonial por conta.
- [ ] Criar grÃ¡ficos de saldo e patrimÃ´nio.
- [ ] Exibir evoluÃ§Ã£o do lucro e prejuÃ­zo.
- [ ] Permitir consulta por perÃ­odos.
- [ ] Comparar evoluÃ§Ã£o entre contas.
- [ ] Consolidar resultados histÃ³ricos.

### v0.5.0 â€” ConsolidaÃ§Ã£o de mÃºltiplas moedas

- [ ] Ampliar suporte a moedas.
- [ ] Implementar taxas cambiais histÃ³ricas.
- [ ] Separar valores originais e equivalentes.
- [ ] Criar consolidaÃ§Ã£o financeira por moeda.
- [ ] Criar consolidaÃ§Ã£o geral em moeda de referÃªncia.
- [ ] Preservar rastreabilidade das conversÃµes.

### v0.6.0 â€” Performance e gestÃ£o de risco

- [ ] Indicadores de desempenho.
- [ ] Resultado por conta.
- [ ] Resultado por estratÃ©gia.
- [ ] Agrupamento por Magic Number.
- [ ] AnÃ¡lise de exposiÃ§Ã£o financeira.
- [ ] GestÃ£o de risco.
- [ ] HistÃ³rico de operaÃ§Ãµes.
- [ ] GrÃ¡ficos de desempenho operacional.

### v0.7.0 â€” Livro fiscal Forex

- [ ] OrganizaÃ§Ã£o do histÃ³rico de operaÃ§Ãµes.
- [ ] IdentificaÃ§Ã£o dos resultados realizados.
- [ ] ConversÃµes cambiais histÃ³ricas.
- [ ] Regras de apuraÃ§Ã£o tributÃ¡ria.
- [ ] ValidaÃ§Ã£o dos critÃ©rios legais aplicÃ¡veis.
- [ ] RelatÃ³rios de apoio Ã  apuraÃ§Ã£o.
- [ ] PreparaÃ§Ã£o dos dados para declaraÃ§Ã£o.

### v0.8.0 â€” IntegraÃ§Ã£o B3

- [ ] Estrutura para ativos negociados na B3.
- [ ] Cadastro de ativos e operaÃ§Ãµes.
- [ ] ImportaÃ§Ã£o de operaÃ§Ãµes.
- [ ] IntegraÃ§Ã£o com fontes de dados e corretoras.
- [ ] OrganizaÃ§Ã£o de notas e movimentaÃ§Ãµes.
- [ ] ConsolidaÃ§Ã£o dos dados da B3.

### v0.9.0 â€” ApuraÃ§Ã£o fiscal B3

- [ ] OrganizaÃ§Ã£o das operaÃ§Ãµes.
- [ ] CÃ¡lculo de resultados.
- [ ] SeparaÃ§Ã£o por tipo de operaÃ§Ã£o.
- [ ] Regras tributÃ¡rias aplicÃ¡veis.
- [ ] RelatÃ³rios de apoio Ã  apuraÃ§Ã£o.

### v1.0.0 â€” ConsolidaÃ§Ã£o anual

- [ ] Fechamento anual.
- [ ] ConsolidaÃ§Ã£o Forex e B3.
- [ ] RelatÃ³rios financeiros consolidados.
- [ ] RelatÃ³rios de apoio ao IRPF.
- [ ] RevisÃ£o geral de seguranÃ§a.
- [ ] RevisÃ£o de desempenho e estabilidade.
- [ ] PreparaÃ§Ã£o para utilizaÃ§Ã£o contÃ­nua em servidor central.

## 5. Arquitetura planejada

A arquitetura final deverÃ¡ permitir que diferentes terminais enviem informaÃ§Ãµes para uma estrutura centralizada.

**Estrutura prevista:**

```text
MetaTrader 4 â”€â”€â”
               â”‚
MetaTrader 5 â”€â”€â”¼â”€â”€> API central â”€â”€> PostgreSQL
               â”‚         â”‚
Outros agentes â”˜         â”‚
                         â–¼
                    Dashboard Web
```

Os agentes poderÃ£o funcionar em:

- Windows 11 local.
- VPS Windows.
- Linux com Wine.
- Outros computadores autorizados.

O objetivo Ã© permitir que novas contas sejam adicionadas sem exigir mudanÃ§as estruturais no nÃºcleo do sistema.

## 6. Diretrizes permanentes do projeto

- Desenvolver e validar inicialmente no Windows 11 local.
- Manter compatibilidade planejada com Windows e Linux.
- Utilizar PostgreSQL como banco central.
- Preservar um protocolo comum para MT4 e MT5.
- Manter os conectores independentes do backend.
- Manter os conectores somente leitura.
- NÃ£o armazenar senhas de negociaÃ§Ã£o.
- NÃ£o compartilhar tokens ou credenciais.
- Preservar os valores e moedas originais recebidos.
- Centralizar as conversÃµes financeiras no backend.
- Fazer backup antes de alteraÃ§Ãµes estruturais.
- Validar mudanÃ§as antes de substituir componentes funcionais.
- Preservar versÃµes anteriores dos conectores.
- NÃ£o modificar funcionalidades jÃ¡ validadas sem necessidade.
- Entregar sempre arquivos completos para substituiÃ§Ã£o, nunca alteraÃ§Ãµes fragmentadas.
- Executar uma etapa por vez e conferir o resultado antes de avanÃ§ar.
- Evitar compartilhamento de arquivos ZIP contendo dados do projeto ou configuraÃ§Ãµes sensÃ­veis.

## 7. OrganizaÃ§Ã£o dos conectores

Os fontes de referÃªncia atualmente preservados sÃ£o:

```text
Trading_Manager/
â””â”€â”€ conectores/
    â”œâ”€â”€ mt4/
    â”‚   â””â”€â”€ EA_TradingManager_Conector_v1_03.mq4
    â””â”€â”€ mt5/
        â””â”€â”€ EA_TradingManager_Conector_v1_00.mq5
```

As futuras versÃµes deverÃ£o manter identificaÃ§Ã£o prÃ³pria e preservar os fontes anteriores.

## 8. Ponto de continuidade

A versÃ£o atual do dashboard permanece em 0.2.0, com integraÃ§Ã£o MT4 e MT5 validada. A ediÃ§Ã£o controlada de contas tambÃ©m foi implementada e testada, sem alterar os conectores ou o protocolo de comunicaÃ§Ã£o dos snapshots.

A prÃ³xima etapa Ã© a v0.3.0 â€” Agentes DistribuÃ­dos.

O diagnÃ³stico inicial jÃ¡ identificou a existÃªncia de uma rota de heartbeat no backend e a ausÃªncia de chamadas a essa rota nos conectores atuais.

O prÃ³ximo trabalho serÃ¡ concluir a anÃ¡lise tÃ©cnica do endpoint e implementar o monitoramento de conexÃ£o nos dois conectores, preservando integralmente as versÃµes originais.

**O objetivo Ã© transformar o Trading Manager em uma plataforma centralizada, confiÃ¡vel e preparada para administrar diversas contas de Forex, independentemente de onde os terminais estejam instalados.**
