from sqlalchemy import text
from app.database import obter_mecanismo_banco

mecanismo = obter_mecanismo_banco()

tabelas = [
    "eventos_recebidos",
    "snapshots_contas",
    "ordens",
    "negocios",
    "posicoes_abertas",
    "movimentacoes",
]

with mecanismo.connect() as conexao:
    for tabela in tabelas:
        resultado = conexao.execute(
            text("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'forex'
                  AND table_name = :tabela
                ORDER BY ordinal_position
            """),
            {"tabela": tabela},
        ).mappings().all()

        print(f"\n=== TABELA: {tabela} ===")

        for coluna in resultado:
            print(
                f"{coluna['column_name']} | "
                f"{coluna['data_type']} | "
                f"aceita nulo: {coluna['is_nullable']}"
            )