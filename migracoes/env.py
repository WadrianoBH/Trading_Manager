from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import engine_from_config, pool

PASTA_PROJETO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PASTA_PROJETO))

from app.config import configuracoes  # noqa: E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

if not configuracoes.endereco_banco:
    raise RuntimeError("DATABASE_URL não foi configurada no arquivo .env.")

config.set_main_option(
    "sqlalchemy.url",
    configuracoes.endereco_banco.replace("%", "%%"),
)

target_metadata = None


def executar_migracoes_offline():
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def executar_migracoes_online():
    configuracao_conexao = config.get_section(config.config_ini_section) or {}
    mecanismo = engine_from_config(
        configuracao_conexao,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with mecanismo.connect() as conexao:
        context.configure(connection=conexao, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    executar_migracoes_offline()
else:
    executar_migracoes_online()
