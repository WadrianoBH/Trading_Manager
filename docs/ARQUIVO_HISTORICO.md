# Arquivo Histórico — Trading Manager

## 2026-12-01 — Evolução patrimonial e consolidação do dashboard

Foi implementado e validado o gráfico de evolução patrimonial no dashboard, permitindo acompanhar o comportamento financeiro das contas ao longo do tempo.

Foi criada a rota `GET /api/painel/evolucao`, com suporte aos períodos:
- 24 horas.
- 7 dias.
- 30 dias.
- 90 dias.

A API utiliza os registros históricos de snapshots, considerando o horário de coleta (`coletado_em`) e aplicando o fator de escala individual de cada conta.

O gráfico apresenta três séries:
- Saldo.
- Patrimônio.
- Resultado flutuante.

Foram adicionados controles para seleção do período e da moeda, mantendo USD e USC separados, sem conversão automática entre moedas.

A atualização do gráfico ocorre a cada 15 segundos, enquanto o restante do painel continua com atualização automática a cada 3 segundos.

A API foi testada com sucesso no período de 7 dias, retornando dados de duas moedas e 151 pontos. O funcionamento visual e os controles do gráfico também foram conferidos no dashboard.

Foi realizado um backup integral do projeto e do banco PostgreSQL em 01/12/2026, incluindo os arquivos locais do projeto e um dump do banco `trading_manager`. A operação foi concluída sem falhas.

**Preservação:** os conectores MT4/MT5, o protocolo de comunicação, a autenticação dos terminais e o envio de snapshots foram preservados.

**Resultado:** primeira versão do gráfico de evolução patrimonial concluída e validada. A versão do dashboard permanece 0.2.0.

## 2026-11-30 — Manutenção de cadastros — Edição controlada de contas

Foi implementada e validada a funcionalidade de edição de contas no dashboard, como melhoria da versão 0.2.0.

A tela de cadastros passou a oferecer a opção **Editar** para as contas existentes. A edição permite alterar somente os seguintes campos:
- Nome de exibição.
- Tipo de conta.
- Moeda.
- Alavancagem.

Os campos de identificação e vínculo foram preservados e não podem ser alterados por essa funcionalidade:
- Corretora.
- Número/login da conta.
- Plataforma.
- UUID da conta.
- Identificador e associação do terminal.

No backend, foi adicionada a rota `PATCH /api/cadastros/contas/{conta_id}`, limitada à atualização dos quatro campos permitidos. A lista de contas continua exibindo o UUID, e as funcionalidades existentes de cadastro e ativação foram preservadas.

A edição foi testada em uma conta RoboForex: o nome de exibição foi alterado temporariamente e, em seguida, restaurado ao valor original. As duas operações foram concluídas com sucesso.

Também foi registrada a regra para contas Micro: o tipo de conta e a moeda são informações distintas. Na conta Hantec Micro, a moeda original USC deve ser mantida; para equivalência em dólares americanos, considera-se 100 USC = 1 USD.

**Preservação:** não foram alterados os conectores MT4/MT5, o protocolo de comunicação, a autenticação dos terminais, o envio de snapshots, nem as rotas de comunicação existentes.

**Resultado:** edição controlada de contas concluída e validada. A versão do dashboard permanece 0.2.0.

## 2026-11-28 — v0.2.0 — Integração MT4 e dashboard

Concluída a primeira integração operacional entre MetaTrader 4, API FastAPI e PostgreSQL.

Foram implementados e validados os cadastros de corretoras, contas e terminais, além da API de recepção de dados e do EA conector MT4 versão 1.03.

O conector passou a realizar autenticação do terminal e envio periódico de snapshots. Também foram implementados mecanismos de fila local, idempotência e registro de atividades em arquivo de log.

A comunicação entre MT4, API e PostgreSQL foi validada com respostas HTTP 200 e armazenamento dos snapshots no banco de dados.

Foi criada a rota `/api/painel/resumo`, responsável por disponibilizar informações de contas, terminais, snapshots e totais financeiros agrupados por moeda.

O dashboard foi atualizado para apresentar:
- Quantidade de contas cadastradas e conectadas.
- Quantidade de terminais online.
- Patrimônio, saldo e resultado flutuante por moeda.
- Tabela de contas e informações dos terminais.
- Diagnóstico da API e do banco de dados.
- Atualização automática a cada 3 segundos.

A integração foi testada com uma conta HFM MT4 no ambiente Windows 11 e PostgreSQL 16.1. Os dados recebidos foram conferidos no banco e apresentados corretamente no dashboard.

**Resultado:** primeira integração MT4 ponta a ponta concluída e validada. O próximo grande marco é o desenvolvimento do conector MT5.

## 2026-11-27 — Validação da instalação v0.1.2

Após a atualização dos arquivos, foi realizado backup do banco `trading_manager` e aplicada a migração Alembic `0002_modelo_operacional`. O comando `alembic current` confirmou `0002_modelo_operacional (head)`.

A consulta ao schema `forex` confirmou as 13 tabelas: `contas`, `contas_estrategias`, `corretoras`, `estrategias`, `eventos_recebidos`, `historico_conexoes`, `movimentacoes`, `negocios`, `operacoes`, `ordens`, `posicoes_abertas`, `snapshots_contas` e `terminais`.

A aplicação foi iniciada com `python executar.py`, o dashboard abriu no navegador e `/api/health` retornou aplicação online, versão 0.1.2 e PostgreSQL conectado.

`.env` e `.venv` locais foram preservados. A validação cobre o ambiente local Windows 11 + PostgreSQL 16.1; Docker, Linux e instalação limpa continuam pendentes.

## 2026-11-27 — v0.1.2

Consolidação do modelo de dados para preparar os conectores MT4 e MT5. Criadas entidades separadas para ordens e negócios, associação de estratégias por conta/Magic Number, aprimoramento de idempotência e snapshots, proteção de detalhes internos no endpoint de saúde e especificação do protocolo comum.

Migração 0002 aditiva; downgrade automático bloqueado.

## 2026-11-27 — v0.1.1

Revisão de portabilidade, caminhos independentes do diretório atual, preparação Docker e início do controle de migrações com Alembic.

O usuário atualizou a instalação Windows e validou `/api/health` com versão 0.1.1 e PostgreSQL conectado.

## 2026-11-27 — v0.1.0

Fundação inicial: PostgreSQL 16.1, banco `trading_manager`, schema `forex`, dashboard e endpoint `/api/health` validados no Windows 11.