from sqlalchemy import text
from app.database import obter_mecanismo_banco

mecanismo = obter_mecanismo_banco()

with mecanismo.connect() as conexao:
    tabelas = conexao.execute(
        text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'forex'
              AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """)
    ).scalars().all()

    print("\n=== TABELAS DO ESQUEMA FOREX ===")

    for tabela in tabelas:
        print(tabela)
