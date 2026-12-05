# Modelo de dados operacional — v0.1.2

## Princípios
- `contas` identifica a conta de negociação; cada registro pertence a uma corretora e a uma plataforma (MT4 ou MT5).
- `terminais` identifica cada instalação/conector que envia dados para uma conta.
- `ordens` registra instruções e estados de ordens.
- `negocios` registra execuções efetivas (deals), incluindo volume, preço, lucro, comissão, swap e taxas.
- `posicoes_abertas` mantém o retrato atual das posições abertas.
- `operacoes` é mantida por compatibilidade com a primeira versão e não deve ser tratada como substituta definitiva de `ordens` e `negocios`.
- `contas_estrategias` associa uma estratégia a uma conta e ao Magic Number usado naquela conta.
- `eventos_recebidos` mantém a chave de idempotência por terminal e UUID do evento.
- `snapshots_contas` aceita mais de uma coleta no mesmo instante; a ordenação usa data e ID.

## MT4 e MT5
Os conectores deverão normalizar os conceitos próprios de cada plataforma para as tabelas comuns. Os dados brutos recebidos devem continuar preservados em `payload_original` para auditoria e reprocessamento.

No MT5, ordens, deals e posições são entidades diferentes. No MT4, o histórico tradicional de ordens exige adaptação para produzir registros de execução consistentes. O conector será responsável por essa tradução; o servidor não deve inferir que ticket de ordem, ticket de negócio e ticket de posição são sempre iguais.

## Magic Number
O Magic Number é interpretado dentro do contexto de uma conta. Portanto, o mesmo número pode ser utilizado em contas diferentes sem misturar estratégias ou resultados. A restrição única é `(conta_id, magic_number)` em `contas_estrategias`.

## Valores e moedas
Valores monetários e preços usam `NUMERIC`, não ponto flutuante binário. A moeda original deve acompanhar cada registro financeiro. A consolidação entre USD, EUR e BRL será implementada em módulo próprio, com taxa e data da conversão registradas.

## Compatibilidade e migrações
A migração `0001_fundacao_inicial` passa a usar uma cópia imutável do SQL original armazenada em `migracoes/versions/estrutura/`. A migração `0002_modelo_operacional` é aditiva, preserva as tabelas legadas e não apaga registros. Downgrade automático é bloqueado para evitar perda de dados financeiros.
