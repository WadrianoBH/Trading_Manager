
"""Prepara as tabelas financeiras para importação CSV flexível.

Revisão: 0005_importacao_csv_flexivel

Preserva as revisões anteriores e os registros financeiros existentes.
"""

from alembic import op

revision = "0005_importacao_csv_flexivel"
down_revision = "0004_controle_lotes_importacao"
branch_labels = None
depends_on = None


def upgrade():
    # Operações: campos que podem estar ausentes na origem.
    op.execute("""
        ALTER TABLE forex.operacoes
            ALTER COLUMN ticket_corretora DROP NOT NULL,
            ALTER COLUMN simbolo DROP NOT NULL,
            ALTER COLUMN tipo DROP NOT NULL,
            ALTER COLUMN moeda DROP NOT NULL,
            ALTER COLUMN lucro DROP NOT NULL,
            ALTER COLUMN comissao DROP NOT NULL,
            ALTER COLUMN swap DROP NOT NULL
    """)

    # Preserva taxas separadamente de lucro e comissão.
    op.execute("""
        ALTER TABLE forex.operacoes
        ADD COLUMN IF NOT EXISTS taxas NUMERIC(20,8)
    """)

    # Movimentações: permite preservar campos ausentes.
    op.execute("""
        ALTER TABLE forex.movimentacoes
            ALTER COLUMN identificador_externo DROP NOT NULL,
            ALTER COLUMN tipo DROP NOT NULL,
            ALTER COLUMN ocorrida_em DROP NOT NULL,
            ALTER COLUMN valor DROP NOT NULL,
            ALTER COLUMN moeda DROP NOT NULL
    """)


def downgrade():
    raise RuntimeError(
        "Downgrade automático bloqueado por segurança. "
        "A revisão altera a estrutura financeira. "
        "Faça backup e planeje uma migração corretiva específica."
    )
