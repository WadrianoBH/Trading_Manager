
"""Adiciona fator de escala financeira individual por conta.

Revisão: 0003_fator_escala_conta
A alteração preserva os dados cadastrais e históricos existentes.
"""

from alembic import op

revision = "0003_fator_escala_conta"
down_revision = "0002_modelo_operacional"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE forex.contas
        ADD COLUMN IF NOT EXISTS fator_escala
        NUMERIC(18,8) NOT NULL DEFAULT 1
    """)


def downgrade():
    raise RuntimeError(
        "Downgrade automático bloqueado: a revisão adiciona configuração "
        "financeira por conta. Faça backup e planeje reversão específica."
    )
