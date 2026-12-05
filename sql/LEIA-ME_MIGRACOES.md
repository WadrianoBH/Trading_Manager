# Migrações do banco

A estrutura inicial e as evoluções são controladas pelo Alembic em `migracoes/versions/`.

- `0001_fundacao_inicial`: fundação original, com SQL congelado em `migracoes/versions/estrutura/0001_fundacao_inicial.sql`.
- `0002_modelo_operacional`: ordens, negócios, vínculo de estratégias por conta, melhorias de eventos e snapshots.

Não execute manualmente os arquivos de migração e não reaplique `001_schema.sql` em uma base existente. Faça backup antes de qualquer migração.
