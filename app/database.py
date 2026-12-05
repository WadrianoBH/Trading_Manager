import logging

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import configuracoes

registrador = logging.getLogger(__name__)
_mecanismo_banco = None


def obter_mecanismo_banco():
    global _mecanismo_banco

    if not configuracoes.endereco_banco:
        return None

    if _mecanismo_banco is None:
        _mecanismo_banco = create_engine(
            configuracoes.endereco_banco,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            pool_recycle=1800,
        )

    return _mecanismo_banco


def verificar_banco_de_dados():
    mecanismo_banco = obter_mecanismo_banco()

    if mecanismo_banco is None:
        return {
            "status": "nao_configurado",
            "mensagem": "Banco de dados não configurado.",
        }

    try:
        with mecanismo_banco.connect() as conexao:
            conexao.execute(text("SELECT 1"))
        return {"status": "conectado"}
    except SQLAlchemyError:
        # Detalhes técnicos ficam no log do servidor, nunca na resposta pública.
        registrador.exception("Falha ao verificar conexão com PostgreSQL.")
        return {
            "status": "erro",
            "mensagem": "Não foi possível conectar ao banco de dados.",
        }


# Aliases mantidos para compatibilidade com versões anteriores.
get_engine = obter_mecanismo_banco
database_status = verificar_banco_de_dados
