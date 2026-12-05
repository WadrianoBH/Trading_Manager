# Protocolo de comunicação dos conectores — especificação v1

**Status nesta versão:** especificação aprovada para orientar o desenvolvimento. Os endpoints ainda não estão implementados na v0.1.2.

## Objetivo
Um protocolo HTTPS único para conectores MT4 e MT5, independentemente de o terminal estar em Windows, Linux/Wine ou VPS Windows. Cada conector adapta os dados da plataforma para o formato comum. O servidor não envia comandos de negociação; a comunicação é somente leitura.

## Envelope comum de evento

```json
{
  "versao_protocolo": 1,
  "identificador_evento": "UUID",
  "tipo_evento": "negocio_atualizado",
  "criado_em_utc": "2026-11-27T17:00:00Z",
  "identificador_terminal": "UUID",
  "identificador_conta": "conta-cadastrada-no-servidor",
  "plataforma": "MT4",
  "dados": {},
  "dados_originais": {}
}
```

O exemplo é um contrato conceitual, não um endpoint funcional nesta versão. `dados` contém os campos normalizados; `dados_originais` preserva a representação nativa quando disponível.

## Tipos de evento previstos
- `heartbeat`
- `snapshot_conta`
- `ordem_atualizada`
- `negocio_novo`
- `posicao_atualizada`
- `movimentacao_conta`
- `sincronizacao_historico_concluida`

## Regras obrigatórias
1. Cada terminal recebe identidade própria e credencial individual.
2. O servidor armazena somente hash da credencial; o segredo em texto puro é exibido uma única vez no provisionamento.
3. Toda comunicação remota utiliza HTTPS/TLS. Não publicar a API diretamente na internet sem proxy TLS, firewall, autenticação e limites de requisição.
4. O identificador do evento é UUID e a combinação terminal + identificador do evento é a chave de idempotência.
5. Em falha de rede, o conector mantém fila local persistente e reenvia o mesmo evento com o mesmo UUID.
6. O servidor confirma recebimento somente depois de persistir o evento. Reenvios duplicados não podem duplicar negócios ou movimentações.
7. Datas são enviadas em UTC, no formato ISO 8601.
8. Valores monetários, preços e volumes devem ser enviados como strings decimais para evitar perda de precisão JSON.
9. O conector não envia senha de negociação e não abre, altera ou fecha operações.
10. O servidor valida se a conta informada pertence ao terminal autenticado.

## Endpoints planejados
- `POST /api/v1/terminais/{identificador_terminal}/heartbeat`
- `POST /api/v1/eventos`
- `POST /api/v1/snapshots/conta`

Esses caminhos serão confirmados ao implementar a API; não devem ser utilizados por conectores nesta versão.

## Frequência e sincronização
A meta inicial é atualizar snapshots financeiros a cada poucos segundos (alvo configurável de aproximadamente 3 segundos). Histórico de ordens, negócios e movimentações será incremental, com cursor/última data confirmada. A fila local deve sobreviver ao reinício do terminal ou do sistema operacional.

## Separação de responsabilidades
- Conector MQL4: coleta e normaliza dados disponíveis no MT4.
- Conector MQL5: coleta e normaliza ordens, deals e posições do MT5.
- Servidor: autentica, valida, persiste, deduplica e consolida.
- Nenhum conector pode assumir que os tickets de ordem, negócio e posição são equivalentes entre plataformas.
