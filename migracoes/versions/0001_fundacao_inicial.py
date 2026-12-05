"""Cria a estrutura inicial imutável do Trading Manager.

Revisão: 0001_fundacao_inicial
Não editar o SQL desta revisão após sua publicação.
"""

from pathlib import Path
from alembic import op

revision = "0001_fundacao_inicial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    arquivo_sql = (
        Path(__file__).resolve().parent
        / "estrutura"
        / "0001_fundacao_inicial.sql"
    )
    comando_sql = arquivo_sql.read_text(encoding="utf-8")
    for instrucao in comando_sql.split(";"):
        instrucao = instrucao.strip()
        if instrucao:
            op.execute(instrucao)


def downgrade():
    raise RuntimeError(
        "Downgrade bloqueado por segurança. Faça backup e planeje "
        "uma migração corretiva específica."
    )
