from sqlalchemy import text
from app.database import obter_mecanismo_banco

mecanismo = obter_mecanismo_banco()

with mecanismo.connect() as conexao:
    resultado = conexao.execute(text("""
        SELECT
            column_name,
            data_type,
            is_nullable,
            column_default
        FROM information_schema.columns
        WHERE table_schema = 'forex'
          AND table_name = 'contas'
        ORDER BY ordinal_position
    """)).mappings().all()

    print("\n=== ESTRUTURA DA TABELA CONTAS ===")

    for item in resultado:
        print(dict(item))

    resultado = conexao.execute(text("""
        SELECT
            id,
            corretora_id,
            identificador,
            numero_conta,
            plataforma,
            moeda,
            ativa
        FROM forex.contas
        ORDER BY id
    """)).mappings().all()

    print("\n=== CONTAS CADASTRADAS ===")

    for item in resultado:
        print(dict(item))