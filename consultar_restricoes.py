from sqlalchemy import text
from app.database import obter_mecanismo_banco

mecanismo = obter_mecanismo_banco()

with mecanismo.connect() as conexao:
    resultado = conexao.execute(text("""
        SELECT
            tabela.relname AS tabela,
            indice.relname AS indice,
            pg_get_indexdef(indice.oid) AS definicao
        FROM pg_class tabela
        JOIN pg_index i ON i.indrelid = tabela.oid
        JOIN pg_class indice ON indice.oid = i.indexrelid
        JOIN pg_namespace esquema ON esquema.oid = tabela.relnamespace
        WHERE esquema.nspname = 'forex'
          AND tabela.relname IN (
              'eventos_recebidos',
              'snapshots_contas',
              'ordens',
              'negocios',
              'posicoes_abertas',
              'movimentacoes'
          )
        ORDER BY tabela.relname, indice.relname
    """)).mappings().all()

    print("\n=== ÍNDICES DAS TABELAS ===")

    for item in resultado:
        print(f"\nTabela: {item['tabela']}")
        print(f"Índice: {item['indice']}")
        print(f"Definição: {item['definicao']}")

    resultado = conexao.execute(text("""
        SELECT
            tabela.relname AS tabela,
            restricao.conname AS restricao,
            restricao.contype AS tipo,
            pg_get_constraintdef(restricao.oid) AS definicao
        FROM pg_constraint restricao
        JOIN pg_class tabela ON tabela.oid = restricao.conrelid
        JOIN pg_namespace esquema ON esquema.oid = tabela.relnamespace
        WHERE esquema.nspname = 'forex'
          AND tabela.relname IN (
              'eventos_recebidos',
              'snapshots_contas',
              'ordens',
              'negocios',
              'posicoes_abertas',
              'movimentacoes'
          )
        ORDER BY tabela.relname, restricao.conname
    """)).mappings().all()

    print("\n=== RESTRIÇÕES E RELACIONAMENTOS ===")

    for item in resultado:
        print(f"\nTabela: {item['tabela']}")
        print(f"Restrição: {item['restricao']}")
        print(f"Tipo: {item['tipo']}")
        print(f"Definição: {item['definicao']}")
