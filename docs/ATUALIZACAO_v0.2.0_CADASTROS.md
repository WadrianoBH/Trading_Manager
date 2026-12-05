# Trading Manager v0.2.0 — módulo de cadastros

## Objetivo
Adicionar ao dashboard os cadastros de corretoras, contas de negociação e terminais MT4/MT5, utilizando as tabelas já existentes no schema `forex`.

## Funcionalidades
- Cadastro e listagem de corretoras.
- Ativação e desativação de corretoras sem apagar registros.
- Cadastro e listagem de contas, vinculadas a uma corretora.
- Identificador interno UUID gerado automaticamente para cada conta.
- Cadastro de terminais vinculados a uma conta.
- Identificador UUID e token individual gerados para cada terminal.
- Armazenamento somente do hash SHA-256 do token; o token puro é mostrado uma única vez na tela de confirmação.
- Ativação e desativação de contas e terminais.
- Preservação da tela inicial e do endpoint `/api/health`.

## Banco de dados
Esta atualização não cria, remove ou altera tabelas. Utiliza as tabelas `forex.corretoras`, `forex.contas` e `forex.terminais` já existentes na migração `0001_fundacao_inicial`, incluindo os campos de token adicionados pela migração `0002_modelo_operacional`.

Não é necessário executar `alembic upgrade` para esta atualização.

## Limites desta versão
- O cadastro do terminal ainda não faz o MT4 transmitir dados.
- Os endpoints de heartbeat, eventos e snapshots do protocolo ainda não foram implementados.
- O token é gerado e armazenado como hash, mas sua validação na API de recepção será implementada junto com a autenticação dos conectores.
- A aplicação deve permanecer em ambiente local; não publique a API na internet nesta etapa.
- A conexão MT4 será desenvolvida e testada em etapa posterior.

## Segurança
O token puro não é armazenado no PostgreSQL e não aparece na listagem. O usuário deve copiá-lo e guardá-lo no momento do cadastro. Se perder o token, será necessário implementar/realizar um procedimento de revogação e provisionamento de uma nova credencial antes de conectar o terminal.
